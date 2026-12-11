package com.job_tracker.job.tracker;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface CompRepository extends JpaRepository<CompUser, Long> {
    List<CompUser> findByOwnerIdOrderByIdAsc(Long ownerId);
    List<CompUser> findByOwnerIdAndStatusOrderByIdAsc(Long ownerId, String status);
    Optional<CompUser> findByApplicationId(Long applicationId);
}
