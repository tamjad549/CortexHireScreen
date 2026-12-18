import * as api from "./api.js";
import * as ui from "./ui.js";

const state = {
  jobs: [],
  jobId: "",
  files: [],
  results: [],
  jobSkills: [],
  skipped: {},
  requiredExperienceYears: null,
  sort: "score",
  filter: "all",
  search: "",
  jobDescription: "",
  jobValidationAttempted: false,
  replaceIndex: null,
};

const byId = (id) => document.getElementById(id);
const jobSelect = byId("saved-jobs");
const jobTitle = byId("job-title");
const jobDescription = byId("job-description");
const resumeInput = byId("resume-files");

function setStep(step) {
  byId("job-panel").hidden = step !== "job";
  byId("resumes-panel").hidden = step !== "resumes";
  byId("results-panel").hidden = step !== "results";
  document.querySelectorAll("[data-step-nav]").forEach((button) => {
    const current = button.dataset.stepNav;
    button.classList.toggle("is-active", current === step);
    button.classList.toggle("is-complete", current !== step && ["resumes", "results"].indexOf(current) < ["resumes", "results"].indexOf(step));
    button.setAttribute("aria-current", current === step ? "step" : "false");
  });
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function updateJobControls() {
  byId("delete-job").disabled = !state.jobId;
  byId("char-count").textContent = `${jobDescription.value.length.toLocaleString()} / 20,000`;
  if (state.jobValidationAttempted) validateJobDetails();
}

function validateJobDetails() {
  const title = jobTitle.value.trim();
  const description = jobDescription.value.trim();
  const titleValid = title.length >= 2 && title.length <= 200;
  const descriptionValid = description.length >= 20 && description.length <= 20000;
  const titleError = byId("job-title-error");
  const descriptionError = byId("job-description-error");
  titleError.textContent = title.length === 0
    ? "Job title is required."
    : "Job title must contain at least 2 characters.";
  descriptionError.textContent = description.length === 0
    ? "Job description is required."
    : "Job description must contain at least 20 characters.";
  titleError.hidden = titleValid;
  descriptionError.hidden = descriptionValid;
  jobTitle.setAttribute("aria-invalid", String(!titleValid));
  jobDescription.setAttribute("aria-invalid", String(!descriptionValid));
  return titleValid && descriptionValid;
}

async function refreshJobs(selectedId = state.jobId) {
  state.jobs = await api.getJobs();
  state.jobId = selectedId || "";
  ui.renderJobs(jobSelect, state.jobs, state.jobId);
  updateJobControls();
}

function selectedSavedJob() {
  return state.jobs.find((job) => job.job_id === state.jobId) || null;
}

async function ensureSavedJob() {
  state.jobValidationAttempted = true;
  if (!validateJobDetails()) {
    const invalidField = jobTitle.getAttribute("aria-invalid") === "true" ? jobTitle : jobDescription;
    invalidField.focus();
    throw new Error("Please complete the required job title and description.");
  }
  const description = jobDescription.value.trim();
  const title = jobTitle.value.trim();
  const saved = await api.saveJob({ title, description }, state.jobId || null);
  state.jobId = saved.job_id;
  state.jobDescription = saved.description;
  await refreshJobs(saved.job_id);
  return saved;
}

function fileValidationMessage(file, excludedIndex = null) {
  const extension = file.name.toLowerCase().split(".").pop();
  if (!["pdf", "docx"].includes(extension)) return `${file.name}: use a PDF or DOCX file.`;
  if (file.size > 5 * 1024 * 1024) return `${file.name}: the maximum file size is 5 MB.`;
  if (excludedIndex == null && state.files.length >= 20) return "You can rank up to 20 resumes at a time.";
  const duplicate = state.files.some((existing, index) => index !== excludedIndex
    && existing.name.toLocaleLowerCase() === file.name.toLocaleLowerCase()
    && existing.size === file.size
    && existing.lastModified === file.lastModified);
  if (duplicate) return `${file.name} is already in the upload list.`;
  return "";
}

function acceptedFiles(fileList) {
  for (const file of fileList) {
    const issue = fileValidationMessage(file);
    if (issue) {
      ui.toast(issue, "error");
      continue;
    }
    state.files.push(file);
  }
  updateFiles();
}

function replaceFile(file) {
  const index = state.replaceIndex;
  state.replaceIndex = null;
  if (index == null || !file) return;
  const issue = fileValidationMessage(file, index);
  if (issue) {
    ui.toast(issue, "error");
    return;
  }
  state.files[index] = file;
  updateFiles();
  ui.toast("Resume replaced.");
}

function updateFiles() {
  ui.renderFiles(byId("file-list"), byId("file-count"), state.files);
  byId("rank-button").disabled = state.files.length === 0;
  byId("clear-files").disabled = state.files.length === 0;
}

function filteredCandidates() {
  const search = state.search.toLocaleLowerCase();
  const results = state.results.filter((candidate) => {
    const decision = candidate.decision || "pending";
    return (state.filter === "all" || decision === state.filter)
      && candidate.name.toLocaleLowerCase().includes(search);
  });
  results.sort((a, b) => {
    if (state.sort === "experience") return (b.experience_years || 0) - (a.experience_years || 0);
    if (state.sort === "name") return a.name.localeCompare(b.name);
    return b.score - a.score;
  });
  return results;
}

function renderResults() {
  const visible = filteredCandidates();
  byId("results-summary").textContent = `${visible.length} of ${state.results.length} candidate${state.results.length === 1 ? "" : "s"} · ranked by job fit`;
  byId("job-skill-wrap").hidden = state.jobSkills.length === 0;
  ui.renderCandidates(
    byId("candidate-list"),
    byId("empty-results"),
    visible,
    state.jobSkills.length,
    state.requiredExperienceYears,
  );
  ui.renderJobSkills(byId("job-skills"), state.jobSkills);
  ui.renderSkipped(byId("skipped-list"), byId("skipped-wrap"), state.skipped);
}

async function rank() {
  ui.clearError();
  if (state.files.length === 0) {
    ui.showError("Choose at least one PDF or DOCX resume to continue.");
    return;
  }
  const button = byId("rank-button");
  ui.setBusy(button, true, "Reading and comparing resumes…");
  ui.hideUploadProgress();
  setStep("resumes");
  try {
    await ensureSavedJob();
    const response = await api.rankResumes(state.jobId, "", state.files, (percent) => {
      const complete = percent >= 100;
      ui.setUploadProgress(
        percent,
        complete ? "Upload complete. Extracting and ranking resumes…" : `Uploading resumes… ${Math.round(percent)}%`,
      );
      if (complete) {
        setStep("results");
        ui.showRankingSkeleton(true);
        byId("results-summary").textContent = "Extracting skills and comparing resume text…";
      }
    });
    state.jobId = response.job_id;
    state.results = response.results;
    state.jobSkills = response.job_skills;
    state.requiredExperienceYears = response.required_experience_years ?? null;
    state.skipped = response.skipped || {};
    ui.showRankingSkeleton(false);
    renderResults();
    await refreshDashboard();
    ui.toast(`${state.results.length} candidates ranked. Review the match details before deciding.`);
    setStep("results");
  } catch (error) {
    ui.showRankingSkeleton(false);
    setStep("resumes");
    ui.showError(error.message || "Could not rank these resumes. Please try again.");
  } finally {
    ui.hideUploadProgress();
    ui.setBusy(button, false, "Rank candidates");
  }
}

async function recordDecision(card, decision) {
  const candidateId = card.dataset.candidateId;
  const note = card.querySelector(".note-input").value.trim();
  try {
    const feedback = await api.saveFeedback(state.jobId, candidateId, decision, note);
    const candidate = state.results.find((item) => item.candidate_id === candidateId);
    if (candidate) {
      candidate.decision = feedback.decision;
      candidate.note = feedback.note;
    }
    ui.toast(`${feedback.candidate_name} marked ${decision}.`);
    renderResults();
    await refreshDashboard();
  } catch (error) {
    ui.showError(error.message || "Could not save this review.");
  }
}

async function openQuestions(card) {
  const candidate = state.results.find((item) => item.candidate_id === card.dataset.candidateId);
  if (!candidate) return;
  ui.clearError();
  const button = card.querySelector('[data-action="questions"]');
  button.disabled = true;
  button.textContent = "Preparing questions…";
  try {
    const result = await api.getQuestions(jobDescription.value.trim(), candidate);
    ui.renderQuestions(byId("question-list"), result.questions);
    byId("question-candidate").textContent = candidate.name;
    byId("question-source").textContent = result.source === "llm" ? "LLM generated" : "Template questions";
    byId("questions-dialog").showModal();
  } catch (error) {
    ui.showError(error.message || "Could not generate interview questions.");
  } finally {
    button.disabled = false;
    button.textContent = "Interview questions";
  }
}

jobTitle.addEventListener("input", updateJobControls);
byId("job-description").addEventListener("input", updateJobControls);
jobSelect.addEventListener("change", () => {
  state.jobId = jobSelect.value;
  const job = selectedSavedJob();
  jobTitle.value = job?.title || "";
  jobDescription.value = job?.description || "";
  state.jobDescription = job?.description || "";
  state.jobValidationAttempted = false;
  jobTitle.removeAttribute("aria-invalid");
  jobDescription.removeAttribute("aria-invalid");
  byId("job-title-error").hidden = true;
  byId("job-description-error").hidden = true;
  updateJobControls();
  ui.clearError();
});

byId("new-job").addEventListener("click", () => {
  state.jobId = "";
  jobSelect.value = "";
  jobTitle.value = "";
  jobDescription.value = "";
  state.jobDescription = "";
  state.jobValidationAttempted = false;
  jobTitle.removeAttribute("aria-invalid");
  jobDescription.removeAttribute("aria-invalid");
  byId("job-title-error").hidden = true;
  byId("job-description-error").hidden = true;
  updateJobControls();
  ui.clearError();
});

byId("save-job").addEventListener("click", async () => {
  ui.clearError();
  const button = byId("save-job");
  button.disabled = true;
  try {
    const saved = await ensureSavedJob();
    jobTitle.value = saved.title;
    jobDescription.value = saved.description;
    ui.toast("Job posting saved.");
  } catch (error) {
    ui.showError(error.message);
  } finally {
    button.disabled = false;
  }
});

byId("delete-job").addEventListener("click", async () => {
  if (!state.jobId) return;
  const button = byId("delete-job");
  button.disabled = true;
  try {
    await api.deleteJob(state.jobId);
    state.jobId = "";
    jobSelect.value = "";
    jobTitle.value = "";
    jobDescription.value = "";
    await refreshJobs("");
    await refreshDashboard();
    updateJobControls();
    ui.toast("Job posting deleted.");
  } catch (error) {
    ui.showError(error.message);
  } finally {
    button.disabled = !state.jobId;
  }
});

byId("to-resumes").addEventListener("click", async () => {
  ui.clearError();
  const button = byId("to-resumes");
  button.disabled = true;
  try {
    const job = await ensureSavedJob();
    jobTitle.value = job.title;
    jobDescription.value = job.description;
    setStep("resumes");
  } catch (error) {
    ui.showError(error.message);
  } finally {
    button.disabled = false;
  }
});

byId("back-to-job").addEventListener("click", () => setStep("job"));
resumeInput.addEventListener("change", () => {
  acceptedFiles(resumeInput.files);
  resumeInput.value = "";
});
byId("replace-file-input").addEventListener("change", (event) => {
  replaceFile(event.target.files[0]);
  event.target.value = "";
});
byId("dropzone").addEventListener("dragover", (event) => {
  event.preventDefault();
  byId("dropzone").classList.add("is-dragging");
});
byId("dropzone").addEventListener("dragleave", () => byId("dropzone").classList.remove("is-dragging"));
byId("dropzone").addEventListener("drop", (event) => {
  event.preventDefault();
  byId("dropzone").classList.remove("is-dragging");
  acceptedFiles(event.dataTransfer.files);
});
byId("file-list").addEventListener("click", (event) => {
  const replace = event.target.closest("[data-replace-file]");
  if (replace) {
    state.replaceIndex = Number(replace.dataset.replaceFile);
    byId("replace-file-input").click();
    return;
  }
  const button = event.target.closest("[data-remove-file]");
  if (!button) return;
  state.files.splice(Number(button.dataset.removeFile), 1);
  updateFiles();
});
byId("clear-files").addEventListener("click", () => {
  state.files = [];
  updateFiles();
});
byId("rank-button").addEventListener("click", rank);

byId("candidate-list").addEventListener("click", (event) => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const card = button.closest(".candidate-card");
  if (button.dataset.action === "questions") openQuestions(card);
  else recordDecision(card, button.dataset.action);
});
byId("sort-candidates").addEventListener("change", (event) => {
  state.sort = event.target.value;
  renderResults();
});
byId("filter-candidates").addEventListener("change", (event) => {
  state.filter = event.target.value;
  renderResults();
});
byId("candidate-search").addEventListener("input", (event) => {
  state.search = event.target.value;
  renderResults();
});
byId("download-report").addEventListener("click", async () => {
  try {
    await api.downloadReport({
      job_id: state.jobId,
      job_skills: state.jobSkills,
      results: state.results,
      skipped: state.skipped,
    });
    ui.toast("Shortlist CSV downloaded.");
  } catch (error) {
    ui.showError(error.message || "Could not download the CSV report.");
  }
});
byId("start-over").addEventListener("click", () => {
  state.files = [];
  state.results = [];
  state.jobSkills = [];
  state.skipped = {};
  state.filter = "all";
  state.search = "";
  byId("candidate-search").value = "";
  byId("filter-candidates").value = "all";
  updateFiles();
  setStep("resumes");
});
byId("close-questions").addEventListener("click", () => byId("questions-dialog").close());
byId("questions-dialog").addEventListener("click", (event) => {
  if (event.target === byId("questions-dialog")) byId("questions-dialog").close();
});
byId("copy-questions").addEventListener("click", async () => {
  const text = Array.from(byId("question-list").children, (item, index) => `${index + 1}. ${item.textContent}`).join("\n");
  try {
    await navigator.clipboard.writeText(text);
    ui.toast("Questions copied to clipboard.");
  } catch {
    ui.toast("Clipboard access is unavailable in this browser.", "error");
  }
});
document.querySelectorAll("[data-step-nav]").forEach((button) => {
  button.addEventListener("click", () => {
    const step = button.dataset.stepNav;
    if (step === "results" && state.results.length === 0) return;
    if (step === "resumes" && !state.jobId) return;
    setStep(step);
  });
});

