package com.job_tracker.job.tracker.service;

import com.job_tracker.job.tracker.*;
import com.job_tracker.job.tracker.dto.JobCardRequest;
import com.job_tracker.job.tracker.dto.JobCardResponse;
import com.job_tracker.job.tracker.dto.JobStatusUpdateRequest;
import com.job_tracker.job.tracker.exception.BadRequestException;
import com.job_tracker.job.tracker.exception.ConflictException;
import com.job_tracker.job.tracker.exception.ForbiddenAccessException;
import com.job_tracker.job.tracker.exception.ResourceNotFoundException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDate;
import java.util.List;

@Service
public class KanbanService {

    private final CompRepository compRepository;
    private final AppRepository appRepository;
    private final CurrentUserService currentUserService;

    public KanbanService(
            CompRepository compRepository,
            AppRepository appRepository,
            CurrentUserService currentUserService
    ) {
        this.compRepository = compRepository;
        this.appRepository = appRepository;
        this.currentUserService = currentUserService;
    }

    @Transactional(readOnly = true)
    public List<JobCardResponse> listCards(String statusFilter) {
        LoginUser owner = currentUserService.requireCurrentUser();
        List<CompUser> cards;
        if (statusFilter != null && !statusFilter.isBlank()) {
            KanbanStatus status = KanbanStatus.fromString(statusFilter);
            cards = compRepository.findByOwnerIdAndStatusOrderByIdAsc(owner.getId(), status.name());
        } else {
            cards = compRepository.findByOwnerIdOrderByIdAsc(owner.getId());
        }
        return cards.stream().map(JobCardResponse::from).toList();
    }

    @Transactional
    public JobCardResponse createCard(JobCardRequest request) {
        LoginUser owner = currentUserService.requireCurrentUser();

        AppUser linkedApp = null;
        if (request.applicationId() != null) {
            linkedApp = appRepository.findById(request.applicationId())
                    .orElseThrow(() -> new ResourceNotFoundException(
                            "Application not found with id: " + request.applicationId()
                    ));
            if (linkedApp.getOwner() == null || !linkedApp.getOwner().getId().equals(owner.getId())) {
                throw new ForbiddenAccessException("You do not have permission to link this application.");
            }
            if (linkedApp.getKanbanCard() != null || compRepository.findByApplicationId(linkedApp.getId()).isPresent()) {
                throw new ConflictException("This application already has a linked Kanban card.");
            }
        }

        String title = request.title() != null ? request.title().trim() : "";
        if (title.isEmpty()) {
            if (linkedApp != null) {
                title = (linkedApp.getJobTitle() + " - " + linkedApp.getCompany()).trim();
                if (title.length() > 200) {
                    title = title.substring(0, 200);
                }
            } else {
                throw new BadRequestException("Title is required when applicationId is not provided.");
            }
        }

        KanbanStatus status;
        if (request.status() != null && !request.status().isBlank()) {
            status = KanbanStatus.fromString(request.status());
            if (linkedApp != null) {
                linkedApp.setStatus(status.toJobStatus());
            }
        } else if (linkedApp != null) {
            status = KanbanStatus.fromJobStatus(linkedApp.getStatus());
        } else {
            status = KanbanStatus.APPLIED;
        }

        CompUser card = new CompUser();
        card.setOwner(owner);
        card.setApplication(linkedApp);
        card.setTitle(title);
        card.setDate(request.date() != null && !request.date().isBlank() ? request.date().trim() : LocalDate.now().toString());
        card.setNotes(request.notes() != null ? request.notes().trim() : (linkedApp != null ? linkedApp.getNotes() : ""));
        card.setImageUrl(request.imageUrl() != null && !request.imageUrl().isBlank()
                ? request.imageUrl().trim()
                : "/images/default-company.png");
        card.setStatus(status.name());

        if (linkedApp != null) {
            linkedApp.setKanbanCard(card);
        }

        return JobCardResponse.from(compRepository.save(card));
    }

    @Transactional
    public JobCardResponse updateCardStatus(Long id, JobStatusUpdateRequest request) {
        CompUser card = requireOwnedCard(id);
        KanbanStatus newStatus = KanbanStatus.fromString(request.status());
        card.setStatus(newStatus.name());

        if (card.getApplication() != null) {
            card.getApplication().setStatus(newStatus.toJobStatus());
        }

        return JobCardResponse.from(compRepository.save(card));
    }

    @Transactional
    public void deleteCard(Long id) {
        CompUser card = requireOwnedCard(id);
        if (card.getApplication() != null) {
            AppUser app = card.getApplication();
            app.setKanbanCard(null);
            card.setApplication(null);
        }
        compRepository.delete(card);
    }

    private CompUser requireOwnedCard(Long id) {
        LoginUser owner = currentUserService.requireCurrentUser();
        CompUser card = compRepository.findById(id)
                .orElseThrow(() -> new ResourceNotFoundException("Kanban card not found with id: " + id));
        if (card.getOwner() == null || !card.getOwner().getId().equals(owner.getId())) {
            throw new ForbiddenAccessException("You do not have permission to access this Kanban card.");
        }
        return card;
    }
}
