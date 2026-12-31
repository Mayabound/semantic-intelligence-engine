import os
from dotenv import load_dotenv
from pymongo import MongoClient, ReturnDocument
from pymongo.errors import PyMongoError
from datetime import datetime, timezone
from urllib.parse import urlparse

# Load environment variables
load_dotenv()

# Retrieve database configuration
MONGODB_URI: str = (os.getenv("MONGODB_URI") or "").strip()
DATABASE_NAME: str = (os.getenv("MONGODB_DATABASE") or "").strip()


# Function to establish a database connection
def connect_database():

    # Validate database configuration
    if not MONGODB_URI or not DATABASE_NAME:

        print("Database configuration is missing.")
        return None

    client = None

    try:

        # Create MongoDB client
        client = MongoClient(
            MONGODB_URI,
            serverSelectionTimeoutMS=5000
        )

        # Verify the database connection
        client.admin.command("ping")

        print("MongoDB connected successfully.")

        return client

    except PyMongoError as error:

        print("Database connection failed:", type(error).__name__)

        if client is not None:
            client.close()

        return None


# Initialize the project database and its indexes
def initialize_database(db):

    # Select project collections
    queries = db["queries"]
    articles = db["articles"]
    search_results = db["search_results"]
    responses = db["responses"]

    # Index queries by creation timestamp
    queries.create_index("created_at")

    # Prevent duplicate article URLs
    articles.create_index("url", unique=True)

    # Prevent duplicate query-article relationships
    search_results.create_index(
        [
            ("query_id", 1),
            ("article_id", 1)
        ],
        unique=True
    )

    # Index responses by their associated query
    responses.create_index("query_id")

    print("Database initialized successfully.")
    print("Collections and indexes configured.")


# Function to store the original search query
def save_query(db, query, nlp_result, expanded_queries):

    query_document = {
        "query": query,
        "keywords": nlp_result["keywords"],
        "nouns": nlp_result["nouns"],
        "entities": nlp_result["entities"],
        "expanded_queries": expanded_queries,
        "created_at": datetime.now(timezone.utc)
    }

    # Insert query into MongoDB
    result = db["queries"].insert_one(query_document)

    # Return the unique query ID
    return result.inserted_id


# Function to store an article without duplication
def save_article(db, article):

    # Extract article-specific information
    article_document = {
        "title": article.get("title"),
        "description": article.get("description"),
        "source": article.get("source"),
        "author": article.get("author"),
        "published_date": article.get("published_date"),
        "url": article.get("url"),
        "category": article.get("category")
    }

    # Validate article URL
    if not article_document["url"]:
        raise ValueError("Article URL is missing.")

    # Update existing article or insert a new article
    stored_article = db["articles"].find_one_and_update(
        {"url": article_document["url"]},
        {
            "$set": article_document,
            "$setOnInsert": {
                "created_at": datetime.now(timezone.utc)
            }
        },
        upsert=True,
        return_document=ReturnDocument.AFTER
    )

    # Return the unique article ID
    return stored_article["_id"]


# Function to store search results and relevance scores
def save_search_results(db, query_id, articles):

    saved_count = 0

    for rank, article in enumerate(articles, start=1):

        # Save article and retrieve its ID
        article_id = save_article(db, article)

        # Establish relationship between query and article
        search_document = {
            "query_id": query_id,
            "article_id": article_id,
            "search_query": article.get("search_query"),
            "relevance_score": article["relevance_score"],
            "rank": rank
        }

        # Prevent duplicate query-article relationships
        db["search_results"].update_one(
            {
                "query_id": query_id,
                "article_id": article_id
            },
            {"$set": search_document},
            upsert=True
        )

        saved_count += 1

    return saved_count


