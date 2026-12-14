package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.service.CurrentUserService;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.time.*;
import java.time.temporal.TemporalAdjusters;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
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
    @Transactional(readOnly = true)
    public Map<String, Object> getDashboardData() {
        LoginUser owner = currentUserService.requireCurrentUser();
        Long ownerId = owner.getId();

        long total = appRepo.countByOwnerId(ownerId);
        long applied = appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.APPLIED);
        long interviewing = appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.INTERVIEWING);
        long offer = appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.OFFER);
        long rejected = appRepo.countByOwnerIdAndStatus(ownerId, JobStatus.REJECTED);

        Map<String, Long> weeklyActivity = computeWeeklyActivity(owner);

        Map<String, Object> data = new HashMap<>();
        data.put("totalApplications", total);
        data.put("stages", Map.of(
                "applied", applied,
                "interviewing", interviewing,
                "offer", offer,
                "rejected", rejected
        ));
        data.put("weeklyActivity", weeklyActivity);
        return data;
    }

    private Map<String, Long> computeWeeklyActivity(LoginUser owner) {
        ZoneId zone = resolveZone(owner.getTimezone());
        LocalDate monday = LocalDate.now(zone).with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
        LocalDate nextMonday = monday.plusDays(7);
        Instant startOfWeek = monday.atStartOfDay(zone).toInstant();
        Instant endOfWeek = nextMonday.atStartOfDay(zone).toInstant();

        long[] counts = new long[7];
        List<AppUser> recentApps = appRepo.findByOwnerIdAndCreatedAtGreaterThanEqual(owner.getId(), startOfWeek);
        for (AppUser app : recentApps) {
            Instant createdAt = app.getCreatedAt();
            if (createdAt == null || !createdAt.isBefore(endOfWeek)) {
                continue;
            }
            int dayIndex = ZonedDateTime.ofInstant(createdAt, zone).getDayOfWeek().getValue() - 1;
            if (dayIndex >= 0 && dayIndex < 7) {
                counts[dayIndex]++;
            }
        }

        Map<String, Long> weekly = new LinkedHashMap<>();
        weekly.put("mon", counts[0]);
        weekly.put("tue", counts[1]);
        weekly.put("wed", counts[2]);
        weekly.put("thu", counts[3]);
        weekly.put("fri", counts[4]);
        weekly.put("sat", counts[5]);
        weekly.put("sun", counts[6]);
        return weekly;
    }

    private ZoneId resolveZone(String rawZone) {
        if (rawZone == null || rawZone.isBlank()) {
            return ZoneOffset.UTC;
        }
        try {
            return ZoneId.of(rawZone.trim());
        } catch (Exception ex) {
            return ZoneOffset.UTC;
        }
    }
}
