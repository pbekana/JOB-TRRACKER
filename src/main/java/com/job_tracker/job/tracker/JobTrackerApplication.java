package com.job_tracker.job.tracker;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

import java.util.Map;

@SpringBootApplication
@EnableScheduling
public class JobTrackerApplication {

	public static void main(String[] args) {
		SpringApplication app = new SpringApplication(JobTrackerApplication.class);
		app.setDefaultProperties(Map.of("spring.jpa.open-in-view", "false"));
		app.run(args);
	}

}
