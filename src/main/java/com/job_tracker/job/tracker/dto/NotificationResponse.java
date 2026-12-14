package com.job_tracker.job.tracker.dto;

import com.job_tracker.job.tracker.Notification;
import com.job_tracker.job.tracker.NotificationType;

import java.time.Instant;

public record NotificationResponse(
        Long id,
        NotificationType type,
        Long applicationId,
        Long kanbanCardId,
        String title,
        String company,
        String message,
        String scheduledDate,
        String scheduledTime,
        String linkUrl,
        boolean read,
        Instant createdAt,
        Instant readAt
) {
    public static NotificationResponse from(Notification n) {
        return new NotificationResponse(
                n.getId(),
                n.getType(),
                n.getApplication() != null ? n.getApplication().getId() : null,
                n.getKanbanCard() != null ? n.getKanbanCard().getId() : null,
                n.getTitle(),
                n.getCompany(),
                n.getMessage(),
                n.getScheduledDate(),
                n.getScheduledTime(),
                n.getLinkUrl(),
                n.isRead(),
                n.getCreatedAt(),
                n.getReadAt()
        );
    }
}
