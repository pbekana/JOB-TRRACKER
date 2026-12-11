package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.exception.BadRequestException;

public enum KanbanStatus {
    APPLIED,
    PHONE_SCREEN,
    INTERVIEWING,
    OFFER,
    REJECTED,
    HIRED;

    public static KanbanStatus fromString(String raw) {
        if (raw == null || raw.isBlank()) {
            return APPLIED;
        }
        try {
            return KanbanStatus.valueOf(raw.trim().toUpperCase());
        } catch (IllegalArgumentException ex) {
            throw new BadRequestException(
                    "Invalid Kanban status '" + raw + "'. Allowed: APPLIED, PHONE_SCREEN, INTERVIEWING, OFFER, REJECTED, HIRED"
            );
        }
    }

    public static KanbanStatus fromJobStatus(JobStatus status) {
        if (status == null) {
            return APPLIED;
        }
        return switch (status) {
            case APPLIED -> APPLIED;
            case INTERVIEWING -> INTERVIEWING;
            case OFFER -> OFFER;
            case REJECTED -> REJECTED;
        };
    }

    public JobStatus toJobStatus() {
        return switch (this) {
            case APPLIED -> JobStatus.APPLIED;
            case PHONE_SCREEN, INTERVIEWING -> JobStatus.INTERVIEWING;
            case OFFER, HIRED -> JobStatus.OFFER;
            case REJECTED -> JobStatus.REJECTED;
        };
    }
}
