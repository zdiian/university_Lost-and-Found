CREATE TABLE IF NOT EXISTS users (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(32) COLLATE utf8mb4_0900_as_cs NOT NULL UNIQUE,
    display_name VARCHAR(40) NOT NULL,
    password_hash VARCHAR(255) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS posts (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    publisher_id INT UNSIGNED NOT NULL,
    type ENUM('found', 'lost') NOT NULL,
    title VARCHAR(80) NOT NULL,
    category VARCHAR(32) NOT NULL,
    campus VARCHAR(50) NOT NULL,
    building VARCHAR(60) NOT NULL,
    location_detail VARCHAR(120) NOT NULL,
    occurred_on DATE NOT NULL,
    description VARCHAR(1000) NOT NULL,
    status ENUM('pending_claim', 'pending_handover', 'returned', 'searching', 'resolved') NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    request_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
    CONSTRAINT fk_posts_publisher FOREIGN KEY (publisher_id) REFERENCES users(id),
    INDEX ix_posts_type_created (type, created_at DESC, id DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS claims (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    post_id INT UNSIGNED NOT NULL,
    applicant_id INT UNSIGNED NOT NULL,
    verification_description VARCHAR(1000) NOT NULL,
    applicant_contact VARCHAR(255) NOT NULL,
    handover_info VARCHAR(255) NULL,
    status ENUM('pending', 'approved', 'rejected', 'cancelled', 'closed') NOT NULL DEFAULT 'pending',
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    reviewed_at DATETIME(6) NULL,
    CONSTRAINT fk_claims_post FOREIGN KEY (post_id) REFERENCES posts(id),
    CONSTRAINT fk_claims_applicant FOREIGN KEY (applicant_id) REFERENCES users(id),
    CONSTRAINT uq_claims_post_applicant UNIQUE (post_id, applicant_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
