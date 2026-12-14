document.addEventListener("DOMContentLoaded", async () => {
    const user = await window.jtAuth.requireAuth();
    if (!user) return;

    const container = document.getElementById("timeline-content");
    const searchInput = document.getElementById("timeline-search-input");
    const headerSearchInput = document.getElementById("jt-header-search-input");
    const clearBtn = document.getElementById("timeline-search-clear");
    const exportPdfBtn = document.getElementById("timeline-export-pdf-btn");

    const params = new URLSearchParams(window.location.search);
    const scopedApplicationId = params.get("applicationId");
    let currentGroups = [];
    let debounceTimer = null;

    function tr(key, vars, fallback) {
        if (window.jtI18n && typeof window.jtI18n.t === "function") {
            const val = window.jtI18n.t(key, vars);
            if (val !== key) return val;
        }
        return fallback || key;
    }

    function iconSvgForType(eventType) {
        switch (eventType) {
            case "APPLICATION_SUBMITTED":
                return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/></svg>`;
            case "INTERVIEW_SCHEDULED":
                return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>`;
            case "INTERVIEW_COMPLETED":
                return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="4" width="20" height="15" rx="2"/><polygon points="10 8.5 16 11.5 10 14.5 10 8.5"/></svg>`;
            case "OFFER_RECEIVED":
                return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="4" width="20" height="16" rx="2"/><polyline points="22 6 12 13 2 6"/></svg>`;
            case "OFFER_ACCEPTED":
                return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>`;
            case "APPLICATION_REJECTED":
                return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>`;
            default:
                return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><circle cx="12" cy="12" r="5"/></svg>`;
        }
    }

    function renderTimeline(groups) {
        container.innerHTML = "";
        const query = (searchInput ? searchInput.value.trim() : "");

        if (!groups || groups.length === 0) {
            const box = document.createElement("div");
            box.className = "timeline-state-box";
            box.textContent = query
                ? tr("timeline.emptySearch", null, "No timeline activities matched your search.")
                : tr("timeline.empty", null, "No application timeline activities found yet.");
            container.appendChild(box);
            return;
        }

        groups.forEach(group => {
            const card = document.createElement("article");
            card.className = "timeline-app-card";
            card.dataset.applicationId = String(group.applicationId);

            const header = document.createElement("div");
            header.className = "timeline-app-header";

            const titleWrap = document.createElement("div");
            titleWrap.className = "timeline-app-title-wrap";

            const titleEl = document.createElement("h2");
            titleEl.className = "timeline-app-title";
            titleEl.textContent = `${group.jobTitle || ""} — ${group.company || ""}`;

            const metaEl = document.createElement("div");
            metaEl.className = "timeline-app-meta";

            const pill = document.createElement("span");
            pill.className = `timeline-status-pill timeline-status-pill--${group.status || "APPLIED"}`;
            pill.textContent = window.jtI18n ? window.jtI18n.statusLabel(group.status) : (group.status || "APPLIED");
            metaEl.appendChild(pill);

            if (group.interviewDate) {
                const intSpan = document.createElement("span");
                const formatted = window.jtI18n
                    ? window.jtI18n.formatDateTime(group.interviewDate, group.interviewTime)
                    : `${group.interviewDate}${group.interviewTime ? " " + group.interviewTime : ""}`;
                intSpan.textContent = tr("timeline.interviewLabel", { date: formatted }, formatted);
                metaEl.appendChild(intSpan);
            }

            titleWrap.append(titleEl, metaEl);

            const actions = document.createElement("div");
            actions.className = "timeline-app-actions";

            const eventTypes = new Set((group.events || []).map(ev => ev.eventType));
            if (group.status === "INTERVIEWING" && !eventTypes.has("INTERVIEW_COMPLETED")) {
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = "timeline-milestone-btn";
                btn.textContent = tr("timeline.markInterviewCompleted", null, "+ Interview Completed");
                btn.addEventListener("click", () => recordMilestone(group.applicationId, "INTERVIEW_COMPLETED"));
                actions.appendChild(btn);
            }
            if (group.status === "OFFER" && !eventTypes.has("OFFER_ACCEPTED")) {
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = "timeline-milestone-btn";
                btn.textContent = tr("timeline.markOfferAccepted", null, "+ Offer Accepted");
                btn.addEventListener("click", () => recordMilestone(group.applicationId, "OFFER_ACCEPTED"));
                actions.appendChild(btn);
            }

            header.append(titleWrap, actions);

            const track = document.createElement("div");
            track.className = "timeline-track";

            (group.events || []).forEach(ev => {
                const step = document.createElement("div");
                step.className = "timeline-step";

                const rail = document.createElement("div");
                rail.className = "timeline-rail";

                const iconDiv = document.createElement("div");
                iconDiv.className = `timeline-step-icon timeline-step-icon--${ev.eventType}`;
                iconDiv.innerHTML = iconSvgForType(ev.eventType);

                const connector = document.createElement("div");
                connector.className = "timeline-connector";

                rail.append(iconDiv, connector);

                const body = document.createElement("div");
                body.className = "timeline-step-body";

                const evTitle = document.createElement("h3");
                evTitle.className = "timeline-step-title";
                evTitle.textContent = window.jtI18n
                    ? window.jtI18n.timelineEventTitle(ev.eventType)
                    : (ev.title || ev.eventType);

                const evDate = document.createElement("p");
                evDate.className = "timeline-step-date";
                const rawDate = ev.eventDate || ev.occurredAt;
                evDate.textContent = window.jtI18n
                    ? window.jtI18n.formatDateTime(rawDate, ev.eventTime)
                    : (rawDate || "");

                body.append(evTitle, evDate);

                if (ev.description) {
                    const descEl = document.createElement("p");
                    descEl.className = "timeline-step-desc";
                    descEl.textContent = ev.description;
                    body.appendChild(descEl);
                }

                step.append(rail, body);
                track.appendChild(step);
            });

            card.append(header, track);
            container.appendChild(card);
        });
    }

    async function fetchTimeline() {
        container.innerHTML = "";
        const loadingBox = document.createElement("div");
        loadingBox.className = "timeline-state-box";
        loadingBox.textContent = tr("timeline.loading", null, "Loading...");
        container.appendChild(loadingBox);

        const q = searchInput ? searchInput.value.trim() : "";
        if (clearBtn) clearBtn.hidden = !q;

        const qs = new URLSearchParams();
        if (q) qs.set("q", q);
        if (scopedApplicationId) qs.set("applicationId", scopedApplicationId);

        const url = "/api/timeline" + (qs.toString() ? "?" + qs.toString() : "");
        try {
            const res = await window.jtFetch(url);
            if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
            currentGroups = await res.json();
            renderTimeline(currentGroups);
        } catch (err) {
            container.innerHTML = "";
            const errBox = document.createElement("div");
            errBox.className = "timeline-state-box";
            errBox.textContent = err.message;
            container.appendChild(errBox);
        }
    }

    async function recordMilestone(applicationId, eventType) {
        try {
            const res = await window.jtFetch(`/api/applications/${encodeURIComponent(applicationId)}/events`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ eventType })
            });
            if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
            window.showToast(tr("timeline.milestoneRecorded", null, "Timeline milestone recorded."), "success");
            await fetchTimeline();
        } catch (err) {
            window.showToast(err.message, "error");
        }
    }

    function triggerSearch(val) {
        if (searchInput && searchInput.value !== val) searchInput.value = val;
        if (headerSearchInput && headerSearchInput.value !== val) headerSearchInput.value = val;
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(fetchTimeline, 220);
    }

    if (searchInput) {
        searchInput.addEventListener("input", () => triggerSearch(searchInput.value));
        searchInput.addEventListener("keydown", e => {
            if (e.key === "Enter") {
                clearTimeout(debounceTimer);
                fetchTimeline();
            }
        });
    }

    if (headerSearchInput) {
        headerSearchInput.addEventListener("input", () => triggerSearch(headerSearchInput.value));
        headerSearchInput.addEventListener("keydown", e => {
            if (e.key === "Enter") {
                clearTimeout(debounceTimer);
                fetchTimeline();
            }
        });
    }

    if (clearBtn) {
        clearBtn.addEventListener("click", () => {
            if (searchInput) searchInput.value = "";
            if (headerSearchInput) headerSearchInput.value = "";
            clearBtn.hidden = true;
            fetchTimeline();
        });
    }

    if (exportPdfBtn) {
        exportPdfBtn.addEventListener("click", async () => {
            const span = exportPdfBtn.querySelector("span");
            const lang = window.jtI18n ? window.jtI18n.getLanguage() : "en";
            const q = searchInput ? searchInput.value.trim() : "";

            exportPdfBtn.disabled = true;
            if (span) span.textContent = tr("timeline.exportingPdf", null, "Exporting PDF...");

            try {
                const qs = new URLSearchParams();
                qs.set("lang", lang);
                if (q) qs.set("q", q);
                if (scopedApplicationId) qs.set("applicationId", scopedApplicationId);

                const res = await window.jtFetch("/api/timeline/export/pdf?" + qs.toString());
                if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));

                const blob = await res.blob();
                const url = URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = "job-tracker-timeline.pdf";
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                URL.revokeObjectURL(url);

                window.showToast(tr("timeline.exportSuccess", null, "Timeline PDF exported."), "success");
            } catch (err) {
                window.showToast(tr("timeline.exportFailed", { error: err.message }, err.message), "error");
            } finally {
                exportPdfBtn.disabled = false;
                if (span) span.textContent = tr("timeline.exportPdf", null, "Export PDF");
            }
        });
    }

    window.addEventListener("jt:languagechange", () => {
        renderTimeline(currentGroups);
    });

    await fetchTimeline();
});
