-- Run after bootstrap on a development database. Expected errors are asserted.
-- T08, T09 and T45–T52 use the application test suite.
USE bubble_diary_demo;
SET SESSION time_zone = '+00:00';

DROP PROCEDURE IF EXISTS bd_test_validation;
DROP PROCEDURE IF EXISTS bd_expect_error;
DELIMITER $$

CREATE PROCEDURE bd_expect_error(IN case_id VARCHAR(20), IN expected INT, IN sql_text TEXT)
BEGIN
    DECLARE actual INT DEFAULT 0;
    DECLARE failure VARCHAR(128);
    SET @bd_test_sql = sql_text;
    PREPARE test_statement FROM @bd_test_sql;
    BEGIN
        DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
            GET DIAGNOSTICS CONDITION 1 actual = MYSQL_ERRNO;
        EXECUTE test_statement;
    END;
    DEALLOCATE PREPARE test_statement;
    IF actual <> expected THEN
        SET failure = CONCAT(case_id, ': expected MySQL errno ', expected, ', got ', actual);
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = failure;
    END IF;
    SELECT case_id AS test_id, 'PASS' AS result, actual AS mysql_errno;
END$$

CREATE PROCEDURE bd_test_validation()
BEGIN
    DECLARE first_deletion DATETIME(6);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;
    SET @v_name = CONCAT('val_', REPLACE(UUID(), '-', ''));
    SET @v_email = CONCAT(UUID(), '@example.com');
    INSERT INTO Users (username, nickname, email, password_hash)
    VALUES (@v_name, 'Validation fixture', @v_email, 'disabled-fixture');
    SET @v_owner = LAST_INSERT_ID();
    INSERT INTO Users (username, nickname, email, password_hash)
    VALUES (CONCAT('val_', REPLACE(UUID(), '-', '')), 'Other fixture',
            CONCAT(UUID(), '@example.com'), 'disabled-fixture');
    SET @v_other = LAST_INSERT_ID();

    CALL bd_expect_error('T01', 1062,
        'INSERT INTO Users (username,nickname,email,password_hash) VALUES (@v_name,''x'',CONCAT(UUID(),''@example.com''),''x'')');
    CALL bd_expect_error('T02', 1062,
        'INSERT INTO Users (username,nickname,email,password_hash) VALUES (CONCAT(@v_name,''x''),''x'',@v_email,''x'')');
    CALL bd_expect_error('T03', 1062,
        'INSERT INTO Users (username,nickname,email,password_hash) VALUES (UPPER(@v_name),''x'',CONCAT(UUID(),''@example.com''),''x'')');
    CALL bd_expect_error('T04', 1048,
        'INSERT INTO Users (username,nickname,email,password_hash) VALUES (NULL,''x'',CONCAT(UUID(),''@example.com''),''x'')');
    CALL bd_expect_error('T05', 3819,
        'INSERT INTO Users (username,nickname,email,password_hash) VALUES (''bad!name'',''x'',CONCAT(UUID(),''@example.com''),''x'')');
    CALL bd_expect_error('T06', 1406,
        'INSERT INTO Users (username,nickname,email,password_hash) VALUES (REPEAT(''a'',46),''x'',CONCAT(UUID(),''@example.com''),''x'')');
    CALL bd_expect_error('T07', 3819,
        'UPDATE Users SET nickname = CONCAT('' '', CHAR(9), CHAR(10)) WHERE user_id = @v_owner');
    UPDATE Users SET nickname = 'Nickname 🌿' WHERE user_id = @v_owner;
    CALL bd_expect_error('T10', 1644, 'UPDATE Users SET username = UPPER(username) WHERE user_id = @v_owner');

    INSERT INTO Bubbles (user_id, title, content) VALUES (@v_owner, NULL, 'Valid draft ✨');
    SET @v_bubble = LAST_INSERT_ID();
    SELECT 'T13' AS test_id, 'PASS' AS result;
    CALL bd_expect_error('T14', 3819, 'INSERT INTO Bubbles (user_id,content) VALUES (@v_owner,'''')');
    CALL bd_expect_error('T15', 3819,
        'INSERT INTO Bubbles (user_id,content) VALUES (@v_owner, CONCAT('' '',CHAR(9),CHAR(10)))');
    CALL bd_expect_error('T16', 3819,
        'INSERT INTO Bubbles (user_id,content,color) VALUES (@v_owner,''text'',''#BADG12'')');
    CALL bd_expect_error('T17', 3819,
        'INSERT INTO Bubbles (user_id,content,size) VALUES (@v_owner,''text'',''Gigantic'')');
    CALL bd_expect_error('T18', 1452, 'INSERT INTO Bubbles (user_id,content) VALUES (0,''text'')');
    CALL bd_expect_error('T19', 3819,
        'INSERT INTO Bubbles (user_id,content,is_favorite) VALUES (@v_owner,''text'',2)');
    CALL bd_expect_error('T20', 3819,
        'INSERT INTO Bubbles (user_id,content,is_deleted,deleted_at) VALUES (@v_owner,''text'',1,NULL)');

    INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (@v_owner, 'Love', '#F4C2C2');
    SET @v_tag = LAST_INSERT_ID();
    INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (@v_other, 'Love', '#F4C2C2');
    SET @v_other_tag = LAST_INSERT_ID();
    SELECT 'T26' AS test_id, 'PASS' AS result;

    CALL bd_expect_error('T25', 1062,
        'INSERT INTO Tags (user_id,tag_name,tag_color) VALUES (@v_owner,''LOVE'',''#F4C2C2'')');
    CALL bd_expect_error('T27', 3819, 'UPDATE Tags SET tag_name = CHAR(9) WHERE tag_id = @v_tag');
    CALL bd_expect_error('T28', 3819, 'UPDATE Tags SET tag_color = ''#ZZZZZZ'' WHERE tag_id = @v_tag');

    INSERT INTO Bubble_Tags (user_id, bubble_id, tag_id) VALUES (@v_owner, @v_bubble, @v_tag);
    CALL bd_expect_error('T29', 1062,
        'INSERT INTO Bubble_Tags (user_id,bubble_id,tag_id) VALUES (@v_owner,@v_bubble,@v_tag)');
    CALL bd_expect_error('T30', 1452,
        'INSERT INTO Bubble_Tags (user_id,bubble_id,tag_id) VALUES (@v_owner,@v_bubble,0)');
    CALL bd_expect_error('T31', 1452,
        'INSERT INTO Bubble_Tags (user_id,bubble_id,tag_id) VALUES (@v_owner,0,@v_tag)');
    CALL bd_expect_error('T32', 1452,
        'INSERT INTO Bubble_Tags (user_id,bubble_id,tag_id) VALUES (@v_owner,@v_bubble,@v_other_tag)');

    INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (@v_owner, 'School', '#BDE0FE');
    SET @v_spare_tag = LAST_INSERT_ID();
    CALL bd_expect_error('CHECK link date', 3819,
        'INSERT INTO Bubble_Tags (user_id,bubble_id,tag_id,created_at) VALUES (@v_owner,@v_bubble,@v_spare_tag,''1999-12-31'')');

    UPDATE Tags SET tag_name = 'Renamed' WHERE tag_id = @v_tag;
    IF NOT EXISTS (
        SELECT 1 FROM vw_bubble_tags
        WHERE bubble_id = @v_bubble AND user_id = @v_owner AND tag_name = 'Renamed'
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T34: renamed tag did not appear in view';
    END IF;
    SELECT 'T34' AS test_id, 'PASS' AS result;

    UPDATE Bubbles SET is_deleted = 1 WHERE bubble_id = @v_bubble;
    SELECT deleted_at INTO first_deletion FROM Bubbles WHERE bubble_id = @v_bubble;
    UPDATE Bubbles SET is_deleted = 1, deleted_at = UTC_TIMESTAMP(6) + INTERVAL 1 DAY WHERE bubble_id = @v_bubble;
    IF first_deletion IS NULL
        OR (SELECT deleted_at FROM Bubbles WHERE bubble_id = @v_bubble) <> first_deletion
        OR NOT EXISTS (SELECT 1 FROM Bubbles WHERE bubble_id = @v_bubble AND content = 'Valid draft ✨')
        OR NOT EXISTS (SELECT 1 FROM Bubble_Tags WHERE bubble_id = @v_bubble AND tag_id = @v_tag) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T21: soft deletion did not preserve data and timestamp';
    END IF;
    SELECT 'T21' AS test_id, 'PASS' AS result;
    CALL bd_expect_error('T35', 1644,
        'INSERT INTO Bubble_Tags (user_id,bubble_id,tag_id) VALUES (@v_owner,@v_bubble,@v_spare_tag)');

    CALL sp_restore_bubble(@v_owner, @v_bubble);
    IF NOT EXISTS (SELECT 1 FROM Bubbles WHERE bubble_id = @v_bubble AND is_deleted = 0 AND deleted_at IS NULL)
        OR NOT EXISTS (SELECT 1 FROM Bubble_Tags WHERE bubble_id = @v_bubble AND tag_id = @v_tag) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T22: restore did not preserve original records';
    END IF;
    SELECT 'T22' AS test_id, 'PASS' AS result;

    UPDATE Bubbles SET is_deleted = 1 WHERE bubble_id = @v_bubble;
    CALL sp_empty_trash(@v_owner);
    IF EXISTS (SELECT 1 FROM Bubbles WHERE bubble_id = @v_bubble)
        OR EXISTS (SELECT 1 FROM Bubble_Tags WHERE bubble_id = @v_bubble)
        OR NOT EXISTS (SELECT 1 FROM Tags WHERE tag_id = @v_tag) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T23: permanent deletion did not cascade correctly';
    END IF;
    SELECT 'T23' AS test_id, 'PASS' AS result;

    INSERT INTO User_Settings (user_id, theme_color) VALUES (@v_owner, '#A012BC');
    CALL bd_expect_error('T37', 1062, 'INSERT INTO User_Settings (user_id) VALUES (@v_owner)');
    CALL bd_expect_error('T38', 1452, 'INSERT INTO User_Settings (user_id) VALUES (0)');
    CALL bd_expect_error('T39', 3819, 'UPDATE User_Settings SET theme_color = ''red'' WHERE user_id = @v_owner');
    CALL bd_expect_error('T40', 3819, 'UPDATE User_Settings SET default_view = ''Grid'' WHERE user_id = @v_owner');
    CALL bd_expect_error('T41', 3819, 'UPDATE User_Settings SET default_sort = ''random'' WHERE user_id = @v_owner');

    INSERT INTO Theme_Presets (theme_name, hex_color) VALUES ('Validation preset', '#A012BC');
    SET @v_theme = LAST_INSERT_ID();
    CALL bd_expect_error('T42 duplicate', 1062,
        'INSERT INTO Theme_Presets (theme_name,hex_color) VALUES (''Other'',''#A012BC'')');
    CALL bd_expect_error('T42 lowercase', 3819,
        'INSERT INTO Theme_Presets (theme_name,hex_color) VALUES (''Other'',''#a012bc'')');
    INSERT INTO Theme_Presets (theme_name, hex_color) VALUES ('Validation preset', '#A012BD');
    SELECT 'T43' AS test_id, 'PASS' AS result;
    UPDATE Theme_Presets SET hex_color = '#A012BE' WHERE theme_id = @v_theme;
    IF (SELECT theme_color FROM User_Settings WHERE user_id = @v_owner) <> '#A012BC' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'T44: preset update changed a saved preference';
    END IF;
    SELECT 'T44' AS test_id, 'PASS' AS result;

    ROLLBACK;
END$$

DELIMITER ;
CALL bd_test_validation();
DROP PROCEDURE bd_test_validation;
DROP PROCEDURE bd_expect_error;
