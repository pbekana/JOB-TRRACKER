package com.job_tracker.job.tracker.service;

import com.job_tracker.job.tracker.*;
import com.job_tracker.job.tracker.dto.ApplicationTimelineGroupResponse;
import com.job_tracker.job.tracker.dto.TimelineEventResponse;
import com.job_tracker.job.tracker.dto.TimelineMilestoneRequest;
import com.job_tracker.job.tracker.exception.BadRequestException;
import com.job_tracker.job.tracker.exception.ConflictException;
import com.job_tracker.job.tracker.exception.ForbiddenAccessException;
import com.job_tracker.job.tracker.exception.ResourceNotFoundException;
import com.lowagie.text.Document;
import com.lowagie.text.Element;
import com.lowagie.text.Font;
import com.lowagie.text.PageSize;
import com.lowagie.text.Paragraph;
import com.lowagie.text.Phrase;
import com.lowagie.text.Rectangle;
import com.lowagie.text.pdf.PdfPCell;
import com.lowagie.text.pdf.PdfPTable;
import com.lowagie.text.pdf.PdfWriter;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.*;

@Service
public class TimelineService {

    private static final Color BRAND_BLUE = new Color(13, 128, 242);
    private static final Color TEXT_DARK = new Color(18, 20, 23);
    private static final Color TEXT_MUTED = new Color(97, 117, 138);
    private static final Color BG_SUBTLE = new Color(240, 242, 245);
    private static final Color BORDER_LIGHT = new Color(226, 232, 240);

    private final ApplicationActivityRepository activityRepository;
    private final AppRepository appRepository;
    private final CurrentUserService currentUserService;
    private final NotificationService notificationService;

    public TimelineService(
            ApplicationActivityRepository activityRepository,
            AppRepository appRepository,
            CurrentUserService currentUserService,
            NotificationService notificationService
    ) {
        this.activityRepository = activityRepository;
        this.appRepository = appRepository;
        this.currentUserService = currentUserService;
        this.notificationService = notificationService;
    }

    @Transactional
    public void recordSubmissionAndInitialEvents(AppUser app) {
        if (app == null || app.getId() == null || app.getOwner() == null) {
            return;
        }
        ZoneId zone = resolveZone(app.getOwner().getTimezone());
        Instant created = app.getCreatedAt() != null ? app.getCreatedAt() : Instant.now();
        String submittedDate = LocalDate.ofInstant(created, zone).toString();

        if (!activityRepository.existsByApplicationIdAndEventType(app.getId(), TimelineEventType.APPLICATION_SUBMITTED)) {
            saveActivity(
                    app,
                    TimelineEventType.APPLICATION_SUBMITTED,
                    "Application Submitted",
                    "Applied for " + safeText(app.getJobTitle(), "Role") + " at " + safeText(app.getCompany(), "Company"),
                    submittedDate,
                    null
            );
        }

        String interviewDate = trimToNull(app.getInterviewDate());
        String interviewTime = trimToNull(app.getInterviewTime());
        if (interviewDate != null) {
            recordInterviewScheduledIfAbsent(app, interviewDate, interviewTime);
        } else if (app.getStatus() == JobStatus.INTERVIEWING) {
            recordInterviewScheduledIfAbsent(app, submittedDate, null);
        }

        if (app.getStatus() == JobStatus.OFFER) {
            recordStatusMilestoneIfLatestDiffers(
                    app,
                    TimelineEventType.OFFER_RECEIVED,
                    "Offer Received",
                    "Offer received from " + safeText(app.getCompany(), "Company"),
                    LocalDate.now(zone).toString()
            );
        } else if (app.getStatus() == JobStatus.REJECTED) {
            recordStatusMilestoneIfLatestDiffers(
                    app,
                    TimelineEventType.APPLICATION_REJECTED,
                    "Application Rejected",
                    "Application marked rejected for " + safeText(app.getCompany(), "Company"),
                    LocalDate.now(zone).toString()
            );
        }
    }

