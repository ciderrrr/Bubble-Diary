USE bubble_diary_demo;

DELIMITER $$

CREATE PROCEDURE sp_restore_bubble(IN p_user_id INT, IN p_bubble_id INT)
SQL SECURITY INVOKER
MODIFIES SQL DATA
BEGIN
    UPDATE Bubbles
    SET is_deleted = 0
    WHERE user_id = p_user_id
        AND bubble_id = p_bubble_id
        AND is_deleted = 1
        AND deleted_at > UTC_TIMESTAMP(6) - INTERVAL 30 DAY;

    IF ROW_COUNT() = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bubble is missing, active, or expired';
    END IF;
END$$

CREATE PROCEDURE sp_empty_trash(IN p_user_id INT)
SQL SECURITY INVOKER
MODIFIES SQL DATA
BEGIN
    DELETE FROM Bubbles WHERE user_id = p_user_id AND is_deleted = 1;
END$$

CREATE PROCEDURE sp_purge_expired_bubbles()
SQL SECURITY INVOKER
MODIFIES SQL DATA
BEGIN
    DECLARE finished BOOLEAN DEFAULT FALSE;
    DECLARE expired_bubble_id INT;
    DECLARE expiry_cutoff DATETIME(6);
    DECLARE expired_bubbles CURSOR FOR
        SELECT bubble_id FROM Bubbles
        WHERE is_deleted = 1 AND deleted_at <= expiry_cutoff;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET finished = TRUE;

    SET expiry_cutoff = UTC_TIMESTAMP(6) - INTERVAL 30 DAY;
    OPEN expired_bubbles;
    cleanup: LOOP
        FETCH expired_bubbles INTO expired_bubble_id;
        IF finished THEN
            LEAVE cleanup;
        END IF;
        -- Check again in case a concurrent transaction restored the bubble.
        DELETE FROM Bubbles
        WHERE bubble_id = expired_bubble_id
            AND is_deleted = 1 AND deleted_at <= expiry_cutoff;
    END LOOP;
    CLOSE expired_bubbles;
END$$

DELIMITER ;
