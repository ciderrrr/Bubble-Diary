-- Compact English sample data for the Bubble Diary demo.
USE bubble_diary_demo;
SET NAMES utf8mb4;
SET SESSION time_zone = '+00:00';
SET @sample_day = UTC_DATE() - INTERVAL 1 DAY;
START TRANSACTION;

INSERT INTO Users (user_id, username, nickname, email, password_hash, created_at) VALUES
    (1, 'lin', 'Lin', 'lin@bubble.example.com', 'BubbleDemo8', @sample_day - INTERVAL 4 DAY),
    (2, 'mia', 'Mia', 'mia@bubble.example.com', 'BubbleDemo8', @sample_day - INTERVAL 4 DAY),
    (3, 'kai', 'Kai', 'kai@bubble.example.com', 'BubbleDemo8', @sample_day - INTERVAL 4 DAY),
    (4, 'riley', 'Riley', 'riley@bubble.example.com', 'BubbleDemo8', @sample_day - INTERVAL 4 DAY),
    (5, 'sam', 'Sam', 'sam@bubble.example.com', 'BubbleDemo8', @sample_day - INTERVAL 4 DAY);

INSERT INTO Theme_Presets (theme_id, theme_name, hex_color) VALUES
    (1, 'Cream White', '#FFFDF5'),
    (2, 'Baby Pink', '#F6D7E0'),
    (3, 'Mint Green', '#D3ECD8'),
    (4, 'Lavender', '#E8DDF8'),
    (5, 'Sky Blue', '#D7E9FA'),
    (6, 'Warm Peach', '#FCE4D0'),
    (7, 'Soft Lilac', '#F2E4F4');

INSERT INTO User_Settings (user_id, theme_color, default_view, default_sort) VALUES
    (1, '#FFFDF5', 'Bubble', 'created_at'),
    (2, '#F6D7E0', 'Bubble', 'created_at'),
    (3, '#D3ECD8', 'List', 'created_at'),
    (4, '#E8DDF8', 'Bubble', 'updated_at'),
    (5, '#D7E9FA', 'Bubble', 'title');

INSERT INTO Tags (tag_id, user_id, tag_name, tag_color, created_at) VALUES
    (1, 1, 'Love', '#F4C2C2', @sample_day - INTERVAL 2 DAY),
    (2, 1, 'Friendship', '#C5BAEB', @sample_day - INTERVAL 2 DAY),
    (3, 1, 'Study', '#CDE8F6', @sample_day - INTERVAL 2 DAY),
    (4, 1, 'Food', '#F9DDBF', @sample_day - INTERVAL 2 DAY),
    (5, 1, 'Family', '#F7D9E6', @sample_day - INTERVAL 2 DAY),
    (6, 1, 'Rainy Days', '#D6E0EC', @sample_day - INTERVAL 2 DAY),
    (7, 2, 'Art', '#EADDF5', @sample_day - INTERVAL 2 DAY),
    (8, 3, 'Travel', '#D5EDDF', @sample_day - INTERVAL 2 DAY),
    (9, 4, 'Family', '#F7DCE7', @sample_day - INTERVAL 2 DAY);

INSERT INTO Bubbles (bubble_id, user_id, title, content, color, size, is_favorite, created_at) VALUES
    (1, 1, 'Morning Coffee', 'Coffee and notes with Mia.', '#F4C2C2', 'Small', 1, TIMESTAMP(@sample_day, '08:15:00')),
    (2, 1, 'Coffee Break', 'Coffee after the morning lecture.', '#E4DBF4', 'Small', 1, TIMESTAMP(@sample_day, '10:30:00')),
    (3, 1, 'Reading Notes', 'Read two chapters and marked the main ideas.', '#D5EAF7', 'Small', 0, TIMESTAMP(@sample_day, '12:00:00')),
    (4, 1, 'Garden Walk', 'A cool walk after class with Kai. The afternoon sky stayed clear.', '#DBEEDC', 'Medium', 0, TIMESTAMP(@sample_day - INTERVAL 1 DAY, '15:20:00')),
    (5, 1, 'Quiet Evening', 'Tea and a chapter before bed.', '#F1E0F3', 'Small', 1, TIMESTAMP(@sample_day - INTERVAL 1 DAY, '21:00:00')),
    (6, 1, 'Study Plan', 'Made a study plan for the database quiz.', '#D4E8F6', 'Small', 1, TIMESTAMP(@sample_day, '16:00:00')),
    (7, 1, 'Cafe Notes', 'Coffee, notes, and a clear plan.', '#F9E4D2', 'Small', 1, TIMESTAMP(@sample_day, '18:30:00')),
    (8, 2, 'Weekend Sketch', 'Finished a pencil sketch at home.', '#EADDF5', 'Small', 0, TIMESTAMP(@sample_day, '14:00:00')),
    (9, 3, 'Evening Walk', 'Walked along the river.', '#D5EDDF', 'Small', 0, TIMESTAMP(@sample_day, '17:00:00')),
    (10, 4, 'Family Dinner', 'We made soup and shared stories.', '#F7DCE7', 'Small', 1, TIMESTAMP(@sample_day, '19:00:00'));

INSERT INTO Bubble_Tags (bubble_id, tag_id, user_id, created_at) VALUES
    (1, 1, 1, TIMESTAMP(@sample_day, '08:15:00')),
    (1, 2, 1, TIMESTAMP(@sample_day, '08:15:00')),
    (2, 2, 1, TIMESTAMP(@sample_day, '10:30:00')),
    (3, 3, 1, TIMESTAMP(@sample_day, '12:00:00')),
    (4, 1, 1, TIMESTAMP(@sample_day - INTERVAL 1 DAY, '15:20:00')),
    (6, 3, 1, TIMESTAMP(@sample_day, '16:00:00')),
    (7, 4, 1, TIMESTAMP(@sample_day, '18:30:00')),
    (8, 7, 2, TIMESTAMP(@sample_day, '14:00:00')),
    (9, 8, 3, TIMESTAMP(@sample_day, '17:00:00')),
    (10, 9, 4, TIMESTAMP(@sample_day, '19:00:00'));

COMMIT;