    @Transactional
    public void recordChangesOnUpdate(
            AppUser app,
            JobStatus previousStatus,
            String previousInterviewDate,
            String previousInterviewTime
    ) {
        if (app == null || app.getId() == null || app.getOwner() == null) {
            return;
        }
        ZoneId zone = resolveZone(app.getOwner().getTimezone());
        if (!activityRepository.existsByApplicationIdAndEventType(app.getId(), TimelineEventType.APPLICATION_SUBMITTED)) {
            Instant created = app.getCreatedAt() != null ? app.getCreatedAt() : Instant.now();
            saveActivity(
                    app,
                    TimelineEventType.APPLICATION_SUBMITTED,
                    "Application Submitted",
                    "Applied for " + safeText(app.getJobTitle(), "Role") + " at " + safeText(app.getCompany(), "Company"),
                    LocalDate.ofInstant(created, zone).toString(),
                    null
            );
        }

        String newDate = trimToNull(app.getInterviewDate());
        String newTime = trimToNull(app.getInterviewTime());
        String prevDate = trimToNull(previousInterviewDate);
        String prevTime = trimToNull(previousInterviewTime);

        boolean scheduleChanged = newDate != null && (!Objects.equals(newDate, prevDate) || !Objects.equals(newTime, prevTime));
        if (scheduleChanged) {
            recordInterviewScheduledIfAbsent(app, newDate, newTime);
        }

        if (app.getStatus() != previousStatus && app.getStatus() != null) {
            String today = LocalDate.now(zone).toString();
            switch (app.getStatus()) {
                case INTERVIEWING -> {
                    if (newDate == null && !activityRepository.existsByApplicationIdAndEventType(
                            app.getId(), TimelineEventType.INTERVIEW_SCHEDULED)) {
                        recordInterviewScheduledIfAbsent(app, today, null);
                    }
                }
                case OFFER -> recordStatusMilestoneIfLatestDiffers(
                        app,
                        TimelineEventType.OFFER_RECEIVED,
                        "Offer Received",
                        "Offer received from " + safeText(app.getCompany(), "Company"),
                        today
                );
                case REJECTED -> recordStatusMilestoneIfLatestDiffers(
                        app,
                        TimelineEventType.APPLICATION_REJECTED,
                        "Application Rejected",
                        "Application status updated to Rejected",
                        today
                );
                case APPLIED -> {
                    // Initial APPLIED state does not append a duplicate submission event.
                }
            }
        }
    }

    @Transactional
    public void recordKanbanStatusChange(AppUser app, JobStatus previousStatus) {
        if (app == null) {
            return;
        }
        recordChangesOnUpdate(app, previousStatus, app.getInterviewDate(), app.getInterviewTime());
    }

