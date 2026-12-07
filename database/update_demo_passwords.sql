-- Update the five original demo records for the web edition.
-- The original credential values identify the rows to update.
USE bubble_diary_demo;

UPDATE Users
SET password_hash = 'BubbleDemo8'
WHERE (user_id, username, CAST(password_hash AS BINARY)) IN (
    (1, 'lin', _binary'$argon2id$v=19$m=65536,t=3,p=4$Fe2nhiSz3ETK/hwJpd7KAw$0hO/i0AFnVjjNCY0x5WchkA7qFR/wmPu7ssF+wAfJWY'),
    (2, 'mia', _binary'$argon2id$v=19$m=65536,t=3,p=4$bV4OLKh58ItYSitdQ+barw$ySjPMwJNsGHcxABr11IEIejPFohreEpP4SK8tvasvCk'),
    (3, 'kai', _binary'$argon2id$v=19$m=65536,t=3,p=4$UTZllh7pIl4H2IzgaZE3IQ$/OLoucdSffLmyPXSB0JwBKSiJpXYQhSY9KYr3wt7oYI'),
    (4, 'riley', _binary'$argon2id$v=19$m=65536,t=3,p=4$u+SNy6vWNYbCWDfxM2l/sg$ntwMaLrkHcETBw2RK0+dePE5LjANHfRua4aq6VExbqo'),
    (5, 'sam', _binary'$argon2id$v=19$m=65536,t=3,p=4$nUG0AzmzJoFave9fVo8Y6w$A4D9X86OoCfMe+iCTXlm6P9Hfz+94KwAsCx+NMVR7ss')
);

SELECT ROW_COUNT() AS updated_demo_accounts;
