package com.job_tracker.job.tracker.service;

import com.job_tracker.job.tracker.*;
import com.job_tracker.job.tracker.dto.JobCardUpdateRequest;
import com.job_tracker.job.tracker.exception.ForbiddenAccessException;
import com.job_tracker.job.tracker.exception.ResourceNotFoundException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class KanbanServiceTest {

    @Mock
    private CompRepository compRepository;

    @Mock
    private AppRepository appRepository;

    @Mock
    private CurrentUserService currentUserService;

    @Mock
    private TimelineService timelineService;

    @Mock
    private NotificationService notificationService;

    @InjectMocks
    private KanbanService kanbanService;

    private LoginUser owner;

    @BeforeEach
    void setUp() {
        owner = new LoginUser();
        owner.setId(1L);
        owner.setEmail("user@example.com");
        when(currentUserService.requireCurrentUser()).thenReturn(owner);
    }

    // -----------------------------------------------------------------------
    // Helper: build a CompUser card owned by `owner`
    // -----------------------------------------------------------------------
    private CompUser buildCard(Long cardId, AppUser linkedApp) {
        CompUser card = new CompUser();
        card.setId(cardId);
        card.setOwner(owner);
        card.setTitle("Software Engineer");
        card.setStatus(KanbanStatus.APPLIED.name());
        card.setNotes("old notes");
        card.setApplication(linkedApp);
        return card;
    }

    private AppUser buildLinkedApp() {
        AppUser app = new AppUser();
        app.setId(10L);
        app.setOwner(owner);
        app.setStatus(JobStatus.APPLIED);
        app.setNotes("old app notes");
        return app;
    }

    // -----------------------------------------------------------------------
    // 1. Editing notes updates comp_user.notes
    // -----------------------------------------------------------------------
    @Test
    void updateCard_setsNotesOnCompUser() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "new kanban notes", "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, false);

        assertThat(card.getNotes()).isEqualTo("new kanban notes");
    }

    // -----------------------------------------------------------------------
    // 2. Editing notes also updates app_user.notes (the new sync)
    // -----------------------------------------------------------------------
    @Test
    void updateCard_propagatesNotesToLinkedAppUser() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "synced notes", "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, false);

        assertThat(linkedApp.getNotes()).isEqualTo("synced notes");
    }

    // -----------------------------------------------------------------------
    // 3. Status sync still works (existing behaviour preserved)
    // -----------------------------------------------------------------------
    @Test
    void updateCard_propagatesStatusToLinkedAppUser() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "some notes", "/images/default-company.png", "INTERVIEWING"
        );
        kanbanService.updateCard(5L, req, false);

        assertThat(card.getStatus()).isEqualTo("INTERVIEWING");
        assertThat(linkedApp.getStatus()).isEqualTo(JobStatus.INTERVIEWING);
    }

    // -----------------------------------------------------------------------
    // 4. Null notes → both entities store ""
    // -----------------------------------------------------------------------
    @Test
    void updateCard_nullNotesSetsEmptyStringOnBothEntities() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", null, "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, false);

        assertThat(card.getNotes()).isEqualTo("");
        assertThat(linkedApp.getNotes()).isEqualTo("");
    }

    // -----------------------------------------------------------------------
    // 5. Empty string notes → both entities store ""
    // -----------------------------------------------------------------------
    @Test
    void updateCard_emptyNotesSetsEmptyStringOnBothEntities() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "   ", "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, false);

        assertThat(card.getNotes()).isEqualTo("");
        assertThat(linkedApp.getNotes()).isEqualTo("");
    }

    // -----------------------------------------------------------------------
    // 6. No linked AppUser → no NPE
    // -----------------------------------------------------------------------
    @Test
    void updateCard_withNoLinkedAppUser_doesNotThrow() {
        CompUser card = buildCard(5L, null);  // no linked app
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "standalone notes", "/images/default-company.png", "APPLIED"
        );
        // Must not throw
        kanbanService.updateCard(5L, req, false);

        assertThat(card.getNotes()).isEqualTo("standalone notes");
    }

    // -----------------------------------------------------------------------
    // 7. compRepository.save is called with updated notes;
    //    app_user changes are reflected on the in-memory object
    //    (JPA dirty-checking persists it; we verify the object state)
    // -----------------------------------------------------------------------
    @Test
    void updateCard_saveIsCalledWithUpdatedNotesAndAppUserIsDirty() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));

        ArgumentCaptor<CompUser> savedCardCaptor = ArgumentCaptor.forClass(CompUser.class);
        when(compRepository.save(savedCardCaptor.capture())).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "persisted notes", "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, false);

        // compRepository.save was called exactly once with the updated card
        verify(compRepository, times(1)).save(any(CompUser.class));
        assertThat(savedCardCaptor.getValue().getNotes()).isEqualTo("persisted notes");

        // linkedApp is the same managed entity; its notes were set (JPA flushes with the transaction)
        assertThat(linkedApp.getNotes()).isEqualTo("persisted notes");
    }

    // -----------------------------------------------------------------------
    // 8. Card not found → ResourceNotFoundException
    // -----------------------------------------------------------------------
    @Test
    void updateCard_notFound_throwsResourceNotFoundException() {
        when(compRepository.findById(99L)).thenReturn(Optional.empty());

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Title", "2025-01-01", "notes", "/images/default-company.png", "APPLIED"
        );
        assertThatThrownBy(() -> kanbanService.updateCard(99L, req, false))
                .isInstanceOf(ResourceNotFoundException.class);
    }

    // -----------------------------------------------------------------------
    // 9. Card owned by another user → ForbiddenAccessException
    // -----------------------------------------------------------------------
    @Test
    void updateCard_wrongOwner_throwsForbiddenAccessException() {
        LoginUser other = new LoginUser();
        other.setId(999L);
        CompUser card = buildCard(5L, null);
        card.setOwner(other);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Title", "2025-01-01", "notes", "/images/default-company.png", "APPLIED"
        );
        assertThatThrownBy(() -> kanbanService.updateCard(5L, req, false))
                .isInstanceOf(ForbiddenAccessException.class);
    }

    // -----------------------------------------------------------------------
    // 10. PATCH with notes omitted → both entities UNCHANGED (bug fix)
    // -----------------------------------------------------------------------
    @Test
    void patchUpdate_notesOmitted_preservesExistingNotesOnBothEntities() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", null, "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, true);

        assertThat(card.getNotes()).isEqualTo("old notes");
        assertThat(linkedApp.getNotes()).isEqualTo("old app notes");
    }

    // -----------------------------------------------------------------------
    // 11. PATCH with notes = "" → both entities get ""
    // -----------------------------------------------------------------------
    @Test
    void patchUpdate_emptyNotes_clearsBothEntities() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "", "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, true);

        assertThat(card.getNotes()).isEqualTo("");
        assertThat(linkedApp.getNotes()).isEqualTo("");
    }

    // -----------------------------------------------------------------------
    // 12. PATCH with notes = "Updated notes" → both entities get "Updated notes"
    // -----------------------------------------------------------------------
    @Test
    void patchUpdate_notesProvided_updatesBothEntities() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "Updated notes", "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, true);

        assertThat(card.getNotes()).isEqualTo("Updated notes");
        assertThat(linkedApp.getNotes()).isEqualTo("Updated notes");
    }

    // -----------------------------------------------------------------------
    // 13. PUT with notes = null → both entities get "" (verify existing PUT behaviour)
    // -----------------------------------------------------------------------
    @Test
    void putUpdate_nullNotes_setsEmptyStringOnBothEntities() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", null, "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, false);

        assertThat(card.getNotes()).isEqualTo("");
        assertThat(linkedApp.getNotes()).isEqualTo("");
    }

    // -----------------------------------------------------------------------
    // 14. PUT with notes = "Updated notes" → both entities get "Updated notes"
    // -----------------------------------------------------------------------
    @Test
    void putUpdate_notesProvided_updatesBothEntities() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "Updated notes", "/images/default-company.png", "APPLIED"
        );
        kanbanService.updateCard(5L, req, false);

        assertThat(card.getNotes()).isEqualTo("Updated notes");
        assertThat(linkedApp.getNotes()).isEqualTo("Updated notes");
    }

    // -----------------------------------------------------------------------
    // 15. PATCH with notes omitted AND no linked AppUser → no NPE
    // -----------------------------------------------------------------------
    @Test
    void patchUpdate_notesOmitted_noLinkedApp_doesNotThrow() {
        CompUser card = buildCard(5L, null);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", null, "/images/default-company.png", "APPLIED"
        );
        // Must not throw
        kanbanService.updateCard(5L, req, true);
    }

    // -----------------------------------------------------------------------
    // 16. PATCH status changes, notes omitted → status updated, notes unchanged
    // -----------------------------------------------------------------------
    @Test
    void patchUpdate_statusChanges_notesUntouched() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", null, "/images/default-company.png", "INTERVIEWING"
        );
        kanbanService.updateCard(5L, req, true);

        assertThat(card.getStatus()).isEqualTo("INTERVIEWING");
        assertThat(linkedApp.getStatus()).isEqualTo(JobStatus.INTERVIEWING);
        assertThat(card.getNotes()).isEqualTo("old notes");
        assertThat(linkedApp.getNotes()).isEqualTo("old app notes");
    }

    // -----------------------------------------------------------------------
    // 17. PUT status changes still works
    // -----------------------------------------------------------------------
    @Test
    void putUpdate_statusChanges_works() {
        AppUser linkedApp = buildLinkedApp();
        CompUser card = buildCard(5L, linkedApp);
        when(compRepository.findById(5L)).thenReturn(Optional.of(card));
        when(compRepository.save(any(CompUser.class))).thenAnswer(inv -> inv.getArgument(0));

        JobCardUpdateRequest req = new JobCardUpdateRequest(
                "Software Engineer", "2025-01-01", "some notes", "/images/default-company.png", "INTERVIEWING"
        );
        kanbanService.updateCard(5L, req, false);

        assertThat(card.getStatus()).isEqualTo("INTERVIEWING");
        assertThat(linkedApp.getStatus()).isEqualTo(JobStatus.INTERVIEWING);
    }
}

// TRANSACTION ROLLBACK GAP
// The Mockito unit tests above prove that KanbanService.updateCard mutates both
// CompUser and AppUser correctly, but they do NOT prove that both mutations are
// committed or rolled back atomically by the database.
//
// To verify @Transactional rollback behaviour an integration test is needed:
//   - Add H2 (or Testcontainers MySQL) to the test scope in pom.xml.
//   - Annotate the test class with @SpringBootTest and @Transactional.
//   - Use @Rollback(true) to verify that a mid-method exception leaves both
//     comp_user and app_user tables unchanged.
//   - Use @Rollback(false) to verify that a successful call commits both rows.
// H2 is NOT currently a dependency in pom.xml (only mysql-connector-j is present),
// so this integration test cannot be added without a schema change.
