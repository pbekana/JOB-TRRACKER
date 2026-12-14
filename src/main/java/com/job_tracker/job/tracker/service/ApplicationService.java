package com.job_tracker.job.tracker.service;

import com.job_tracker.job.tracker.*;
import com.job_tracker.job.tracker.dto.ApplicationPatchRequest;
import com.job_tracker.job.tracker.dto.ApplicationRequest;
import com.job_tracker.job.tracker.dto.ApplicationResponse;
import com.job_tracker.job.tracker.exception.BadRequestException;
import com.job_tracker.job.tracker.exception.ForbiddenAccessException;
import com.job_tracker.job.tracker.exception.ResourceNotFoundException;
import jakarta.persistence.criteria.Predicate;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

@Service
public class ApplicationService {

    private static final Set<String> ALLOWED_SORT_FIELDS = Set.of(
            "id", "company", "jobTitle", "status", "interviewDate", "createdAt", "updatedAt"
    );
    private static final int MAX_PAGE_SIZE = 100;

    private final AppRepository appRepository;
    private final CurrentUserService currentUserService;
    private final NotificationService notificationService;
    private final TimelineService timelineService;

    public ApplicationService(
            AppRepository appRepository,
            CurrentUserService currentUserService,
            NotificationService notificationService,
            TimelineService timelineService
    ) {
        this.appRepository = appRepository;
        this.currentUserService = currentUserService;
        this.notificationService = notificationService;
        this.timelineService = timelineService;
    }

    @Transactional
    public ApplicationResponse createApplication(ApplicationRequest request) {
        LoginUser owner = currentUserService.requireCurrentUser();

        AppUser app = new AppUser();
        app.setOwner(owner);
        applyFullFields(app, request);

        if (Boolean.TRUE.equals(request.createKanbanCard())) {
            CompUser card = new CompUser();
            card.setOwner(owner);
            card.setApplication(app);
            card.setTitle(buildCardTitle(app.getJobTitle(), app.getCompany()));
            card.setDate(LocalDate.now().toString());
            card.setNotes(app.getNotes());
            card.setImageUrl("/images/default-company.png");
            card.setStatus(KanbanStatus.fromJobStatus(app.getStatus()).name());
            app.setKanbanCard(card);
        }

        AppUser saved = appRepository.save(app);
        timelineService.recordSubmissionAndInitialEvents(saved);
        notificationService.recordNewJobNotification(owner, saved, saved.getKanbanCard());
        return ApplicationResponse.from(saved);
    }

    @Transactional(readOnly = true)
    public Page<ApplicationResponse> listApplications(
            String company,
            String jobTitle,
            JobStatus status,
            String interviewDate,
            String keyword,
            Pageable pageable
    ) {
        LoginUser owner = currentUserService.requireCurrentUser();
        Pageable safePageable = sanitizePageable(pageable);

        Specification<AppUser> spec = (root, query, cb) -> {
            List<Predicate> predicates = new ArrayList<>();
            predicates.add(cb.equal(root.get("owner").get("id"), owner.getId()));

            if (company != null && !company.isBlank()) {
                String pattern = "%" + company.trim().toLowerCase() + "%";
                predicates.add(cb.like(cb.lower(root.get("company")), pattern));
            }
            if (jobTitle != null && !jobTitle.isBlank()) {
                String pattern = "%" + jobTitle.trim().toLowerCase() + "%";
                predicates.add(cb.like(cb.lower(root.get("jobTitle")), pattern));
            }
            if (status != null) {
                predicates.add(cb.equal(root.get("status"), status));
            }
            if (interviewDate != null && !interviewDate.isBlank()) {
                predicates.add(cb.equal(root.get("interviewDate"), interviewDate.trim()));
            }
            if (keyword != null && !keyword.isBlank()) {
                String pattern = "%" + keyword.trim().toLowerCase() + "%";
                predicates.add(cb.or(
                        cb.like(cb.lower(root.get("company")), pattern),
                        cb.like(cb.lower(root.get("jobTitle")), pattern),
                        cb.like(cb.lower(root.get("description")), pattern),
                        cb.like(cb.lower(root.get("notes")), pattern)
                ));
            }
            return cb.and(predicates.toArray(new Predicate[0]));
        };

        return appRepository.findAll(spec, safePageable).map(ApplicationResponse::from);
    }

    @Transactional(readOnly = true)
    public ApplicationResponse getApplication(Long id) {
        AppUser app = requireOwnedApplication(id);
        return ApplicationResponse.from(app);
    }

    @Transactional
    public ApplicationResponse updateApplication(Long id, ApplicationRequest request) {
        AppUser app = requireOwnedApplication(id);
        JobStatus previousStatus = app.getStatus();
        String prevDate = app.getInterviewDate();
        String prevTime = app.getInterviewTime();

        applyFullFields(app, request);
        syncLinkedKanbanCard(app);
        AppUser saved = appRepository.save(app);

        timelineService.recordChangesOnUpdate(saved, previousStatus, prevDate, prevTime);
        clearStaleRemindersIfNeeded(saved, prevDate, prevTime);
        return ApplicationResponse.from(saved);
    }

