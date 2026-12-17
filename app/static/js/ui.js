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

export function renderFiles(list, count, files) {
  count.textContent = String(files.length);
  list.replaceChildren();
  files.forEach((file, index) => {
    const row = element("li", "file-item");
    row.append(element("span", "file-symbol", file.name.toLowerCase().endsWith(".pdf") ? "PDF" : "DOCX"));
    const info = element("span", "file-info");
    info.append(element("strong", "", file.name), element("small", "", formatBytes(file.size)));
    row.append(info);
    const remove = element("button", "icon-button", "×");
    remove.type = "button";
    remove.dataset.removeFile = String(index);
    remove.setAttribute("aria-label", `Remove ${file.name}`);
    row.append(remove);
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

function candidateCard(candidate, index) {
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
  scoreArea.append(scoreTop, track, element("small", "semantic-value", `${candidate.semantic}% semantic similarity`));

  const decision = ["shortlisted", "rejected", "pending"].includes(candidate.decision) ? candidate.decision : "pending";
  const status = element("span", `candidate-status ${decision}`, decision);
  main.append(identity, scoreArea, status);

  const skills = element("div", "candidate-skills");
  const matched = element("div", "skill-group");
  matched.append(element("span", "skill-group-label", "Matched skills"));
  const matchedChips = element("div", "chip-row");
  addChips(matchedChips, candidate.matched_skills, "chip-match");
  matched.append(matchedChips);
  const missing = element("div", "skill-group");
  missing.append(element("span", "skill-group-label", "Skills to explore"));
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
  actions.append(note, questions, shortlist, reject);

  card.append(main, skills, actions);
  return card;
}

export function renderCandidates(target, empty, candidates) {
  target.replaceChildren();
  empty.hidden = candidates.length > 0;
  candidates.forEach((candidate, index) => target.append(candidateCard(candidate, index)));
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
