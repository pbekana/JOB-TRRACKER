package com.job_tracker.job.tracker;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class KanbanStatusUnitTests {

    @Test
    void mapsKanbanStatusesToJobStatusConsistently() {
        assertThat(KanbanStatus.APPLIED.toJobStatus()).isEqualTo(JobStatus.APPLIED);
        assertThat(KanbanStatus.PHONE_SCREEN.toJobStatus()).isEqualTo(JobStatus.INTERVIEWING);
        assertThat(KanbanStatus.INTERVIEWING.toJobStatus()).isEqualTo(JobStatus.INTERVIEWING);
        assertThat(KanbanStatus.OFFER.toJobStatus()).isEqualTo(JobStatus.OFFER);
        assertThat(KanbanStatus.HIRED.toJobStatus()).isEqualTo(JobStatus.OFFER);
        assertThat(KanbanStatus.REJECTED.toJobStatus()).isEqualTo(JobStatus.REJECTED);
    }

    @Test
    void mapsJobStatusToKanbanStatusAndRejectsInvalidValues() {
        assertThat(KanbanStatus.fromJobStatus(JobStatus.INTERVIEWING)).isEqualTo(KanbanStatus.INTERVIEWING);
        assertThat(KanbanStatus.fromString("phone_screen")).isEqualTo(KanbanStatus.PHONE_SCREEN);
        assertThatThrownBy(() -> KanbanStatus.fromString("INVALID_STAGE"))
                .hasMessageContaining("Invalid Kanban status");
    }
}
