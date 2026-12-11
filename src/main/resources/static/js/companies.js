window.addEventListener("DOMContentLoaded", async () => {
  const user = await window.jtAuth.requireAuth();
  if (!user) return;

  const columns = document.querySelectorAll(".tabactive, .tabactive1, .tabactive3, .tabactive4, .tabactive5, .tabactive6");

  let uploadConfig = {
    maxImageBytes: 5 * 1024 * 1024,
    allowedImageExtensions: ["png", "jpg", "jpeg", "gif", "webp"]
  };
  try {
    const cfgRes = await window.jtFetch("/api/uploads/config", { skipRedirect: true });
    if (cfgRes.ok) uploadConfig = await cfgRes.json();
  } catch (_) {}

  function selectFile() {
    return new Promise(resolve => {
      const fileInput = document.createElement("input");
      fileInput.type = "file";
      fileInput.accept = ".png,.jpg,.jpeg,.gif,.webp";
      fileInput.click();
      fileInput.onchange = () => resolve(fileInput.files[0] || null);
    });
  }

  function validateImageFile(file) {
    if (!file) return;
    if (file.size <= 0) throw new Error("Image file is empty.");
    if (file.size > uploadConfig.maxImageBytes) {
      const maxMb = (uploadConfig.maxImageBytes / (1024 * 1024)).toFixed(1);
      throw new Error("Image exceeds max limit of " + maxMb + " MB.");
    }
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    if (Array.isArray(uploadConfig.allowedImageExtensions) &&
        !uploadConfig.allowedImageExtensions.includes(ext)) {
      throw new Error("Image extension '." + ext + "' is not allowed.");
    }
  }

  function createJobCardElement(job) {
    const article = document.createElement("article");
    article.className = "job-card";
    article.dataset.id = job.id != null ? String(job.id) : "";
    article.setAttribute("draggable", "true");

    const header = document.createElement("div");
    header.className = "card-header";

    const img = document.createElement("img");
    const safeUrl = (job.imageUrl && (job.imageUrl.startsWith("/") || /^https?:\/\//i.test(job.imageUrl)))
      ? job.imageUrl
      : "/images/default-company.png";
    img.src = safeUrl;
    img.alt = "Company Logo";

    const delBtn = document.createElement("button");
    delBtn.className = "delete-btn";
    delBtn.title = "Delete Job";
    delBtn.textContent = "✖";

    header.append(img, delBtn);

    const h3 = document.createElement("h3");
    h3.textContent = job.title || "";

    const dateP = document.createElement("p");
    dateP.className = "date";
    dateP.textContent = "Added on " + (job.date || "");

    const notesP = document.createElement("p");
    notesP.textContent = "Notes: " + (job.notes || "No notes yet");

    article.append(header, h3, dateP, notesP);

    if (job.applicationId) {
      const linkBadge = document.createElement("p");
      linkBadge.style.fontSize = "12px";
      linkBadge.style.color = "#2563eb";
      linkBadge.textContent = `Linked Application #${job.applicationId}` + (job.company ? ` (${job.company})` : "");
      article.appendChild(linkBadge);
    }

    return article;
  }

  function enableDelete(card) {
    const delBtn = card.querySelector(".delete-btn");
    if (!delBtn) return;
    delBtn.addEventListener("click", () => {
      window.showConfirm("Delete this Kanban card? (Linked application records are kept.)", async function () {
        const jobId = card.getAttribute("data-id");
        if (jobId) {
          try {
            const res = await window.jtFetch(`/api/jobs/${jobId}`, { method: "DELETE" });
            if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
          } catch (err) {
            window.showToast("Failed to delete card: " + err.message, "error");
            return;
          }
        }
        card.remove();
        window.showToast("Kanban card deleted.", "success");
      }, null);
    });
  }

  let draggedCard = null;
  function enableDragging(card) {
    card.setAttribute("draggable", "true");
    card.addEventListener("dragstart", (e) => {
      draggedCard = card;
      e.dataTransfer.setData("text/plain", card.dataset.id || "");
      card.classList.add("dragging");
    });
    card.addEventListener("dragend", () => {
      card.classList.remove("dragging");
      draggedCard = null;
    });
  }

  function attachCardEvents(card) {
    enableDelete(card);
    enableDragging(card);
  }

  columns.forEach(column => {
    column.addEventListener("dragover", (e) => {
      e.preventDefault();
      column.classList.add("drag-over");
    });
    column.addEventListener("dragleave", (e) => {
      if (!column.contains(e.relatedTarget)) {
        column.classList.remove("drag-over");
      }
    });
    column.addEventListener("drop", async (e) => {
      e.preventDefault();
      column.classList.remove("drag-over");
      if (!draggedCard) return;

      const originalParent = draggedCard.parentElement;
      const originalNextSibling = draggedCard.nextSibling;

      const addBtn = column.querySelector(".add-job-btn");
      if (addBtn) {
        column.insertBefore(draggedCard, addBtn);
      } else {
        column.appendChild(draggedCard);
      }

      const newStatus = column.dataset.status || "APPLIED";
      const jobId = draggedCard.dataset.id;
      if (!jobId) {
        if (originalNextSibling) originalParent.insertBefore(draggedCard, originalNextSibling);
        else originalParent.appendChild(draggedCard);
        return;
      }

      try {
        const res = await window.jtFetch(`/api/jobs/${jobId}/status`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: newStatus })
        });
        if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
      } catch (err) {
        console.error("Failed to update job status:", err);
        if (originalNextSibling) originalParent.insertBefore(draggedCard, originalNextSibling);
        else originalParent.appendChild(draggedCard);
        window.showToast("Could not save status: " + err.message, "error");
      }
    });
  });

  columns.forEach(column => {
    const addJobBtn = column.querySelector(".add-job-btn");
    if (!addJobBtn) return;
    addJobBtn.addEventListener("click", async () => {
      let appOptions = [{ value: "", label: "-- Standalone card (unlinked) --" }];
      try {
        const appsRes = await window.jtFetch("/api/applications?size=100", { skipRedirect: true });
        if (appsRes.ok) {
          const page = await appsRes.json();
          const list = Array.isArray(page.content) ? page.content : [];
          list.filter(a => !a.kanbanCardId).forEach(a => {
            appOptions.push({ value: String(a.id), label: `#${a.id}: ${a.jobTitle} - ${a.company}` });
          });
        }
      } catch (_) {}

      window.showPromptModal(
        [
          { label: "Job Title (optional if linked)", placeholder: "e.g. Software Engineer", required: false },
          { label: "Notes", placeholder: "Optional notes", required: false },
          { label: "Link Existing Application", type: "select", options: appOptions, required: false }
        ],
        async function (vals) {
          const title = (vals[0] || "").trim();
          const notes = (vals[1] || "").trim();
          const applicationId = vals[2] ? Number(vals[2]) : null;
          if (!title && !applicationId) {
            window.showToast("Provide a title or select an application to link.", "warning");
            return;
          }

          const columnStatus = column.dataset.status || "APPLIED";
          let imageUrl = "/images/default-company.png";
          const file = await selectFile();
          if (file) {
            try {
              validateImageFile(file);
              const formData = new FormData();
              formData.append("file", file);
              const uploadRes = await window.jtFetch("/api/images/upload", { method: "POST", body: formData });
              if (!uploadRes.ok) throw new Error(await window.jtAuth.parseErrorMessage(uploadRes));
              const result = await uploadRes.json();
              imageUrl = result.path || imageUrl;
            } catch (err) {
              window.showToast("Image upload failed: " + err.message, "warning");
            }
          }

          try {
            const payload = {
              title,
              notes,
              date: new Date().toISOString().slice(0, 10),
              imageUrl,
              status: columnStatus
            };
            if (applicationId) payload.applicationId = applicationId;

            const res = await window.jtFetch("/api/jobs", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(payload)
            });
            if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
            const newJob = await res.json();
            const cardEl = createJobCardElement(newJob);
            addJobBtn.parentElement.insertBefore(cardEl, addJobBtn);
            attachCardEvents(cardEl);
            window.showToast("Kanban card added.", "success");
          } catch (err) {
            console.error("Failed to save job:", err);
            window.showToast("Could not save card: " + err.message, "error");
          }
        },
        null
      );
    });
  });

  async function loadJobsFromBackend() {
    try {
      const res = await window.jtFetch("/api/jobs");
      if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
      const jobs = await res.json();

      columns.forEach(column => {
        column.querySelectorAll(".job-card").forEach(card => card.remove());
      });

      jobs.forEach(job => {
        let column;
        switch (job.status) {
          case "APPLIED": column = document.querySelector(".tabactive"); break;
          case "PHONE_SCREEN": column = document.querySelector(".tabactive1"); break;
          case "INTERVIEWING": column = document.querySelector(".tabactive3"); break;
          case "OFFER": column = document.querySelector(".tabactive4"); break;
          case "REJECTED": column = document.querySelector(".tabactive5"); break;
          case "HIRED": column = document.querySelector(".tabactive6"); break;
          default: column = document.querySelector(".tabactive"); break;
        }
        if (!column) return;
        const addBtn = column.querySelector(".add-job-btn");
        const cardEl = createJobCardElement(job);
        if (addBtn) column.insertBefore(cardEl, addBtn);
        else column.appendChild(cardEl);
        attachCardEvents(cardEl);
      });
    } catch (err) {
      console.error("Failed to load jobs:", err);
      window.showToast("Failed to load Kanban cards: " + err.message, "error");
    }
  }

  loadJobsFromBackend();

  window.addEventListener("pageshow", function (e) {
    if (e.persisted) loadJobsFromBackend();
  });

  const profLink = document.querySelector(".prof");
  const pprofile = document.querySelector(".pprofile");
  if (profLink && pprofile) {
    const usernameEl = pprofile.querySelector(".username");
    if (user && user.email && usernameEl) {
      usernameEl.textContent = user.email;
    }

    profLink.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      pprofile.hidden = !pprofile.hidden;
    });
    document.addEventListener("click", (e) => {
      if (!pprofile.contains(e.target) && e.target !== profLink) {
        pprofile.hidden = true;
      }
    });
  }
});
