"""Run a Tavily search and return related YouTube videos."""

import logging
from datetime import datetime, timezone

from pymongo.errors import PyMongoError
from requests.exceptions import RequestException

from .database import (
    DATABASE_NAME,
    can_store_response,
    connect_database,
    initialize_database,
    save_query,
    save_response,
)
from .intent_classifier import classify_intent
from .nlp_processor import process_query
from .query_expander import expand_query
from .social_retriever import retrieve_youtube
from .web_retriever import generate_web_rag

logger = logging.getLogger(__name__)


def _save_search(query, nlp, expanded_queries, web, storage_allowed):
    """Save query history and eligible web answers. Keep videos out of MongoDB."""
    client = None
    try:
        client = connect_database()
        if client is None:
            logger.warning("MongoDB unavailable. Search history was skipped.")
            return

        db = client[DATABASE_NAME]
        initialize_database(db)
        query_id = save_query(db, query, nlp, expanded_queries)

        if query_id is not None and storage_allowed:
            save_response(db, query_id, web)

    except (PyMongoError, ValueError) as error:
        logger.warning("Could not save search history (%s).", type(error).__name__)
    finally:
        if client is not None:
            client.close()


def execute_search(query):
    # Clean and validate the user's input.
    query = query.strip()
    if not query:
        raise ValueError("Please enter a valid query.")
    if len(query) > 500:
        raise ValueError("Query cannot exceed 500 characters.")

    searched_at = datetime.now(timezone.utc).isoformat()

    # Use the original query for intent detection and NLP.
    nlp = process_query(query)
    intent = classify_intent(query)
    expanded_queries = expand_query(
        query, nlp["nouns"], limit=5, intent=intent["intent"]
    )

    # Only Tavily web evidence feeds the answer and its citations.
    web = generate_web_rag(
        query,
        topic=intent["search_topic"],
        expanded_queries=expanded_queries,
        max_web_queries=2,
        web_limit=10,
        intent=intent["intent"],
    )
    web["evidence_provider"] = "Tavily Web Search"
    storage_allowed = can_store_response(web)
    _save_search(query, nlp, expanded_queries, web, storage_allowed)

    # Related videos are separate from the evidence used for the answer.
    try:
        videos = retrieve_youtube(query, limit=15, days=7)
    except RequestException as error:
        logger.warning("YouTube request failed (%s).", type(error).__name__)
        videos = []

    # file_output.py uses the status and storage flag when exporting the answer.
    return {
        "query": query,
        "searched_at": searched_at,
        "ai": {
            "response": web["response"],
            "status": web["status"],
            "citations": web["cited_sources"],
            "storage_allowed": storage_allowed,
        },
        "youtube": videos,
    }
