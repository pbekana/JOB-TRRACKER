package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.dto.JobCardRequest;
import com.job_tracker.job.tracker.dto.JobCardResponse;
import com.job_tracker.job.tracker.dto.JobCardUpdateRequest;
import com.job_tracker.job.tracker.dto.JobStatusUpdateRequest;
import com.job_tracker.job.tracker.service.KanbanService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/jobs")
public class CompController {

    private final KanbanService kanbanService;

    public CompController(KanbanService kanbanService) {
        this.kanbanService = kanbanService;
    }

    @GetMapping
    public ResponseEntity<List<JobCardResponse>> getAllJobs(@RequestParam(required = false) String status) {
        return ResponseEntity.ok(kanbanService.listCards(status));
    }

    @PostMapping
    public ResponseEntity<JobCardResponse> addJob(@Valid @RequestBody JobCardRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(kanbanService.createCard(request));
    }

    @PutMapping("/{id}")
    public ResponseEntity<JobCardResponse> updateJob(
            @PathVariable Long id,
            @Valid @RequestBody JobCardUpdateRequest request
    ) {
        return ResponseEntity.ok(kanbanService.updateCard(id, request, false));
    }

    @PatchMapping("/{id}")
    public ResponseEntity<JobCardResponse> patchJob(
            @PathVariable Long id,
            @Valid @RequestBody JobCardUpdateRequest request
    ) {
        return ResponseEntity.ok(kanbanService.updateCard(id, request, true));
    }

    @PatchMapping("/{id}/status")
    public ResponseEntity<JobCardResponse> updateStatus(
            @PathVariable Long id,
            @Valid @RequestBody JobStatusUpdateRequest request
    ) {
        return ResponseEntity.ok(kanbanService.updateCardStatus(id, request));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteJob(@PathVariable Long id) {
        kanbanService.deleteCard(id);
        return ResponseEntity.noContent().build();
    }
}
