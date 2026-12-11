package com.job_tracker.job.tracker.dto;

import com.job_tracker.job.tracker.Image;

public record FileUploadResponse(
        Long id,
        String name,
        String originalName,
        String type,
        String category,
        Long sizeBytes,
        String path
) {
    public static FileUploadResponse from(Image image) {
        return new FileUploadResponse(
                image.getId(),
                image.getName(),
                image.getOriginalName(),
                image.getType(),
                image.getCategory(),
                image.getSizeBytes(),
                "/uploads/" + image.getName()
        );
    }
}
