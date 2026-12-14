package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.service.CurrentUserService;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.HashMap;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class DashboardRestController {

    private final AppRepository appRepo;
    private final CurrentUserService currentUserService;

    public DashboardRestController(AppRepository appRepo, CurrentUserService currentUserService) {
        this.appRepo = appRepo;
        this.currentUserService = currentUserService;
    }

    @GetMapping("/stats")
    @Transactional(readOnly = true)
    public Map<String, Long> getStats() {
        Long ownerId = currentUserService.requireCurrentUserId();
        Map<String, Long> stats = new HashMap<>();
        stats.put("total", appRepo.countByOwnerId(ownerId));
        stats.put("applied", appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.APPLIED));
        stats.put("interviewing", appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.INTERVIEWING));
        stats.put("offer", appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.OFFER));
        stats.put("rejected", appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.REJECTED));
        return stats;
    }
}
