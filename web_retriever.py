import os
import requests

from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from urllib.parse import urlparse

from data_cleaner import clean_articles
from relevance_ranker import rank_articles
from rag_engine import generate_rag_response

from evidence_policy import (
    get_evidence_policy,
    select_evidence
)

# Load environment variables
load_dotenv()

# Retrieve Tavily API key
API_KEY = os.getenv("TAVILY_API_KEY")

# Exclude platforms not yet approved for direct RAG use
EXCLUDED_DOMAINS = [
    "youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
    "reddit.com",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
    "tiktok.com"
]


# Function to retrieve web information
def retrieve_web(
    query,
    limit=10,
    topic="general",
    time_range=None
):

    # Validate API key
    if not API_KEY:

        print("Tavily API key is missing.")
        return []

    # Validate search topic
    if topic not in ["general", "news"]:

        print("Invalid search topic.")
        return []

    # Tavily search endpoint
    url = "https://api.tavily.com/search"

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    # Prepare search configuration
    payload = {
        "query": query,
        "search_depth": "basic",
        "topic": topic,
        "max_results": limit,
        "include_answer": False,
        "include_raw_content": False,
        "include_published_date": True,
        "include_images": False,
        "auto_parameters": False,
        "exclude_domains": EXCLUDED_DOMAINS
    }

    # Apply appropriate date restriction
    if time_range:

        payload["time_range"] = time_range

    elif topic == "news":

        payload["time_range"] = "week"

    try:

        # Send search request
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=(5, 30)
        )

        print("Web search:", query)
        print("Tavily HTTP Status:", response.status_code)

        if response.status_code == 429:

            print("Tavily rate limit reached.")
            return []

        response.raise_for_status()

        data = response.json()

        articles = []
        seen_urls = set()

        # Extract individual results
        for item in data.get("results", []):

            title = item.get("title") or ""
            description = item.get("content") or ""
            article_url = item.get("url") or ""

            if not description or not article_url:
                continue

            try:

                parsed_url = urlparse(article_url)

            except ValueError:

                continue

            if parsed_url.scheme not in ["http", "https"]:
                continue

            if not parsed_url.hostname:
                continue

            hostname = parsed_url.hostname.lower()

            # Exclude restricted domains
            if any(
                hostname == domain
                or hostname.endswith("." + domain)
                for domain in EXCLUDED_DOMAINS
            ):
                continue

            # Prevent duplicate results
            if article_url in seen_urls:
                continue

            seen_urls.add(article_url)

            # Normalize retrieved web information
            articles.append({
                "title": title,
                "description": description[:900],
                "source": hostname,
                "author": "Unknown",
                "published_date": (
                    item.get("published_date")
                    or "Unknown"
                ),
                "url": article_url,
                "category": [topic],
                "source_type": "web",
                "platform": "Tavily",
                "search_query": query,
                "provider_score": item.get("score"),
                "ai_allowed": True
            })

        return articles

    except requests.exceptions.JSONDecodeError:

        print("Invalid JSON response from Tavily.")
        return []

    except requests.exceptions.RequestException as error:

        print(
            "Tavily retrieval failed:",
            type(error).__name__
        )

        return []


# Function to aggregate multiple web searches
def aggregate_web(
    query,
    expanded_queries=None,
    topic="general",
    max_queries=2,
    limit=10,
    time_range=None
):

    unique_articles = []
    seen_urls = set()
    seen_queries = set()

    search_queries = []

    # Include original and expanded queries
    candidates = [query] + (expanded_queries or [])

    for candidate in candidates:

        if not isinstance(candidate, str):
            continue

        candidate = candidate.strip()

        if not candidate:
            continue

        normalized = candidate.casefold()

        if normalized in seen_queries:
            continue

        seen_queries.add(normalized)
        search_queries.append(candidate)

    # Keep web API consumption bounded
    selected_queries = search_queries[:max_queries]

    total_retrieved = 0
    duplicates_removed = 0

    if selected_queries:

        # Run independent web searches concurrently
        with ThreadPoolExecutor(max_workers=2) as executor:

            futures = [
                executor.submit(
                    retrieve_web,
                    search_query,
                    limit=limit,
                    topic=topic,
                    time_range=time_range
                )
                for search_query in selected_queries
            ]

            # Preserve query order when aggregating results
            for future in futures:

                articles = future.result()

                total_retrieved += len(articles)

                for article in articles:

                    article_url = article["url"]

                    if article_url in seen_urls:

                        duplicates_removed += 1
                        continue

                    seen_urls.add(article_url)

                    unique_articles.append(article)

    statistics = {
        "web_requests": len(selected_queries),
        "web_results_retrieved": total_retrieved,
        "web_duplicates_removed": duplicates_removed,
        "unique_web_results": len(unique_articles)
    }

    print("\nWeb Retrieval Statistics:")

    for key, value in statistics.items():

        print(key, ":", value)

    return {
        "articles": unique_articles,
        "statistics": statistics
    }