let authMode = "signin";
function showAuth(mode) {
  authMode = mode;
  byId("auth-title").textContent = mode === "signup" ? "Create your account" : "Welcome back";
  byId("auth-copy").textContent = mode === "signup" ? "Set up a private hiring workspace." : "Sign in to your hiring workspace.";
  byId("auth-submit").textContent = mode === "signup" ? "Create account" : "Sign in";
  byId("auth-mode").textContent = mode === "signup" ? "Already have an account? Sign in" : "Create an account";
  byId("confirm-field").hidden = mode !== "signup";
  byId("auth-confirm").required = mode === "signup";
  byId("auth-password").autocomplete = mode === "signup" ? "new-password" : "current-password";
  byId("auth-panel").hidden = false;
  byId("app-workspace").hidden = true;
  byId("signout-button").hidden = true;
}
async function enterWorkspace() {
  byId("auth-panel").hidden = true;
  byId("app-workspace").hidden = false;
  byId("signout-button").hidden = false;
  await initialize();
}
byId("auth-mode").addEventListener("click", () => showAuth(authMode === "signin" ? "signup" : "signin"));
byId("show-password").addEventListener("change", (event) => {
  const type = event.target.checked ? "text" : "password";
  byId("auth-password").type = type;
  byId("auth-confirm").type = type;
});
byId("auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = byId("auth-error");
  error.hidden = true;
  const button = byId("auth-submit");
  button.disabled = true;
  const data = { email: byId("auth-email").value, password: byId("auth-password").value };
  if (authMode === "signup") data.confirm_password = byId("auth-confirm").value;
  try {
    await api.authenticate(authMode, data);
    await enterWorkspace();
  } catch (failure) {
    error.textContent = failure.message || "Could not sign in.";
    error.hidden = false;
  } finally { button.disabled = false; }
});
byId("signout-button").addEventListener("click", async () => {
  try { await api.signout(); } finally { showAuth("signin"); }
});

async function initialize() {
  updateJobControls();
  updateFiles();
  try {
    await refreshJobs("");
  } catch (error) {
    ui.showError(`Could not load saved job postings: ${error.message}`);
  }
  await refreshDashboard();
}

async function refreshDashboard() {
  try {
    ui.renderDashboard(await api.getDashboardSummary());
  } catch (error) {
    ui.showError(`Could not load dashboard totals: ${error.message}`);
  }
}

api.currentUser().then(enterWorkspace).catch(() => showAuth("signin"));
