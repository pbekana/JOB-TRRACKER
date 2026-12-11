package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.dto.ApplicationPatchRequest;
import com.job_tracker.job.tracker.dto.ApplicationRequest;
import com.job_tracker.job.tracker.dto.ApplicationResponse;
import com.job_tracker.job.tracker.dto.PageResponse;
import com.job_tracker.job.tracker.service.ApplicationService;
import jakarta.validation.Valid;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/applications")
public class AppUserController {

    private final ApplicationService applicationService;

    public AppUserController(ApplicationService applicationService) {
        this.applicationService = applicationService;
    }

    @PostMapping
    public ResponseEntity<ApplicationResponse> createApplication(@Valid @RequestBody ApplicationRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(applicationService.createApplication(request));
    }

    @GetMapping
    public ResponseEntity<PageResponse<ApplicationResponse>> listApplications(
            @RequestParam(required = false) String company,
            @RequestParam(required = false) String jobTitle,
            @RequestParam(required = false) JobStatus status,
            @RequestParam(required = false) String interviewDate,
            @RequestParam(required = false) String keyword,
            @PageableDefault(size = 20, sort = "id", direction = Sort.Direction.DESC) Pageable pageable
    ) {
        return ResponseEntity.ok(
                PageResponse.from(
                        applicationService.listApplications(company, jobTitle, status, interviewDate, keyword, pageable)
                )
        );
    }

    @GetMapping("/{id}")
    public ResponseEntity<ApplicationResponse> getApplication(@PathVariable Long id) {
        return ResponseEntity.ok(applicationService.getApplication(id));
    }

    @PutMapping("/{id}")
    public ResponseEntity<ApplicationResponse> updateApplication(
            @PathVariable Long id,
            @Valid @RequestBody ApplicationRequest request
    ) {
        return ResponseEntity.ok(applicationService.updateApplication(id, request));
    }

    @PatchMapping("/{id}")
    public ResponseEntity<ApplicationResponse> patchApplication(
            @PathVariable Long id,
            @Valid @RequestBody ApplicationPatchRequest request
    ) {
        return ResponseEntity.ok(applicationService.patchApplication(id, request));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteApplication(@PathVariable Long id) {
        applicationService.deleteApplication(id);
        return ResponseEntity.noContent().build();
    }
}