# Function to check response storage eligibility
def can_store_response(rag_result):

    # Only consider successful generations
    if rag_result.get("status") != "success":
        return False

    # Verify citation validation
    validation = rag_result.get("citation_validation") or {}

    if validation.get("is_valid") is not True:
        return False

    # Verify generated response
    generated_response = rag_result.get("response")

    if not isinstance(generated_response, str):
        return False

    if not generated_response.strip():
        return False

    # Retrieve evidence provider
    provider = rag_result.get("evidence_provider")

    # Allow only supported evidence providers
    if provider not in [
        "Federal Register",
        "Tavily Web Search"
    ]:
        return False

    # Check configuration for web-derived summary storage
    if provider == "Tavily Web Search":

        web_storage_enabled = (
            (os.getenv("STORE_WEB_RESPONSES") or "false").strip().lower() == "true"
        )

        if not web_storage_enabled:
            return False

    # Verify that evidence and citations exist
    sources = rag_result.get("sources") or {}
    cited_sources = rag_result.get("cited_sources") or {}

    if not sources or not cited_sources:
        return False

    # Validate original evidence URLs
    for source in sources.values():

        url = source.get("url") or ""

        try:

            parsed_url = urlparse(url)

        except ValueError:

            return False

        if parsed_url.scheme not in ["http", "https"]:
            return False

        if not parsed_url.hostname:
            return False

        # Check government source identity
        if provider == "Federal Register":

            if source.get("source") != "Federal Register":
                return False

            if parsed_url.hostname != "www.federalregister.gov":
                return False

        # Check publisher identity for web evidence
        if provider == "Tavily Web Search":

            if source.get("source") != parsed_url.hostname:
                return False

    # Verify that cited sources match the evidence mapping
    for source_id, source in cited_sources.items():

        if source_id not in sources:
            return False

        if source != sources[source_id]:
            return False

    return True


# Function to store validated AI-generated responses
def save_response(db, query_id, rag_result):

    # Check response storage eligibility
    if not can_store_response(rag_result):

        print("Response is not eligible for storage.")

        return None

    # Verify that the associated query exists
    if db["queries"].find_one({"_id": query_id}) is None:

        raise ValueError("Associated query does not exist.")

    # Extract the generated AI response
    generated_response = rag_result["response"]

    # Prepare validated citation information
    citations = []

    cited_sources = rag_result["cited_sources"]

    # Convert validated sources into citation documents
    for source_id, source in cited_sources.items():

        citations.append({
            "source_id": source_id,

            "title": source.get("title"),

            "source": source.get("source"),

            "url": source.get("url"),

            "published_date": source.get(
                "published_date"
            ),

            "semantic_score": source.get(
                "semantic_score"
            ),

            "provider_score": source.get(
                "provider_score"
            ),

            "title_relevance": source.get(
                "title_relevance"
            ),

            "selection_score": source.get(
                "selection_score"
            ),

            "age_days": source.get(
                "age_days"
            ),

            "date_status": source.get(
                "date_status"
            ),

            "source_class": source.get(
                "source_class"
            ),

            "selection_reason": source.get(
                "selection_reason"
            )
        })

    # Construct the response document
    response_document = {
        "query_id": query_id,

        "response": generated_response,

        "citations": citations,

        "citation_count": len(citations),

        "source_count": rag_result.get(
            "source_count",
            0
        ),

        "model": rag_result.get("model"),

        "status": rag_result.get("status"),

        "citation_validated": True,

        "evidence_provider": rag_result[
            "evidence_provider"
        ],

        # Store evidence selection requirements
        "evidence_policy": rag_result.get(
            "evidence_policy",
            {}
        ),

        # Store evidence filtering statistics
        "evidence_statistics": rag_result.get(
            "evidence_statistics",
            {}
        ),

        # Store the number of generation attempts
        "generation_attempts": rag_result.get(
            "generation_attempts",
            0
        ),

        "updated_at": datetime.now(timezone.utc)
    }

    # Store one AI response per search execution
    stored_response = db["responses"].find_one_and_update(
        {"_id": query_id},
        {
            "$set": response_document,
            "$setOnInsert": {
                "created_at": datetime.now(timezone.utc)
            }
        },
        upsert=True,
        return_document=ReturnDocument.AFTER
    )

    # Return the stored response ID
    return stored_response["_id"]


# Function to test database connectivity independently
if __name__ == "__main__":

    client = connect_database()

    if client is not None:

        try:

            # Select project database
            db = client[DATABASE_NAME]

            print("Database selected:", db.name)

            # Initialize collections and indexes
            initialize_database(db)

            # Display available collections
            print("\nAvailable collections:")

            for collection in db.list_collection_names():

                print(collection)

        except PyMongoError as error:

            print("Database initialization failed:", error)

        finally:

            # Close the database connection
            client.close()

            print("\nDatabase connection closed.")