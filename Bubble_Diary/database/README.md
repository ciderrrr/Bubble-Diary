# Bubble Diary database

The bubble_diary schema uses InnoDB, utf8mb4, and UTC. Its six tables contain 40 columns. The sample includes 5 users, 50 bubbles, 35 tags, 100 bubble-tag links, 5 user settings rows, and 7 theme presets. The User_Settings primary key and explicit UNIQUE constraint both enforce one settings row per user.

## Initialize the schema

Use MySQL 8.0.31 or later. Connect with MySQL Workbench and run all of bubble_diary_full.sql, or use the command below. The installation account needs privileges to create the database, views, stored programs, triggers, and event.

~~~sh
mysql --default-character-set=utf8mb4 -u root -p < database/bubble_diary_full.sql
~~~

Use [bubble_diary_full.sql](bubble_diary_full.sql) on an empty schema. It installs the schema objects, inserts samples, and runs 21 demo queries plus the two reports. The historical trash samples retain their original tag links because step 03 loads them before step 04 installs the triggers.

| Files | Purpose |
| --- | --- |
| scripts/01–04 | Create the schema and six tables, load samples, and install three triggers |
| scripts/05–07 | Install four views, three procedures including the cursor, and the daily event |
| scripts/08–12 | Demonstrate basic, set operator, JOIN, nested, and grouping queries |
| tests/13–15 | Run cursor, transaction, and constraint tests on an initialized development schema |
| scripts/16 | Query bubble activity and tag usage with an inclusive UTC date range |

Files in `scripts` are the sources for the combined script. After updating a source, run `python database/build_bundle.py` from the project directory.

For an older schema that lacks the explicit UNIQUE constraint expected by the grading checklist, use [add_user_settings_unique.sql](add_user_settings_unique.sql) if it is needed. The primary key already enforces uniqueness.

Use [update_demo_passwords.sql](update_demo_passwords.sql) to hash the original five demo accounts if they still store the documented legacy value. To upgrade every legacy account, use Flask's `migrate-passwords` command.

## JOIN queries

| ID | Type | Expected result on sample data |
| --- | --- | --- |
| Q10 | INNER JOIN | Active bubbles and their owner |
| Q11 | INNER JOIN | Each active bubble and its tags |
| Q12 | LEFT OUTER JOIN | The untagged bubble has a NULL tag ID |
| Q13 | RIGHT OUTER JOIN | The unused Rainy Days tag has a count of 0 |
| Q14 | LEFT OUTER JOIN | Sam has zero active bubbles |

The grading subset consists of Q10, Q12, and Q13. The team target uses all five [JOIN examples](scripts/10_join_queries.sql) and 21 main queries. Script 09 uses EXCEPT, the MySQL set difference operator corresponding to MINUS. Queries that aggregate across users are for the course demo. The application scopes diary, trash, and report access to the signed-in user.

## Scheduler and SQL tests

The app moves entries to Trash with a soft delete. The database trigger assigns a UTC deletion timestamp. Restore is available until 30 days have elapsed. The permanent actions remove the bubble and cascade to its tag links.

The cursor in sp_purge_expired_bubbles visits expired trash rows. The ev_daily_trash_cleanup event runs daily, beginning a day after installation. Docker Compose enables the MySQL event scheduler. With a manual installation, an administrator can check SHOW VARIABLES LIKE 'event_scheduler' and enable it with SET GLOBAL event_scheduler = ON.

Run the three files in `database/tests` on an initialized development database. They verify the expected outcomes and roll back their fixture writes. With Docker Compose, run the following from the project directory.

~~~sh
for script in database/tests/*.sql; do
  docker compose exec -T db sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql --default-character-set=utf8mb4 -u root "$MYSQL_DATABASE"' < "$script" || exit "$?"
done
~~~

The application suite covers T08, T09, and T45–T52. Check the initial row counts before the event removes expired entries and their tag links.
