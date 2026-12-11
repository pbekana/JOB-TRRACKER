-- V2: User ownership, AppUser <-> CompUser 1:1 relationship, column lengths, and search indexes.
-- Existing rows are preserved with nullable owner/application foreign keys.

ALTER TABLE login_users
    ADD COLUMN auth_provider VARCHAR(32) NOT NULL DEFAULT 'LOCAL',
    ADD COLUMN role VARCHAR(32) NOT NULL DEFAULT 'USER',
    ADD COLUMN created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE app_user
    ADD COLUMN user_id BIGINT NULL,
    ADD COLUMN created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    MODIFY COLUMN company VARCHAR(150) NULL,
    MODIFY COLUMN job_title VARCHAR(150) NULL,
    MODIFY COLUMN description LONGTEXT NULL,
    MODIFY COLUMN notes TEXT NULL,
    MODIFY COLUMN app_link VARCHAR(1024) NULL,
    MODIFY COLUMN resume VARCHAR(512) NULL,
    MODIFY COLUMN cover_letter VARCHAR(512) NULL,
    MODIFY COLUMN interview_date VARCHAR(32) NULL,
    MODIFY COLUMN status VARCHAR(32) NOT NULL DEFAULT 'APPLIED',
    ADD CONSTRAINT fk_app_user_owner FOREIGN KEY (user_id) REFERENCES login_users(id) ON DELETE CASCADE;

CREATE INDEX idx_app_user_owner ON app_user (user_id);
CREATE INDEX idx_app_user_status ON app_user (status);
CREATE INDEX idx_app_user_company ON app_user (company);
CREATE INDEX idx_app_user_job_title ON app_user (job_title);
CREATE INDEX idx_app_user_interview_date ON app_user (interview_date);

ALTER TABLE comp_user
    ADD COLUMN user_id BIGINT NULL,
    ADD COLUMN application_id BIGINT NULL,
    ADD COLUMN created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    MODIFY COLUMN title VARCHAR(200) NULL,
    MODIFY COLUMN date VARCHAR(32) NULL,
    MODIFY COLUMN notes TEXT NULL,
    MODIFY COLUMN image_url VARCHAR(512) NULL,
    MODIFY COLUMN status VARCHAR(32) NOT NULL DEFAULT 'APPLIED',
    ADD CONSTRAINT uk_comp_user_application UNIQUE (application_id),
    ADD CONSTRAINT fk_comp_user_owner FOREIGN KEY (user_id) REFERENCES login_users(id) ON DELETE CASCADE,
    ADD CONSTRAINT fk_comp_user_application FOREIGN KEY (application_id) REFERENCES app_user(id) ON DELETE CASCADE;

CREATE INDEX idx_comp_user_owner ON comp_user (user_id);
CREATE INDEX idx_comp_user_status ON comp_user (status);

ALTER TABLE images
    ADD COLUMN user_id BIGINT NULL,
    ADD COLUMN category VARCHAR(32) NOT NULL DEFAULT 'IMAGE',
    ADD COLUMN original_name VARCHAR(255) NULL,
    ADD COLUMN size_bytes BIGINT NULL,
    ADD COLUMN created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    MODIFY COLUMN name VARCHAR(255) NOT NULL,
    MODIFY COLUMN type VARCHAR(120) NULL,
    MODIFY COLUMN path VARCHAR(512) NOT NULL,
    ADD CONSTRAINT fk_images_owner FOREIGN KEY (user_id) REFERENCES login_users(id) ON DELETE CASCADE;

CREATE INDEX idx_images_owner ON images (user_id);
CREATE INDEX idx_images_name ON images (name);
