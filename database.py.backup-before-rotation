import os
import psycopg2
from psycopg2.extras import RealDictCursor

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://stuff_db_zadt_user:E4mWmhLIJUzRZUdQBcJqECH2kfpifmWo@dpg-dcpltrd6e07s73ec7eog-a/stuff_db_zadt").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

def get_conn():
    if not DATABASE_URL:
        return None
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)

def init_db():
    conn = get_conn()
    if not conn:
        return
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS products (
                        id TEXT PRIMARY KEY,
                        data JSONB NOT NULL
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS orders (
                        order_id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        data JSONB NOT NULL
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS biometric_keys (
                        user_id TEXT PRIMARY KEY,
                        public_key_pem TEXT NOT NULL
                    );
                """)
    finally:
        conn.close()
