package com.job_tracker.job.tracker;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;

public interface LoginRepository extends JpaRepository<LoginUser, Long> {
    Optional<LoginUser> findByEmail(String email);
    Optional<LoginUser> findByEmailIgnoreCase(String email);
    boolean existsByEmailIgnoreCase(String email);
}
