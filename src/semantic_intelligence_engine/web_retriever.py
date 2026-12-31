"""Tavily web retrieval, evidence filtering and optional RAG generation."""

from concurrent.futures import ThreadPoolExecutor
import logging
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests
from dotenv import load_dotenv

from .data_cleaner import clean_articles
from .evidence_policy import get_evidence_policy, select_evidence
from .rag_engine import generate_rag_response
from .relevance_ranker import rank_articles

load_dotenv()

logger = logging.getLogger(__name__)
TAVILY_SEARCH_URL = "https://api.tavily.com/search"
EXCLUDED_DOMAINS = frozenset({
    "youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
    "reddit.com",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
    "tiktok.com",
})
VALID_TOPICS = {"general", "news"}
VALID_TIME_RANGES = {"day", "week", "month", "year"}


def _normalized_url(url):
    """Normalize a URL for duplicate detection without changing its output URL."""
    try:
        parts = urlsplit(url)
        tracking_keys = {"fbclid", "gclid", "mc_cid", "mc_eid"}
        query = [
            (key, value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
            if not key.lower().startswith("utm_") and key.lower() not in tracking_keys
        ]
        return urlunsplit((
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path.rstrip("/"),
            urlencode(sorted(query)),
            "",
        ))
    except (TypeError, ValueError):
        return url


def _is_excluded_domain(hostname):
    hostname = (hostname or "").lower().removeprefix("www.")
    return any(
        hostname == domain or hostname.endswith("." + domain)
        for domain in EXCLUDED_DOMAINS
    )


def retrieve_web(query, limit=10, topic="general", time_range=None):
    """Fetch and normalize web results from Tavily."""
    if not isinstance(query, str) or not query.strip():
        return []

    if topic not in VALID_TOPICS:
        logger.warning("Unsupported Tavily search topic: %s", topic)
        return []

    try:
        limit = int(limit)
    except (TypeError, ValueError, OverflowError):
        return []
    if not 1 <= limit <= 20:
        logger.warning("Tavily result limit must be between 1 and 20.")
        return []

    if time_range is not None and time_range not in VALID_TIME_RANGES:
        logger.warning("Unsupported Tavily time range: %s", time_range)
        return []

    api_key = (os.getenv("TAVILY_API_KEY") or "").strip()
    if not api_key:
        logger.warning("Tavily API key is missing; web retrieval was skipped.")
        return []

    payload = {
        "query": query.strip(),
        "search_depth": "basic",
        "topic": topic,
        "max_results": limit,
        "include_answer": False,
        "include_raw_content": False,
        "include_published_date": True,
        "include_images": False,
        "auto_parameters": False,
        "exclude_domains": sorted(EXCLUDED_DOMAINS),
    }
    if time_range:
        payload["time_range"] = time_range
    elif topic == "news":
        payload["time_range"] = "week"

    try:
        response = requests.post(
            TAVILY_SEARCH_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=(5, 30),
        )
        if response.status_code == 429:
            logger.warning("Tavily rate limit reached.")
            return []
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.JSONDecodeError:
        logger.warning("Tavily returned an invalid JSON response.")
        return []
    except requests.exceptions.RequestException as error:
        logger.warning("Tavily request failed (%s).", type(error).__name__)
        return []

    if not isinstance(data, dict):
        logger.warning("Tavily returned an unexpected response structure.")
        return []

    articles = []
    seen_urls = set()
    results = data.get("results", [])
    if not isinstance(results, list):
        return articles

    for item in results:
        if not isinstance(item, dict):
            continue

        title = item.get("title") or ""
        description = item.get("content") or ""
        article_url = item.get("url") or ""
        if not isinstance(article_url, str) or not article_url.strip():
            continue
        if not isinstance(description, str) or not description.strip():
            continue

        try:
            parsed_url = urlsplit(article_url)
            hostname = parsed_url.hostname
        except ValueError:
            continue

        if parsed_url.scheme not in {"http", "https"} or not hostname:
            continue
        if _is_excluded_domain(hostname):
            continue

        normalized_url = _normalized_url(article_url)
        if normalized_url in seen_urls:
            continue
        seen_urls.add(normalized_url)

        articles.append({
            "title": title if isinstance(title, str) else "",
            "description": description[:900],
            "source": hostname.lower(),
            "author": "Unknown",
            "published_date": item.get("published_date") or "Unknown",
            "url": article_url,
            "category": [topic],
            "source_type": "web",
            "platform": "Tavily",
            "search_query": query.strip(),
            "provider_score": item.get("score"),
            "ai_allowed": True,
        })

    logger.info("Tavily returned %d usable results for one query.", len(articles))
    return articles


def aggregate_web(
    query,
    expanded_queries=None,
    topic="general",
    max_queries=2,
    limit=10,
    time_range=None,
):
    """Run a bounded number of Tavily requests and merge unique results."""
    if not isinstance(query, str) or not query.strip():
        return {
            "articles": [],
            "statistics": {
                "web_requests": 0,
                "web_results_retrieved": 0,
                "web_duplicates_removed": 0,
                "unique_web_results": 0,
            },
        }

    try:
        max_queries = int(max_queries)
    except (TypeError, ValueError, OverflowError):
        max_queries = 2
    max_queries = max(1, min(max_queries, 5))

    candidates = [query]
    if isinstance(expanded_queries, (list, tuple)):
        candidates.extend(expanded_queries)

    selected_queries = []
    seen_queries = set()
    for candidate in candidates:
        if not isinstance(candidate, str):
            continue
        candidate = candidate.strip()
        normalized = candidate.casefold()
        if not candidate or normalized in seen_queries:
            continue
        seen_queries.add(normalized)
        selected_queries.append(candidate)
        if len(selected_queries) >= max_queries:
            break

    unique_articles = []
    seen_urls = set()
    total_retrieved = 0
    duplicates_removed = 0

    if selected_queries:
        worker_count = min(2, len(selected_queries))
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = [
                executor.submit(
                    retrieve_web,
                    search_query,
                    limit=limit,
                    topic=topic,
                    time_range=time_range,
                )
                for search_query in selected_queries
            ]

            # Iterating in submission order keeps output deterministic.
            for future in futures:
                try:
                    articles = future.result()
                except Exception as error:
                    logger.warning(
                        "A Tavily search task failed (%s).",
                        type(error).__name__,
                    )
                    continue

                if not isinstance(articles, list):
                    continue
                total_retrieved += len(articles)

                for article in articles:
                    if not isinstance(article, dict):
                        continue
                    article_url = article.get("url")
                    if not isinstance(article_url, str) or not article_url:
                        continue

                    normalized_url = _normalized_url(article_url)
                    if normalized_url in seen_urls:
                        duplicates_removed += 1
                        continue

                    seen_urls.add(normalized_url)
                    unique_articles.append(article)

    statistics = {
        "web_requests": len(selected_queries),
        "web_results_retrieved": total_retrieved,
        "web_duplicates_removed": duplicates_removed,
        "unique_web_results": len(unique_articles),
    }
    logger.info("Tavily retrieval statistics: %s", statistics)

    return {"articles": unique_articles, "statistics": statistics}


def generate_web_rag(
    query,
    topic="general",
    expanded_queries=None,
    max_web_queries=2,
    web_limit=10,
    intent=None,
):
    """Retrieve web evidence, select eligible sources and generate a cited answer."""
    logger.info("Retrieving live web evidence.")

    if intent is None:
        intent = "recent_news" if topic == "news" else "general_knowledge"

    policy = get_evidence_policy(query, intent)
    max_age = policy["max_age_days"]

    time_range = None
    if max_age is not None:
        if max_age == 0:
            time_range = "day"
        elif max_age <= 7:
            time_range = "week"
        else:
            time_range = "month"

    web_result = aggregate_web(
        query,
        expanded_queries=expanded_queries,
        topic=topic,
        max_queries=max_web_queries,
        limit=web_limit,
        time_range=time_range,
    )

    cleaning_result = clean_articles(web_result["articles"])
    articles = cleaning_result["articles"]

    ranked_articles = rank_articles(
        query,
        articles,
        threshold=-1.0,
    )
    selection_result = select_evidence(query, ranked_articles, policy)
    selected_articles = selection_result["articles"]

    logger.info("Evidence selection statistics: %s", selection_result["statistics"])

    instructions = {
        "recent_news": (
            "Report recent developments, not general definitions. "
            "Distinguish event dates from publication dates."
        ),
        "current_fact": (
            "Answer the current factual question directly. "
            "If sources do not establish the present status, state that uncertainty."
        ),
        "general_knowledge": "Provide a clear explanation supported by evidence.",
        "historical": "Preserve the historical context and chronology.",
        "public_discussion": (
            "Summarize reported public reactions cautiously. "
            "Do not claim they represent the entire population. "
            "Direct social media posts have not been collected."
        ),
    }

    rag_result = generate_rag_response(
        query,
        selected_articles,
        max_sources=policy["max_sources"],
        analysis_instructions=instructions.get(intent, ""),
    )

    rag_result["evidence_provider"] = "Tavily Web Search"
    rag_result["evidence_policy"] = policy
    rag_result["evidence_statistics"] = {
        **web_result["statistics"],
        "cleaned_web_results": len(articles),
        **selection_result["statistics"],
        "sources_supplied_to_llm": rag_result.get("source_count", 0),
    }
    return rag_result


if __name__ == "__main__":
    from .intent_classifier import classify_intent

    user_query = input("Enter your query: ").strip()
    if not user_query:
        print("Please enter a valid query.")
    else:
        intent_result = classify_intent(user_query)
        result = generate_web_rag(
            user_query,
            topic=intent_result["search_topic"],
            intent=intent_result["intent"],
        )

        print("\n" + "=" * 60)
        print("AI GENERATED COMMENT")
        print("=" * 60)
        print(result.get("response"))

        print("\nCITED SOURCES:")
        for source_id, source in result.get("cited_sources", {}).items():
            print(f"\n[{source_id}] {source.get('title')}")
            print("URL:", source.get("url"))
            print("Published:", source.get("published_date"))

        print("\nGeneration status:", result.get("status"))
        print("Model:", result.get("model"))
        print("Total citations:", result.get("citation_count"))
