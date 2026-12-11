package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.service.FileStorageService;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;

@RestController
public class FileDownloadController {

    private final FileStorageService fileStorageService;

    public FileDownloadController(FileStorageService fileStorageService) {
        this.fileStorageService = fileStorageService;
    }

    @GetMapping({"/uploads/{fileName}", "/api/uploads/{fileName}"})
    public ResponseEntity<Resource> downloadOwnedFile(@PathVariable String fileName) {
        FileStorageService.StoredFileHandle handle = fileStorageService.loadOwnedFile(fileName);
        String contentType = handle.metadata().getType() != null
                ? handle.metadata().getType()
                : MediaType.APPLICATION_OCTET_STREAM_VALUE;

        String downloadName = handle.metadata().getOriginalName() != null
                ? handle.metadata().getOriginalName()
                : handle.metadata().getName();

        ContentDisposition disposition = ContentDisposition.inline()
                .filename(downloadName, StandardCharsets.UTF_8)
                .build();

        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
                .header("X-Content-Type-Options", "nosniff")
                .header(HttpHeaders.CACHE_CONTROL, "private, max-age=3600")
                .contentType(MediaType.parseMediaType(contentType))
                .body(handle.resource());
    }
}
