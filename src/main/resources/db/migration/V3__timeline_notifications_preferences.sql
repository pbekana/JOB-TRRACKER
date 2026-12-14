-- V3: User language/timezone preferences, interview_time, application_activities timeline, and persistent notifications.

ALTER TABLE login_users
    ADD COLUMN preferred_language VARCHAR(10) NOT NULL DEFAULT 'en',
    ADD COLUMN timezone VARCHAR(64) NOT NULL DEFAULT 'UTC';

ALTER TABLE app_user
    ADD COLUMN interview_time VARCHAR(16) NULL;

CREATE TABLE IF NOT EXISTS application_activities (
    id BIGINT NOT NULL AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    application_id BIGINT NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT NULL,
    event_date VARCHAR(32) NULL,
    event_time VARCHAR(16) NULL,
    occurred_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT fk_activity_owner FOREIGN KEY (user_id) REFERENCES login_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_activity_app FOREIGN KEY (application_id) REFERENCES app_user(id) ON DELETE CASCADE
);

CREATE INDEX idx_activity_owner_occurred ON application_activities (user_id, occurred_at);
CREATE INDEX idx_activity_app_occurred ON application_activities (application_id, occurred_at);

CREATE TABLE IF NOT EXISTS notifications (
    id BIGINT NOT NULL AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    application_id BIGINT NULL,
    kanban_card_id BIGINT NULL,
    type VARCHAR(40) NOT NULL,
    dedup_key VARCHAR(180) NOT NULL,
    title VARCHAR(200) NULL,
    company VARCHAR(150) NULL,
    message TEXT NULL,
    scheduled_date VARCHAR(32) NULL,
    scheduled_time VARCHAR(16) NULL,
    link_url VARCHAR(255) NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    read_at TIMESTAMP NULL,
    PRIMARY KEY (id),
    CONSTRAINT uk_notifications_user_dedup UNIQUE (user_id, dedup_key),
    CONSTRAINT fk_notification_owner FOREIGN KEY (user_id) REFERENCES login_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_notification_app FOREIGN KEY (application_id) REFERENCES app_user(id) ON DELETE CASCADE,
    CONSTRAINT fk_notification_card FOREIGN KEY (kanban_card_id) REFERENCES comp_user(id) ON DELETE CASCADE
);

CREATE INDEX idx_notifications_user_created ON notifications (user_id, created_at);
CREATE INDEX idx_notifications_user_read ON notifications (user_id, is_read);

-- Backfill real submission & status events for pre-existing owned applications (without fabricating fake events)
INSERT INTO application_activities (user_id, application_id, event_type, title, description, event_date, event_time, occurred_at)
SELECT
    a.user_id,
    a.id,
    'APPLICATION_SUBMITTED',
    COALESCE(NULLIF(TRIM(a.job_title), ''), 'Application Submitted'),
    CONCAT('Applied to ', COALESCE(NULLIF(TRIM(a.company), ''), 'Company')),
    DATE_FORMAT(COALESCE(a.created_at, CURRENT_TIMESTAMP), '%Y-%m-%d'),
    NULL,
    COALESCE(a.created_at, CURRENT_TIMESTAMP)
FROM app_user a
WHERE a.user_id IS NOT NULL;

INSERT INTO application_activities (user_id, application_id, event_type, title, description, event_date, event_time, occurred_at)
SELECT
    a.user_id,
    a.id,
    'INTERVIEW_SCHEDULED',
    COALESCE(NULLIF(TRIM(a.job_title), ''), 'Interview Scheduled'),
    CONCAT('Interview scheduled with ', COALESCE(NULLIF(TRIM(a.company), ''), 'Company')),
    a.interview_date,
    a.interview_time,
    COALESCE(a.updated_at, a.created_at, CURRENT_TIMESTAMP)
FROM app_user a
WHERE a.user_id IS NOT NULL
  AND a.interview_date IS NOT NULL
  AND TRIM(a.interview_date) <> '';

INSERT INTO application_activities (user_id, application_id, event_type, title, description, event_date, event_time, occurred_at)
SELECT
    a.user_id,
    a.id,
    'OFFER_RECEIVED',
    COALESCE(NULLIF(TRIM(a.job_title), ''), 'Offer Received'),
    CONCAT('Offer received from ', COALESCE(NULLIF(TRIM(a.company), ''), 'Company')),
    DATE_FORMAT(COALESCE(a.updated_at, a.created_at, CURRENT_TIMESTAMP), '%Y-%m-%d'),
    NULL,
    COALESCE(a.updated_at, a.created_at, CURRENT_TIMESTAMP)
FROM app_user a
WHERE a.user_id IS NOT NULL
  AND a.status = 'OFFER';

INSERT INTO application_activities (user_id, application_id, event_type, title, description, event_date, event_time, occurred_at)
SELECT
    a.user_id,
    a.id,
    'APPLICATION_REJECTED',
    COALESCE(NULLIF(TRIM(a.job_title), ''), 'Application Rejected'),
    CONCAT('Application rejected by ', COALESCE(NULLIF(TRIM(a.company), ''), 'Company')),
    DATE_FORMAT(COALESCE(a.updated_at, a.created_at, CURRENT_TIMESTAMP), '%Y-%m-%d'),
    NULL,
    COALESCE(a.updated_at, a.created_at, CURRENT_TIMESTAMP)
FROM app_user a
WHERE a.user_id IS NOT NULL
  AND a.status = 'REJECTED';
