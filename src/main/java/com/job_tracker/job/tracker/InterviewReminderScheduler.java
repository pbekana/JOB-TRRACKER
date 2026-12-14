package com.job_tracker.job.tracker;

import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.List;

@Component
public class InterviewReminderScheduler {

    private static final LocalTime DEFAULT_INTERVIEW_TIME = LocalTime.of(9, 0);

    private final AppRepository appRepository;
    private final NotificationService notificationService;

    public InterviewReminderScheduler(AppRepository appRepository, NotificationService notificationService) {
        this.appRepository = appRepository;
        this.notificationService = notificationService;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void scanOnStartup() {
        scanAndDispatchReminders(Instant.now());
    }

    @Scheduled(initialDelay = 15_000L, fixedDelay = 60_000L)
    public void scheduledScan() {
        scanAndDispatchReminders(Instant.now());
    }

    public int scanAndDispatchReminders(Instant referenceNow) {
        List<AppUser> scheduledApps = appRepository.findActiveScheduledInterviews();
        int createdCount = 0;

        for (AppUser app : scheduledApps) {
            String rawDate = app.getInterviewDate();
            if (rawDate == null || rawDate.isBlank()) {
                continue;
            }
            LocalDate interviewDate;
            try {
                interviewDate = LocalDate.parse(rawDate.trim());
            } catch (DateTimeParseException ex) {
                continue;
            }

            String rawTime = app.getInterviewTime() != null ? app.getInterviewTime().trim() : "";
            LocalTime interviewTime = parseTimeOrDefault(rawTime);
            String displayTime = rawTime.isEmpty() ? "09:00" : rawTime;
            ZoneId zone = parseZoneId(app.getOwner() != null ? app.getOwner().getTimezone() : "UTC");

            ZonedDateTime scheduledZdt = ZonedDateTime.of(interviewDate, interviewTime, zone);
            long minutesRemaining = Duration.between(referenceNow, scheduledZdt.toInstant()).toMinutes();

            NotificationType typeToTrigger = resolveWindowType(minutesRemaining);
            if (typeToTrigger == null) {
                continue;
            }

            String dedupKey = typeToTrigger.name() + ":APP:" + app.getId() + ":" + interviewDate + "T" + displayTime;
            String title = app.getJobTitle() != null && !app.getJobTitle().isBlank() ? app.getJobTitle().trim() : "Interview";
            String company = app.getCompany() != null && !app.getCompany().isBlank() ? app.getCompany().trim() : "Company";

            String message = switch (typeToTrigger) {
                case INTERVIEW_REMINDER_24H -> "Interview reminder (in ~24h): " + title + " at " + company + " on " + interviewDate + " " + displayTime;
                case INTERVIEW_REMINDER_1H -> "Interview reminder (in <= 1h): " + title + " at " + company + " on " + interviewDate + " " + displayTime;
                case INTERVIEW_REMINDER_NOW -> "Interview starting now: " + title + " at " + company + " (" + interviewDate + " " + displayTime + ")";
                default -> "Interview reminder: " + title + " at " + company;
            };

            if (notificationService.createInterviewReminderIfAbsent(
                    app, typeToTrigger, dedupKey, interviewDate.toString(), displayTime, message)) {
                createdCount++;
            }
        }

        return createdCount;
    }

    private NotificationType resolveWindowType(long minutesRemaining) {
        if (minutesRemaining >= -15 && minutesRemaining <= 5) {
            return NotificationType.INTERVIEW_REMINDER_NOW;
        }
        if (minutesRemaining > 5 && minutesRemaining <= 60) {
            return NotificationType.INTERVIEW_REMINDER_1H;
        }
        if (minutesRemaining > 60 && minutesRemaining <= 24 * 60) {
            return NotificationType.INTERVIEW_REMINDER_24H;
        }
        return null;
    }

    private LocalTime parseTimeOrDefault(String rawTime) {
        if (rawTime.isEmpty()) {
            return DEFAULT_INTERVIEW_TIME;
        }
        try {
            return LocalTime.parse(rawTime);
        } catch (DateTimeParseException ex) {
            return DEFAULT_INTERVIEW_TIME;
        }
    }

    private ZoneId parseZoneId(String rawZone) {
        if (rawZone == null || rawZone.isBlank()) {
            return ZoneOffset.UTC;
        }
        try {
            return ZoneId.of(rawZone.trim());
        } catch (Exception ex) {
            return ZoneOffset.UTC;
        }
    }
}
