async function request(path, options = {}) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (body.detail) message = JSON.stringify(body.detail);
    } catch {
      message = response.statusText || message;
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  return response;
}

export async function getJobs() {
  return (await request("/api/jobs")).json();
}

export async function saveJob(job, jobId = null) {
  const response = await request(jobId ? `/api/jobs/${encodeURIComponent(jobId)}` : "/api/jobs", {
    method: jobId ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(job),
  });
  return response.json();
}

export async function deleteJob(jobId) {
  await request(`/api/jobs/${encodeURIComponent(jobId)}`, { method: "DELETE" });
}

export async function rankResumes(jobId, description, files) {
  const form = new FormData();
  if (jobId) form.append("job_id", jobId);
  else form.append("job_description", description);
  for (const file of files) form.append("files", file, file.name);
  return (await request("/api/rank", { method: "POST", body: form })).json();
}

export async function getQuestions(jobDescription, candidate) {
  const response = await request("/api/questions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      job_description: jobDescription,
      name: candidate.name,
      matched_skills: candidate.matched_skills,
      missing_skills: candidate.missing_skills,
      count: 6,
    }),
  });
  return response.json();
}

export async function saveFeedback(jobId, candidateId, decision, note) {
  const response = await request("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ job_id: jobId, candidate_id: candidateId, decision, note }),
  });
  return response.json();
}

export async function downloadReport(reportData) {
  const response = await request("/api/report", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(reportData),
  });
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "shortlist.csv";
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
