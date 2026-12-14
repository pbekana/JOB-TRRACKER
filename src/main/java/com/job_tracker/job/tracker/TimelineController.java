package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.dto.ApplicationTimelineGroupResponse;
import com.job_tracker.job.tracker.dto.TimelineEventResponse;
import com.job_tracker.job.tracker.dto.TimelineMilestoneRequest;
import com.job_tracker.job.tracker.service.TimelineService;
import jakarta.validation.Valid;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.nio.charset.StandardCharsets;
import java.util.List;

@RestController
@RequestMapping("/api")
public class TimelineController {

    private final TimelineService timelineService;

    public TimelineController(TimelineService timelineService) {
        this.timelineService = timelineService;
    }

    @GetMapping("/timeline")
    public ResponseEntity<List<ApplicationTimelineGroupResponse>> getTimeline(
            @RequestParam(required = false) String q,
            @RequestParam(required = false) Long applicationId
    ) {
        return ResponseEntity.ok(timelineService.getTimeline(q, applicationId));
    }

    @PostMapping("/applications/{id}/events")
    public ResponseEntity<TimelineEventResponse> addMilestone(
            @PathVariable Long id,
            @Valid @RequestBody TimelineMilestoneRequest request
    ) {
        return ResponseEntity.status(HttpStatus.CREATED).body(timelineService.addMilestone(id, request));
    }

    @GetMapping(value = "/timeline/export/pdf", produces = MediaType.APPLICATION_PDF_VALUE)
    public ResponseEntity<byte[]> exportTimelinePdf(
            @RequestParam(required = false) String q,
            @RequestParam(required = false) Long applicationId,
            @RequestParam(required = false) String lang,
            @RequestHeader(value = "Accept-Language", required = false) String acceptLanguage
    ) {
        String resolvedLang = (lang != null && !lang.isBlank()) ? lang : acceptLanguage;
        byte[] pdfBytes = timelineService.exportTimelinePdf(q, applicationId, resolvedLang);

        ContentDisposition disposition = ContentDisposition.attachment()
                .filename("job-tracker-timeline.pdf", StandardCharsets.UTF_8)
                .build();

        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
                .header("X-Content-Type-Options", "nosniff")
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .contentType(MediaType.APPLICATION_PDF)
                .body(pdfBytes);
    }
}
