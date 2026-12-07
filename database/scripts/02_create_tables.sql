USE bubble_diary_demo;

CREATE TABLE Users (
    user_id INT NOT NULL AUTO_INCREMENT,
    username VARCHAR(45) COLLATE utf8mb4_0900_as_ci NOT NULL,
    nickname VARCHAR(45) NOT NULL,
    email VARCHAR(254) COLLATE utf8mb4_0900_as_ci NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    last_login_at DATETIME(6) DEFAULT NULL,
    PRIMARY KEY (user_id),
    CONSTRAINT uq_users_username UNIQUE (username),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT chk_users_username CHECK (
        CHAR_LENGTH(username) BETWEEN 3 AND 45
        AND NOT REGEXP_LIKE(username, '[^A-Za-z0-9_]', 'c')
    ),
    CONSTRAINT chk_users_nickname CHECK (REGEXP_LIKE(nickname, '[^[:space:]]'))
) ENGINE = InnoDB;

CREATE TABLE Bubbles (
    bubble_id INT NOT NULL AUTO_INCREMENT,
    user_id INT NOT NULL,
    title VARCHAR(100) DEFAULT NULL,
    content MEDIUMTEXT NOT NULL,
    color CHAR(7) NOT NULL DEFAULT '#F4C2C2',
    size VARCHAR(10) COLLATE utf8mb4_0900_as_cs NOT NULL DEFAULT 'Medium',
    is_favorite BOOLEAN NOT NULL DEFAULT FALSE,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    deleted_at DATETIME(6) DEFAULT NULL,
    PRIMARY KEY (bubble_id),
    CONSTRAINT uq_bubbles_owner_id UNIQUE (user_id, bubble_id),
    CONSTRAINT fk_bubbles_user FOREIGN KEY (user_id)
        REFERENCES Users (user_id) ON DELETE CASCADE,
    CONSTRAINT chk_bubbles_content CHECK (REGEXP_LIKE(content, '[^[:space:]]')),
    CONSTRAINT chk_bubbles_color CHECK (REGEXP_LIKE(color, '^#[A-F0-9]{6}$', 'c')),
    CONSTRAINT chk_bubbles_size CHECK (size IN ('Small', 'Medium', 'Large')),
    CONSTRAINT chk_bubbles_favorite CHECK (is_favorite IN (0, 1)),
    CONSTRAINT chk_bubbles_deleted CHECK (is_deleted IN (0, 1)),
    CONSTRAINT chk_bubbles_deleted_at CHECK (
        (is_deleted = 0 AND deleted_at IS NULL) OR
        (is_deleted = 1 AND deleted_at IS NOT NULL AND deleted_at >= created_at)
    ),
    INDEX ix_bubbles_owner_active_created (user_id, is_deleted, created_at),
    INDEX ix_bubbles_trash_expiry (is_deleted, deleted_at)
) ENGINE = InnoDB;

CREATE TABLE Tags (
    tag_id INT NOT NULL AUTO_INCREMENT,
    user_id INT NOT NULL,
    tag_name VARCHAR(45) NOT NULL,
    tag_color CHAR(7) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (tag_id),
    CONSTRAINT uq_tags_owner_name UNIQUE (user_id, tag_name),
    CONSTRAINT uq_tags_owner_id UNIQUE (user_id, tag_id),
    CONSTRAINT fk_tags_user FOREIGN KEY (user_id)
        REFERENCES Users (user_id) ON DELETE CASCADE,
    CONSTRAINT chk_tags_name CHECK (REGEXP_LIKE(tag_name, '[^[:space:]]')),
    CONSTRAINT chk_tags_color CHECK (REGEXP_LIKE(tag_color, '^#[A-F0-9]{6}$', 'c'))
) ENGINE = InnoDB;

CREATE TABLE Bubble_Tags (
    bubble_tag_id INT NOT NULL AUTO_INCREMENT,
    bubble_id INT NOT NULL,
    tag_id INT NOT NULL,
    user_id INT NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (bubble_tag_id),
    CONSTRAINT uq_bubble_tags_pair UNIQUE (bubble_id, tag_id),
    CONSTRAINT fk_bubble_tags_bubble FOREIGN KEY (user_id, bubble_id)
        REFERENCES Bubbles (user_id, bubble_id) ON DELETE CASCADE,
    CONSTRAINT fk_bubble_tags_tag FOREIGN KEY (user_id, tag_id)
        REFERENCES Tags (user_id, tag_id) ON DELETE CASCADE,
    CONSTRAINT chk_bubble_tags_created_at CHECK (created_at >= '2000-01-01 00:00:00'),
    INDEX ix_bubble_tags_owner_bubble (user_id, bubble_id),
    INDEX ix_bubble_tags_owner_tag (user_id, tag_id)
) ENGINE = InnoDB;

CREATE TABLE User_Settings (
    user_id INT NOT NULL,
    theme_color CHAR(7) NOT NULL DEFAULT '#FFFDF5',
    default_view VARCHAR(10) COLLATE utf8mb4_0900_as_cs NOT NULL DEFAULT 'Bubble',
    default_sort VARCHAR(20) COLLATE utf8mb4_0900_as_cs NOT NULL DEFAULT 'created_at',
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (user_id),
    CONSTRAINT uq_user_settings_user_id UNIQUE (user_id),
    CONSTRAINT fk_user_settings_user FOREIGN KEY (user_id)
        REFERENCES Users (user_id) ON DELETE CASCADE,
    CONSTRAINT chk_user_settings_theme CHECK (REGEXP_LIKE(theme_color, '^#[A-F0-9]{6}$', 'c')),
    CONSTRAINT chk_user_settings_view CHECK (default_view IN ('Bubble', 'List')),
    CONSTRAINT chk_user_settings_sort CHECK (default_sort IN ('created_at', 'updated_at', 'title'))
) ENGINE = InnoDB;

CREATE TABLE Theme_Presets (
    theme_id INT NOT NULL AUTO_INCREMENT,
    theme_name VARCHAR(30) NOT NULL,
    hex_color CHAR(7) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (theme_id),
    CONSTRAINT uq_theme_presets_hex UNIQUE (hex_color),
    CONSTRAINT chk_theme_presets_name CHECK (REGEXP_LIKE(theme_name, '[^[:space:]]')),
    CONSTRAINT chk_theme_presets_hex CHECK (REGEXP_LIKE(hex_color, '^#[A-F0-9]{6}$', 'c')),
    CONSTRAINT chk_theme_presets_active CHECK (is_active IN (0, 1))
) ENGINE = InnoDB;
