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

export async function currentUser() { return (await request("/api/auth/me")).json(); }
export async function authenticate(mode, credentials) {
  return (await request(`/api/auth/${mode}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(credentials) })).json();
}
export async function signout() { await request("/api/auth/signout", { method: "POST" }); }

export async function getJobs() {
  return (await request("/api/jobs")).json();
}

export async function getDashboardSummary() {
  return (await request("/api/dashboard")).json();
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

export function rankResumes(jobId, description, files, onProgress = () => {}) {
  const form = new FormData();
  if (jobId) form.append("job_id", jobId);
  else form.append("job_description", description);
  for (const file of files) form.append("files", file, file.name);
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/rank");
    xhr.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) onProgress((event.loaded / event.total) * 100);
    });
    xhr.upload.addEventListener("load", () => onProgress(100));
    xhr.addEventListener("load", () => {
      let body;
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        reject(new Error("The server returned an unreadable response."));
        return;
      }
      if (xhr.status < 200 || xhr.status >= 300) {
        const detail = body.detail;
        const message = typeof detail === "string"
          ? detail
          : Array.isArray(detail)
            ? detail.map((item) => item.msg).join("; ")
            : `Upload failed (${xhr.status}).`;
        const error = new Error(message);
        error.status = xhr.status;
        reject(error);
        return;
      }
      resolve(body);
    });
    xhr.addEventListener("error", () => reject(new Error("Network error while uploading resumes.")));
    xhr.addEventListener("abort", () => reject(new Error("Resume upload was canceled.")));
    xhr.send(form);
  });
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
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
