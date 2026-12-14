document.addEventListener("DOMContentLoaded", async () => {
    const user = await window.jtAuth.requireAuth();
    if (!user) return;

    const formHeading = document.getElementById("para1");
    const saveBtn = document.querySelector(".btns");
    const cancelEditBtn = document.getElementById("cancel-edit-btn");
    const viewBtn = document.querySelector(".btns1");
    const statusMessage = document.getElementById("Status");
    const appList = document.getElementById("appList");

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
    const interviewTimeInput = document.getElementById("interview-time");

    const inlineTimelineCard = document.getElementById("app-inline-timeline");
    const inlineTimelineTitle = document.getElementById("inline-timeline-title");
    const inlineTimelineEvents = document.getElementById("inline-timeline-events");
    const inlineTimelineFullLink = document.getElementById("inline-timeline-full-link");

    const urlParams = new URLSearchParams(window.location.search);
    const highlightId = urlParams.get("highlight") ? Number(urlParams.get("highlight")) : null;

    let editingAppId = null;
    let activeTimelineAppId = highlightId;
    let existingResumePath = "";
    let existingCoverPath = "";
    let currentPage = 0;
    let lastPageData = null;

    let uploadConfig = {
        maxDocumentBytes: 10 * 1024 * 1024,
        allowedDocumentExtensions: ["pdf", "doc", "docx", "txt", "rtf"]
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

    const setStatus = (text, color) => {
        if (statusMessage) {
            statusMessage.textContent = text;
            statusMessage.style.color = color;
        }
    };

    function validateDocumentFile(file, label) {
        if (!file) return;
        if (file.size <= 0) throw new Error(label + " file is empty.");
        if (file.size > uploadConfig.maxDocumentBytes) {
            const maxMb = (uploadConfig.maxDocumentBytes / (1024 * 1024)).toFixed(1);
            throw new Error(label + " exceeds max limit of " + maxMb + " MB.");
        }
        const ext = (file.name.split(".").pop() || "").toLowerCase();
        if (Array.isArray(uploadConfig.allowedDocumentExtensions) && !uploadConfig.allowedDocumentExtensions.includes(ext)) {
            throw new Error(label + " extension '." + ext + "' is not allowed.");
        }
    }

    async function loadInlineTimeline(appId) {
        if (!inlineTimelineCard || !inlineTimelineEvents || !appId) return;
        activeTimelineAppId = appId;
        try {
            const res = await window.jtFetch(`/api/timeline?applicationId=${encodeURIComponent(appId)}`, { skipRedirect: true });
            if (!res.ok) return;
            const groups = await res.json();
            inlineTimelineCard.hidden = false;
            if (inlineTimelineFullLink) {
                inlineTimelineFullLink.href = `/Timeline?applicationId=${encodeURIComponent(appId)}`;
            }
            inlineTimelineEvents.innerHTML = "";

            if (!groups || groups.length === 0 || !groups[0].events || groups[0].events.length === 0) {
                if (inlineTimelineTitle) {
                    inlineTimelineTitle.textContent = tr("apps.activityTitle", null, "Application Activity Timeline");
                }
                const empty = document.createElement("p");
                empty.className = "apps-empty";
                empty.style.padding = "6px 0";
                empty.style.textAlign = "left";
                empty.textContent = tr("apps.noTimelineYet", null, "No recorded activities yet.");
                inlineTimelineEvents.appendChild(empty);
                return;
            }

            const group = groups[0];
            if (inlineTimelineTitle) {
                inlineTimelineTitle.textContent = `${tr("apps.activityTitle", null, "Application Activity Timeline")} — ${group.jobTitle} (${group.company})`;
            }
            group.events.forEach(ev => {
                const item = document.createElement("div");
                item.className = "inline-timeline-event";

                const titleEl = document.createElement("strong");
                titleEl.textContent = window.jtI18n ? window.jtI18n.timelineEventTitle(ev.eventType) : (ev.title || ev.eventType);

                const rawDate = ev.eventDate || ev.occurredAt;
                const formatted = window.jtI18n ? window.jtI18n.formatDateTime(rawDate, ev.eventTime) : (rawDate || "");
                const dateEl = document.createElement("span");
                dateEl.textContent = formatted + (ev.description ? ` — ${ev.description}` : "");

                item.append(titleEl, dateEl);
                inlineTimelineEvents.appendChild(item);
            });
        } catch (_) {}
    }

    function resetForm() {
        editingAppId = null;
        existingResumePath = "";
        existingCoverPath = "";
        document.getElementById("company").value = "";
        document.getElementById("job").value = "";
        document.getElementById("description").value = "";
        const resumeInput = document.getElementById("resume-upload");
        const coverInput = document.getElementById("cover-upload");
        if (resumeInput) resumeInput.value = "";
        if (coverInput) coverInput.value = "";
        document.getElementById("app-link").value = "";
        document.getElementById("status-select").selectedIndex = 0;
        document.getElementById("interview-date").value = "";
        if (interviewTimeInput) interviewTimeInput.value = "";
        document.getElementById("notes").value = "";
        if (createKanbanCheckbox) {
            createKanbanCheckbox.checked = false;
            createKanbanCheckbox.disabled = false;
        }
        if (formHeading) formHeading.textContent = tr("apps.addNewHeading", null, "Add New Application");
        saveBtn.textContent = tr("apps.saveBtn", null, "Save Application");
        if (cancelEditBtn) cancelEditBtn.hidden = true;
    }

    function startEdit(app) {
        editingAppId = app.id;
        existingResumePath = app.resume || "";
        existingCoverPath = app.coverLetter || "";
        document.getElementById("company").value = app.company || "";
        document.getElementById("job").value = app.jobTitle || "";
        document.getElementById("description").value = app.description || "";
        document.getElementById("app-link").value = app.appLink || "";
        document.getElementById("status-select").value = app.status || "APPLIED";
        document.getElementById("interview-date").value = app.interviewDate || "";
        if (interviewTimeInput) interviewTimeInput.value = app.interviewTime || "";
        document.getElementById("notes").value = app.notes || "";
        if (createKanbanCheckbox) {
            createKanbanCheckbox.checked = Boolean(app.kanbanCardId);
            createKanbanCheckbox.disabled = true;
        }
        if (formHeading) formHeading.textContent = tr("apps.editingHeading", { id: app.id }, `Edit Application #${app.id}`);
        saveBtn.textContent = tr("apps.updateBtn", null, "Update Application");
        if (cancelEditBtn) cancelEditBtn.hidden = false;
        setStatus(tr("apps.editingStatus", { id: app.id }, "Editing application #" + app.id), "var(--jt-primary)");
        loadInlineTimeline(app.id);
        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    if (cancelEditBtn) {
        cancelEditBtn.addEventListener("click", () => {
            resetForm();
            setStatus(tr("apps.editCancelled", null, "Edit cancelled."), "var(--jt-text-muted)");
        });
    }

    saveBtn.addEventListener("click", async e => {
        e.preventDefault();
        saveBtn.disabled = true;
        saveBtn.textContent = tr("apps.savingBtn", null, "Saving...");

        try {
            const resumeInput = document.getElementById("resume-upload");
            const coverInput = document.getElementById("cover-upload");
            const resumeFile = resumeInput && resumeInput.files.length > 0 ? resumeInput.files[0] : null;
            const coverFile = coverInput && coverInput.files.length > 0 ? coverInput.files[0] : null;

            validateDocumentFile(resumeFile, tr("apps.resumeLabel", null, "Resume"));
            validateDocumentFile(coverFile, tr("apps.coverLetterLabel", null, "Cover Letter"));

            let resumePath = existingResumePath;
            let coverLetterPath = existingCoverPath;

            if (resumeFile || coverFile) {
                const formData = new FormData();
                if (resumeFile) formData.append("resume", resumeFile);
                if (coverFile) formData.append("coverLetter", coverFile);

                const uploadRes = await window.jtFetch("/api/uploads", { method: "POST", body: formData });
                if (!uploadRes.ok) throw new Error(await window.jtAuth.parseErrorMessage(uploadRes));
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
                appLink: document.getElementById("app-link").value.trim(),
                status: document.getElementById("status-select").value,
                interviewDate: document.getElementById("interview-date").value,
                interviewTime: interviewTimeInput ? interviewTimeInput.value : "",
                notes: document.getElementById("notes").value.trim(),
                createKanbanCard: editingAppId === null && createKanbanCheckbox ? createKanbanCheckbox.checked : false
            };

            if (!applicationData.company || !applicationData.jobTitle) {
                setStatus(tr("apps.validationRequired", null, "Please enter at least Company Name and Job Title."), "var(--jt-danger)");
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
            if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
            const savedApp = await res.json();

            setStatus(isUpdate ? tr("apps.appUpdated", null, "Application updated!") : tr("apps.appSaved", null, "Application saved!"), "var(--jt-success)");
            if (typeof window.showToast === "function") {
                window.showToast(
                    isUpdate
                        ? tr("apps.toastUpdated", { jobTitle: applicationData.jobTitle, company: applicationData.company })
                        : tr("apps.toastSaved", { jobTitle: applicationData.jobTitle, company: applicationData.company }),
                    "success"
                );
            }

            resetForm();
            await loadInlineTimeline(savedApp.id);
            await loadApplications(currentPage);
            if (window.jtNotifications) window.jtNotifications.refresh();
        } catch (err) {
            console.error("Error saving application:", err);
            setStatus(err.message, "var(--jt-danger)");
        } finally {
            saveBtn.disabled = false;
            saveBtn.textContent = editingAppId !== null
                ? tr("apps.updateBtn", null, "Update Application")
                : tr("apps.saveBtn", null, "Save Application");
        }
    });

    function renderApplicationsTable(data) {
        lastPageData = data;
        const applications = Array.isArray(data.content) ? data.content : [];
        appList.innerHTML = "";

        if (applications.length === 0) {
            const empty = document.createElement("p");
            empty.className = "apps-empty";
            empty.textContent = tr("apps.emptyApps", null, "No matching applications found.");
            appList.appendChild(empty);
        } else {
            const table = document.createElement("table");
            table.className = "apps-table";
            const thead = document.createElement("thead");
            const header = document.createElement("tr");
            [
                "apps.tableCompany",
                "apps.tableTitle",
                "apps.tableDescription",
                "apps.tableFiles",
                "apps.tableLink",
                "apps.tableStatus",
                "apps.tableInterview",
                "apps.tableNotes",
                "apps.tableKanban",
                "apps.tableActions"
            ].forEach(key => {
                const th = document.createElement("th");
                th.textContent = tr(key, null, key);
                header.appendChild(th);
            });
            thead.appendChild(header);
            table.appendChild(thead);

            const tbody = document.createElement("tbody");
            applications.forEach(app => {
                const row = document.createElement("tr");
                if (highlightId && app.id === highlightId) {
                    row.className = "apps-row-highlight";
                }

                const addTextCell = val => {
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
                    a.textContent = tr("apps.resumeLink", null, "Resume");
                    filesTd.appendChild(a);
                }
                if (app.coverLetter && app.coverLetter.startsWith("/uploads/")) {
                    if (filesTd.childNodes.length > 0) filesTd.appendChild(document.createTextNode(" | "));
                    const a2 = document.createElement("a");
                    a2.href = app.coverLetter;
                    a2.target = "_blank";
                    a2.rel = "noopener noreferrer";
                    a2.textContent = tr("apps.coverLink", null, "Cover");
                    filesTd.appendChild(a2);
                }
                row.appendChild(filesTd);

                const linkTd = document.createElement("td");
                if (app.appLink && /^https?:\/\//i.test(app.appLink)) {
                    const linkA = document.createElement("a");
                    linkA.href = app.appLink;
                    linkA.target = "_blank";
                    linkA.rel = "noopener noreferrer";
                    linkA.textContent = tr("apps.openLink", null, "Open");
                    linkTd.appendChild(linkA);
                }
                row.appendChild(linkTd);

                addTextCell(window.jtI18n ? window.jtI18n.statusLabel(app.status) : app.status);
                const formattedInterview = app.interviewDate
                    ? (window.jtI18n ? window.jtI18n.formatDateTime(app.interviewDate, app.interviewTime) : app.interviewDate)
                    : "";
                addTextCell(formattedInterview);
                addTextCell(app.notes);
                addTextCell(app.kanbanCardId
                    ? `#${app.kanbanCardId} (${window.jtI18n ? window.jtI18n.statusLabel(app.kanbanStatus) : app.kanbanStatus})`
                    : "-");

                const actionsTd = document.createElement("td");
                const actionsWrap = document.createElement("div");
                actionsWrap.className = "apps-table-actions";

                const editBtn = document.createElement("button");
                editBtn.type = "button";
                editBtn.textContent = tr("common.edit", null, "Edit");
                editBtn.addEventListener("click", () => startEdit(app));

                const tlBtn = document.createElement("button");
                tlBtn.type = "button";
                tlBtn.textContent = tr("nav.timeline", null, "Timeline");
                tlBtn.addEventListener("click", () => {
                    loadInlineTimeline(app.id);
                    if (inlineTimelineCard) inlineTimelineCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
                });

                const delBtn = document.createElement("button");
                delBtn.type = "button";
                delBtn.className = "apps-del-btn";
                delBtn.textContent = tr("common.delete", null, "Delete");
                delBtn.addEventListener("click", () => {
                    window.showConfirm(
                        tr("apps.deleteConfirm", { jobTitle: app.jobTitle, company: app.company }),
                        async () => {
                            try {
                                const delRes = await window.jtFetch(`/api/applications/${app.id}`, { method: "DELETE" });
                                if (!delRes.ok) throw new Error(await window.jtAuth.parseErrorMessage(delRes));
                                window.showToast(tr("apps.deletedToast", null, "Application deleted."), "success");
                                if (editingAppId === app.id) resetForm();
                                if (activeTimelineAppId === app.id && inlineTimelineCard) inlineTimelineCard.hidden = true;
                                await loadApplications(currentPage);
                                if (window.jtNotifications) window.jtNotifications.refresh();
                            } catch (err) {
                                window.showToast(err.message, "error");
                            }
                        }
                    );
                });

                actionsWrap.append(editBtn, tlBtn, delBtn);
                actionsTd.appendChild(actionsWrap);
                row.appendChild(actionsTd);
                tbody.appendChild(row);
            });
            table.appendChild(tbody);
            appList.appendChild(table);
        }

        const totalPages = Math.max(1, data.totalPages || 1);
        const totalElements = data.totalElements ?? applications.length;
        if (pageInfo) {
            pageInfo.textContent = tr("apps.pageInfo", {
                page: currentPage + 1,
                totalPages,
                total: totalElements
            }, `Page ${currentPage + 1} of ${totalPages} (${totalElements} total)`);
        }
        if (prevPageBtn) prevPageBtn.disabled = currentPage <= 0;
        if (nextPageBtn) nextPageBtn.disabled = currentPage + 1 >= totalPages;
    }

    async function loadApplications(page) {
        currentPage = Math.max(0, page || 0);
        appList.innerHTML = `<p class="apps-empty">${tr("apps.loadingApps", null, "Loading applications...")}</p>`;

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
            renderApplicationsTable(data);
        } catch (err) {
            appList.innerHTML = "";
            const errP = document.createElement("p");
            errP.className = "apps-empty";
            errP.textContent = err.message;
            appList.appendChild(errP);
        }
    }

    viewBtn.addEventListener("click", e => {
        e.preventDefault();
        loadApplications(0);
    });
    if (filterApplyBtn) filterApplyBtn.addEventListener("click", () => loadApplications(0));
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

    window.addEventListener("jt:languagechange", () => {
        if (formHeading) {
            formHeading.textContent = editingAppId !== null
                ? tr("apps.editingHeading", { id: editingAppId })
                : tr("apps.addNewHeading", null, "Add New Application");
        }
        saveBtn.textContent = editingAppId !== null
            ? tr("apps.updateBtn", null, "Update Application")
            : tr("apps.saveBtn", null, "Save Application");
        if (lastPageData) renderApplicationsTable(lastPageData);
        if (activeTimelineAppId) loadInlineTimeline(activeTimelineAppId);
    });

    await loadApplications(0);
    if (highlightId) {
        await loadInlineTimeline(highlightId);
    }
});
