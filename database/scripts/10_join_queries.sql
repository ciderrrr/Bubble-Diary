USE bubble_diary_demo;
SET @demo_user = (SELECT user_id FROM Users WHERE username = 'lin');

-- Q10 | INNER JOIN: each active bubble and its owner.
SELECT b.bubble_id, b.title, u.username
FROM Bubbles AS b
INNER JOIN Users AS u ON u.user_id = b.user_id
WHERE b.user_id = @demo_user AND b.is_deleted = 0
ORDER BY b.bubble_id;

-- Q11 | INNER JOIN: each active bubble-tag association for the demo user.
SELECT b.bubble_id, b.title, t.tag_id, t.tag_name
FROM Bubbles AS b
INNER JOIN Bubble_Tags AS bt ON bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
INNER JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
WHERE b.user_id = @demo_user AND b.is_deleted = 0
ORDER BY b.bubble_id, t.tag_id;

-- Q12 | LEFT OUTER JOIN: untagged active bubbles have a NULL tag ID.
SELECT b.bubble_id, b.title, bt.tag_id
FROM Bubbles AS b
LEFT OUTER JOIN Bubble_Tags AS bt ON bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
WHERE b.user_id = @demo_user AND b.is_deleted = 0
ORDER BY b.bubble_id, bt.tag_id;

-- Q13 | RIGHT OUTER JOIN: all tags, including zero uses on active bubbles.
SELECT t.tag_id, t.tag_name, COUNT(bt.bubble_id) AS bubble_count
FROM Bubble_Tags AS bt
RIGHT OUTER JOIN Tags AS t
    ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
    AND EXISTS (
        SELECT 1
        FROM Bubbles AS b
        WHERE b.user_id = bt.user_id AND b.bubble_id = bt.bubble_id AND b.is_deleted = 0
    )
WHERE t.user_id = @demo_user
GROUP BY t.tag_id, t.tag_name
ORDER BY t.tag_id;

-- Q14 | LEFT OUTER JOIN: every demo user, with zero for users without active bubbles.
SELECT u.user_id, u.username, COUNT(b.bubble_id) AS bubble_count
FROM Users AS u
LEFT OUTER JOIN Bubbles AS b ON b.user_id = u.user_id AND b.is_deleted = 0
GROUP BY u.user_id, u.username
ORDER BY u.user_id;
