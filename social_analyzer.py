import json

from pathlib import Path
from urllib.parse import urlparse

from data_cleaner import clean_articles
from relevance_ranker import rank_articles
from evidence_policy import (
    get_evidence_policy,
    select_evidence
)
from rag_engine import generate_rag_response
from llm_engine import LLM_MODEL


# Location of independently supplied social evidence
EVIDENCE_FILE = (
    Path(__file__).resolve().parent
    / "authorized_social.json"
)

# Supported social media platforms
SUPPORTED_PLATFORMS = [
    "YouTube",
    "Bluesky",
    "Mastodon"
]


# Function to load authorized evidence
def load_social_evidence(query):

    if not EVIDENCE_FILE.exists():

        print("No authorized social evidence file found.")
        return []

    try:

        with EVIDENCE_FILE.open(
            "r", encoding="utf-8"
        ) as file:

            data = json.load(file)

        if not isinstance(data, dict):
            return []

        # Ensure evidence belongs to the current query
        saved_query = data.get("query", "")

        if not isinstance(saved_query, str):
            return []

        if saved_query.strip().casefold() != query.casefold():

            print("Evidence belongs to a different query.")
            return []

        records = data.get("records", [])

        if not isinstance(records, list):
            return []

        return records

    except (OSError, ValueError, TypeError):

        print("Unable to load authorized social evidence.")
        return []


# Function to prepare eligible platform evidence
def prepare_social_evidence(records, platform):

    articles = []
    seen_urls = set()

    for record in records:

        if not isinstance(record, dict):
            continue

        # Select evidence belonging to this platform
        if record.get("platform") != platform:
            continue

        # Require documented permission for processing
        if record.get("cloud_processing_allowed") is not True:
            continue

        authorization = record.get(
            "authorization", ""
        )

        if (
            not isinstance(authorization, str)
            or not authorization.strip()
        ):
            continue

        # Validate independently supplied evidence
        content = record.get("content")

        if not isinstance(content, str):
            continue

        content = content.strip()

        if not content:
            continue

        # Validate original reference URL
        url = record.get("url")

        if not isinstance(url, str):
            continue

        try:

            parsed_url = urlparse(url)

        except ValueError:

            continue

        if parsed_url.scheme != "https":
            continue

        if not parsed_url.hostname:
            continue

        if parsed_url.username or parsed_url.password:
            continue

        # Reject duplicate references
        if url in seen_urls:
            continue

        seen_urls.add(url)

        # Convert social evidence into our existing RAG format
        articles.append({
            "title": record.get("title") or platform + " evidence",

            "description": content[:900],

            "source": parsed_url.hostname,

            "author": record.get("author") or "Unknown",

            "published_date": record.get(
                "published_date"
            ) or "Unknown",

            "url": url,

            "category": ["social_discussion"],

            "source_type": "social_media",

            "platform": platform,

            "ai_allowed": True
        })

        # Limit the number of candidates
        if len(articles) >= 20:
            break

    return articles


# Function to analyze an individual social media platform
def analyze_platform(query, platform, records):

    print("\n" + "=" * 60)
    print(platform.upper(), "AI ANALYSIS")
    print("=" * 60)

    # Initialize analysis result
    result = {
        "platform": platform,
        "status": "insufficient_evidence",
        "model": LLM_MODEL,
        "response": None,
        "citations": {},
        "citation_count": 0,
        "source_count": 0,
        "evidence_statistics": {}
    }

    # Validate supported platform
    if platform not in SUPPORTED_PLATFORMS:

        result["status"] = "unsupported_platform"
        return result

    # Prepare permitted social evidence
    articles = prepare_social_evidence(
        records,
        platform
    )

    print("Authorized candidates:", len(articles))

    if not articles:

        result["response"] = (
            "No authorized content is available "
            "for this platform."
        )

        return result

    # Clean retrieved evidence
    articles = clean_articles(
        articles
    )["articles"]

    if not articles:

        result["response"] = "No usable evidence remains."

        return result

    # Calculate semantic relevance scores using MiniLM
    ranked_articles = rank_articles(
        query,
        articles,
        threshold=-1.0
    )

    # Apply existing freshness and relevance policy
    policy = get_evidence_policy(
        query,
        "public_discussion"
    )

    # Limit each platform's evidence to five sources
    policy["max_sources"] = 5

    # Several social posts may share the same platform domain
    policy["max_per_domain"] = 5

    selection_result = select_evidence(
        query,
        ranked_articles,
        policy
    )

    selected_articles = selection_result["articles"]

    result["evidence_statistics"] = (
        selection_result["statistics"]
    )

    print("Selected evidence:", len(selected_articles))

    if not selected_articles:

        result["response"] = (
            "No authorized evidence passed the "
            "relevance and freshness requirements."
        )

        return result

    # Define platform-specific analysis instructions
    instructions = (
        f"Analyze only the supplied {platform} evidence. "
        "Identify relevant discussion topics and viewpoints. "
        "Distinguish opinions from independently verified facts. "
        "Do not assume these sources represent all platform users. "
        "Do not claim that you watched a video. "
        "For video evidence, analyze only the supplied text. "
        "Cite supporting evidence using the source identifiers. "
        "Explain important limitations."
    )

    # Generate analysis using the existing RAG engine
    rag_result = generate_rag_response(
        query,
        selected_articles,
        max_sources=5,
        analysis_instructions=instructions
    )

    # Preserve validated RAG results
    result["status"] = rag_result["status"]

    result["response"] = rag_result["response"]

    result["citations"] = rag_result["cited_sources"]

    result["citation_count"] = rag_result["citation_count"]

    result["source_count"] = rag_result["source_count"]

    result["generation_attempts"] = rag_result.get(
        "generation_attempts", 0
    )

    return result


# Function to analyze all supported social platforms
def analyze_social_sources(query):

    records = load_social_evidence(query)

    results = {}

    for platform in SUPPORTED_PLATFORMS:

        results[platform.lower()] = analyze_platform(
            query,
            platform,
            records
        )

    return results


# Function to display individual analysis results
def display_analysis(result):

    print("\n" + "=" * 60)
    print(result["platform"].upper(), "SUMMARY")
    print("=" * 60)

    print("Generation status:", result["status"])

    print("Model:", result["model"])

    print("\nAI response:")

    print(result["response"])

    print("\nCited sources:")

    for source_id, source in result["citations"].items():

        print(f"\n[{source_id}] {source['title']}")

        print("URL:", source["url"])

        print(
            "Semantic relevance:",
            source.get("semantic_score")
        )

        print(
            "Selection score:",
            source.get("selection_score")
        )

        print(
            "Published:",
            source["published_date"]
        )

    print("\nEvidence statistics:")

    for key, value in result[
        "evidence_statistics"
    ].items():

        print(key, ":", value)


# Test the module independently
if __name__ == "__main__":

    query = input(
        "Enter social analysis query: "
    ).strip()

    if not query:

        print("Please enter a valid query.")

    else:

        results = analyze_social_sources(query)

        for result in results.values():

            display_analysis(result)