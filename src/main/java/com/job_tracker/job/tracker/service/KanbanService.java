package com.job_tracker.job.tracker.service;

import com.job_tracker.job.tracker.*;
import com.job_tracker.job.tracker.dto.JobCardRequest;
import com.job_tracker.job.tracker.dto.JobCardResponse;
import com.job_tracker.job.tracker.dto.JobCardUpdateRequest;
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

    private static final String DEFAULT_CARD_IMAGE = "/images/default-company.png";

    private final CompRepository compRepository;
    private final AppRepository appRepository;
    private final CurrentUserService currentUserService;
    private final TimelineService timelineService;
    private final NotificationService notificationService;

    public KanbanService(
            CompRepository compRepository,
            AppRepository appRepository,
            CurrentUserService currentUserService,
            TimelineService timelineService,
            NotificationService notificationService
    ) {
        this.compRepository = compRepository;
        this.appRepository = appRepository;
        this.currentUserService = currentUserService;
        this.timelineService = timelineService;
        this.notificationService = notificationService;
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
        JobStatus prevLinkedStatus = null;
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
            prevLinkedStatus = linkedApp.getStatus();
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

        CompUser saved = compRepository.save(card);
        if (linkedApp == null) {
            notificationService.recordNewJobNotification(owner, null, saved);
        } else if (prevLinkedStatus != linkedApp.getStatus()) {
            timelineService.recordKanbanStatusChange(linkedApp, prevLinkedStatus);
            if (linkedApp.getStatus() == JobStatus.REJECTED) {
                notificationService.clearUnreadInterviewReminders(linkedApp.getId());
            }
        }
        return JobCardResponse.from(saved);
    }

    @Transactional
    public JobCardResponse updateCard(Long id, JobCardUpdateRequest request, boolean partial) {
        CompUser card = requireOwnedCard(id);

        if (!partial || request.title() != null) {
            if (request.title() == null || request.title().isBlank()) {
                throw new BadRequestException("Title cannot be blank.");
            }
            card.setTitle(request.title().trim());
        }

        if (!partial || request.date() != null) {
            card.setDate(request.date() != null && !request.date().isBlank()
                    ? request.date().trim()
                    : LocalDate.now().toString());
        }

        if (!partial || request.notes() != null) {
            card.setNotes(request.notes() != null ? request.notes().trim() : "");
        }

        if (!partial || request.imageUrl() != null) {
            card.setImageUrl(resolveCardImageUrl(request.imageUrl()));
        }

        AppUser linkedApp = card.getApplication();
        JobStatus previousAppStatus = linkedApp != null ? linkedApp.getStatus() : null;
        if (request.status() != null && !request.status().isBlank()) {
            KanbanStatus newStatus = KanbanStatus.fromString(request.status());
            card.setStatus(newStatus.name());
            if (linkedApp != null) {
                linkedApp.setStatus(newStatus.toJobStatus());
            }
        }

        if (linkedApp != null && (!partial || request.notes() != null)) {
            linkedApp.setNotes(request.notes() != null ? request.notes().trim() : "");
        }

        CompUser saved = compRepository.save(card);
        if (linkedApp != null && previousAppStatus != linkedApp.getStatus()) {
            timelineService.recordKanbanStatusChange(linkedApp, previousAppStatus);
            if (linkedApp.getStatus() == JobStatus.REJECTED) {
                notificationService.clearUnreadInterviewReminders(linkedApp.getId());
            }
        }
        return JobCardResponse.from(saved);
    }

    @Transactional
    public JobCardResponse updateCardStatus(Long id, JobStatusUpdateRequest request) {
        CompUser card = requireOwnedCard(id);
        KanbanStatus newStatus = KanbanStatus.fromString(request.status());
        card.setStatus(newStatus.name());

        AppUser linkedApp = card.getApplication();
        JobStatus previousAppStatus = linkedApp != null ? linkedApp.getStatus() : null;
        if (linkedApp != null) {
            linkedApp.setStatus(newStatus.toJobStatus());
        }

        CompUser saved = compRepository.save(card);
        if (linkedApp != null && previousAppStatus != linkedApp.getStatus()) {
            timelineService.recordKanbanStatusChange(linkedApp, previousAppStatus);
            if (newStatus == KanbanStatus.REJECTED) {
                notificationService.clearUnreadInterviewReminders(linkedApp.getId());
            }
        }
        return JobCardResponse.from(saved);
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

    private String resolveCardImageUrl(String rawUrl) {
        if (rawUrl == null || rawUrl.isBlank()) {
            return DEFAULT_CARD_IMAGE;
        }
        String trimmed = rawUrl.trim();
        if (trimmed.contains("..")) {
            throw new BadRequestException("Image URL must not contain path traversal sequences.");
        }
        if (trimmed.startsWith("/uploads/")
                || trimmed.startsWith("/images/")
                || trimmed.startsWith("http://")
                || trimmed.startsWith("https://")) {
            return trimmed;
        }
        throw new BadRequestException("Image URL must start with /uploads/, /images/, http://, or https://.");
    }
}
