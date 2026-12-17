import re
import math

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse


# Initial semantic relevance threshold
MIN_RELEVANCE = 0.35

# Maximum number of sources from one publisher domain
MAX_PER_DOMAIN = 2


# Function to determine evidence requirements
def get_evidence_policy(query, intent):

    policies = {
        "recent_news": (7, 10),
        "current_fact": (30, 4),
        "general_knowledge": (None, 6),
        "historical": (None, 8),
        "public_discussion": (7, 10)
    }

    max_age, max_sources = policies.get(
        intent,
        policies["recent_news"]
    )

    # Adjust freshness for explicit time requirements
    if intent in ["recent_news", "public_discussion"]:

        if re.search(r"\btoday\b", query, re.IGNORECASE):

            max_age = 0

        elif re.search(
            r"\bthis month\b",
            query,
            re.IGNORECASE
        ):

            max_age = 30

    return {
        "intent": intent,
        "max_age_days": max_age,
        "max_sources": max_sources,
        "minimum_relevance": MIN_RELEVANCE,
        "max_per_domain": MAX_PER_DOMAIN
    }


# Function to parse different publication date formats
def parse_publication_date(value):

    if not isinstance(value, str):
        return None

    value = value.strip()

    if not value:
        return None

    try:

        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

    except ValueError:

        try:

            parsed = parsedate_to_datetime(value)

        except (ValueError, TypeError, OverflowError):

            return None

    if parsed is None:
        return None

    # Normalize dates to UTC
    if parsed.tzinfo is None:

        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


# Function to calculate the age of a source
def calculate_age_days(published_date):

    parsed_date = parse_publication_date(
        published_date
    )

    if parsed_date is None:
        return None

    current_date = datetime.now(timezone.utc).date()

    return (
        current_date - parsed_date.date()
    ).days


# Function to extract a publisher domain
def get_domain(url):

    try:

        hostname = urlparse(url).hostname or ""

        return hostname.lower().removeprefix("www.")

    except (ValueError, TypeError):

        return ""


# Function to classify the source using its domain
def classify_source(url):

    domain = get_domain(url)

    government_suffixes = (
        ".gov",
        ".gov.in",
        ".gov.uk",
        ".gov.au",
        ".go.jp",
        ".nic.in"
    )

    academic_suffixes = (
        ".edu",
        ".edu.in",
        ".ac.in",
        ".ac.uk",
        ".ac.jp"
    )

    if domain.endswith(government_suffixes):

        return "government_domain"

    if domain.endswith(academic_suffixes):

        return "academic_domain"

    return "general_web"


# Function to calculate keyword overlap with the title
def calculate_title_relevance(query, title):

    stop_words = {
        "what", "who", "where", "when",
        "which", "why", "how", "the",
        "and", "for", "from", "with",
        "about", "current", "latest",
        "recent", "news", "today",
        "this", "that", "are", "was"
    }

    query_words = {
        word for word in re.findall(
            r"\w+",
            query.casefold()
        )
        if len(word) >= 3 and word not in stop_words
    }

    title_words = set(
        re.findall(r"\w+", title.casefold())
    )

    if not query_words:
        return 0.0

    matching_words = query_words.intersection(
        title_words
    )

    return len(matching_words) / len(query_words)


# Function to safely process numerical scores
def safe_score(value):

    try:

        score = float(value)

        if math.isfinite(score):
            return score

    except (TypeError, ValueError, OverflowError):

        pass

    return None


# Function to assess and select suitable evidence
def select_evidence(query, articles, policy):

    eligible_articles = []

    statistics = {
        "evaluated_sources": len(articles),
        "relevance_rejected": 0,
        "freshness_rejected": 0,
        "invalid_source_rejected": 0,
        "diversity_rejected": 0,
        "eligible_sources": 0,
        "selected_sources": 0
    }

    for article in articles:

        # Only use evidence eligible for AI processing
        if article.get("ai_allowed") is not True:

            statistics["invalid_source_rejected"] += 1
            continue

        domain = get_domain(
            article.get("url", "")
        )

        if not domain:

            statistics["invalid_source_rejected"] += 1
            continue

        # Check semantic relevance
        semantic_score = safe_score(
            article.get("relevance_score")
        )

        if (
            semantic_score is None
            or semantic_score < policy["minimum_relevance"]
        ):

            statistics["relevance_rejected"] += 1
            continue

        # Calculate publication age
        age_days = calculate_age_days(
            article.get("published_date")
        )

        max_age = policy["max_age_days"]

        # Reject future publication dates
        if age_days is not None and age_days < 0:

            statistics["freshness_rejected"] += 1
            continue

        # Enforce freshness for time-sensitive queries
        if max_age is not None:

            if age_days is None or age_days > max_age:

                statistics["freshness_rejected"] += 1
                continue

        # Assess title relevance
        title_score = calculate_title_relevance(
            query,
            article.get("title") or ""
        )

        # Classify the source domain
        source_class = classify_source(
            article["url"]
        )

        # Prioritize government domains for current facts
        authority_bonus = 0.0

        if policy["intent"] == "current_fact":

            if source_class == "government_domain":

                authority_bonus = 0.05

        # Calculate heuristic selection score
        selection_score = (
            0.85 * semantic_score
            + 0.10 * title_score
            + authority_bonus
        )

        # Preserve original article information
        selected_article = article.copy()

        selected_article["semantic_score"] = round(
            semantic_score, 4
        )

        selected_article["title_relevance"] = round(
            title_score, 4
        )

        selected_article["selection_score"] = round(
            selection_score, 4
        )

        selected_article["provider_score"] = safe_score(
            article.get("provider_score")
        )

        selected_article["age_days"] = age_days

        selected_article["source_class"] = source_class

        selected_article["date_status"] = (
            "provider_reported"
            if age_days is not None
            else "unknown"
        )

        selected_article["selection_reason"] = (
            "Passed semantic and freshness filters"
            if max_age is not None
            else "Passed semantic relevance filter"
        )

        eligible_articles.append(selected_article)

    # Rank eligible articles
    eligible_articles.sort(
        key=lambda article: article["selection_score"],
        reverse=True
    )

    statistics["eligible_sources"] = len(
        eligible_articles
    )

    selected_articles = []
    domain_counts = {}

    # Select a diverse set of evidence sources
    for article in eligible_articles:

        if len(selected_articles) >= policy["max_sources"]:
            break

        domain = get_domain(article["url"])

        current_count = domain_counts.get(
            domain,
            0
        )

        if current_count >= policy["max_per_domain"]:

            statistics["diversity_rejected"] += 1
            continue

        selected_articles.append(article)

        domain_counts[domain] = current_count + 1

    statistics["selected_sources"] = len(
        selected_articles
    )

    return {
        "articles": selected_articles,
        "statistics": statistics,
        "policy": policy
    }