    @Transactional
    public TimelineEventResponse addMilestone(Long applicationId, TimelineMilestoneRequest request) {
        AppUser app = requireOwnedApplication(applicationId);
        ZoneId zone = resolveZone(app.getOwner().getTimezone());
        TimelineEventType type = request.eventType();

        if (type == TimelineEventType.APPLICATION_SUBMITTED
                && activityRepository.existsByApplicationIdAndEventType(app.getId(), TimelineEventType.APPLICATION_SUBMITTED)) {
            throw new ConflictException("Application submission event is already recorded.");
        }
        if (type == TimelineEventType.OFFER_ACCEPTED
                && activityRepository.existsByApplicationIdAndEventType(app.getId(), TimelineEventType.OFFER_ACCEPTED)) {
            throw new ConflictException("Offer accepted event is already recorded for this application.");
        }

        String date = trimToNull(request.eventDate());
        if (date == null) {
            date = LocalDate.now(zone).toString();
        }
        String time = trimToNull(request.eventTime());

        String defaultDesc = switch (type) {
            case APPLICATION_SUBMITTED -> "Applied for " + safeText(app.getJobTitle(), "Role") + " at " + safeText(app.getCompany(), "Company");
            case INTERVIEW_SCHEDULED -> "Interview scheduled with " + safeText(app.getCompany(), "Company");
            case INTERVIEW_COMPLETED -> "Completed interview for " + safeText(app.getJobTitle(), "Role");
            case OFFER_RECEIVED -> "Offer received from " + safeText(app.getCompany(), "Company");
            case OFFER_ACCEPTED -> "Accepted offer from " + safeText(app.getCompany(), "Company");
            case APPLICATION_REJECTED -> "Application marked rejected";
        };
        String description = trimToNull(request.description()) != null ? request.description().trim() : defaultDesc;

        // Keep application state aligned with real milestone transitions without fabricating prior steps.
        if (type == TimelineEventType.INTERVIEW_SCHEDULED && request.eventDate() != null && !request.eventDate().isBlank()) {
            app.setInterviewDate(date);
            if (time != null) {
                app.setInterviewTime(time);
            }
            if (app.getStatus() == JobStatus.APPLIED) {
                app.setStatus(JobStatus.INTERVIEWING);
                syncCardStatus(app);
            }
            notificationService.clearUnreadInterviewReminders(app.getId());
        } else if (type == TimelineEventType.INTERVIEW_COMPLETED && app.getStatus() == JobStatus.APPLIED) {
            app.setStatus(JobStatus.INTERVIEWING);
            syncCardStatus(app);
        } else if ((type == TimelineEventType.OFFER_RECEIVED || type == TimelineEventType.OFFER_ACCEPTED)
                && app.getStatus() != JobStatus.OFFER) {
            app.setStatus(JobStatus.OFFER);
            syncCardStatus(app);
        } else if (type == TimelineEventType.APPLICATION_REJECTED && app.getStatus() != JobStatus.REJECTED) {
            app.setStatus(JobStatus.REJECTED);
            syncCardStatus(app);
            notificationService.clearUnreadInterviewReminders(app.getId());
        }

        ApplicationActivity saved = saveActivity(app, type, eventTitle(type, "en"), description, date, time);
        appRepository.save(app);
        return TimelineEventResponse.from(saved);
    }

    @Transactional(readOnly = true)
    public List<ApplicationTimelineGroupResponse> getTimeline(String keyword, Long applicationId) {
        LoginUser owner = currentUserService.requireCurrentUser();
        List<ApplicationActivity> rawActivities;
        if (applicationId != null) {
            requireOwnedApplication(applicationId);
            rawActivities = activityRepository.findAllByOwnerAndApplicationId(owner.getId(), applicationId);
        } else {
            rawActivities = activityRepository.findAllByOwnerWithApplication(owner.getId());
        }

        Map<Long, List<ApplicationActivity>> grouped = new LinkedHashMap<>();
        for (ApplicationActivity activity : rawActivities) {
            if (activity.getApplication() == null || activity.getApplication().getId() == null) {
                continue;
            }
            grouped.computeIfAbsent(activity.getApplication().getId(), id -> new ArrayList<>()).add(activity);
        }

        String normalizedKeyword = trimToNull(keyword) != null ? keyword.trim().toLowerCase(Locale.ROOT) : null;
        ZoneId zone = resolveZone(owner.getTimezone());

        List<ApplicationTimelineGroupResponse> groups = new ArrayList<>();
        for (List<ApplicationActivity> appActivities : grouped.values()) {
            AppUser app = appActivities.get(0).getApplication();
            if (normalizedKeyword != null && !matchesKeyword(app, appActivities, normalizedKeyword, zone)) {
                continue;
            }
            List<TimelineEventResponse> eventDtos = appActivities.stream()
                    .map(TimelineEventResponse::from)
                    .toList();
            groups.add(new ApplicationTimelineGroupResponse(
                    app.getId(),
                    app.getCompany(),
                    app.getJobTitle(),
                    app.getStatus() != null ? app.getStatus().name() : JobStatus.APPLIED.name(),
                    app.getInterviewDate(),
                    app.getInterviewTime(),
                    app.getCreatedAt(),
                    eventDtos
            ));
        }

        // Show applications with the most recent activity at the top, while keeping events inside each app chronological.
        groups.sort((a, b) -> {
            Instant aLatest = a.events().isEmpty() ? a.createdAt() : a.events().get(a.events().size() - 1).occurredAt();
            Instant bLatest = b.events().isEmpty() ? b.createdAt() : b.events().get(b.events().size() - 1).occurredAt();
            if (aLatest == null && bLatest == null) {
                return Long.compare(b.applicationId(), a.applicationId());
            }
            if (aLatest == null) return 1;
            if (bLatest == null) return -1;
            int cmp = bLatest.compareTo(aLatest);
            return cmp != 0 ? cmp : Long.compare(b.applicationId(), a.applicationId());
        });

        return groups;
    }

