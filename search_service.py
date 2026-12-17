import re

from pymongo.errors import PyMongoError

from nlp_processor import process_query
from query_expander import expand_query
from intent_classifier import classify_intent
from multi_source_retriever import retrieve_all_sources
from data_cleaner import clean_articles
from relevance_ranker import rank_articles
from live_rag import generate_live_rag
from web_retriever import generate_web_rag

from database import (
    connect_database,
    initialize_database,
    DATABASE_NAME,
    save_query,
    save_response,
    can_store_response
)


# Function to execute the complete search pipeline
def execute_search(query):

    query = query.strip()  ##inpuy cleaning

    if not query:
        raise ValueError("Please enter a valid query.")

    if len(query) > 500:
        raise ValueError("Query cannot exceed 500 characters.")

    # Process the original user query
    result = process_query(query) #to end user input to the nlp module for the processing and stores it in result

    # Detect search intent
    print("\nDetecting search intent...")

    intent_result = classify_intent(query)

    search_intent = intent_result["intent"]

    search_topic = intent_result["search_topic"]

    print("Detected intent:", search_intent)

    print(
        "Classification method:",
        intent_result["classification_method"]
    )

    print("Selected web search topic:", search_topic)

    print(
        "Freshness required:",
        intent_result["freshness_required"]
    )

    # Generate intelligent search queries
    expanded_queries = expand_query(
        query,
        result["nouns"],
        limit=5,
        intent=search_intent
    )

    print("\nExpanded Search Queries:")

    for search_query in expanded_queries:

        print(search_query)

    # Retrieve news and social media information
    source_results = retrieve_all_sources(
        query,
        expanded_queries,
        max_queries=5,
        news_limit=10,
        youtube_limit=15,
        youtube_days=7,
        bluesky_limit=15,
        mastodon_limit=15,
        social_days=7
    )

    # Extract individual provider results
    news_result = source_results["news"]

    youtube_results = source_results["youtube"]

    bluesky_result = source_results["bluesky"]

    mastodon_result = source_results["mastodon"]

    articles = news_result["articles"]

    # Clean retrieved news articles
    cleaning_result = clean_articles(articles)

    articles = cleaning_result["articles"]

    # Store article count before relevance filtering
    before_ranking = len(articles)

    # Filter and rank articles using cosine similarity
    articles = rank_articles(
        query,
        articles,
        threshold=0.35
    )

    removed_articles = before_ranking - len(articles)

    # Display social media retrieval statistics
    print("\nSocial Media Retrieval:")

    print("YouTube videos:", len(youtube_results))

    print(
        "Bluesky posts:",
        len(bluesky_result["posts"])
    )

    print(
        "Mastodon posts:",
        len(mastodon_result["posts"])
    )

    # Generate AI response using web evidence
    print("\nStarting intent-aware RAG generation...")

    rag_result = generate_web_rag(
        query,
        topic=search_topic,
        expanded_queries=expanded_queries,
        max_web_queries=2,
        web_limit=10,
        intent=search_intent
    )

    evidence_provider = "Tavily Web Search"

    # Determine whether US official publications are appropriate
    official_context = bool(
        re.search(
            r"\b(federal register|united states|"
            r"USA|US federal)\b|\bU\.S\.",
            query,
            re.IGNORECASE
        )
    )

    regulatory_context = bool(
        re.search(
            r"\b(regulations?|rules?|standards?|"
            r"polic(?:y|ies)|federal register)\b",
            query,
            re.IGNORECASE
        )
    )

    # Use official publications as a conditional fallback
    if (
        rag_result["status"] == "insufficient_evidence"
        and official_context
        and regulatory_context
        and not intent_result["freshness_required"]
    ):

        print("\nWeb evidence insufficient.")
        print("Trying official publications...")

        rag_result = generate_live_rag(query)

        evidence_provider = "Federal Register"

    # Record the actual evidence provider
    rag_result["evidence_provider"] = evidence_provider

    # Display evidence statistics
    print("\nFinal Evidence Statistics:")

    for key, value in rag_result.get(
        "evidence_statistics", {}
    ).items():

        print(key, ":", value)

    # Determine storage eligibility
    storage_allowed = can_store_response(rag_result)

    query_id = None

    response_id = None

    database_status = "unavailable"

    # Establish MongoDB connection
    client = connect_database()

    if client is not None:

        try:

            db = client[DATABASE_NAME]

            initialize_database(db)

            # Save original query and NLP information
            query_id = save_query(
                db,
                query,
                result,
                expanded_queries
            )

            database_status = "query_saved"

            print("Query saved successfully.")

            # Save eligible web AI responses
            if storage_allowed:

                response_id = save_response(
                    db,
                    query_id,
                    rag_result
                )

                if response_id is not None:

                    database_status = "response_saved"

                    print("AI response saved successfully.")

            else:

                print("AI response storage skipped.")

            # Social posts and raw articles are not stored in MongoDB
            print("Raw article and social storage disabled.")

        except (PyMongoError, ValueError) as error:

            database_status = "storage_failed"

            print(
                "Database storage failed:",
                type(error).__name__
            )

        finally:

            client.close()

    # Calculate social media result counts
    bluesky_count = len(bluesky_result["posts"])

    mastodon_count = len(mastodon_result["posts"])

    social_count = (
        len(youtube_results)
        + bluesky_count
        + mastodon_count
    )

    # Construct structured search response
    search_response = {
        "query": query,

        "query_id": (
            str(query_id)
            if query_id is not None
            else None
        ),

        "response_id": (
            str(response_id)
            if response_id is not None
            else None
        ),

        "search_intent": intent_result,

        "nlp": {
            "keywords": result["keywords"],
            "nouns": result["nouns"],
            "entities": result["entities"]
        },

        "expanded_queries": expanded_queries,

        "ai": {
            "response": rag_result["response"],
            "status": rag_result["status"],
            "model": rag_result["model"],
            "citations": rag_result["cited_sources"],
            "citation_count": rag_result["citation_count"],
            "source_count": rag_result["source_count"],
            "evidence_provider": evidence_provider,
            "storage_allowed": storage_allowed,

            "generation_attempts": rag_result.get(
                "generation_attempts",
                0
            ),

            "evidence_policy": rag_result.get(
                "evidence_policy",
                {}
            ),

            "evidence_statistics": rag_result.get(
                "evidence_statistics",
                {}
            )
        },

        # Separate news and social provider results
        "news": articles,

        "youtube": youtube_results,

        "bluesky": bluesky_result,

        "mastodon": mastodon_result,

        "statistics": {
            "total_news_retrieved": news_result["total_retrieved"],

            "duplicates_removed": news_result["duplicate_count"],

            "missing_urls": news_result["missing_url_count"],

            "unique_articles": len(news_result["articles"]),

            "articles_discarded": cleaning_result["discarded_count"],

            "cleaned_articles": cleaning_result["cleaned_count"],

            "articles_before_ranking": before_ranking,

            "irrelevant_articles_removed": removed_articles,

            "relevant_articles": len(articles),

            "youtube_videos": len(youtube_results),

            "bluesky_posts": bluesky_count,

            "mastodon_posts": mastodon_count,

            "total_social_results": social_count,

            "total_displayed_results": (
                len(articles) + social_count
            )
        },

        "database": {
            "status": database_status,
            "query_saved": query_id is not None,
            "response_saved": response_id is not None
        },

        "providers": {
            "news": "Currents News API",
            "social_media": "YouTube Data API",
            "bluesky": "Bluesky AT Protocol API",
            "mastodon": "Mastodon REST API",
            "rag_evidence": evidence_provider
        }
    }

    return search_response