-- Run only on a development database. All fixture writes are rolled back.
USE bubble_diary_demo;
SET SESSION time_zone = '+00:00';

DROP PROCEDURE IF EXISTS bd_test_transactions;
DELIMITER $$

CREATE PROCEDURE bd_test_transactions()
BEGIN
    DECLARE owner_id, other_id, tag_one, tag_two, other_tag, draft_id INT;
    DECLARE caught BOOLEAN DEFAULT FALSE;
    DECLARE test_username VARCHAR(45) DEFAULT CONCAT('tx_', REPLACE(UUID(), '-', ''));
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    -- T11: partial registration must leave neither a user nor its dependents.
    START TRANSACTION;
    INSERT INTO Users (username, nickname, email, password_hash)
    VALUES (test_username, 'Transaction fixture', CONCAT(UUID(), '@example.com'), 'disabled-fixture');
    SET owner_id = LAST_INSERT_ID();
    INSERT INTO User_Settings (user_id) VALUES (owner_id);
    INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (owner_id, 'Love', '#F4C2C2');
    BEGIN
        DECLARE CONTINUE HANDLER FOR 1062 SET caught = TRUE;
        INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (owner_id, 'Love', '#F4C2C2');
    END;
    ROLLBACK;
    IF NOT caught
        OR EXISTS (SELECT 1 FROM Users WHERE user_id = owner_id)
        OR EXISTS (SELECT 1 FROM User_Settings WHERE user_id = owner_id)
        OR EXISTS (SELECT 1 FROM Tags WHERE user_id = owner_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T11: registration rollback failed';
    END IF;
    SELECT 'T11' AS test_id, 'PASS' AS result;

    START TRANSACTION;
    INSERT INTO Users (username, nickname, email, password_hash)
    VALUES (test_username, 'Transaction fixture', CONCAT(UUID(), '@example.com'), 'disabled-fixture');
    SET owner_id = LAST_INSERT_ID();
    INSERT INTO Users (username, nickname, email, password_hash)
    VALUES (CONCAT('tx_', REPLACE(UUID(), '-', '')), 'Other owner', CONCAT(UUID(), '@example.com'), 'disabled-fixture');
    SET other_id = LAST_INSERT_ID();
    INSERT INTO User_Settings (user_id) VALUES (owner_id);
    INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (owner_id, 'Love', '#F4C2C2');
    SET tag_one = LAST_INSERT_ID();
    INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (owner_id, 'School', '#BDE0FE');
    SET tag_two = LAST_INSERT_ID();
    INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (other_id, 'School', '#BDE0FE');
    SET other_tag = LAST_INSERT_ID();

    -- T36: failure on the second tag undoes both the bubble and its first link.
    SAVEPOINT before_bubble;
    INSERT INTO Bubbles (user_id, content) VALUES (owner_id, 'Partial draft');
    SET draft_id = LAST_INSERT_ID();
    INSERT INTO Bubble_Tags (user_id, bubble_id, tag_id) VALUES (owner_id, draft_id, tag_one);
    SET caught = FALSE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 1452 SET caught = TRUE;
        INSERT INTO Bubble_Tags (user_id, bubble_id, tag_id) VALUES (owner_id, draft_id, other_tag);
    END;
    ROLLBACK TO SAVEPOINT before_bubble;
    IF NOT caught
        OR EXISTS (SELECT 1 FROM Bubbles WHERE bubble_id = draft_id)
        OR EXISTS (SELECT 1 FROM Bubble_Tags WHERE bubble_id = draft_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T36: bubble and tag rollback failed';
    END IF;
    SELECT 'T36' AS test_id, 'PASS' AS result;

    -- T33: deleting a tag removes its link and leaves the bubble.
    INSERT INTO Bubbles (user_id, content) VALUES (owner_id, 'Complete bubble');
    SET draft_id = LAST_INSERT_ID();
    INSERT INTO Bubble_Tags (user_id, bubble_id, tag_id)
    VALUES (owner_id, draft_id, tag_one), (owner_id, draft_id, tag_two);

    DELETE FROM Tags WHERE tag_id = tag_one;
    IF EXISTS (SELECT 1 FROM Bubble_Tags WHERE tag_id = tag_one)
        OR NOT EXISTS (SELECT 1 FROM Bubbles WHERE bubble_id = draft_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T33: tag cascade failed';
    END IF;
    SELECT 'T33' AS test_id, 'PASS' AS result;

    -- T12: account deletion cascades through all of its own records.
    DELETE FROM Users WHERE user_id = owner_id;
    IF EXISTS (SELECT 1 FROM User_Settings WHERE user_id = owner_id)
        OR EXISTS (SELECT 1 FROM Bubbles WHERE user_id = owner_id)
        OR EXISTS (SELECT 1 FROM Tags WHERE user_id = owner_id)
        OR EXISTS (SELECT 1 FROM Bubble_Tags WHERE user_id = owner_id)
        OR NOT EXISTS (SELECT 1 FROM Tags WHERE tag_id = other_tag) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T12: account cascade failed';
    END IF;
    ROLLBACK;
    SELECT 'T12' AS test_id, 'PASS' AS result;
END$$

DELIMITER ;
CALL bd_test_transactions();
DROP PROCEDURE bd_test_transactions;