    @Transactional(readOnly = true)
    public byte[] exportTimelinePdf(String keyword, Long applicationId, String requestedLanguage) {
        LoginUser owner = currentUserService.requireCurrentUser();
        String lang = resolveLanguage(requestedLanguage, owner.getPreferredLanguage());
        boolean es = "es".equals(lang);
        ZoneId zone = resolveZone(owner.getTimezone());
        Locale locale = es ? Locale.forLanguageTag("es") : Locale.US;

        List<ApplicationTimelineGroupResponse> groups = getTimeline(keyword, applicationId);

        try (ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Document document = new Document(PageSize.A4, 36, 36, 40, 40);
            PdfWriter.getInstance(document, out);
            document.open();

            Font titleFont = new Font(Font.HELVETICA, 20, Font.BOLD, TEXT_DARK);
            Font subtitleFont = new Font(Font.HELVETICA, 10, Font.NORMAL, TEXT_MUTED);
            Font metaFont = new Font(Font.HELVETICA, 9, Font.BOLD, BRAND_BLUE);
            Font appHeaderFont = new Font(Font.HELVETICA, 13, Font.BOLD, TEXT_DARK);
            Font appSubFont = new Font(Font.HELVETICA, 9, Font.NORMAL, TEXT_MUTED);
            Font eventTitleFont = new Font(Font.HELVETICA, 10, Font.BOLD, TEXT_DARK);
            Font eventDateFont = new Font(Font.HELVETICA, 9, Font.NORMAL, TEXT_MUTED);
            Font eventDescFont = new Font(Font.HELVETICA, 9, Font.NORMAL, TEXT_DARK);
            Font bulletFont = new Font(Font.HELVETICA, 10, Font.BOLD, BRAND_BLUE);
            Font markerFont = new Font(Font.ZAPFDINGBATS, 11f, Font.NORMAL, BRAND_BLUE);

            Paragraph header = new Paragraph(
                    es ? "JobTracker - Línea de Tiempo de Postulaciones" : "JobTracker - Application Activity Timeline",
                    titleFont
            );
            header.setSpacingAfter(4);
            document.add(header);

            String generatedAt = ZonedDateTime.now(zone)
                    .format(DateTimeFormatter.ofPattern(es ? "d 'de' MMMM 'de' yyyy, HH:mm z" : "MMMM d, yyyy, HH:mm z", locale));
            int totalEvents = groups.stream().mapToInt(g -> g.events().size()).sum();

            Paragraph meta = new Paragraph(
                    (es ? "Cuenta: " : "Account: ") + owner.getEmail()
                            + "   |   " + (es ? "Generado: " : "Generated: ") + generatedAt,
                    subtitleFont
            );
            meta.setSpacingAfter(4);
            document.add(meta);

            StringBuilder summaryText = new StringBuilder();
            summaryText.append(es ? "Postulaciones: " : "Applications: ").append(groups.size())
                    .append("   |   ")
                    .append(es ? "Actividades: " : "Activities: ").append(totalEvents);
            if (keyword != null && !keyword.isBlank()) {
                summaryText.append("   |   ")
                        .append(es ? "Filtro: " : "Filter: ")
                        .append(keyword.trim());
            }
            Paragraph summary = new Paragraph(summaryText.toString(), metaFont);
            summary.setSpacingAfter(14);
            document.add(summary);

            if (groups.isEmpty()) {
                Paragraph empty = new Paragraph(
                        es ? "No hay actividades registradas que coincidan con los criterios actuales."
                                : "No recorded application timeline activities match the current criteria.",
                        subtitleFont
                );
                document.add(empty);
                document.close();
                return out.toByteArray();
            }

            for (ApplicationTimelineGroupResponse group : groups) {
                PdfPTable card = new PdfPTable(1);
                card.setWidthPercentage(100);
                card.setSpacingAfter(12);
                card.setKeepTogether(true);

                PdfPCell headerCell = new PdfPCell();
                headerCell.setBackgroundColor(BG_SUBTLE);
                headerCell.setBorderColor(BORDER_LIGHT);
                headerCell.setBorderWidth(0.8f);
                headerCell.setPadding(10);

                Paragraph appTitle = new Paragraph(
                        safeText(group.jobTitle(), "Role") + " - " + safeText(group.company(), "Company"),
                        appHeaderFont
                );
                appTitle.setSpacingAfter(3);
                headerCell.addElement(appTitle);

                StringBuilder subLine = new StringBuilder();
                subLine.append(es ? "Estado: " : "Status: ")
                        .append(localizedStatus(group.status(), es));
                if (group.interviewDate() != null && !group.interviewDate().isBlank()) {
                    subLine.append("   |   ")
                            .append(es ? "Entrevista: " : "Interview: ")
                            .append(formatDateLabel(group.interviewDate(), group.interviewTime(), es, locale));
                }
                headerCell.addElement(new Paragraph(subLine.toString(), appSubFont));
                card.addCell(headerCell);

                PdfPCell eventsCell = new PdfPCell();
                eventsCell.setBorderColor(BORDER_LIGHT);
                eventsCell.setBorderWidth(0.8f);
                eventsCell.setBorderWidthTop(0f);
                eventsCell.setPadding(10);

                PdfPTable eventTable = new PdfPTable(new float[]{1.2f, 9.8f, 4.2f});
                eventTable.setWidthPercentage(100);

                List<TimelineEventResponse> events = group.events();
                for (int i = 0; i < events.size(); i++) {
                    TimelineEventResponse ev = events.get(i);
                    boolean isLast = (i == events.size() - 1);

                    PdfPCell markerCell = new PdfPCell(new Phrase(eventMarker(ev.eventType()), markerFont));
                    markerCell.setBorder(Rectangle.NO_BORDER);
                    markerCell.setPaddingTop(4);
                    markerCell.setPaddingBottom(isLast ? 2 : 6);
                    markerCell.setVerticalAlignment(Element.ALIGN_TOP);
                    eventTable.addCell(markerCell);

                    PdfPCell detailsCell = new PdfPCell();
                    detailsCell.setBorder(Rectangle.NO_BORDER);
                    detailsCell.setPaddingTop(3);
                    detailsCell.setPaddingBottom(isLast ? 2 : 6);
                    Paragraph evTitle = new Paragraph(eventTitle(ev.eventType(), lang), eventTitleFont);
                    detailsCell.addElement(evTitle);
                    if (ev.description() != null && !ev.description().isBlank()) {
                        Paragraph evDesc = new Paragraph(ev.description(), eventDescFont);
                        evDesc.setSpacingBefore(2);
                        detailsCell.addElement(evDesc);
                    }
                    eventTable.addCell(detailsCell);

                    String dateLabel = resolveEventDateDisplay(ev, zone, es, locale);
                    PdfPCell dateCell = new PdfPCell(new Phrase(dateLabel, eventDateFont));
                    dateCell.setBorder(Rectangle.NO_BORDER);
                    dateCell.setHorizontalAlignment(Element.ALIGN_RIGHT);
                    dateCell.setPaddingTop(4);
                    dateCell.setPaddingBottom(isLast ? 2 : 6);
                    dateCell.setVerticalAlignment(Element.ALIGN_TOP);
                    eventTable.addCell(dateCell);
                }

                eventsCell.addElement(eventTable);
                card.addCell(eventsCell);
                document.add(card);
            }

            document.close();
            return out.toByteArray();
        } catch (Exception ex) {
            throw new IllegalStateException("Failed to generate timeline PDF.", ex);
        }
    }

