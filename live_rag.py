import requests
from datetime import date, timedelta

from data_cleaner import clean_articles
from relevance_ranker import rank_articles
from rag_engine import generate_rag_response


# Function to retrieve recent official government information
def retrieve_official_sources(query, limit=20, days=30):

    url = (
        "https://www.federalregister.gov"
        "/api/v1/documents.json"
    )

    # Calculate the publication date range
    start_date = date.today() - timedelta(days=days)

    # Configure API search parameters
    params = {
        "conditions[term]": query,
        "conditions[publication_date][gte]": (
            start_date.isoformat()
        ),
        "conditions[type][]": ["RULE", "PRORULE"],
        "per_page": limit,
        "order": "relevance",
        "fields[]": [
            "title",
            "abstract",
            "publication_date",
            "html_url",
            "agencies",
            "type"
        ]
    }

    try:

        # Retrieve official documents
        response = requests.get(
            url,
            params=params,
            timeout=30
        )

        print("Official API HTTP Status:", response.status_code)

        response.raise_for_status()

        # Convert JSON response into Python data
        data = response.json()

        articles = []

        # Extract document information
        for document in data.get("results", []):

            title = document.get("title") or ""
            description = document.get("abstract") or ""
            article_url = document.get("html_url") or ""

            # Skip documents without usable evidence
            if not description or not article_url:
                continue

            # Restrict processing to government rule summaries
            document_type = document.get("type")

            if document_type not in [
                "Rule",
                "Proposed Rule",
                "RULE",
                "PRORULE"
            ]:
                continue

            # Extract publishing government agencies
            agencies = document.get("agencies") or []

            agency_names = [
                agency["name"]
                for agency in agencies
                if agency.get("name")
            ]

            author = ", ".join(agency_names)

            # Normalize retrieved information
            articles.append({
                "title": title,
                "description": description,
                "source": "Federal Register",
                "author": author or "Government agency",
                "published_date": document.get(
                    "publication_date"
                ),
                "url": article_url,
                "category": [document_type],
                "source_type": "official_publication",
                "platform": "Federal Register",
                "search_query": query,
                "ai_allowed": True
            })

        return articles

    except requests.exceptions.JSONDecodeError:

        print("Invalid JSON response.")
        return []

    except requests.exceptions.RequestException as error:

        print("Official source retrieval failed:", error)
        return []


# Function to generate an AI response using live evidence
def generate_live_rag(query):

    print("\nRetrieving live evidence...")

    # Retrieve eligible official information
    articles = retrieve_official_sources(
        query,
        limit=20,
        days=30
    )

    print("Retrieved documents:", len(articles))

    # Clean retrieved evidence
    cleaning_result = clean_articles(articles)

    articles = cleaning_result["articles"]

    print("Cleaned documents:", len(articles))

    # Rank evidence using semantic similarity
    ranked_articles = rank_articles(
        query,
        articles,
        threshold=0.35
    )

    print("Relevant documents:", len(ranked_articles))

    # Generate evidence-based AI response
    rag_result = generate_rag_response(
        query,
        ranked_articles,
        max_sources=5
    )

    return rag_result


# Run live evidence retrieval independently
if __name__ == "__main__":

    query = input("Enter your query: ").strip()

    if not query:

        print("Please enter a valid query.")

    else:

        result = generate_live_rag(query)

        # Display generated AI response
        print("\n" + "=" * 60)
        print("AI GENERATED COMMENT")
        print("=" * 60)

        print(result["response"])

        # Display validated source references
        print("\n" + "=" * 60)
        print("CITED SOURCES")
        print("=" * 60)

        for source_id, source in result["cited_sources"].items():

            print(f"\n[{source_id}] {source['title']}")

            print("Publisher:", source["source"])
            print("Published:", source["published_date"])
            print("URL:", source["url"])

        # Display generation statistics
        print("\nGeneration status:", result["status"])
        print("Model:", result["model"])
        print("Total citations:", result["citation_count"])