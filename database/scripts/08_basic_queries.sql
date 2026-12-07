USE bubble_diary_demo;
SET NAMES utf8mb4;
SET SESSION time_zone = '+00:00';

SET @demo_user = (SELECT user_id FROM Users WHERE username = 'lin');
SET @keyword = 'coffee';
SET @last_day = (SELECT DATE(MAX(created_at)) FROM Bubbles WHERE user_id = @demo_user);
SET @first_day = @last_day - INTERVAL 14 DAY;

-- Q01 | IN: active small or large bubbles.
SELECT bubble_id, title, size, created_at
FROM Bubbles
WHERE user_id = @demo_user AND is_deleted = 0 AND size IN ('Small', 'Large')
ORDER BY created_at DESC, bubble_id DESC;

-- Q02 | IN: bubbles tagged Love or Friendship, returned once per bubble.
SELECT b.bubble_id, b.title
FROM Bubbles AS b
WHERE b.user_id = @demo_user AND b.is_deleted = 0
    AND b.bubble_id IN (
        SELECT bt.bubble_id
        FROM Bubble_Tags AS bt
        JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
        WHERE bt.user_id = @demo_user AND t.tag_name IN ('Love', 'Friendship')
    )
ORDER BY b.bubble_id;

-- Q03 | BETWEEN: both end dates are inclusive, including the last microsecond.
SELECT bubble_id, title, created_at
FROM Bubbles
WHERE user_id = @demo_user AND is_deleted = 0
    AND created_at BETWEEN TIMESTAMP(@first_day) AND TIMESTAMP(@last_day, '23:59:59.999999')
ORDER BY created_at, bubble_id;

-- Q04 | LIKE: keyword in the title.
SELECT bubble_id, title
FROM Bubbles
WHERE user_id = @demo_user AND is_deleted = 0 AND title LIKE CONCAT('%', @keyword, '%')
ORDER BY bubble_id;

-- Q05 | LIKE: keyword in the text.
SELECT bubble_id, title, LEFT(content, 80) AS content_preview
FROM Bubbles
WHERE user_id = @demo_user AND is_deleted = 0 AND content LIKE CONCAT('%', @keyword, '%')
ORDER BY bubble_id;

-- Q06 | Combined: favorite, text, inclusive calendar range and one chosen tag.
SELECT b.bubble_id, b.title, b.created_at
FROM Bubbles AS b
WHERE b.user_id = @demo_user AND b.is_deleted = 0 AND b.is_favorite = 1
    AND (b.title LIKE CONCAT('%', @keyword, '%') OR b.content LIKE CONCAT('%', @keyword, '%'))
    AND b.created_at >= @first_day AND b.created_at < @last_day + INTERVAL 1 DAY
    AND EXISTS (
        SELECT 1
        FROM Bubble_Tags AS bt
        JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
        WHERE bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id AND t.tag_name = 'Love'
    )
ORDER BY b.created_at DESC, b.bubble_id DESC;
