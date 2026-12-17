from datetime import datetime, timezone
from threading import Lock

from fastapi import FastAPI, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from bson import ObjectId
from pymongo.errors import PyMongoError

from search_service import execute_search
from database import connect_database, DATABASE_NAME


# Initialize FastAPI application
app = FastAPI(
    title="Semantic Intelligence Engine",
    description=(
        "A multi-source information retrieval and "
        "evidence-based AI analysis system."
    ),
    version="1.0.0"
)


# Prevent simultaneous expensive search executions
search_lock = Lock()


# Define the expected search request structure
class SearchRequest(BaseModel):

    query: str = Field(
        min_length=1,
        max_length=500
    )


# Convert MongoDB data into JSON-compatible data
def serialize_document(document):

    return jsonable_encoder(
        document,
        custom_encoder={
            ObjectId: str,
            datetime: lambda value: (
                value.replace(tzinfo=timezone.utc)
                if value.tzinfo is None
                else value
            ).isoformat()
        }
    )


# Root endpoint
@app.get("/")
def root():

    return {
        "application": "Semantic Intelligence Engine",
        "version": "1.0.0",
        "status": "running",
        "documentation": "/docs"
    }


# Backend health endpoint
@app.get("/health")
def health():

    return {
        "status": "healthy",
        "service": "FastAPI backend"
    }


# Main search endpoint
@app.post("/search")
def search(request: SearchRequest):

    query = request.query.strip()

    # Reject empty queries
    if not query:

        raise HTTPException(
            status_code=400,
            detail="Please enter a valid query."
        )

    # Avoid running multiple LLM searches simultaneously
    if not search_lock.acquire(blocking=False):

        raise HTTPException(
            status_code=429,
            detail="Another search is currently being processed."
        )

    try:

        # Execute the search pipeline
        result = execute_search(query)

        return result

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        print("Search execution failed:", type(error).__name__)

        raise HTTPException(
            status_code=500,
            detail="Search execution failed."
        )

    finally:

        # Release the search lock
        search_lock.release()


# Retrieve previous searches
@app.get("/history")
def get_history(
    limit: int = Query(default=10, ge=1, le=100)
):

    client = connect_database()

    if client is None:

        raise HTTPException(
            status_code=503,
            detail="Database unavailable."
        )

    try:

        db = client[DATABASE_NAME]

        # Retrieve recent searches in descending date order
        documents = list(
            db["queries"]
            .find(
                {},
                {
                    "query": 1,
                    "created_at": 1
                }
            )
            .sort("created_at", -1)
            .limit(limit)
        )

        return {
            "count": len(documents),
            "history": serialize_document(documents)
        }

    except PyMongoError:

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve search history."
        )

    finally:

        client.close()


# Retrieve a specific search and its saved AI response
@app.get("/history/{query_id}")
def get_search_details(query_id: str):

    # Validate MongoDB ObjectId
    if not ObjectId.is_valid(query_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid query ID."
        )

    client = connect_database()

    if client is None:

        raise HTTPException(
            status_code=503,
            detail="Database unavailable."
        )

    try:

        db = client[DATABASE_NAME]

        object_id = ObjectId(query_id)

        # Retrieve original search document
        query_document = db["queries"].find_one(
            {"_id": object_id}
        )

        if query_document is None:

            raise HTTPException(
                status_code=404,
                detail="Search not found."
            )

        # Retrieve associated AI response
        response_document = db["responses"].find_one(
            {"query_id": object_id}
        )

        return {
            "query": serialize_document(query_document),
            "response": serialize_document(response_document)
        }

    except PyMongoError:

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve search details."
        )

    finally:

        client.close()