-- Run on a development database after importing bubble_diary_full.sql.
-- The cursor is defined in scripts/06_stored_procedures.sql.
USE bubble_diary_demo;
SET SESSION time_zone = '+00:00';

DROP PROCEDURE IF EXISTS bd_test_cursor;
DELIMITER $$

CREATE PROCEDURE bd_test_cursor()
BEGIN
    DECLARE test_owner, expired_id, recent_id, active_id INT;
    DECLARE link_count, expired_link_count BIGINT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;
    INSERT INTO Users (username, nickname, email, password_hash)
    VALUES (CONCAT('cursor_', REPLACE(UUID(), '-', '')), 'Cursor fixture',
            CONCAT(UUID(), '@example.com'), 'disabled-fixture');
    SET test_owner = LAST_INSERT_ID();

    INSERT INTO Bubbles (user_id, content, created_at, deleted_at, is_deleted)
    VALUES (test_owner, 'Expired trash', UTC_TIMESTAMP(6) - INTERVAL 40 DAY,
            UTC_TIMESTAMP(6) - INTERVAL 31 DAY, 1);
    SET expired_id = LAST_INSERT_ID();

    INSERT INTO Bubbles (user_id, content, created_at, deleted_at, is_deleted)
    VALUES (test_owner, 'Recent trash', UTC_TIMESTAMP(6) - INTERVAL 6 DAY,
            UTC_TIMESTAMP(6) - INTERVAL 5 DAY, 1);
    SET recent_id = LAST_INSERT_ID();

    INSERT INTO Bubbles (user_id, content) VALUES (test_owner, 'Active bubble');
    SET active_id = LAST_INSERT_ID();

    SELECT COUNT(*) INTO link_count FROM Bubble_Tags;
    SELECT COUNT(*) INTO expired_link_count
    FROM Bubble_Tags AS bt
    JOIN Bubbles AS b ON b.user_id = bt.user_id AND b.bubble_id = bt.bubble_id
    WHERE b.is_deleted = 1 AND b.deleted_at <= UTC_TIMESTAMP(6) - INTERVAL 30 DAY;

    CALL sp_purge_expired_bubbles();

    IF EXISTS (SELECT 1 FROM Bubbles WHERE bubble_id = expired_id)
        OR (SELECT COUNT(*) FROM Bubbles WHERE bubble_id IN (recent_id, active_id)) <> 2
        OR (SELECT COUNT(*) FROM Bubble_Tags) <> link_count - expired_link_count THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T24: cursor deletion or cascade failed';
    END IF;

    ROLLBACK;
    SELECT 'T24' AS test_id, 'PASS' AS result, expired_link_count AS expired_links_tested;
END$$

DELIMITER ;
CALL bd_test_cursor();
DROP PROCEDURE bd_test_cursor;
