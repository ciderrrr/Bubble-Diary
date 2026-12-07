"""Verify the 21 demo queries and two report queries on a fresh database."""

from pathlib import Path
import re

from app import create_app, db


SQL_DIR = Path(__file__).resolve().parents[1] / "database" / "scripts"
QUERY_FILES = {
    "08_basic_queries.sql": 6,
    "09_set_operator_queries.sql": 3,
    "10_join_queries.sql": 5,
    "11_nested_queries.sql": 4,
    "12_group_by_queries.sql": 3,
}
EXPECTED_SEED_COUNTS = {
    "Users": 5, "Bubbles": 10, "Tags": 9,
    "Bubble_Tags": 10, "User_Settings": 5, "Theme_Presets": 7,
}


def main():
    app = create_app()
    with app.app_context():
        for table, expected in EXPECTED_SEED_COUNTS.items():
            actual = db.one(f"SELECT COUNT(*) AS n FROM {table}")["n"]
            assert actual == expected, (table, actual, expected)
        column_count = db.one(
            """SELECT COUNT(*) AS n FROM information_schema.COLUMNS
               WHERE table_schema = DATABASE() AND table_name IN (%s, %s, %s, %s, %s, %s)""",
            tuple(EXPECTED_SEED_COUNTS),
        )["n"]
        assert column_count == 40, column_count

        query_results = {}
        for name, expected in QUERY_FILES.items():
            script = (SQL_DIR / name).read_text(encoding="utf-8")
            query_ids = re.findall(r"^-- (Q[0-9]{2}) \|", script, re.MULTILINE)
            with db.connection().cursor(dictionary=True) as cursor:
                cursor.execute(script)
                result_sets = []
                while True:
                    if cursor.with_rows:
                        result_sets.append(cursor.fetchall())
                    if not cursor.nextset():
                        break
            assert len(query_ids) == len(result_sets) == expected, name
            for query_id, rows in zip(query_ids, result_sets, strict=True):
                assert 1 <= len(rows) <= 10, (query_id, len(rows))
                query_results[query_id] = rows

        assert list(query_results) == [f"Q{i:02}" for i in range(1, 22)]
        assert any(row["tag_id"] is None for row in query_results["Q12"]), "Q12 lost untagged bubbles"
        assert any(row["bubble_count"] == 0 for row in query_results["Q13"]), "Q13 lost unused tags"
        assert any(row["username"] == "sam" and row["bubble_count"] == 0 for row in query_results["Q14"])
        expected_sets = {"Q07": {1, 2, 4}, "Q08": {1}, "Q09": {2, 5, 6, 7}}
        for query_id, known_bubbles in expected_sets.items():
            assert known_bubbles == {row["bubble_id"] for row in query_results[query_id]}, query_id
        join_script = (SQL_DIR / "10_join_queries.sql").read_text(encoding="utf-8")
        sql_only = re.sub(r"--[^\n]*", "", join_script)
        assert len(re.findall(r"\b(?:LEFT|RIGHT)\s+OUTER\s+JOIN\b", sql_only)) == 3
        print("PASS: six tables, 40 columns, 46 sample rows and all 21 query results")
        print("PASS: five JOIN examples, including three OUTER JOIN examples with unmatched rows")

        with db.connection().cursor(dictionary=True) as cursor:
            cursor.execute((SQL_DIR / "16_report_queries.sql").read_text(encoding="utf-8"))
            report_sets = []
            while True:
                if cursor.with_rows:
                    report_sets.append(cursor.fetchall())
                if not cursor.nextset():
                    break
        assert all(1 <= len(rows) <= 10 for rows in report_sets)
        days, (totals,), entries, tags = report_sets
        assert len(days) == 8 and totals["record_days"] <= 8
        assert sum(row["bubble_count"] for row in days) == len(entries) == totals["total_bubbles"]
        assert sum(row["favorite_count"] for row in days) == totals["total_favorites"]
        assert any(row["bubble_count"] == 0 for row in tags)
        print("PASS: activity details and totals agree; tag usage includes zero-count tags")


if __name__ == "__main__":
    main()
