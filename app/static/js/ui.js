const element = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
};

const formatBytes = (bytes) => bytes < 1024 * 1024
  ? `${Math.max(1, Math.round(bytes / 1024))} KB`
  : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;

export function showError(message) {
  const banner = document.querySelector("#error-banner");
  banner.textContent = message;
  banner.hidden = false;
}

export function clearError() {
  const banner = document.querySelector("#error-banner");
  banner.textContent = "";
  banner.hidden = true;
}

export function toast(message, kind = "success") {
  const region = document.querySelector("#toast-region");
  const item = element("div", `toast toast-${kind}`, message);
  region.append(item);
  window.setTimeout(() => item.remove(), 3600);
}

export function renderJobs(select, jobs, selectedId = "") {
  select.replaceChildren(new Option("Create a new posting", ""));
  for (const job of jobs) select.add(new Option(job.title, job.job_id));
  select.value = selectedId;
}

export function renderDashboard(summary) {
  document.querySelector("#stat-total-resumes").textContent = summary.total_resumes_processed.toLocaleString();
  document.querySelector("#stat-shortlisted").textContent = summary.shortlisted_candidates.toLocaleString();
  document.querySelector("#stat-average-score").textContent = summary.average_match_score == null
    ? "—"
    : `${summary.average_match_score.toFixed(1)}%`;
  document.querySelector("#stat-pending").textContent = summary.candidates_requiring_review.toLocaleString();
}

export function renderFiles(list, count, files) {
  count.textContent = String(files.length);
  list.replaceChildren();
  files.forEach((file, index) => {
    const row = element("li", "file-item");
    row.append(element("span", "file-symbol", file.name.toLowerCase().endsWith(".pdf") ? "PDF" : "DOCX"));
    const info = element("span", "file-info");
    info.append(element("strong", "", file.name), element("small", "", `${formatBytes(file.size)} · Ready`));
    row.append(info);
    const replace = element("button", "text-button file-replace", "Replace");
    replace.type = "button";
    replace.dataset.replaceFile = String(index);
    replace.setAttribute("aria-label", `Replace ${file.name}`);
    const remove = element("button", "icon-button", "×");
    remove.type = "button";
    remove.dataset.removeFile = String(index);
    remove.setAttribute("aria-label", `Remove ${file.name}`);
    row.append(replace, remove);
    list.append(row);
  });
}

function addChips(target, values, className) {
  target.replaceChildren();
  if (!values || values.length === 0) {
    target.append(element("span", "chip chip-muted", "None identified"));
    return;
  }
  for (const value of values) target.append(element("span", `chip ${className}`, value));
}

export function renderJobSkills(target, skills) {
  addChips(target, skills, "");
}

export function renderSkipped(target, wrapper, skipped) {
  target.replaceChildren();
  const entries = Object.entries(skipped || {});
  wrapper.hidden = entries.length === 0;
  for (const [name, reason] of entries) {
    target.append(element("li", "", `${name}: ${reason}`));
  }
}

