package com.job_tracker.job.tracker;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.job_tracker.job.tracker.dto.NotificationListResponse;
import com.job_tracker.job.tracker.dto.NotificationResponse;
import com.job_tracker.job.tracker.exception.ForbiddenAccessException;
import com.job_tracker.job.tracker.exception.ResourceNotFoundException;
import com.job_tracker.job.tracker.service.CurrentUserService;
import jakarta.annotation.PreDestroy;
import org.springframework.context.SmartLifecycle;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicBoolean;

@Service
public class NotificationService implements SmartLifecycle {

    static final long DEFAULT_EMITTER_TIMEOUT_MS = 300_000L;
    static final int MAX_EMITTERS_PER_USER = 10;

    private static final List<NotificationType> REMINDER_TYPES = List.of(
            NotificationType.INTERVIEW_REMINDER_24H,
            NotificationType.INTERVIEW_REMINDER_1H,
            NotificationType.INTERVIEW_REMINDER_NOW
    );

    private final Map<Long, CopyOnWriteArrayList<SseEmitter>> userEmitters = new ConcurrentHashMap<>();
    private final AtomicBoolean running = new AtomicBoolean(false);
    private final AtomicBoolean shuttingDown = new AtomicBoolean(false);

    private final NotificationRepository notificationRepository;
    private final CurrentUserService currentUserService;
    private final ObjectMapper objectMapper;

    public NotificationService(
            NotificationRepository notificationRepository,
            CurrentUserService currentUserService,
            ObjectMapper objectMapper
    ) {
        this.notificationRepository = notificationRepository;
        this.currentUserService = currentUserService;
        this.objectMapper = objectMapper;
    }

    public SseEmitter addEmitter(Long userId) {
        SseEmitter emitter = new SseEmitter(DEFAULT_EMITTER_TIMEOUT_MS);
        if (shuttingDown.get()) {
            safeComplete(emitter);
            return emitter;
        }
        CopyOnWriteArrayList<SseEmitter> list = userEmitters.computeIfAbsent(userId, k -> new CopyOnWriteArrayList<>());
        list.add(emitter);

        while (list.size() > MAX_EMITTERS_PER_USER) {
            SseEmitter oldest = list.remove(0);
            safeComplete(oldest);
        }

        emitter.onCompletion(() -> removeEmitter(userId, emitter));
        emitter.onTimeout(() -> removeEmitter(userId, emitter));
        emitter.onError(e -> removeEmitter(userId, emitter));

        try {
            emitter.send(SseEmitter.event().comment("connected"));
        } catch (Exception ex) {
            removeEmitter(userId, emitter);
            safeComplete(emitter);
        }
        return emitter;
    }

    public void broadcastToUser(Long userId, String jobTitle, String company) {
        sendSseEvent(userId, "new-job", jobTitle + " at " + company);
    }

    public void broadcastNotificationEvent(Long userId, NotificationResponse notification) {
        try {
            String json = objectMapper.writeValueAsString(notification);
            sendSseEvent(userId, "notification", json);
        } catch (Exception ignored) {
        }
    }

    @Transactional
    public NotificationResponse recordNewJobNotification(LoginUser owner, AppUser app, CompUser card) {
        if (owner == null || owner.getId() == null) {
            return null;
        }
        String dedupKey;
        String title;
        String company;
        String linkUrl;

        if (app != null && app.getId() != null) {
            dedupKey = "NEW_JOB:APP:" + app.getId();
            title = safeNonBlank(app.getJobTitle(), "New Job");
            company = safeNonBlank(app.getCompany(), "Company");
            linkUrl = "/Applications?highlight=" + app.getId();
        } else if (card != null && card.getId() != null) {
            dedupKey = "NEW_JOB:CARD:" + card.getId();
            title = safeNonBlank(card.getTitle(), "New Job Card");
            company = "Kanban";
            linkUrl = "/Companies?highlight=" + card.getId();
        } else {
            return null;
        }

        if (notificationRepository.existsByOwnerIdAndDedupKey(owner.getId(), dedupKey)) {
            return null;
        }

        ZoneId zone = resolveZone(owner.getTimezone());
        String addedDate = LocalDate.now(zone).toString();

        Notification entity = new Notification();
        entity.setOwner(owner);
        entity.setApplication(app);
        entity.setKanbanCard(card);
        entity.setType(NotificationType.NEW_JOB);
        entity.setDedupKey(dedupKey);
        entity.setTitle(truncate(title, 200));
        entity.setCompany(truncate(company, 150));
        entity.setScheduledDate(addedDate);
        entity.setMessage("New job added: " + title + " at " + company);
        entity.setLinkUrl(linkUrl);

        try {
            Notification saved = notificationRepository.save(entity);
            NotificationResponse dto = NotificationResponse.from(saved);
            emitAfterCommit(owner.getId(), dto, true);
            return dto;
        } catch (DataIntegrityViolationException ex) {
            return null;
        }
    }

