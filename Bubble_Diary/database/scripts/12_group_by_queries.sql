USE bubble_diary;
SET @demo_user = (SELECT user_id FROM Users WHERE username = 'lin');

-- Q19 | Owners with more than five active bubbles.
SELECT u.user_id, u.username, COUNT(b.bubble_id) AS bubble_count
FROM Users AS u
JOIN Bubbles AS b ON b.user_id = u.user_id
WHERE b.is_deleted = 0
GROUP BY u.user_id, u.username
HAVING COUNT(b.bubble_id) > 5
ORDER BY bubble_count DESC, u.user_id;

-- Q20 | Tags used on at least two active bubbles.
SELECT t.tag_id, t.tag_name, COUNT(b.bubble_id) AS bubble_count
FROM Tags AS t
JOIN Bubble_Tags AS bt ON bt.user_id = t.user_id AND bt.tag_id = t.tag_id
JOIN Bubbles AS b ON b.user_id = bt.user_id AND b.bubble_id = bt.bubble_id
WHERE t.user_id = @demo_user AND b.is_deleted = 0
GROUP BY t.tag_id, t.tag_name
HAVING COUNT(b.bubble_id) >= 2
ORDER BY bubble_count DESC, t.tag_id;

-- Q21 | UTC dates on which the demo user created at least three active bubbles.
SELECT DATE(created_at) AS created_day, COUNT(bubble_id) AS bubble_count
FROM Bubbles
WHERE user_id = @demo_user AND is_deleted = 0
GROUP BY DATE(created_at)
HAVING COUNT(bubble_id) >= 3
ORDER BY created_day DESC;
