package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.exception.BadRequestException;
import com.job_tracker.job.tracker.service.FileStorageService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.util.Map;

@RestController
@RequestMapping("/api/uploads")
public class UploadController {

    private final FileStorageService fileStorageService;

    public UploadController(FileStorageService fileStorageService) {
        this.fileStorageService = fileStorageService;
    }

    @GetMapping("/config")
    public ResponseEntity<Map<String, Object>> getUploadConfig() {
        return ResponseEntity.ok(Map.of(
                "maxDocumentBytes", fileStorageService.getMaxDocumentBytes(),
                "maxImageBytes", fileStorageService.getMaxImageBytes(),
                "allowedDocumentExtensions", FileStorageService.ALLOWED_DOCUMENT_EXTENSIONS,
                "allowedImageExtensions", FileStorageService.ALLOWED_IMAGE_EXTENSIONS
        ));
    }

    @PostMapping
    public ResponseEntity<UploadResponse> uploadFiles(
            @RequestParam(value = "resume", required = false) MultipartFile resume,
            @RequestParam(value = "coverLetter", required = false) MultipartFile coverLetter) {

        boolean hasResume = resume != null && !resume.isEmpty();
        boolean hasCover = coverLetter != null && !coverLetter.isEmpty();
        if (!hasResume && !hasCover) {
            throw new BadRequestException("At least one non-empty resume or coverLetter file is required.");
        }

        String resumeFilePath = "";
        String coverFilePath = "";

        if (hasResume) {
            Image savedResume = fileStorageService.storeDocument(resume);
            resumeFilePath = savedResume.getPath();
        }
        if (hasCover) {
            Image savedCover = fileStorageService.storeDocument(coverLetter);
            coverFilePath = savedCover.getPath();
        }

        return ResponseEntity.ok(new UploadResponse(resumeFilePath, coverFilePath));
    }

    public static class UploadResponse {
        public String resumePath;
        public String coverLetterPath;

        public UploadResponse(String resumePath, String coverLetterPath) {
            this.resumePath = resumePath;
            this.coverLetterPath = coverLetterPath;
        }
    }
}
