"""Create the jobs table in Neon PostgreSQL. Run once after setting DATABASE_URL in .env."""

import database

if __name__ == "__main__":
    database.connect_db()
    database.create_table()
    print("Done. Table 'jobs' is ready.")
