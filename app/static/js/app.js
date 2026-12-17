import * as api from "./api.js";
import * as ui from "./ui.js";

const state = {
  jobs: [],
  jobId: "",
  files: [],
  results: [],
  jobSkills: [],
  skipped: {},
  sort: "score",
  filter: "all",
  search: "",
  jobDescription: "",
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
  const description = jobDescription.value.trim();
  if (description.length < 20) throw new Error("Add a job description with at least 20 characters.");
  const title = jobTitle.value.trim() || "Untitled position";
  const saved = await api.saveJob({ title, description }, state.jobId || null);
  state.jobId = saved.job_id;
  state.jobDescription = saved.description;
  await refreshJobs(saved.job_id);
  return saved;
}

function acceptedFiles(fileList) {
  for (const file of fileList) {
    const extension = file.name.toLowerCase().split(".").pop();
    if (!["pdf", "docx"].includes(extension)) {
      ui.toast(`${file.name}: use a PDF or DOCX file.`, "error");
      continue;
    }
    if (file.size > 5 * 1024 * 1024) {
      ui.toast(`${file.name}: the maximum file size is 5 MB.`, "error");
      continue;
    }
    if (state.files.length >= 20) {
      ui.toast("You can rank up to 20 resumes at a time.", "error");
      break;
    }
    state.files.push(file);
  }
  updateFiles();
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
  ui.renderCandidates(byId("candidate-list"), byId("empty-results"), visible);
  byId("results-summary").textContent = `${visible.length} of ${state.results.length} candidate${state.results.length === 1 ? "" : "s"} · ranked by job fit`;
  byId("job-skill-wrap").hidden = state.jobSkills.length === 0;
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
  setStep("results");
  ui.showRankingSkeleton(true);
  byId("results-summary").textContent = "Extracting skills and comparing resume text…";
  try {
    await ensureSavedJob();
    const response = await api.rankResumes(state.jobId, "", state.files);
    state.jobId = response.job_id;
    state.results = response.results;
    state.jobSkills = response.job_skills;
    state.skipped = response.skipped || {};
    ui.showRankingSkeleton(false);
    renderResults();
    setStep("results");
  } catch (error) {
    ui.showRankingSkeleton(false);
    setStep("resumes");
    ui.showError(error.message || "Could not rank these resumes. Please try again.");
  } finally {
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

byId("job-description").addEventListener("input", updateJobControls);
jobSelect.addEventListener("change", () => {
  state.jobId = jobSelect.value;
  const job = selectedSavedJob();
  jobTitle.value = job?.title || "";
  jobDescription.value = job?.description || "";
  state.jobDescription = job?.description || "";
  updateJobControls();
  ui.clearError();
});

byId("new-job").addEventListener("click", () => {
  state.jobId = "";
  jobSelect.value = "";
  jobTitle.value = "";
  jobDescription.value = "";
  state.jobDescription = "";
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

async function initialize() {
  updateJobControls();
  updateFiles();
  try {
    await refreshJobs("");
  } catch (error) {
    ui.showError(`Could not load saved job postings: ${error.message}`);
  }
}

initialize();
