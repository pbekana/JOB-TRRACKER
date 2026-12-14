package com.job_tracker.job.tracker;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Query;

import java.time.Instant;
import java.util.List;

public interface AppRepository extends JpaRepository<AppUser, Long>, JpaSpecificationExecutor<AppUser> {

    long countByStatus(JobStatus status);

    @Query("SELECT COUNT(a) FROM AppUser a")
    long countAll();

    long countByOwnerId(Long ownerId);

    long countByOwnerIdAndStatus(Long ownerId, JobStatus status);

    List<AppUser> findByOwnerIdAndCreatedAtGreaterThanEqual(Long ownerId, Instant createdAt);

    @Query("""
            SELECT a FROM AppUser a
            JOIN FETCH a.owner
            WHERE a.owner IS NOT NULL
              AND a.interviewDate IS NOT NULL
              AND TRIM(a.interviewDate) <> ''
              AND a.status <> com.job_tracker.job.tracker.JobStatus.REJECTED
            """)
    List<AppUser> findActiveScheduledInterviews();
}