function candidateCard(candidate, index, jobSkillCount, requiredExperienceYears) {
  const card = element("article", "candidate-card");
  card.dataset.candidateId = candidate.candidate_id;

  const main = element("div", "candidate-main");
  const identity = element("div", "candidate-identity");
  identity.append(element("span", "rank-number", String(index + 1)));
  const nameWrap = element("span", "candidate-name-wrap");
  nameWrap.append(
    element("strong", "candidate-name", candidate.name),
    element("small", "experience", `${candidate.experience_years || 0} years experience`),
  );
  identity.append(nameWrap);

  const score = Math.max(0, Math.min(100, Number(candidate.score) || 0));
  const scoreArea = element("div", "score-area");
  const scoreTop = element("div", "score-top");
  scoreTop.append(element("strong", "score-value", `${score.toFixed(1)}%`), element("span", "score-label", "job fit"));
  const track = element("div", "score-track");
  const fill = element("div", "score-fill");
  fill.style.width = `${score}%`;
  track.append(fill);
  scoreArea.append(scoreTop, track);

  const decision = ["shortlisted", "rejected", "reviewed", "pending"].includes(candidate.decision) ? candidate.decision : "pending";
  const status = element("span", `candidate-status ${decision}`, decision);
  main.append(identity, scoreArea, status);

  const evaluations = element("div", "candidate-evaluations");
  const skillMatch = candidate.skills_match_percentage;
  const skillValue = skillMatch == null ? "No role skills detected" : `${skillMatch.toFixed(1)}%`;
  const experienceYears = Number(candidate.experience_years) || 0;
  let experienceValue = experienceYears > 0
    ? `${experienceYears} years found · no minimum stated`
    : "No experience years found in resume text";
  if (requiredExperienceYears != null) {
    const relation = experienceYears >= requiredExperienceYears ? "Meets" : "Below";
    const detected = experienceYears > 0 ? "" : " (none detected)";
    experienceValue = `${relation}: ${experienceYears} / ${requiredExperienceYears} years${detected}`;
  }
  const addMetric = (label, value, className = "") => {
    const metric = element("div", `evaluation-metric ${className}`);
    metric.append(element("span", "evaluation-label", label), element("strong", "evaluation-value", value));
    evaluations.append(metric);
  };
  addMetric("Skills match", skillValue);
  addMetric("Experience match", experienceValue);
  addMetric("Semantic similarity", `${Number(candidate.semantic).toFixed(1)}%`);
  const explanation = jobSkillCount > 0
    ? `Score explanation: 60% semantic similarity (${Number(candidate.semantic).toFixed(1)}%) + 40% recognized-skill overlap (${candidate.matched_skills.length}/${jobSkillCount}). Experience is shown separately and does not change the score.`
    : "Score explanation: no recognized role skills were found, so this score uses semantic similarity alone. Experience is shown separately.";
  evaluations.append(element("p", "score-explanation", explanation));

  const skills = element("div", "candidate-skills");
  const matched = element("div", "skill-group");
  matched.append(element("span", "skill-group-label", "Matched skills"));
  const matchedChips = element("div", "chip-row");
  addChips(matchedChips, candidate.matched_skills, "chip-match");
  matched.append(matchedChips);
  const missing = element("div", "skill-group");
  missing.append(element("span", "skill-group-label", "Missing skills"));
  const missingChips = element("div", "chip-row");
  addChips(missingChips, candidate.missing_skills, "chip-missing");
  missing.append(missingChips);
  skills.append(matched, missing);

  const actions = element("div", "candidate-actions");
  const note = element("input", "note-input");
  note.type = "text";
  note.maxLength = 2000;
  note.value = candidate.note || "";
  note.placeholder = "Optional review note";
  note.setAttribute("aria-label", `Review note for ${candidate.name}`);
  const questions = element("button", "button button-quiet", "Interview questions");
  questions.type = "button";
  questions.dataset.action = "questions";
  const shortlist = element("button", "button button-secondary", "Shortlist");
  shortlist.type = "button";
  shortlist.dataset.action = "shortlisted";
  const reject = element("button", "button button-danger-quiet", "Reject");
  reject.type = "button";
  reject.dataset.action = "rejected";
  const reviewed = element("button", "button button-quiet", "Mark reviewed");
  reviewed.type = "button";
  reviewed.dataset.action = "reviewed";
  actions.append(note, questions, reviewed, shortlist, reject);

  card.append(main, evaluations, skills, actions);
  return card;
}

export function renderCandidates(target, empty, candidates, jobSkillCount, requiredExperienceYears) {
  target.replaceChildren();
  empty.hidden = candidates.length > 0;
  candidates.forEach((candidate, index) => target.append(candidateCard(candidate, index, jobSkillCount, requiredExperienceYears)));
}

export function renderQuestions(list, questions) {
  list.replaceChildren();
  for (const question of questions) list.append(element("li", "", question));
}

export function setBusy(button, busy, label) {
  button.disabled = busy;
  const text = button.querySelector(".button-label");
  const spinner = button.querySelector(".spinner");
  if (text) text.textContent = busy ? label : "Rank candidates";
  if (spinner) spinner.hidden = !busy;
}

export function showRankingSkeleton(show) {
  document.querySelector("#ranking-skeleton").hidden = !show;
  document.querySelector("#candidate-list").hidden = show;
}

export function setUploadProgress(percent, message) {
  const wrapper = document.querySelector("#upload-progress");
  const bar = document.querySelector("#upload-progress-bar");
  const fill = document.querySelector("#upload-progress-fill");
  const value = Math.max(0, Math.min(100, Math.round(percent)));
  wrapper.hidden = false;
  bar.setAttribute("aria-valuenow", String(value));
  fill.style.width = `${value}%`;
  document.querySelector("#upload-progress-label").textContent = message;
}

export function hideUploadProgress() {
  document.querySelector("#upload-progress").hidden = true;
}
