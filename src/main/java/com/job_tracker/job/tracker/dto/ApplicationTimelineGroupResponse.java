package com.job_tracker.job.tracker.dto;

import java.time.Instant;
import java.util.List;

public record ApplicationTimelineGroupResponse(
        Long applicationId,
        String company,
        String jobTitle,
        String status,
        String interviewDate,
        String interviewTime,
        Instant createdAt,
        List<TimelineEventResponse> events
) {}
