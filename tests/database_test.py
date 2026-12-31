"""Smoke-test MongoDB connectivity using an isolated temporary database."""

from uuid import uuid4

from semantic_intelligence_engine.database import (
    DATABASE_NAME,
    connect_database,
)


def main():
    client = connect_database()
    if client is None:
        print("MongoDB connection test could not run.")
        return

    test_database_name = f"{DATABASE_NAME}_test_{uuid4().hex[:8]}"
    try:
        collection = client[test_database_name]["connection_test"]
        test_record = {
            "test_id": uuid4().hex,
            "message": "temporary connectivity test",
        }
        collection.insert_one(test_record)
        retrieved = collection.find_one({"test_id": test_record["test_id"]})
        assert retrieved is not None, "Inserted test record could not be retrieved."
        print("MongoDB connectivity and read/write test passed.")
    finally:
        client.drop_database(test_database_name)
        client.close()
        print("Temporary test database removed; connection closed.")


if __name__ == "__main__":
    main()
