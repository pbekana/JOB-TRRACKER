package com.job_tracker.job.tracker.dto;

import com.job_tracker.job.tracker.AppUser;
import com.job_tracker.job.tracker.CompUser;
import com.job_tracker.job.tracker.JobStatus;

import java.time.Instant;

public record ApplicationResponse(
        Long id,
        String company,
        String jobTitle,
        String description,
        String resume,
        String coverLetter,
        String appLink,
        String interviewDate,
        String interviewTime,
        String notes,
        JobStatus status,
        Long kanbanCardId,
        String kanbanStatus,
        Instant createdAt,
        Instant updatedAt
) {
    public static ApplicationResponse from(AppUser app) {
        CompUser card = app.getKanbanCard();
        return new ApplicationResponse(
                app.getId(),
                app.getCompany(),
                app.getJobTitle(),
                app.getDescription(),
                app.getResume(),
                app.getCoverLetter(),
                app.getAppLink(),
                app.getInterviewDate(),
                app.getInterviewTime(),
                app.getNotes(),
                app.getStatus(),
                card != null ? card.getId() : null,
                card != null ? card.getStatus() : null,
                app.getCreatedAt(),
                app.getUpdatedAt()
        );
    }
}
