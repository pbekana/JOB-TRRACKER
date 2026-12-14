package com.job_tracker.job.tracker.dto;

import com.job_tracker.job.tracker.TimelineEventType;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record TimelineMilestoneRequest(
        @NotNull(message = "Event type is required")
        TimelineEventType eventType,

        @Size(max = 500)
        String description,

        @Size(max = 32)
        @Pattern(regexp = "^$|^\\d{4}-\\d{2}-\\d{2}$", message = "Event date must be in YYYY-MM-DD format")
        String eventDate,

        @Size(max = 16)
        @Pattern(regexp = "^$|^([01]\\d|2[0-3]):[0-5]\\d$", message = "Event time must be in HH:mm format")
        String eventTime
) {}
