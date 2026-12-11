-- Baseline schema matching the pre-migration Job Tracker database tables.

CREATE TABLE IF NOT EXISTS login_users (
    id BIGINT NOT NULL AUTO_INCREMENT,
    email VARCHAR(255) NOT NULL,
    password VARCHAR(255) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT uk_login_users_email UNIQUE (email)
);

CREATE TABLE IF NOT EXISTS app_user (
    id BIGINT NOT NULL AUTO_INCREMENT,
    app_link VARCHAR(255) NULL,
    company VARCHAR(255) NULL,
    cover_letter VARCHAR(255) NULL,
    description VARCHAR(255) NULL,
    interview_date VARCHAR(255) NULL,
    job_title VARCHAR(255) NULL,
    notes VARCHAR(255) NULL,
    resume VARCHAR(255) NULL,
    status ENUM('APPLIED', 'INTERVIEWING', 'OFFER', 'REJECTED') NULL,
    PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS comp_user (
    id BIGINT NOT NULL AUTO_INCREMENT,
    date VARCHAR(255) NULL,
    image_url VARCHAR(255) NULL,
    notes VARCHAR(255) NULL,
    title VARCHAR(255) NULL,
    status VARCHAR(255) NULL,
    PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS images (
    id BIGINT NOT NULL AUTO_INCREMENT,
    name VARCHAR(255) NULL,
    path VARCHAR(255) NULL,
    type VARCHAR(255) NULL,
    PRIMARY KEY (id)
);