    private void recordInterviewScheduledIfAbsent(AppUser app, String date, String time) {
        if (date == null || date.isBlank()) {
            return;
        }
        String normalizedTime = trimToNull(time);
        if (activityRepository.existsByApplicationIdAndEventTypeAndEventDateAndEventTime(
                app.getId(), TimelineEventType.INTERVIEW_SCHEDULED, date, normalizedTime)) {
            return;
        }
        saveActivity(
                app,
                TimelineEventType.INTERVIEW_SCHEDULED,
                "Interview Scheduled",
                "Interview scheduled with " + safeText(app.getCompany(), "Company"),
                date,
                normalizedTime
        );
    }

    private void recordStatusMilestoneIfLatestDiffers(
            AppUser app,
            TimelineEventType type,
            String title,
            String description,
            String eventDate
    ) {
        List<ApplicationActivity> existing = activityRepository.findAllByOwnerAndApplicationId(
                app.getOwner().getId(), app.getId());
        if (!existing.isEmpty() && existing.get(existing.size() - 1).getEventType() == type) {
            return;
        }
        saveActivity(app, type, title, description, eventDate, null);
    }

    private ApplicationActivity saveActivity(
            AppUser app,
            TimelineEventType type,
            String title,
            String description,
            String eventDate,
            String eventTime
    ) {
        ApplicationActivity activity = new ApplicationActivity();
        activity.setOwner(app.getOwner());
        activity.setApplication(app);
        activity.setEventType(type);
        activity.setTitle(truncate(title, 200));
        activity.setDescription(description);
        activity.setEventDate(eventDate);
        activity.setEventTime(eventTime);
        return activityRepository.save(activity);
    }

