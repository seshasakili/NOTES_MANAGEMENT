import sqlite3
import os

# Path to sqlite database file
DB_PATH = os.path.join(os.path.dirname(__file__), 'notes.db')

CREATE_TABLES_SQL = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL,
        password TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        user_id INTEGER NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS password_resets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        token TEXT NOT NULL UNIQUE,
        user_id INTEGER NOT NULL,
        expires_at DATETIME NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
]


def create_database():
    """Create the sqlite database file and ensure tables exist."""
    # sqlite will create the file automatically when connecting.
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    # enforce foreign keys
    conn.execute('PRAGMA foreign_keys = ON')
    cursor = conn.cursor()

    for stmt in CREATE_TABLES_SQL:
        cursor.execute(stmt)

    conn.commit()
    cursor.close()
    conn.close()
    print(f"SQLite database initialized at {DB_PATH}")


if __name__ == '__main__':
    create_database()
