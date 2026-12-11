package com.job_tracker.job.tracker.security;

public interface GoogleTokenVerifier {
    VerifiedGoogleUser verify(String idToken);

    record VerifiedGoogleUser(String email, String subject) {}
}
