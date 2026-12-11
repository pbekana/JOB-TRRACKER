package com.job_tracker.job.tracker.dto;

import jakarta.validation.constraints.NotBlank;

public record JobStatusUpdateRequest(
        @NotBlank(message = "Status is required")
        String status
) {}
