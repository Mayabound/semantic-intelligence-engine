"""Test MongoDB storage helpers in a temporary, disposable database."""

from uuid import uuid4

from semantic_intelligence_engine.database import (
    DATABASE_NAME,
    connect_database,
    initialize_database,
    save_query,
    save_search_results,
)

def main():
    client = connect_database()
    if client is None:
        print("MongoDB storage test could not run.")
        return

    test_database_name = f"{DATABASE_NAME}_test_{uuid4().hex[:8]}"
    try:
        db = client[test_database_name]
        initialize_database(db)

        query = "renewable energy storage test"
        nlp_result = {
            "keywords": ["renewable", "energy"],
            "nouns": ["energy"],
            "entities": [],
        }
        expanded_queries = [
            query,
            "solar energy storage",
            "wind energy storage",
        ]
        articles = [
            {
                "title": "Solar energy development",
                "description": "Research into solar technology.",
                "source": "Synthetic Test Source",
                "author": "Test Author",
                "published_date": "2026-12-16",
                "url": "https://example.com/solar-storage-test",
                "category": ["technology"],
                "search_query": "solar energy storage",
                "relevance_score": 0.85,
            },
            {
                "title": "Wind energy research",
                "description": "Development of efficient wind turbines.",
                "source": "Synthetic Test Source",
                "author": "Test Author",
                "published_date": "2026-12-16",
                "url": "https://example.com/wind-storage-test",
                "category": ["technology"],
                "search_query": "wind energy storage",
                "relevance_score": 0.72,
            },
        ]

        query_id = save_query(db, query, nlp_result, expanded_queries)
        saved_count = save_search_results(db, query_id, articles)

        assert saved_count == len(articles)
        assert db["queries"].count_documents({"_id": query_id}) == 1
        assert db["articles"].count_documents({}) == len(articles)
        assert db["search_results"].count_documents({"query_id": query_id}) == len(articles)

        print("MongoDB query and article storage tests passed.")
        print("Saved queries:", db["queries"].count_documents({}))
        print("Saved articles:", db["articles"].count_documents({}))
        print("Saved relationships:", db["search_results"].count_documents({}))
    finally:
        client.drop_database(test_database_name)
        client.close()
        print("Temporary test database removed; connection closed.")


if __name__ == "__main__":
    main()
