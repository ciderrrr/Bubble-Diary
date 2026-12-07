USE bubble_diary_demo;
SET SESSION time_zone = '+00:00';

-- The server needs event_scheduler=ON. First run is a day after installation.
DELIMITER $$

CREATE EVENT ev_daily_trash_cleanup
ON SCHEDULE EVERY 1 DAY STARTS CURRENT_TIMESTAMP + INTERVAL 1 DAY
ENABLE
DO
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;
    CALL sp_purge_expired_bubbles();
    COMMIT;
END$$

DELIMITER ;
