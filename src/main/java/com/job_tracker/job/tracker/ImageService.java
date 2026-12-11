package com.job_tracker.job.tracker;

import com.job_tracker.job.tracker.service.FileStorageService;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

@Service
public class ImageService {

    private final FileStorageService fileStorageService;

    public ImageService(FileStorageService fileStorageService) {
        this.fileStorageService = fileStorageService;
    }

    public Image saveImage(MultipartFile file) {
        return fileStorageService.storeImage(file);
    }

    public void deleteImage(Long id) {
        fileStorageService.deleteOwnedFile(id);
    }
}
