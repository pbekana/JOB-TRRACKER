package com.job_tracker.job.tracker.dto;

import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record UserPreferencesRequest(
        @Pattern(regexp = "^(en|es)$", message = "Language must be 'en' or 'es'")
        String preferredLanguage,

        @Size(max = 64, message = "Timezone must be at most 64 characters")
        String timezone
) {}
