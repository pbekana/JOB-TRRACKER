package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.service.CurrentUserService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.HashMap;
import java.util.Map;

@RestController
@RequestMapping("/api/dashboard")
public class DashboardController {

    private final AppRepository appRepo;
    private final CurrentUserService currentUserService;

    public DashboardController(AppRepository appRepo, CurrentUserService currentUserService) {
        this.appRepo = appRepo;
        this.currentUserService = currentUserService;
    }

    @GetMapping
    public Map<String, Object> getDashboardData() {
        Long ownerId = currentUserService.requireCurrentUser().getId();

        long total = appRepo.countByOwnerId(ownerId);
        long applied = appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.APPLIED);
        long interviewing = appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.INTERVIEWING);
        long offer = appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.OFFER);
        long rejected = appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.REJECTED);

        Map<String, Object> data = new HashMap<>();
        data.put("totalApplications", total);
        data.put("stages", Map.of(
                "applied", applied,
                "interviewing", interviewing,
                "offer", offer,
                "rejected", rejected
        ));
        return data;
    }
}
