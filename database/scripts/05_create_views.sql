USE bubble_diary_demo;

CREATE SQL SECURITY INVOKER VIEW vw_user_bubbles AS
SELECT u.user_id, u.username, u.nickname, b.bubble_id, b.title, b.content,
       b.color, b.size, b.is_favorite, b.created_at, b.updated_at
FROM Users AS u
JOIN Bubbles AS b ON b.user_id = u.user_id
WHERE b.is_deleted = 0;

CREATE SQL SECURITY INVOKER VIEW vw_bubble_tags AS
SELECT b.user_id, b.bubble_id, b.title, bt.bubble_tag_id, t.tag_id, t.tag_name, t.tag_color
FROM Bubbles AS b
JOIN Bubble_Tags AS bt ON bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
WHERE b.is_deleted = 0;

CREATE SQL SECURITY INVOKER VIEW vw_tag_statistics AS
SELECT t.user_id, t.tag_id, t.tag_name, t.tag_color, COUNT(b.bubble_id) AS bubble_count
FROM Tags AS t
LEFT JOIN Bubble_Tags AS bt ON bt.user_id = t.user_id AND bt.tag_id = t.tag_id
LEFT JOIN Bubbles AS b ON b.user_id = bt.user_id AND b.bubble_id = bt.bubble_id AND b.is_deleted = 0
GROUP BY t.user_id, t.tag_id, t.tag_name, t.tag_color;

CREATE SQL SECURITY INVOKER VIEW vw_daily_statistics AS
SELECT u.user_id, DATE(b.created_at) AS created_day,
       COUNT(b.bubble_id) AS bubble_count, SUM(b.is_favorite) AS favorite_count
FROM Users AS u
JOIN Bubbles AS b ON b.user_id = u.user_id
WHERE b.is_deleted = 0
GROUP BY u.user_id, DATE(b.created_at);
