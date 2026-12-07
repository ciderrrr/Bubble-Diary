USE bubble_diary;
SET @demo_user = (SELECT user_id FROM Users WHERE username = 'lin');

-- Q15 | Correlated scalar query: longer than the owner's average active bubble.
SELECT b.bubble_id, b.title, CHAR_LENGTH(b.content) AS content_length
FROM Bubbles AS b
WHERE b.user_id = @demo_user AND b.is_deleted = 0
    AND CHAR_LENGTH(b.content) > (
        SELECT AVG(CHAR_LENGTH(peer.content))
        FROM Bubbles AS peer
        WHERE peer.user_id = b.user_id AND peer.is_deleted = 0
    )
ORDER BY content_length DESC, b.bubble_id;

-- Q16 | NOT EXISTS: active bubbles without a tag association.
SELECT b.bubble_id, b.title
FROM Bubbles AS b
WHERE b.user_id = @demo_user AND b.is_deleted = 0
    AND NOT EXISTS (
        SELECT 1 FROM Bubble_Tags AS bt
        WHERE bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
    )
ORDER BY b.bubble_id;

-- Q17 | Derived query: users above the mean count, counting zero-bubble users in the mean.
WITH user_counts AS (
    SELECT u.user_id, u.username, COUNT(b.bubble_id) AS bubble_count
    FROM Users AS u
    LEFT JOIN Bubbles AS b ON b.user_id = u.user_id AND b.is_deleted = 0
    GROUP BY u.user_id, u.username
)
SELECT user_id, username, bubble_count
FROM user_counts
WHERE bubble_count > (SELECT AVG(bubble_count) FROM user_counts)
ORDER BY bubble_count DESC, user_id;

-- Q18 | NOT EXISTS: tags with no association to an active bubble.
SELECT t.tag_id, t.tag_name
FROM Tags AS t
WHERE t.user_id = @demo_user
    AND NOT EXISTS (
        SELECT 1
        FROM Bubble_Tags AS bt
        JOIN Bubbles AS b ON b.user_id = bt.user_id AND b.bubble_id = bt.bubble_id
        WHERE bt.user_id = t.user_id AND bt.tag_id = t.tag_id AND b.is_deleted = 0
    )
ORDER BY t.tag_id;
