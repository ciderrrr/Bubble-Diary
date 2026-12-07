-- Upgrade legacy demo accounts while preserving their documented password.
-- For all legacy accounts, use Flask's migrate-passwords command.
USE bubble_diary;

START TRANSACTION;
UPDATE Users SET password_hash = '$argon2id$v=19$m=65536,t=3,p=4$hm1lPAH+eKjl2BknhY+LOA$zZBTlPcCNQBzsEUSVTsPI21fNdlsrXwMM15e9RQi96A'
WHERE user_id = 1 AND username = 'lin'
    AND CAST(password_hash AS BINARY) = _binary'BubbleDemo8';
UPDATE Users SET password_hash = '$argon2id$v=19$m=65536,t=3,p=4$aZ9srjodxrLp9TGVYyqzKA$YrCX1a6GMSaNhyxM/yQq7ykbAtVabzvh+n/n1IN2KX8'
WHERE user_id = 2 AND username = 'mia'
    AND CAST(password_hash AS BINARY) = _binary'BubbleDemo8';
UPDATE Users SET password_hash = '$argon2id$v=19$m=65536,t=3,p=4$WV5kMFF3liAn8J0Xps7B2g$jt8se6/kuDAtGZ6DhRiEa3dfBfkhpvtxmekwFPV0uRA'
WHERE user_id = 3 AND username = 'kai'
    AND CAST(password_hash AS BINARY) = _binary'BubbleDemo8';
UPDATE Users SET password_hash = '$argon2id$v=19$m=65536,t=3,p=4$yfe87u6ZmCU4Uxsk4rFleg$v9PGSlo3nzJ/0qUW+RVE9awqSGqG4q8ZC7SZFmoJ264'
WHERE user_id = 4 AND username = 'riley'
    AND CAST(password_hash AS BINARY) = _binary'BubbleDemo8';
UPDATE Users SET password_hash = '$argon2id$v=19$m=65536,t=3,p=4$nGfwm2+6ClGo0r3VrH8veg$ep0YQ9Eu9/MgmVfB6gMtEv/bSnMJ83RBFdMDowdAG5I'
WHERE user_id = 5 AND username = 'sam'
    AND CAST(password_hash AS BINARY) = _binary'BubbleDemo8';
COMMIT;
