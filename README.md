# Job Tracker – Job Application Management System

A full-stack web application designed to help job seekers organize, manage, and track their job applications throughout the recruitment process.

## Overview

Job Tracker is a Spring Boot-based web application that simplifies the job search process by providing a centralized platform for managing job applications, monitoring application progress, tracking interviews, and organizing career opportunities.

Instead of managing applications manually using spreadsheets, users can track their entire job search journey through an organized dashboard and Kanban-style workflow.

## Features

- **Job Application Management:** Create, view, update, and manage job applications.
- **Kanban Board:** Visualize applications across different recruitment stages.
- **Application Tracking:** Monitor application statuses and progress.
- **Interview Scheduling:** Store interview dates and manage upcoming interviews.
- **Application Timeline:** View the history of activities and status changes.
- **Dashboard Analytics:** Monitor application statistics and job search progress.
- **Search and Filtering:** Find applications using relevant information and filters.
- **Notifications:** Manage application-related reminders and notifications.
- **Document Management:** Upload and manage application-related documents.
- **PDF Export:** Generate PDF reports of application information.
- **User Preferences:** Manage language and timezone preferences.

## Technology Stack

### Backend
- Java
- Spring Boot
- Spring Data JPA
- Spring Security
- REST API
- JWT Authentication

### Database
- MySQL

### Frontend
- HTML5
- CSS3
- JavaScript
- Thymeleaf

### Development Tools
- Maven
- Flyway Database Migration
- Git and GitHub

## Application Workflow

Applications move through different recruitment stages:

1. Applied
2. Phone Screen
3. Interviewing
4. Offer
5. Rejected
6. Hired

The Kanban workflow provides a visual way to monitor application progress and manage the recruitment pipeline.

## Architecture

The application follows a layered Spring Boot architecture:

- **Controller Layer:** Handles HTTP requests and API endpoints.
- **Service Layer:** Implements business logic and application workflows.
- **Repository Layer:** Manages database operations using Spring Data JPA.
- **Entity Layer:** Defines application and user data models.
- **Frontend Layer:** Provides the user interface for managing applications.

## Getting Started

### Prerequisites

- Java Development Kit (JDK)
- Maven
- MySQL Server
- Git

### Clone the Repository

```bash
git clone https://github.com/pbekana/JOB-TRRACKER.git
cd JOB-TRRACKER
```

### Database Configuration

Create a MySQL database named:

```sql
CREATE DATABASE job_app;
```

Configure your database credentials in the application's configuration file.

### Run the Application

```bash
./mvnw spring-boot:run
```

On Windows:

```bash
mvnw.cmd spring-boot:run
```

The application runs locally at:

http://localhost:8080

## Project Goals

- Simplify job application management.
- Improve organization during the job search process.
- Provide visibility into recruitment progress.
- Help users manage interviews and career opportunities.
- Reduce the complexity of tracking multiple job applications.

## Future Improvements

- Advanced job search integrations.
- Enhanced reporting and analytics.
- Additional notification channels.
- Further improvements to the user experience.

## Author

**Petros Bekana**

Software Engineering Student | Full-Stack Developer

GitHub: https://github.com/pbekana

## License

See the repository for license information.
