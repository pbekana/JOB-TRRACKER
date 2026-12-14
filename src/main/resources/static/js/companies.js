window.addEventListener("DOMContentLoaded", async () => {
    const user = await window.jtAuth.requireAuth();
    if (!user) return;

    const DEFAULT_IMAGE = "/images/default-company.png";
    const STATUSES = ["APPLIED", "PHONE_SCREEN", "INTERVIEWING", "OFFER", "REJECTED", "HIRED"];
    const columns = document.querySelectorAll(".kanban-col");
    let loadedJobs = [];

    let uploadConfig = {
        maxImageBytes: 5 * 1024 * 1024,
        allowedImageExtensions: ["png", "jpg", "jpeg", "gif", "webp"]
    };
    try {
        const cfgRes = await window.jtFetch("/api/uploads/config", { skipRedirect: true });
        if (cfgRes.ok) uploadConfig = await cfgRes.json();
    } catch (_) {}

    function tr(key, vars, fallback) {
        if (window.jtI18n && typeof window.jtI18n.t === "function") {
            const val = window.jtI18n.t(key, vars);
            if (val !== key) return val;
        }
        return fallback || key;
    }

    function validateImageFile(file) {
        if (!file) return;
        if (file.size <= 0) {
            throw new Error(tr("companies.imageEmpty", null, "Selected image file is empty."));
        }
        if (file.size > uploadConfig.maxImageBytes) {
            const maxMb = (uploadConfig.maxImageBytes / (1024 * 1024)).toFixed(1);
            throw new Error(tr("companies.imageTooLarge", { maxMb }, "Image exceeds max limit of " + maxMb + " MB."));
        }
        const ext = (file.name.split(".").pop() || "").toLowerCase();
        if (Array.isArray(uploadConfig.allowedImageExtensions) && !uploadConfig.allowedImageExtensions.includes(ext)) {
            throw new Error(tr("companies.invalidImageType", { ext }, "Image extension '." + ext + "' is not allowed."));
        }
    }

    function safeImageUrl(rawUrl) {
        if (rawUrl && (rawUrl.startsWith("/uploads/") || rawUrl.startsWith("/images/") || /^https?:\/\//i.test(rawUrl))) {
            return rawUrl;
        }
        return DEFAULT_IMAGE;
    }

    function getColumnForStatus(status) {
        return document.querySelector(`.kanban-col[data-status="${status || "APPLIED"}"]`)
            || document.querySelector('.kanban-col[data-status="APPLIED"]');
    }

    function updateColumnCounts() {
        columns.forEach(col => {
            const badge = col.querySelector(".kanban-col-count");
            if (badge) {
                badge.textContent = String(col.querySelectorAll(".job-card").length);
            }
        });
    }

    function createJobCardElement(job) {
        const article = document.createElement("article");
        article.className = "job-card";
        article.dataset.id = job.id != null ? String(job.id) : "";
        article.setAttribute("draggable", "true");

        const header = document.createElement("div");
        header.className = "card-header";

        const img = document.createElement("img");
        img.className = "job-card-img";
        img.src = safeImageUrl(job.imageUrl);
        img.alt = job.title || "Company Logo";
        img.onerror = () => {
            img.onerror = null;
            img.src = DEFAULT_IMAGE;
        };

        const actions = document.createElement("div");
        actions.className = "card-actions";

        const updateBtn = document.createElement("button");
        updateBtn.type = "button";
        updateBtn.className = "card-update-btn";
        updateBtn.textContent = tr("common.update", null, "Update");
        updateBtn.addEventListener("click", () => {
            const latestJob = loadedJobs.find(j => j.id === job.id) || job;
            openCardModal(latestJob, latestJob.status);
        });

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "delete-btn";
        delBtn.title = tr("common.delete", null, "Delete");
        delBtn.textContent = "✕";
        delBtn.addEventListener("click", () => {
            window.showConfirm(
                tr("companies.deleteConfirm", null, "Delete this Kanban card?"),
                async () => {
                    try {
                        const res = await window.jtFetch(`/api/jobs/${encodeURIComponent(job.id)}`, { method: "DELETE" });
                        if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
                        loadedJobs = loadedJobs.filter(j => j.id !== job.id);
                        article.remove();
                        updateColumnCounts();
                        window.showToast(tr("companies.deletedToast", null, "Kanban card deleted."), "success");
                    } catch (err) {
                        window.showToast(err.message, "error");
                    }
                }
            );
        });

        actions.append(updateBtn, delBtn);
        header.append(img, actions);

        const h3 = document.createElement("h3");
        h3.textContent = job.title || "";

        const formattedDate = window.jtI18n ? window.jtI18n.formatDate(job.date) : (job.date || "");
        const dateP = document.createElement("p");
        dateP.className = "date";
        dateP.textContent = tr("companies.addedOn", { date: formattedDate }, "Added on " + formattedDate);

        const notesP = document.createElement("p");
        notesP.className = "job-card-notes";
        const notesVal = job.notes && job.notes.trim() ? job.notes : tr("companies.noNotes", null, "No notes yet");
        notesP.textContent = tr("companies.notesPrefix", { notes: notesVal }, "Notes: " + notesVal);

        article.append(header, h3, dateP, notesP);

        if (job.applicationId) {
            const linkBadge = document.createElement("p");
            linkBadge.className = "job-card-linked";
            linkBadge.textContent = tr("companies.linkedApp", { id: job.applicationId }, `Linked Application #${job.applicationId}`)
                + (job.company ? ` (${job.company})` : "");
            article.appendChild(linkBadge);
        }

        enableDragging(article);
        return article;
    }

    function refreshSingleCardInDom(updatedJob) {
        const idx = loadedJobs.findIndex(j => j.id === updatedJob.id);
        if (idx >= 0) {
            loadedJobs[idx] = updatedJob;
        } else {
            loadedJobs.push(updatedJob);
        }

        const existingEl = document.querySelector(`.job-card[data-id="${updatedJob.id}"]`);
        const targetCol = getColumnForStatus(updatedJob.status);
        const newCardEl = createJobCardElement(updatedJob);

        if (existingEl) {
            if (existingEl.parentElement === targetCol) {
                existingEl.replaceWith(newCardEl);
            } else {
                existingEl.remove();
                const addBtn = targetCol.querySelector(".add-job-btn");
                if (addBtn) targetCol.insertBefore(newCardEl, addBtn);
                else targetCol.appendChild(newCardEl);
            }
        } else {
            const addBtn = targetCol.querySelector(".add-job-btn");
            if (addBtn) targetCol.insertBefore(newCardEl, addBtn);
            else targetCol.appendChild(newCardEl);
        }
        updateColumnCounts();
    }

    let draggedCard = null;
    function enableDragging(card) {
        card.setAttribute("draggable", "true");
        card.addEventListener("dragstart", e => {
            draggedCard = card;
            e.dataTransfer.setData("text/plain", card.dataset.id || "");
            card.classList.add("dragging");
        });
        card.addEventListener("dragend", () => {
            card.classList.remove("dragging");
            draggedCard = null;
        });
    }

    columns.forEach(column => {
        column.addEventListener("dragover", e => {
            e.preventDefault();
            column.classList.add("drag-over");
        });
        column.addEventListener("dragleave", e => {
            if (!column.contains(e.relatedTarget)) {
                column.classList.remove("drag-over");
            }
        });
        column.addEventListener("drop", async e => {
            e.preventDefault();
            column.classList.remove("drag-over");
            if (!draggedCard) return;

            const originalParent = draggedCard.parentElement;
            const originalNextSibling = draggedCard.nextSibling;
            const addBtn = column.querySelector(".add-job-btn");
            if (addBtn) column.insertBefore(draggedCard, addBtn);
            else column.appendChild(draggedCard);
            updateColumnCounts();

            const newStatus = column.dataset.status || "APPLIED";
            const jobId = Number(draggedCard.dataset.id);
            if (!jobId) {
                if (originalNextSibling) originalParent.insertBefore(draggedCard, originalNextSibling);
                else originalParent.appendChild(draggedCard);
                updateColumnCounts();
                return;
            }

            try {
                const res = await window.jtFetch(`/api/jobs/${jobId}/status`, {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ status: newStatus })
                });
                if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
                const updated = await res.json();
                refreshSingleCardInDom(updated);
            } catch (err) {
                if (originalNextSibling) originalParent.insertBefore(draggedCard, originalNextSibling);
                else originalParent.appendChild(draggedCard);
                updateColumnCounts();
                window.showToast(err.message, "error");
            }
        });
    });

    async function openCardModal(existingJob, defaultStatus) {
        const isEdit = Boolean(existingJob && existingJob.id);
        let appOptions = [{ value: "", label: tr("companies.standaloneOption", null, "-- Standalone card (unlinked) --") }];
        if (!isEdit) {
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
        }

        const overlay = document.createElement("div");
        overlay.className = "jt-overlay";
        const modal = document.createElement("div");
        modal.className = "jt-modal";

        const heading = document.createElement("h2");
        heading.className = "jt-modal-title";
        heading.textContent = isEdit
            ? tr("companies.editModalTitle", null, "Update Kanban Card")
            : tr("companies.addJob", null, "+ Add Job").replace(/^\+\s*/, "");

        // Title field
        const titleField = createFieldWrapper(isEdit
            ? tr("companies.fieldTitle", null, "Card Title")
            : tr("companies.addTitleLabel", null, "Job Title (optional if linked)"));
        const titleInput = document.createElement("input");
        titleInput.type = "text";
        titleInput.maxLength = 200;
        titleInput.value = existingJob ? (existingJob.title || "") : "";
        titleInput.placeholder = tr("companies.addTitlePlaceholder", null, "e.g. Software Engineer");
        titleField.appendChild(titleInput);

        // Date field
        const dateField = createFieldWrapper(tr("companies.fieldDate", null, "Date"));
        const dateInput = document.createElement("input");
        dateInput.type = "date";
        dateInput.value = existingJob && existingJob.date ? existingJob.date : new Date().toISOString().slice(0, 10);
        dateField.appendChild(dateInput);

        // Status field
        const statusField = createFieldWrapper(tr("companies.fieldStatus", null, "Column / Stage"));
        const statusSelect = document.createElement("select");
        STATUSES.forEach(st => {
            const opt = document.createElement("option");
            opt.value = st;
            opt.textContent = window.jtI18n ? window.jtI18n.statusLabel(st) : st;
            statusSelect.appendChild(opt);
        });
        statusSelect.value = (existingJob && existingJob.status) || defaultStatus || "APPLIED";
        statusField.appendChild(statusSelect);

        // Optional linked application dropdown when creating
        let linkSelect = null;
        let linkField = null;
        if (!isEdit) {
            linkField = createFieldWrapper(tr("companies.linkAppLabel", null, "Link Existing Application"));
            linkSelect = document.createElement("select");
            appOptions.forEach(opt => {
                const optionEl = document.createElement("option");
                optionEl.value = opt.value;
                optionEl.textContent = opt.label;
                linkSelect.appendChild(optionEl);
            });
            linkField.appendChild(linkSelect);
        }

        // Notes field
        const notesField = createFieldWrapper(tr("companies.fieldNotes", null, "Notes"));
        const notesInput = document.createElement("textarea");
        notesInput.value = existingJob ? (existingJob.notes || "") : "";
        notesInput.placeholder = tr("companies.addNotesPlaceholder", null, "Optional notes");
        notesField.appendChild(notesInput);

        // Image preview + upload + remove + URL field
        const imgSection = document.createElement("div");
        imgSection.className = "kanban-image-editor";

        const imgLabel = document.createElement("label");
        imgLabel.style.fontSize = "13px";
        imgLabel.style.fontWeight = "600";
        imgLabel.textContent = tr("companies.fieldUploadImage", null, "Upload image from device (PNG, JPG, GIF, WebP)");

        const previewRow = document.createElement("div");
        previewRow.className = "kanban-image-preview-row";

        const previewImg = document.createElement("img");
        previewImg.className = "kanban-image-preview";
        previewImg.alt = tr("companies.imagePreview", null, "Image Preview");
        let activeImageUrl = (existingJob && existingJob.imageUrl) ? existingJob.imageUrl : DEFAULT_IMAGE;
        previewImg.src = safeImageUrl(activeImageUrl);

        let selectedFile = null;
        let previewObjectUrl = null;
        let removedImage = false;

        const controls = document.createElement("div");
        controls.className = "kanban-image-controls";

        const fileId = "kanban-img-upload-" + Date.now();
        const fileInput = document.createElement("input");
        fileInput.type = "file";
        fileInput.id = fileId;
        fileInput.accept = ".png,.jpg,.jpeg,.gif,.webp";
        fileInput.hidden = true;

        const uploadLabel = document.createElement("label");
        uploadLabel.className = "kanban-upload-label";
        uploadLabel.setAttribute("for", fileId);
        uploadLabel.textContent = tr("companies.replaceImage", null, "Choose Image File");

        const removeImgBtn = document.createElement("button");
        removeImgBtn.type = "button";
        removeImgBtn.className = "jt-btn-danger";
        removeImgBtn.style.padding = "6px 10px";
        removeImgBtn.style.fontSize = "12.5px";
        removeImgBtn.textContent = tr("companies.removeImage", null, "Remove Image");

        controls.append(fileInput, uploadLabel, removeImgBtn);
        previewRow.append(previewImg, controls);

        const urlField = createFieldWrapper(tr("companies.fieldImageUrl", null, "Image URL or uploaded path"));
        const urlInput = document.createElement("input");
        urlInput.type = "text";
        urlInput.value = existingJob && existingJob.imageUrl && existingJob.imageUrl !== DEFAULT_IMAGE ? existingJob.imageUrl : "";
        urlInput.placeholder = "/uploads/... or https://...";
        urlField.appendChild(urlInput);

        imgSection.append(imgLabel, previewRow, urlField);

        fileInput.addEventListener("change", () => {
            const file = fileInput.files && fileInput.files[0];
            if (!file) return;
            try {
                validateImageFile(file);
            } catch (err) {
                window.showToast(err.message, "error");
                fileInput.value = "";
                return;
            }
            selectedFile = file;
            removedImage = false;
            if (previewObjectUrl) URL.revokeObjectURL(previewObjectUrl);
            previewObjectUrl = URL.createObjectURL(file);
            previewImg.src = previewObjectUrl;
        });

        urlInput.addEventListener("input", () => {
            const typed = urlInput.value.trim();
            if (!selectedFile) {
                removedImage = !typed;
                previewImg.src = safeImageUrl(typed || DEFAULT_IMAGE);
            }
        });

        removeImgBtn.addEventListener("click", () => {
            selectedFile = null;
            fileInput.value = "";
            if (previewObjectUrl) {
                URL.revokeObjectURL(previewObjectUrl);
                previewObjectUrl = null;
            }
            removedImage = true;
            activeImageUrl = "";
            urlInput.value = "";
            previewImg.src = DEFAULT_IMAGE;
        });

        // Modal Actions
        const actions = document.createElement("div");
        actions.className = "jt-modal-actions";

        const cancelBtn = document.createElement("button");
        cancelBtn.type = "button";
        cancelBtn.className = "jt-btn-cancel";
        cancelBtn.textContent = tr("common.cancel", null, "Cancel");

        const saveBtn = document.createElement("button");
        saveBtn.type = "button";
        saveBtn.className = "jt-btn-confirm";
        saveBtn.textContent = tr("companies.saveChanges", null, "Save Changes");

        function cleanupAndClose() {
            document.removeEventListener("keydown", escHandler);
            if (previewObjectUrl) URL.revokeObjectURL(previewObjectUrl);
            overlay.remove();
        }

        const escHandler = e => {
            if (e.key === "Escape") cleanupAndClose();
        };
        document.addEventListener("keydown", escHandler);
        cancelBtn.addEventListener("click", cleanupAndClose);

        saveBtn.addEventListener("click", async () => {
            const title = titleInput.value.trim();
            const applicationId = linkSelect && linkSelect.value ? Number(linkSelect.value) : null;

            if (isEdit && !title) {
                window.showToast(tr("companies.titleRequired", null, "Card title is required."), "warning");
                titleInput.focus();
                return;
            }
            if (!isEdit && !title && !applicationId) {
                window.showToast(tr("companies.provideTitleOrApp", null, "Provide a title or select an application to link."), "warning");
                titleInput.focus();
                return;
            }

            saveBtn.disabled = true;
            saveBtn.textContent = tr("companies.savingChanges", null, "Saving...");

            try {
                let finalImageUrl = removedImage ? "" : (urlInput.value.trim() || (existingJob && existingJob.imageUrl) || DEFAULT_IMAGE);

                if (selectedFile) {
                    saveBtn.textContent = tr("companies.uploadingImage", null, "Uploading image...");
                    const fd = new FormData();
                    fd.append("file", selectedFile);
                    const upRes = await window.jtFetch("/api/images/upload", { method: "POST", body: fd });
                    if (!upRes.ok) throw new Error(await window.jtAuth.parseErrorMessage(upRes));
                    const upJson = await upRes.json();
                    finalImageUrl = upJson.path || DEFAULT_IMAGE;
                }

                const payload = {
                    title,
                    date: dateInput.value || new Date().toISOString().slice(0, 10),
                    notes: notesInput.value.trim(),
                    imageUrl: finalImageUrl,
                    status: statusSelect.value
                };
                if (!isEdit && applicationId) payload.applicationId = applicationId;

                const targetUrl = isEdit ? `/api/jobs/${existingJob.id}` : "/api/jobs";
                const method = isEdit ? "PUT" : "POST";

                const res = await window.jtFetch(targetUrl, {
                    method,
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });
                if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
                const savedJob = await res.json();

                refreshSingleCardInDom(savedJob);
                if (!isEdit && window.jtNotifications) {
                    window.jtNotifications.refresh();
                }
                window.showToast(
                    isEdit
                        ? tr("companies.updatedToast", null, "Kanban card updated.")
                        : tr("companies.addedToast", null, "Kanban card added."),
                    "success"
                );
                cleanupAndClose();
            } catch (err) {
                window.showToast(err.message, "error");
                saveBtn.disabled = false;
                saveBtn.textContent = tr("companies.saveChanges", null, "Save Changes");
            }
        });

        actions.append(cancelBtn, saveBtn);
        modal.append(heading, titleField, dateField, statusField);
        if (linkField) modal.appendChild(linkField);
        modal.append(notesField, imgSection, actions);
        overlay.appendChild(modal);
        document.body.appendChild(overlay);
        titleInput.focus();
    }

    function createFieldWrapper(labelText) {
        const wrap = document.createElement("div");
        wrap.className = "jt-modal-field";
        const lbl = document.createElement("label");
        lbl.textContent = labelText;
        wrap.appendChild(lbl);
        return wrap;
    }

    columns.forEach(column => {
        const addJobBtn = column.querySelector(".add-job-btn");
        if (!addJobBtn) return;
        addJobBtn.addEventListener("click", () => {
            openCardModal(null, column.dataset.status || "APPLIED");
        });
    });

    function renderBoardFromCache() {
        columns.forEach(col => col.querySelectorAll(".job-card").forEach(c => c.remove()));
        loadedJobs.forEach(job => {
            const col = getColumnForStatus(job.status);
            if (!col) return;
            const addBtn = col.querySelector(".add-job-btn");
            const cardEl = createJobCardElement(job);
            if (addBtn) col.insertBefore(cardEl, addBtn);
            else col.appendChild(cardEl);
        });
        updateColumnCounts();
    }

    async function loadJobsFromBackend() {
        try {
            const res = await window.jtFetch("/api/jobs");
            if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
            loadedJobs = await res.json();
            renderBoardFromCache();
        } catch (err) {
            console.error("Failed to load jobs:", err);
            window.showToast(err.message, "error");
        }
    }

    window.addEventListener("jt:languagechange", renderBoardFromCache);
    window.addEventListener("pageshow", e => {
        if (e.persisted) loadJobsFromBackend();
    });

    await loadJobsFromBackend();
});
