package com.job_tracker.job.tracker.dto;

import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record JobCardRequest(
        @Size(max = 200, message = "Title must be at most 200 characters")
        String title,

        @Size(max = 32)
        String date,

        @Size(max = 20000, message = "Notes are too long")
        String notes,

        @Size(max = 512)
        @Pattern(regexp = "^$|^/[^/].*$|^https?://.*$", message = "imageUrl must be a safe relative /path or http(s) URL")
        String imageUrl,

        @Size(max = 32)
        String status,

        Long applicationId
) {}
