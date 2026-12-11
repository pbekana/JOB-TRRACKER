document.addEventListener("DOMContentLoaded", async () => {
  const user = await window.jtAuth.requireAuth();
  if (!user) return;

  const saveBtn = document.querySelector(".btns");
  const cancelEditBtn = document.getElementById("cancel-edit-btn");
  const viewBtn = document.querySelector(".btns1");
  const statusMessage = document.getElementById("Status");
  const appList = document.getElementById("appList");
  const savedSection = document.querySelector(".saved-applications");
  const savedHeading = document.getElementById("saved");

  const filterKeyword = document.getElementById("filter-keyword");
  const filterCompany = document.getElementById("filter-company");
  const filterStatus = document.getElementById("filter-status");
  const filterInterviewDate = document.getElementById("filter-interview-date");
  const filterSort = document.getElementById("filter-sort");
  const filterSize = document.getElementById("filter-size");
  const filterApplyBtn = document.getElementById("filter-apply-btn");
  const filterResetBtn = document.getElementById("filter-reset-btn");
  const prevPageBtn = document.getElementById("prev-page-btn");
  const nextPageBtn = document.getElementById("next-page-btn");
  const pageInfo = document.getElementById("page-info");
  const createKanbanCheckbox = document.getElementById("create-kanban-card");

  let editingAppId = null;
  let existingResumePath = "";
  let existingCoverPath = "";
  let currentPage = 0;
  let uploadConfig = {
    maxDocumentBytes: 10 * 1024 * 1024,
    allowedDocumentExtensions: ["pdf", "doc", "docx", "txt", "rtf"]
  };

  try {
    const cfgRes = await window.jtFetch("/api/uploads/config", { skipRedirect: true });
    if (cfgRes.ok) {
      uploadConfig = await cfgRes.json();
    }
  } catch (_) {}

  const setStatus = (text, color) => {
    if (statusMessage) {
      statusMessage.textContent = text;
      statusMessage.style.color = color;
    }
  };

  function validateDocumentFile(file, label) {
    if (!file) return;
    if (file.size <= 0) {
      throw new Error(label + " file is empty.");
    }
    if (file.size > uploadConfig.maxDocumentBytes) {
      const maxMb = (uploadConfig.maxDocumentBytes / (1024 * 1024)).toFixed(1);
      throw new Error(label + " exceeds max limit of " + maxMb + " MB.");
    }
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    if (Array.isArray(uploadConfig.allowedDocumentExtensions) &&
        !uploadConfig.allowedDocumentExtensions.includes(ext)) {
      throw new Error(label + " extension '." + ext + "' is not allowed.");
    }
  }

  function resetForm() {
    editingAppId = null;
    existingResumePath = "";
    existingCoverPath = "";
    document.getElementById("company").value = "";
    document.getElementById("job").value = "";
    document.getElementById("description").value = "";
    const resumeInput = document.querySelector(".Resume input[type='file']");
    const coverInput = document.querySelector(".cover input[type='file']");
    if (resumeInput) resumeInput.value = "";
    if (coverInput) coverInput.value = "";
    document.querySelector(".application-link input").value = "";
    document.querySelector(".Status select").selectedIndex = 0;
    document.querySelector(".Interview input").value = "";
    document.getElementById("notes").value = "";
    if (createKanbanCheckbox) {
      createKanbanCheckbox.checked = false;
      createKanbanCheckbox.disabled = false;
    }
    saveBtn.textContent = "Save Application";
    if (cancelEditBtn) cancelEditBtn.hidden = true;
  }

  function startEdit(app) {
    editingAppId = app.id;
    existingResumePath = app.resume || "";
    existingCoverPath = app.coverLetter || "";
    document.getElementById("company").value = app.company || "";
    document.getElementById("job").value = app.jobTitle || "";
    document.getElementById("description").value = app.description || "";
    document.querySelector(".application-link input").value = app.appLink || "";
    document.querySelector(".Status select").value = app.status || "APPLIED";
    document.querySelector(".Interview input").value = app.interviewDate || "";
    document.getElementById("notes").value = app.notes || "";
    if (createKanbanCheckbox) {
      createKanbanCheckbox.checked = Boolean(app.kanbanCardId);
      createKanbanCheckbox.disabled = true;
    }
    saveBtn.textContent = "Update Application";
    if (cancelEditBtn) cancelEditBtn.hidden = false;
    setStatus("Editing application #" + app.id, "#2563eb");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  if (cancelEditBtn) {
    cancelEditBtn.addEventListener("click", () => {
      resetForm();
      setStatus("Edit cancelled.", "#6b7280");
    });
  }

  saveBtn.addEventListener("click", async (e) => {
    e.preventDefault();
    saveBtn.disabled = true;
    const originalLabel = saveBtn.textContent;
    saveBtn.textContent = "Saving...";

    try {
      const resumeInput = document.querySelector(".Resume input[type='file']");
      const coverInput = document.querySelector(".cover input[type='file']");
      const resumeFile = resumeInput && resumeInput.files.length > 0 ? resumeInput.files[0] : null;
      const coverFile = coverInput && coverInput.files.length > 0 ? coverInput.files[0] : null;

      validateDocumentFile(resumeFile, "Resume");
      validateDocumentFile(coverFile, "Cover Letter");

      let resumePath = existingResumePath;
      let coverLetterPath = existingCoverPath;

      if (resumeFile || coverFile) {
        const formData = new FormData();
        if (resumeFile) formData.append("resume", resumeFile);
        if (coverFile) formData.append("coverLetter", coverFile);

        const uploadRes = await window.jtFetch("/api/uploads", { method: "POST", body: formData });
        if (!uploadRes.ok) {
          throw new Error(await window.jtAuth.parseErrorMessage(uploadRes));
        }
        const uploadJson = await uploadRes.json();
        if (uploadJson.resumePath) resumePath = uploadJson.resumePath;
        if (uploadJson.coverLetterPath) coverLetterPath = uploadJson.coverLetterPath;
      }

      const applicationData = {
        company: document.getElementById("company").value.trim(),
        jobTitle: document.getElementById("job").value.trim(),
        description: document.getElementById("description").value.trim(),
        resume: resumePath,
        coverLetter: coverLetterPath,
        appLink: document.querySelector(".application-link input").value.trim(),
        status: document.querySelector(".Status select").value,
        interviewDate: document.querySelector(".Interview input").value,
        notes: document.getElementById("notes").value.trim(),
        createKanbanCard: editingAppId === null && createKanbanCheckbox ? createKanbanCheckbox.checked : false
      };

      if (!applicationData.company || !applicationData.jobTitle) {
        setStatus("Please enter at least Company Name and Job Title.", "red");
        return;
      }

      const isUpdate = editingAppId !== null;
      const targetUrl = isUpdate ? `/api/applications/${editingAppId}` : "/api/applications";
      const method = isUpdate ? "PUT" : "POST";

      const res = await window.jtFetch(targetUrl, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(applicationData)
      });
      if (!res.ok) {
        throw new Error(await window.jtAuth.parseErrorMessage(res));
      }
      await res.json();

      setStatus(isUpdate ? "Application updated!" : "Application saved!", "green");
      if (typeof window.showToast === "function") {
        window.showToast(
          (isUpdate ? "Updated: " : "Saved: ") + applicationData.jobTitle + " at " + applicationData.company,
          "success"
        );
      }

      resetForm();
      await loadApplications(currentPage);
    } catch (err) {
      console.error("Error saving application:", err);
      setStatus("Failed: " + err.message, "red");
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = editingAppId !== null ? "Update Application" : "Save Application";
    }
  });

  async function loadApplications(page) {
    currentPage = Math.max(0, page || 0);
    if (savedHeading) savedHeading.style.visibility = "visible";
    appList.textContent = "Loading applications...";

    const params = new URLSearchParams();
    params.set("page", String(currentPage));
    params.set("size", filterSize ? filterSize.value : "10");
    params.set("sort", filterSort ? filterSort.value : "id,desc");
    if (filterKeyword && filterKeyword.value.trim()) params.set("keyword", filterKeyword.value.trim());
    if (filterCompany && filterCompany.value.trim()) params.set("company", filterCompany.value.trim());
    if (filterStatus && filterStatus.value) params.set("status", filterStatus.value);
    if (filterInterviewDate && filterInterviewDate.value) params.set("interviewDate", filterInterviewDate.value);

    try {
      const res = await window.jtFetch("/api/applications?" + params.toString());
      if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
      const data = await res.json();
      const applications = Array.isArray(data.content) ? data.content : [];

      appList.innerHTML = "";
      if (applications.length === 0) {
        const empty = document.createElement("p");
        empty.textContent = "No matching applications found.";
        appList.appendChild(empty);
      } else {
        const table = document.createElement("table");
        const header = document.createElement("tr");
        ["Company", "Job Title", "Description", "Files", "Link", "Status", "Interview Date", "Notes", "Kanban", "Actions"].forEach(key => {
          const th = document.createElement("th");
          th.textContent = key;
          header.appendChild(th);
        });
        table.appendChild(header);

        applications.forEach(app => {
          const row = document.createElement("tr");

          const addTextCell = (val) => {
            const td = document.createElement("td");
            td.textContent = val || "";
            row.appendChild(td);
          };

          addTextCell(app.company);
          addTextCell(app.jobTitle);
          addTextCell(app.description);

          const filesTd = document.createElement("td");
          if (app.resume && app.resume.startsWith("/uploads/")) {
            const a = document.createElement("a");
            a.href = app.resume;
            a.target = "_blank";
            a.rel = "noopener noreferrer";
            a.textContent = "Resume";
            filesTd.appendChild(a);
          }
          if (app.coverLetter && app.coverLetter.startsWith("/uploads/")) {
            if (filesTd.childNodes.length > 0) filesTd.appendChild(document.createTextNode(" | "));
            const a2 = document.createElement("a");
            a2.href = app.coverLetter;
            a2.target = "_blank";
            a2.rel = "noopener noreferrer";
            a2.textContent = "Cover";
            filesTd.appendChild(a2);
          }
          row.appendChild(filesTd);

          const linkTd = document.createElement("td");
          if (app.appLink && /^https?:\/\//i.test(app.appLink)) {
            const linkA = document.createElement("a");
            linkA.href = app.appLink;
            linkA.target = "_blank";
            linkA.rel = "noopener noreferrer";
            linkA.textContent = "Open";
            linkTd.appendChild(linkA);
          }
          row.appendChild(linkTd);

          addTextCell(app.status);
          addTextCell(app.interviewDate);
          addTextCell(app.notes);
          addTextCell(app.kanbanCardId ? `#${app.kanbanCardId} (${app.kanbanStatus})` : "-");

          const actionsTd = document.createElement("td");
          actionsTd.style.display = "flex";
          actionsTd.style.gap = "6px";

          const editBtn = document.createElement("button");
          editBtn.type = "button";
          editBtn.textContent = "Edit";
          editBtn.addEventListener("click", () => startEdit(app));

          const delBtn = document.createElement("button");
          delBtn.type = "button";
          delBtn.textContent = "Delete";
          delBtn.addEventListener("click", () => {
            window.showConfirm(
              `Delete application "${app.jobTitle}" at "${app.company}"? Any linked Kanban card will also be removed.`,
              async () => {
                try {
                  const delRes = await window.jtFetch(`/api/applications/${app.id}`, { method: "DELETE" });
                  if (!delRes.ok) throw new Error(await window.jtAuth.parseErrorMessage(delRes));
                  window.showToast("Application deleted.", "success");
                  if (editingAppId === app.id) resetForm();
                  await loadApplications(currentPage);
                } catch (err) {
                  window.showToast("Delete failed: " + err.message, "error");
                }
              },
              null
            );
          });

          actionsTd.append(editBtn, delBtn);
          row.appendChild(actionsTd);
          table.appendChild(row);
        });

        appList.appendChild(table);
      }

      const totalPages = Math.max(1, data.totalPages || 1);
      const totalElements = data.totalElements ?? applications.length;
      if (pageInfo) {
        pageInfo.textContent = `Page ${currentPage + 1} of ${totalPages} (${totalElements} total)`;
      }
      if (prevPageBtn) prevPageBtn.disabled = currentPage <= 0;
      if (nextPageBtn) nextPageBtn.disabled = currentPage + 1 >= totalPages;
    } catch (err) {
      console.error("Error fetching applications:", err);
      appList.textContent = "Failed to load applications: " + err.message;
    }
  }

  viewBtn.addEventListener("click", (e) => {
    e.preventDefault();
    loadApplications(0);
  });

  if (filterApplyBtn) {
    filterApplyBtn.addEventListener("click", () => loadApplications(0));
  }
  if (filterResetBtn) {
    filterResetBtn.addEventListener("click", () => {
      if (filterKeyword) filterKeyword.value = "";
      if (filterCompany) filterCompany.value = "";
      if (filterStatus) filterStatus.value = "";
      if (filterInterviewDate) filterInterviewDate.value = "";
      if (filterSort) filterSort.value = "id,desc";
      if (filterSize) filterSize.value = "10";
      loadApplications(0);
    });
  }
  if (prevPageBtn) prevPageBtn.addEventListener("click", () => loadApplications(currentPage - 1));
  if (nextPageBtn) nextPageBtn.addEventListener("click", () => loadApplications(currentPage + 1));

  // Initial load of user's applications
  loadApplications(0);

  // Profile dropdown toggle
  const profContainer = document.querySelector(".prof-container");
  const containerProfile = document.getElementById("container-profile");
  if (profContainer && containerProfile) {
    const usernameEl = document.getElementById("username");
    if (user && user.email && usernameEl) {
      usernameEl.textContent = user.email;
    }

    profContainer.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      containerProfile.hidden = !containerProfile.hidden;
    });
    document.addEventListener("click", (e) => {
      if (!containerProfile.contains(e.target) && e.target !== profContainer) {
        containerProfile.hidden = true;
      }
    });
  }
});