    @Transactional
    public ApplicationResponse patchApplication(Long id, ApplicationPatchRequest request) {
        AppUser app = requireOwnedApplication(id);
        JobStatus previousStatus = app.getStatus();
        String prevDate = app.getInterviewDate();
        String prevTime = app.getInterviewTime();

        if (request.company() != null) {
            if (request.company().isBlank()) {
                throw new BadRequestException("Company cannot be blank.");
            }
            app.setCompany(request.company().trim());
        }
        if (request.jobTitle() != null) {
            if (request.jobTitle().isBlank()) {
                throw new BadRequestException("Job title cannot be blank.");
            }
            app.setJobTitle(request.jobTitle().trim());
        }
        if (request.description() != null) {
            app.setDescription(request.description().trim());
        }
        if (request.resume() != null) {
            app.setResume(sanitizeUploadPath(request.resume()));
        }
        if (request.coverLetter() != null) {
            app.setCoverLetter(sanitizeUploadPath(request.coverLetter()));
        }
        if (request.appLink() != null) {
            app.setAppLink(request.appLink().trim());
        }
        if (request.interviewDate() != null) {
            app.setInterviewDate(request.interviewDate().trim());
        }
        if (request.interviewTime() != null) {
            app.setInterviewTime(request.interviewTime().trim());
        }
        if (request.notes() != null) {
            app.setNotes(request.notes().trim());
        }
        if (request.status() != null) {
            app.setStatus(request.status());
            syncLinkedKanbanCard(app);
        }

        AppUser saved = appRepository.save(app);
        timelineService.recordChangesOnUpdate(saved, previousStatus, prevDate, prevTime);
        clearStaleRemindersIfNeeded(saved, prevDate, prevTime);
        return ApplicationResponse.from(saved);
    }

    @Transactional
    public void deleteApplication(Long id) {
        AppUser app = requireOwnedApplication(id);
        appRepository.delete(app);
    }

    @Transactional(readOnly = true)
    public AppUser requireOwnedApplication(Long id) {
        LoginUser owner = currentUserService.requireCurrentUser();
        AppUser app = appRepository.findById(id)
                .orElseThrow(() -> new ResourceNotFoundException("Application not found with id: " + id));
        if (app.getOwner() == null || !app.getOwner().getId().equals(owner.getId())) {
            throw new ForbiddenAccessException("You do not have permission to access this application.");
        }
        return app;
    }

    private void applyFullFields(AppUser app, ApplicationRequest request) {
        app.setCompany(request.company().trim());
        app.setJobTitle(request.jobTitle().trim());
        app.setDescription(trimOrEmpty(request.description()));
        app.setResume(sanitizeUploadPath(request.resume()));
        app.setCoverLetter(sanitizeUploadPath(request.coverLetter()));
        app.setAppLink(trimOrEmpty(request.appLink()));
        app.setInterviewDate(trimOrEmpty(request.interviewDate()));
        app.setInterviewTime(trimOrEmpty(request.interviewTime()));
        app.setNotes(trimOrEmpty(request.notes()));
        app.setStatus(request.status() != null ? request.status() : JobStatus.APPLIED);
    }

    private void syncLinkedKanbanCard(AppUser app) {
        CompUser card = app.getKanbanCard();
        if (card != null) {
            card.setStatus(KanbanStatus.fromJobStatus(app.getStatus()).name());
        }
    }

    private void clearStaleRemindersIfNeeded(AppUser app, String prevDate, String prevTime) {
        String newDate = trimOrEmpty(app.getInterviewDate());
        String newTime = trimOrEmpty(app.getInterviewTime());
        String oldDate = trimOrEmpty(prevDate);
        String oldTime = trimOrEmpty(prevTime);

        if (app.getStatus() == JobStatus.REJECTED
                || newDate.isEmpty()
                || !newDate.equals(oldDate)
                || !newTime.equals(oldTime)) {
            notificationService.clearUnreadInterviewReminders(app.getId());
        }
    }

    private String sanitizeUploadPath(String rawPath) {
        if (rawPath == null || rawPath.isBlank()) {
            return "";
        }
        String trimmed = rawPath.trim();
        if (trimmed.contains("..") || !trimmed.startsWith("/uploads/")) {
            throw new BadRequestException("Uploaded file path must begin with /uploads/ and not contain traversal sequences.");
        }
        return trimmed;
    }

    private String buildCardTitle(String jobTitle, String company) {
        String raw = (jobTitle + " - " + company).trim();
        return raw.length() > 200 ? raw.substring(0, 200) : raw;
    }

    private String trimOrEmpty(String val) {
        return val == null ? "" : val.trim();
    }

    private Pageable sanitizePageable(Pageable pageable) {
        int page = Math.max(0, pageable.getPageNumber());
        int size = Math.min(Math.max(1, pageable.getPageSize()), MAX_PAGE_SIZE);

        Sort sort = pageable.getSort();
        if (sort.isUnsorted()) {
            sort = Sort.by(Sort.Direction.DESC, "id");
        } else {
            for (Sort.Order order : sort) {
                if (!ALLOWED_SORT_FIELDS.contains(order.getProperty())) {
                    throw new BadRequestException("Unsupported sort field: " + order.getProperty());
                }
            }
        }
        return PageRequest.of(page, size, sort);
    }
}
