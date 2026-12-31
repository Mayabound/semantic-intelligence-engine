"""Local HTTP interface for the Semantic Intelligence Engine."""

import logging
from contextlib import contextmanager
from datetime import datetime, timezone
from threading import Lock

from bson import ObjectId
from fastapi import FastAPI, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from pymongo.errors import PyMongoError

from .database import DATABASE_NAME, connect_database
from .search_service import execute_search

app = FastAPI(
    title="Semantic Intelligence Engine",
    description="Search the web with Tavily and find related YouTube videos.",
    version="2.0.0",
)
search_lock = Lock()
logger = logging.getLogger(__name__)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


def _iso_date(value):
    # MongoDB may return UTC timestamps without a timezone.
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def serialize_document(document):
    return jsonable_encoder(document, custom_encoder={ObjectId: str, datetime: _iso_date})


@contextmanager
def history_database():
    """Close the MongoDB client even if a history lookup fails."""
    client = None
    try:
        client = connect_database()
        if client is None:
            raise HTTPException(503, "Database unavailable.")
        yield client[DATABASE_NAME]
    except PyMongoError as error:
        raise HTTPException(503, "Unable to read search history.") from error
    finally:
        if client is not None:
            client.close()


@app.get("/")
def root():
    return {
        "application": app.title,
        "version": app.version,
        "status": "running",
        "documentation": "/docs",
    }


@app.get("/health")
def health():
    """Check that the API is running without calling external services."""
    return {"status": "healthy", "service": "FastAPI backend"}


@app.post("/search")
def search(request: SearchRequest):
    query = request.query.strip()
    if not query:
        raise HTTPException(400, "Please enter a valid query.")

    # Limit each server process to one active search.
    if not search_lock.acquire(blocking=False):
        raise HTTPException(429, "Another search is currently being processed.")

    try:
        return serialize_document(execute_search(query))
    except ValueError as error:
        raise HTTPException(400, "Invalid search request.") from error
    except Exception as error:
        logger.error("Search failed (%s).", type(error).__name__)
        raise HTTPException(500, "Search execution failed.") from error
    finally:
        search_lock.release()


@app.get("/history")
def get_history(limit: int = Query(default=10, ge=1, le=100)):
    with history_database() as db:
        records = list(
            db["queries"]
            .find({}, {"query": 1, "created_at": 1})
            .sort("created_at", -1)
            .limit(limit)
        )
    return {"count": len(records), "history": serialize_document(records)}


@app.get("/history/{query_id}")
def get_search_details(query_id: str):
    if not ObjectId.is_valid(query_id):
        raise HTTPException(400, "Invalid query ID.")

    object_id = ObjectId(query_id)
    with history_database() as db:
        query = db["queries"].find_one({"_id": object_id})
        if query is None:
            raise HTTPException(404, "Search not found.")
        # A saved query can have no response if storage was skipped.
        response = db["responses"].find_one({"query_id": object_id})

    return serialize_document({"query": query, "response": response})
