package com.job_tracker.job.tracker;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;

public interface ImageRepository extends JpaRepository<Image, Long> {
    Optional<Image> findByName(String name);
    Optional<Image> findByIdAndOwnerId(Long id, Long ownerId);
}