    private AppUser requireOwnedApplication(Long applicationId) {
        LoginUser owner = currentUserService.requireCurrentUser();
        AppUser app = appRepository.findById(applicationId)
                .orElseThrow(() -> new ResourceNotFoundException("Application not found with id: " + applicationId));
        if (app.getOwner() == null || !app.getOwner().getId().equals(owner.getId())) {
            throw new ForbiddenAccessException("You do not have permission to access this application.");
        }
        return app;
    }

    private void syncCardStatus(AppUser app) {
        CompUser card = app.getKanbanCard();
        if (card != null && app.getStatus() != null) {
            card.setStatus(KanbanStatus.fromJobStatus(app.getStatus()).name());
        }
    }

    private boolean matchesKeyword(
            AppUser app,
            List<ApplicationActivity> activities,
            String q,
            ZoneId zone
    ) {
        if (containsIgnoreCase(app.getCompany(), q)
                || containsIgnoreCase(app.getJobTitle(), q)
                || containsIgnoreCase(app.getInterviewDate(), q)
                || containsIgnoreCase(app.getStatus() != null ? app.getStatus().name() : "", q)) {
            return true;
        }
        for (ApplicationActivity act : activities) {
            if (containsIgnoreCase(act.getEventDate(), q)
                    || containsIgnoreCase(act.getEventTime(), q)
                    || containsIgnoreCase(act.getTitle(), q)
                    || containsIgnoreCase(act.getDescription(), q)
                    || containsIgnoreCase(eventTitle(act.getEventType(), "en"), q)
                    || containsIgnoreCase(eventTitle(act.getEventType(), "es"), q)
                    || containsIgnoreCase(formatEventDateForSearch(act, zone), q)) {
                return true;
            }
        }
        return false;
    }

    private String formatEventDateForSearch(ApplicationActivity act, ZoneId zone) {
        LocalDate parsed = parseDateOrInstant(act.getEventDate(), act.getOccurredAt(), zone);
        if (parsed == null) {
            return "";
        }
        String en = parsed.format(DateTimeFormatter.ofPattern("MMMM d, yyyy", Locale.US));
        String es = parsed.format(DateTimeFormatter.ofPattern("d 'de' MMMM 'de' yyyy", Locale.forLanguageTag("es")));
        return en + " " + es;
    }

    private String resolveEventDateDisplay(TimelineEventResponse ev, ZoneId zone, boolean es, Locale locale) {
        if (ev.eventDate() != null && !ev.eventDate().isBlank()) {
            return formatDateLabel(ev.eventDate(), ev.eventTime(), es, locale);
        }
        if (ev.occurredAt() != null) {
            LocalDate date = LocalDate.ofInstant(ev.occurredAt(), zone);
            return formatDateLabel(date.toString(), ev.eventTime(), es, locale);
        }
        return "";
    }

