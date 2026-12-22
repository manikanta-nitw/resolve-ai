from pathlib import Path
from connection import get_connection

schema_file = Path(__file__).with_name("schema.sql")

sql = schema_file.read_text(encoding="utf-8")

with get_connection() as conn:

    conn.execute(sql)

    print("Database schema created successfully!")

    tables = conn.execute("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        ORDER BY table_name;
    """).fetchall()

    print("\nAvailable tables:")

    for table in tables:
        print("-", table[0])