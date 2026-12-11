package com.job_tracker.job.tracker;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebConfig implements WebMvcConfigurer {
    // /uploads/** is served exclusively via authenticated FileDownloadController, not as unauthenticated static files.
}
