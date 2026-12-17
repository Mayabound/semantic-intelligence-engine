from database import (
    connect_database,
    initialize_database,
    DATABASE_NAME,
    save_query,
    save_search_results
)


def main():

    # Establish database connection
    client = connect_database()

    if client is None:
        return

    try:

        # Select database
        db = client[DATABASE_NAME]

        # Ensure collections and indexes exist
        initialize_database(db)

        # Sample user query
        query = "renewable energy"

        # Sample NLP results
        nlp_result = {
            "keywords": ["renewable", "energy"],
            "nouns": ["energy"],
            "entities": []
        }

        # Sample expanded queries
        expanded_queries = [
            "renewable energy",
            "solar energy",
            "wind energy"
        ]

        # Sample ranked articles
        articles = [
            {
                "title": "Solar energy development",
                "description": "Research into solar technology.",
                "source": "Synthetic Test Source",
                "author": "Test Author",
                "published_date": "2026-12-16",
                "url": "https://example.com/solar",
                "category": ["technology"],
                "search_query": "solar energy",
                "relevance_score": 0.85
            },
            {
                "title": "Wind energy research",
                "description": "Development of efficient wind turbines.",
                "source": "Synthetic Test Source",
                "author": "Test Author",
                "published_date": "2026-12-16",
                "url": "https://example.com/wind",
                "category": ["technology"],
                "search_query": "wind energy",
                "relevance_score": 0.72
            }
        ]

        # Save the original query
        query_id = save_query(
            db,
            query,
            nlp_result,
            expanded_queries
        )

        print("\nQuery saved successfully.")
        print("Query ID:", query_id)

        # Save articles and search results
        saved_count = save_search_results(
            db,
            query_id,
            articles
        )

        print("\nSearch results saved:", saved_count)

        # Display database statistics
        print("\nDatabase Statistics:")

        print("Total queries:",
              db["queries"].count_documents({}))

        print("Total unique articles:",
              db["articles"].count_documents({}))

        print("Total search results:",
              db["search_results"].count_documents({}))

    finally:

        # Close database connection
        client.close()

        print("\nDatabase connection closed.")


if __name__ == "__main__":
    main()