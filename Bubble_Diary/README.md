# Bubble Diary

Bubble Diary is a diary application built with Python, Flask, and MySQL for CPS3740. The diary opens in Bubble view by default and can switch to List view.

Drag a bubble in any direction to stretch it and place it on the board. If its landing spot overlaps another bubble, that bubble moves to nearby free space. Positions are saved for the current account in this browser. Longer entries have larger bubbles. Tap or click a bubble to make it pop and open the entry. To arrange with a keyboard, focus a bubble and use Shift with the arrow keys. On a touchscreen, swipe the space between bubbles to scroll.

This package contains the database, application, and test code.

## Run locally with MySQL Workbench

1. Start MySQL Server 8.0.31 or later and connect in MySQL Workbench. For a first installation, open and run `database/bubble_diary_full.sql` on an empty schema. For an existing installation, use the existing `bubble_diary` schema.
2. Open the project folder in VS Code with Python 3.10 or later installed. Create a file named `.env` next to `requirements.txt`. Fill in your Workbench connection details.

~~~dotenv
BUBBLE_DB_HOST=127.0.0.1
BUBBLE_DB_PORT=3306
BUBBLE_DB_NAME=bubble_diary
BUBBLE_DB_USER=root
MYSQL_PASSWORD='your_mysql_password'
~~~

3. Run these commands in the VS Code PowerShell terminal.

~~~powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app run --port 3000
~~~

On macOS or Linux, use `python3 -m venv .venv` and `.venv/bin/python` for the Python executable. Flask creates a session key for each run when `BUBBLE_SECRET_KEY` is blank.

Open Bubble Diary in your browser. [Local application](http://127.0.0.1:3000/)

For Docker Compose, copy `.env.example` to `.env`, set the local MySQL passwords, and run `docker compose up -d --wait db` before starting Flask. The container uses port 3307 by default and loads the combined SQL on its first start. Later starts reuse the database volume.

The interface displays English field errors, confirmation dialogs, and dates. Enter diary filter dates as YYYY-MM-DD. Use the palette, custom picker, HEX field, or RGB sliders to set a bubble color.

## Try the demo

The sample accounts are lin, mia, kai, riley, and sam. The password for each is BubbleDemo8. Sam has an empty diary. You can also register a new account. Registration creates the user, settings row, and six starter tags in one transaction. Signing in opens My diary.

Passwords are stored using Argon2id. Existing accounts with a legacy password are upgraded when they next sign in. To upgrade every legacy account in one operation, stop old Flask processes and run `python -m flask --app app migrate-passwords` from the project directory with the project's virtual environment. The command keeps the original sign-in passwords, and upgraded accounts need to sign back in.

| Table | List | Single record form |
| --- | --- | --- |
| Users | Account → Demo users | Register, Account, or an entry in Demo users |
| Bubbles | Diary, List, or Trash | New bubble, Edit bubble, or read-only trash detail |
| Tags | Tags | New tag or Edit tag |
| Bubble_Tags | Edit bubble → Manage links | Add tag or open an existing link |
| User_Settings | Account → Demo settings | Settings or an entry in Demo settings |
| Theme_Presets | Settings → Theme library | Preset details or the demo admin editor |

To enable the controlled course demo, set BUBBLE_ADMIN_USERNAME=lin in .env before starting Flask. This enables the read-only user and settings lists and the theme editor for Lin. Other accounts see their own data and the active theme presets. Keep the demo credentials for local use. The theme setting tints the diary background and each bubble retains its own color.

Entry changes and tag changes save together. Concurrent edits are checked against the entry's update timestamp. The local Flask process keeps a form ticket for each new entry to prevent double saves.

Open an entry and choose **Move to Trash** to remove it from the diary while keeping its content and tags. Open **Trash** in the navigation to preview, restore within 30 days, delete an individual entry forever, or empty the trash. MySQL's daily event permanently removes entries that have spent at least 30 days in Trash. Check that the event scheduler is enabled with `SHOW VARIABLES LIKE 'event_scheduler'`.

Open **Reports** to view activity by day, week, month, or a custom UTC date range. Bubble activity includes dated entries, days with no entries, and totals. Tag usage includes unused tags and links back to the filtered diary.

## Queries and tests

The course JOIN file contains five queries, including three OUTER JOIN examples. The [database guide](database/README.md) identifies the three-query grading subset and lists the report queries and SQL test steps.

The exception tests cover invalid account and diary values, duplicated records, UTC date boundaries, access control, CSRF, expired forms, oversized requests, and retryable MySQL errors. They check stored rows after rejected writes and after a transaction rolls back.

Run these commands with the local database active. The app tests remove their own fixtures. The query check uses the 202 rows from a fresh seed before the scheduled cleanup runs.

~~~sh
python -m unittest discover -s tests -v
python -m tests.check_queries
node --test tests/test_bubble_layout.mjs
~~~
