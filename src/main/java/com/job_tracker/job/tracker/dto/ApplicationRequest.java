package com.job_tracker.job.tracker.dto;

import com.job_tracker.job.tracker.JobStatus;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record ApplicationRequest(
        @NotBlank(message = "Company is required")
        @Size(max = 150, message = "Company must be at most 150 characters")
        String company,

        @NotBlank(message = "Job title is required")
        @Size(max = 150, message = "Job title must be at most 150 characters")
        String jobTitle,

        @Size(max = 50000, message = "Description is too long")
        String description,

        @Size(max = 512, message = "Resume path must be at most 512 characters")
        String resume,

        @Size(max = 512, message = "Cover letter path must be at most 512 characters")
        String coverLetter,

        @Size(max = 1024, message = "Application link must be at most 1024 characters")
        @Pattern(regexp = "^$|^https?://.*$", message = "Application link must be an http:// or https:// URL")
        String appLink,

        @Size(max = 32)
        @Pattern(regexp = "^$|^\\d{4}-\\d{2}-\\d{2}$", message = "Interview date must be in YYYY-MM-DD format")
        String interviewDate,

        @Size(max = 16)
        @Pattern(regexp = "^$|^([01]\\d|2[0-3]):[0-5]\\d$", message = "Interview time must be in HH:mm format")
        String interviewTime,

        @Size(max = 20000, message = "Notes are too long")
        String notes,

        JobStatus status,

        Boolean createKanbanCard
) {}
