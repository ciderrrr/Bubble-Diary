USE bubble_diary_demo;
SET @report_user = (SELECT user_id FROM Users WHERE username = 'lin');
SET @report_end = UTC_DATE();
SET @report_start = @report_end - INTERVAL 7 DAY;
SET @report_until = @report_end + INTERVAL 1 DAY;

-- R01 | Bubble activity for an inclusive UTC date range. Empty dates have count zero.
WITH RECURSIVE report_days AS (
    SELECT CAST(@report_start AS DATE) AS report_day
    UNION ALL
    SELECT report_day + INTERVAL 1 DAY FROM report_days WHERE report_day < @report_end
)
SELECT d.report_day, COUNT(b.bubble_id) AS bubble_count,
       COALESCE(SUM(b.is_favorite), 0) AS favorite_count
FROM report_days AS d
LEFT JOIN Bubbles AS b ON b.user_id = @report_user AND b.is_deleted = 0
    AND b.created_at >= d.report_day AND b.created_at < d.report_day + INTERVAL 1 DAY
GROUP BY d.report_day
ORDER BY d.report_day DESC;

SELECT COUNT(*) AS total_bubbles, COUNT(DISTINCT DATE(created_at)) AS record_days,
       COALESCE(SUM(is_favorite), 0) AS total_favorites
FROM Bubbles
WHERE user_id = @report_user AND is_deleted = 0
    AND created_at >= @report_start AND created_at < @report_until;

SELECT DATE(created_at) AS report_day, bubble_id, color, title,
       LEFT(content, 120) AS preview, is_favorite, created_at
FROM Bubbles
WHERE user_id = @report_user AND is_deleted = 0
    AND created_at >= @report_start AND created_at < @report_until
ORDER BY created_at DESC, bubble_id DESC;

-- R02 | Tag usage in the same date range. Tags with no matching bubbles remain visible.
SELECT t.tag_id, t.tag_name, t.tag_color, COUNT(b.bubble_id) AS bubble_count
FROM Tags AS t
LEFT JOIN Bubble_Tags AS bt ON bt.user_id = t.user_id AND bt.tag_id = t.tag_id
LEFT JOIN Bubbles AS b ON b.user_id = bt.user_id AND b.bubble_id = bt.bubble_id
    AND b.is_deleted = 0 AND b.created_at >= @report_start AND b.created_at < @report_until
WHERE t.user_id = @report_user
GROUP BY t.tag_id, t.tag_name, t.tag_color
ORDER BY bubble_count DESC, t.tag_name, t.tag_id;
