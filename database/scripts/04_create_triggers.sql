USE bubble_diary_demo;

DELIMITER $$

CREATE TRIGGER trg_prevent_username_update
BEFORE UPDATE ON Users
FOR EACH ROW
BEGIN
    IF CAST(OLD.username AS BINARY) <> CAST(NEW.username AS BINARY) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Username cannot be changed';
    END IF;
END$$

CREATE TRIGGER trg_bubble_delete_status
BEFORE UPDATE ON Bubbles
FOR EACH ROW
BEGIN
    IF NEW.is_deleted = 1 THEN
        IF OLD.is_deleted = 0 THEN
            SET NEW.deleted_at = UTC_TIMESTAMP(6);
        ELSE
            SET NEW.deleted_at = OLD.deleted_at;
        END IF;
    ELSEIF NEW.is_deleted = 0 AND OLD.is_deleted = 1 THEN
        SET NEW.deleted_at = NULL;
    END IF;
END$$

CREATE TRIGGER trg_validate_bubble_tag
BEFORE INSERT ON Bubble_Tags
FOR EACH ROW
BEGIN
    DECLARE deleted_state BOOLEAN;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET deleted_state = NULL;

    -- Hold the parent row through the insert so a concurrent trash move cannot slip past the check.
    SELECT is_deleted INTO deleted_state
    FROM Bubbles
    WHERE user_id = NEW.user_id AND bubble_id = NEW.bubble_id
    FOR SHARE;

    IF deleted_state = 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A trashed bubble cannot receive a tag';
    END IF;
END$$

DELIMITER ;
