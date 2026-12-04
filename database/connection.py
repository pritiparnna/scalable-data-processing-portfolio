
import os
from pathlib import Path

import psycopg2
from dotenv import load_dotenv


# Load environment variables from project root
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def get_connection():
    """
    Establish a connection to the PostgreSQL database.
    """

    connection = psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )

    return connection


def test_connection():

    connection = None

    try:
        connection = get_connection()

        with connection.cursor() as cursor:

            cursor.execute("SELECT version();")
            version = cursor.fetchone()[0]

            cursor.execute(
                "SELECT current_database(), current_user;"
            )

            database, user = cursor.fetchone()

            print("Database connection successful!")
            print(f"Database: {database}")
            print(f"User: {user}")
            print(f"PostgreSQL version: {version}")

    except psycopg2.Error as error:

        print(f"Database connection failed: {error}")
        raise

    finally:

        if connection is not None:
            connection.close()
            print("Database connection closed.")


if __name__ == "__main__":
    test_connection()
