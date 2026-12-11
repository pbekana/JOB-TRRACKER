package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.dto.FileUploadResponse;
import com.job_tracker.job.tracker.service.FileStorageService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/images")
public class ImageController {

    private final FileStorageService fileStorageService;

    public ImageController(FileStorageService fileStorageService) {
        this.fileStorageService = fileStorageService;
    }

    @PostMapping("/upload")
    public ResponseEntity<FileUploadResponse> uploadImage(@RequestParam("file") MultipartFile file) {
        Image savedImage = fileStorageService.storeImage(file);
        return ResponseEntity.ok(FileUploadResponse.from(savedImage));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteImage(@PathVariable Long id) {
        fileStorageService.deleteOwnedFile(id);
        return ResponseEntity.noContent().build();
    }
}