# Function to generate AI responses using web evidence
def generate_web_rag(
    query,
    topic="general",
    expanded_queries=None,
    max_web_queries=2,
    web_limit=10,
    intent=None
):

    print("\nRetrieving live web evidence...")

    # Maintain compatibility with standalone execution
    if intent is None:

        intent = (
            "recent_news"
            if topic == "news"
            else "general_knowledge"
        )

    # Determine evidence selection policy
    policy = get_evidence_policy(query, intent)

    max_age = policy["max_age_days"]

    # Configure provider-side date filtering
    time_range = None

    if max_age is not None:

        if max_age == 0:

            time_range = "day"

        elif max_age <= 7:

            time_range = "week"

        else:

            time_range = "month"

    print("Evidence intent:", intent)
    print("Maximum source age:", max_age)
    print("Maximum evidence sources:", policy["max_sources"])

    # Retrieve information using multiple search queries
    web_result = aggregate_web(
        query,
        expanded_queries=expanded_queries,
        topic=topic,
        max_queries=max_web_queries,
        limit=web_limit,
        time_range=time_range
    )

    articles = web_result["articles"]

    # Clean retrieved information
    cleaning_result = clean_articles(articles)

    articles = cleaning_result["articles"]

    # Calculate semantic scores before policy filtering
    ranked_articles = rank_articles(
        query,
        articles,
        threshold=-1.0
    )

    # Apply semantic, freshness and diversity filters
    selection_result = select_evidence(
        query,
        ranked_articles,
        policy
    )

    selected_articles = selection_result["articles"]

    print("\nEvidence Selection Statistics:")

    for key, value in selection_result["statistics"].items():

        print(key, ":", value)

    print("\nSelected Web Evidence:")

    for article in selected_articles:

        print("\nTitle:", article["title"])
        print("Semantic score:", article["semantic_score"])
        print("Selection score:", article["selection_score"])
        print("Provider score:", article["provider_score"])
        print("Age in days:", article["age_days"])
        print("Source class:", article["source_class"])

    # Construct intent-specific generation instructions
    instructions = {
        "recent_news": (
            "Report recent developments, not general definitions. "
            "Distinguish event dates from publication dates."
        ),
        "current_fact": (
            "Answer the current factual question directly. "
            "If sources do not establish the present status, "
            "state that uncertainty."
        ),
        "general_knowledge": (
            "Provide a clear explanation supported by evidence."
        ),
        "historical": (
            "Preserve the historical context and chronology."
        ),
        "public_discussion": (
            "Summarize reported public reactions cautiously. "
            "Do not claim they represent the entire population. "
            "Direct social media posts have not been collected."
        )
    }

    # Generate evidence-based AI response
    rag_result = generate_rag_response(
        query,
        selected_articles,
        max_sources=policy["max_sources"],
        analysis_instructions=instructions.get(intent, "")
    )

    # Preserve evidence provider and statistics
    rag_result["evidence_provider"] = "Tavily Web Search"

    rag_result["evidence_policy"] = policy

    rag_result["evidence_statistics"] = {
        **web_result["statistics"],
        "cleaned_web_results": len(articles),
        **selection_result["statistics"],
        "sources_supplied_to_llm": rag_result["source_count"]
    }

    return rag_result


# Run web retrieval independently
if __name__ == "__main__":

    from intent_classifier import classify_intent

    query = input("Enter your query: ").strip()

    if not query:

        print("Please enter a valid query.")

    else:

        intent_result = classify_intent(query)

        result = generate_web_rag(
            query,
            topic=intent_result["search_topic"],
            intent=intent_result["intent"]
        )

        print("\n" + "=" * 60)
        print("AI GENERATED COMMENT")
        print("=" * 60)

        print(result["response"])

        print("\nCITED SOURCES:")

        for source_id, source in result["cited_sources"].items():

            print(f"\n[{source_id}] {source['title']}")
            print("URL:", source["url"])
            print("Published:", source["published_date"])
            print("Semantic score:", source.get("semantic_score"))

        print("\nGeneration status:", result["status"])
        print("Model:", result["model"])
        print("Total citations:", result["citation_count"])