    @Transactional
    public boolean createInterviewReminderIfAbsent(
            AppUser app,
            NotificationType reminderType,
            String dedupKey,
            String scheduledDate,
            String scheduledTime,
            String message
    ) {
        if (app == null || app.getOwner() == null || app.getOwner().getId() == null) {
            return false;
        }
        Long ownerId = app.getOwner().getId();
        if (notificationRepository.existsByOwnerIdAndDedupKey(ownerId, dedupKey)) {
            return false;
        }

        Notification entity = new Notification();
        entity.setOwner(app.getOwner());
        entity.setApplication(app);
        entity.setType(reminderType);
        entity.setDedupKey(dedupKey);
        entity.setTitle(truncate(safeNonBlank(app.getJobTitle(), "Interview"), 200));
        entity.setCompany(truncate(safeNonBlank(app.getCompany(), "Company"), 150));
        entity.setScheduledDate(scheduledDate);
        entity.setScheduledTime(scheduledTime);
        entity.setMessage(message);
        entity.setLinkUrl("/Applications?highlight=" + app.getId());

        try {
            Notification saved = notificationRepository.save(entity);
            NotificationResponse dto = NotificationResponse.from(saved);
            emitAfterCommit(ownerId, dto, false);
            return true;
        } catch (DataIntegrityViolationException ex) {
            return false;
        }
    }

    @Transactional
    public void clearUnreadInterviewReminders(Long applicationId) {
        if (applicationId == null) {
            return;
        }
        notificationRepository.deleteUnreadRemindersByApplicationId(applicationId, REMINDER_TYPES);
    }

    @Transactional(readOnly = true)
    public NotificationListResponse listForCurrentUser(boolean unreadOnly) {
        Long userId = currentUserService.requireCurrentUserId();
        List<Notification> items = unreadOnly
                ? notificationRepository.findByOwnerIdAndReadFalseOrderByCreatedAtDescIdDesc(userId)
                : notificationRepository.findTop50ByOwnerIdOrderByCreatedAtDescIdDesc(userId);
        long unreadCount = notificationRepository.countByOwnerIdAndReadFalse(userId);
        return new NotificationListResponse(
                unreadCount,
                items.stream().map(NotificationResponse::from).toList()
        );
    }

    @Transactional
    public NotificationResponse markRead(Long notificationId) {
        Long userId = currentUserService.requireCurrentUserId();
        Notification notification = notificationRepository.findById(notificationId)
                .orElseThrow(() -> new ResourceNotFoundException("Notification not found with id: " + notificationId));
        if (notification.getOwner() == null || !notification.getOwner().getId().equals(userId)) {
            throw new ForbiddenAccessException("You do not have permission to modify this notification.");
        }
        if (!notification.isRead()) {
            notification.setRead(true);
            notification.setReadAt(Instant.now());
            notification = notificationRepository.save(notification);
        }
        return NotificationResponse.from(notification);
    }

    @Transactional
    public int markAllRead() {
        Long userId = currentUserService.requireCurrentUserId();
        List<Notification> unread = notificationRepository.findByOwnerIdAndReadFalseOrderByCreatedAtDescIdDesc(userId);
        if (unread.isEmpty()) {
            return 0;
        }
        Instant now = Instant.now();
        for (Notification n : unread) {
            n.setRead(true);
            n.setReadAt(now);
        }
        notificationRepository.saveAll(unread);
        return unread.size();
    }

    private void emitAfterCommit(Long userId, NotificationResponse dto, boolean alsoSendNewJobEvent) {
        Runnable task = () -> {
            if (alsoSendNewJobEvent) {
                broadcastToUser(userId, dto.title(), dto.company());
            }
            broadcastNotificationEvent(userId, dto);
        };
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    task.run();
                }
            });
        } else {
            task.run();
        }
    }

    private void sendSseEvent(Long userId, String eventName, Object data) {
        CopyOnWriteArrayList<SseEmitter> list = userEmitters.get(userId);
        if (list == null || list.isEmpty()) {
            return;
        }
        List<SseEmitter> deadEmitters = new ArrayList<>();
        for (SseEmitter emitter : list) {
            try {
                emitter.send(SseEmitter.event()
                        .name(eventName)
                        .data(data));
            } catch (Exception ex) {
                deadEmitters.add(emitter);
            }
        }
        for (SseEmitter dead : deadEmitters) {
            removeEmitter(userId, dead);
            safeComplete(dead);
        }
    }

    @Override
    public void start() {
        shuttingDown.set(false);
        running.set(true);
    }

    @Override
    public void stop() {
        shuttingDown.set(true);
        running.set(false);
        closeAllEmitters();
    }

    @Override
    public void stop(Runnable callback) {
        stop();
        callback.run();
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public int getPhase() {
        // Stop before WebServerGracefulShutdownLifecycle (Integer.MAX_VALUE - 1024) so active SSE streams complete immediately.
        return Integer.MAX_VALUE;
    }

    @PreDestroy
    public void closeAllEmitters() {
        List<SseEmitter> all = new ArrayList<>();
        userEmitters.values().forEach(all::addAll);
        userEmitters.clear();
        all.forEach(this::safeComplete);
    }

    private void removeEmitter(Long userId, SseEmitter emitter) {
        userEmitters.computeIfPresent(userId, (id, list) -> {
            list.remove(emitter);
            return list.isEmpty() ? null : list;
        });
    }

    private void safeComplete(SseEmitter emitter) {
        try {
            emitter.complete();
        } catch (Exception ignored) {
        }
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

    private String safeNonBlank(String value, String fallback) {
        return (value != null && !value.isBlank()) ? value.trim() : fallback;
    }

    private String truncate(String val, int maxLen) {
        return val.length() > maxLen ? val.substring(0, maxLen) : val;
    }
}
