
from database import get_connection

tables = [
    "incidents",
    "ai_assessments",
    "llm_assessments",
    "incident_updates",
    "users",
    "points_ledger"
]

with get_connection() as conn:
    for table in tables:
        print(f"\n{'=' * 50}")
        print(f"TABLE: {table}")
        print("=" * 50)

        columns = conn.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()

        for column in columns:
            print(
                f"{column['name']} "
                f"({column['type']})"
            )
