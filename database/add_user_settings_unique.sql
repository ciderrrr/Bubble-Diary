-- Add the explicit UNIQUE constraint to an existing Bubble Diary schema.
USE bubble_diary_demo;

SET @user_settings_unique_sql = IF(
    EXISTS (
        SELECT 1
        FROM information_schema.TABLE_CONSTRAINTS
        WHERE TABLE_SCHEMA = DATABASE()
          AND LOWER(TABLE_NAME) = 'user_settings'
          AND CONSTRAINT_NAME = 'uq_user_settings_user_id'
          AND CONSTRAINT_TYPE = 'UNIQUE'
    ),
    'DO 0',
    'ALTER TABLE User_Settings ADD CONSTRAINT uq_user_settings_user_id UNIQUE (user_id)'
);

PREPARE add_user_settings_unique FROM @user_settings_unique_sql;
EXECUTE add_user_settings_unique;
DEALLOCATE PREPARE add_user_settings_unique;