    private String formatDateLabel(String isoDate, String time, boolean es, Locale locale) {
        try {
            LocalDate parsed = LocalDate.parse(isoDate.trim());
            String base = parsed.format(DateTimeFormatter.ofPattern(es ? "d 'de' MMMM 'de' yyyy" : "MMMM d, yyyy", locale));
            return (time != null && !time.isBlank()) ? base + " " + time.trim() : base;
        } catch (Exception ex) {
            return (time != null && !time.isBlank()) ? isoDate + " " + time.trim() : isoDate;
        }
    }

    private LocalDate parseDateOrInstant(String rawDate, Instant occurredAt, ZoneId zone) {
        if (rawDate != null && !rawDate.isBlank()) {
            try {
                return LocalDate.parse(rawDate.trim());
            } catch (Exception ignored) {
            }
        }
        return occurredAt != null ? LocalDate.ofInstant(occurredAt, zone) : null;
    }

    private String eventTitle(TimelineEventType type, String lang) {
        boolean es = "es".equals(lang);
        return switch (type) {
            case APPLICATION_SUBMITTED -> es ? "Solicitud enviada" : "Application Submitted";
            case INTERVIEW_SCHEDULED -> es ? "Entrevista programada" : "Interview Scheduled";
            case INTERVIEW_COMPLETED -> es ? "Entrevista completada" : "Interview Completed";
            case OFFER_RECEIVED -> es ? "Oferta recibida" : "Offer Received";
            case OFFER_ACCEPTED -> es ? "Oferta aceptada" : "Offer Accepted";
            case APPLICATION_REJECTED -> es ? "Solicitud rechazada" : "Application Rejected";
        };
    }

    private String localizedStatus(String status, boolean es) {
        if (status == null) {
            return es ? "Postulado" : "Applied";
        }
        if (!es) {
            return switch (status) {
                case "INTERVIEWING" -> "Interviewing";
                case "OFFER" -> "Offer";
                case "REJECTED" -> "Rejected";
                default -> "Applied";
            };
        }
        return switch (status) {
            case "INTERVIEWING" -> "En entrevista";
            case "OFFER" -> "Oferta";
            case "REJECTED" -> "Rechazada";
            default -> "Postulado";
        };
    }

    private String eventMarker(TimelineEventType type) {
        return switch (type) {
            case APPLICATION_SUBMITTED -> "\u00DC";  // ➜ heavy right arrow
            case INTERVIEW_SCHEDULED -> "\u006C";    // ◆ medium black diamond (ZapfDingbats a69, byte 108)
            case INTERVIEW_COMPLETED -> "\u00FC";    // ✔ heavy check mark
            case OFFER_RECEIVED -> "\u0048";         // ★ black star
            case OFFER_ACCEPTED -> "\u00FC";         // ✔ heavy check mark
            case APPLICATION_REJECTED -> "\u00FB";   // ✗ heavy ballot X
        };
    }

    private String resolveLanguage(String requested, String userPreferred) {
        String candidate = trimToNull(requested) != null ? requested : userPreferred;
        if (candidate != null && candidate.trim().toLowerCase(Locale.ROOT).startsWith("es")) {
            return "es";
        }
        return "en";
    }

    private ZoneId resolveZone(String rawZone) {
        if (rawZone == null || rawZone.isBlank()) {
            return ZoneOffset.UTC;
        }
        try {
            return ZoneId.of(rawZone.trim());
        } catch (Exception ex) {
            return ZoneOffset.UTC;
        }
    }

    private boolean containsIgnoreCase(String value, String needle) {
        return value != null && value.toLowerCase(Locale.ROOT).contains(needle);
    }

    private String safeText(String val, String fallback) {
        return (val != null && !val.isBlank()) ? val.trim() : fallback;
    }

    private String trimToNull(String val) {
        if (val == null) return null;
        String trimmed = val.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    private String truncate(String val, int maxLen) {
        return val.length() > maxLen ? val.substring(0, maxLen) : val;
    }
}
