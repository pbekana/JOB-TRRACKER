package com.job_tracker.job.tracker.dto;

import com.job_tracker.job.tracker.ApplicationActivity;
import com.job_tracker.job.tracker.TimelineEventType;

import java.time.Instant;

public record TimelineEventResponse(
        Long id,
        Long applicationId,
        String company,
        String jobTitle,
        String status,
        TimelineEventType eventType,
        String title,
        String description,
        String eventDate,
        String eventTime,
        Instant occurredAt
) {
    public static TimelineEventResponse from(ApplicationActivity activity) {
        return new TimelineEventResponse(
                activity.getId(),
                activity.getApplication().getId(),
                activity.getApplication().getCompany(),
                activity.getApplication().getJobTitle(),
                activity.getApplication().getStatus() != null ? activity.getApplication().getStatus().name() : "APPLIED",
                activity.getEventType(),
                activity.getTitle(),
                activity.getDescription(),
                activity.getEventDate(),
                activity.getEventTime(),
                activity.getOccurredAt()
        );
    }
}
