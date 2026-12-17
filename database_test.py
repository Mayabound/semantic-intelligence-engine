from database import connect_database, DATABASE_NAME

# Establish database connection
client = connect_database()

if client is not None:

    # Select database
    db = client[DATABASE_NAME]

    # Select collection
    collection = db["test_articles"]

    # Create a unique index for article URLs
    collection.create_index("url", unique=True)

    print("Unique URL index created.")

    # Sample article for database testing
    article = {
        "title": "Renewable energy development",
        "description": "Research into solar energy technology.",
        "source": "Test Source",
        "url": "https://example.com/energy",
        "relevance_score": 0.95
    }

    # Update existing document or insert a new document
    result = collection.update_one(
        {"url": article["url"]},
        {"$set": article},
        upsert=True
    )

    # Check whether a new document was inserted
    if result.upserted_id is not None:

        print("New document inserted.")
        print("Document ID:", result.upserted_id)

    else:

        print("Existing document found.")
        print("Documents matched:", result.matched_count)
        print("Documents modified:", result.modified_count)

    # Retrieve the stored document
    document = collection.find_one({
        "url": article["url"]
    })

    print("\nRetrieved Document:")
    print(document)

    # Count total documents in the collection
    print("\nTotal documents:",
          collection.count_documents({}))

    # Close database connection
    client.close()