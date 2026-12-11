package com.job_tracker.job.tracker.dto;

import com.job_tracker.job.tracker.AppUser;
import com.job_tracker.job.tracker.CompUser;

import java.time.Instant;

public record JobCardResponse(
        Long id,
        String title,
        String date,
        String notes,
        String imageUrl,
        String status,
        Long applicationId,
        String company,
        String jobTitle,
        Instant createdAt,
        Instant updatedAt
) {
    public static JobCardResponse from(CompUser card) {
        AppUser app = card.getApplication();
        return new JobCardResponse(
                card.getId(),
                card.getTitle(),
                card.getDate(),
                card.getNotes(),
                card.getImageUrl(),
                card.getStatus(),
                app != null ? app.getId() : null,
                app != null ? app.getCompany() : null,
                app != null ? app.getJobTitle() : null,
                card.getCreatedAt(),
                card.getUpdatedAt()
        );
    }
}
