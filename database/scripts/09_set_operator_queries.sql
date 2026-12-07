USE bubble_diary_demo;
SET @demo_user = (SELECT user_id FROM Users WHERE username = 'lin');

-- Q07 | UNION: active bubbles tagged Love or Friendship, without duplicates.
SELECT b.bubble_id, b.title
FROM Bubbles AS b
JOIN Bubble_Tags AS bt ON bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
WHERE b.user_id = @demo_user AND b.is_deleted = 0 AND t.tag_name = 'Love'
UNION
SELECT b.bubble_id, b.title
FROM Bubbles AS b
JOIN Bubble_Tags AS bt ON bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
WHERE b.user_id = @demo_user AND b.is_deleted = 0 AND t.tag_name = 'Friendship'
ORDER BY bubble_id;

-- Q08 | INTERSECT: active bubbles tagged with both Love and Friendship.
SELECT b.bubble_id, b.title
FROM Bubbles AS b
JOIN Bubble_Tags AS bt ON bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
WHERE b.user_id = @demo_user AND b.is_deleted = 0 AND t.tag_name = 'Love'
INTERSECT
SELECT b.bubble_id, b.title
FROM Bubbles AS b
JOIN Bubble_Tags AS bt ON bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
WHERE b.user_id = @demo_user AND b.is_deleted = 0 AND t.tag_name = 'Friendship'
ORDER BY bubble_id;

-- Q09 | EXCEPT: active favorites without Love. EXCEPT is MySQL's set difference (MINUS).
SELECT b.bubble_id, b.title
FROM Bubbles AS b
WHERE b.user_id = @demo_user AND b.is_deleted = 0 AND b.is_favorite = 1
EXCEPT
SELECT b.bubble_id, b.title
FROM Bubbles AS b
JOIN Bubble_Tags AS bt ON bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
WHERE b.user_id = @demo_user AND b.is_deleted = 0 AND t.tag_name = 'Love'
ORDER BY bubble_id;
