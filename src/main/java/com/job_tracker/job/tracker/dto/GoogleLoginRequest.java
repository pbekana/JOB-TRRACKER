package com.job_tracker.job.tracker.dto;

import jakarta.validation.constraints.NotBlank;

public record GoogleLoginRequest(
        @NotBlank(message = "Google idToken is required")
        String idToken
) {}
