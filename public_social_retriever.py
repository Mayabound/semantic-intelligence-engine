import os
import re
import requests

from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse, quote
from dotenv import load_dotenv

from social_search_policy import (
    build_bluesky_query,
    extract_hashtags
)

load_dotenv()

# Bluesky endpoints
BLUESKY_PUBLIC_URL = "https://public.api.bsky.app/xrpc/"
BLUESKY_AUTH_URL = "https://bsky.social/xrpc/"

# Keep authenticated session in memory
_bluesky_token = None


# Function to check environment settings
def enabled(name, default="false"):

    return os.getenv(
        name, default
    ).strip().lower() == "true"


# Function to construct a social retrieval result
def create_result(platform, mode, days=7):

    return {
        "platform": platform,
        "search_mode": mode,
        "status": "pending",
        "search_terms": [],
        "posts": [],
        "errors": [],
        "freshness_days": days,
        "relevance_method": "provider_search",
        "filter_statistics": {
            "candidates_received": 0,
            "freshness_rejected": 0,
            "duplicate_rejected": 0,
            "invalid_rejected": 0,
            "visibility_rejected": 0,
            "boosts_rejected": 0,
            "hashtag_mismatch_rejected": 0,
            "limit_excluded": 0,
            "retained_posts": 0
        }
    }


# Function to send API requests safely
def request_json(method, url, **kwargs):

    try:

        response = requests.request(
            method,
            url,
            timeout=(5, 20),
            allow_redirects=False,
            **kwargs
        )

        print(
            "Social API HTTP Status:",
            response.status_code
        )

        if response.status_code in [401, 403]:
            return None, "authentication_required"

        if response.status_code == 429:
            return None, "rate_limited"

        if response.status_code != 200:
            return None, f"http_{response.status_code}"

        return response.json(), None

    except requests.exceptions.JSONDecodeError:

        return None, "invalid_json"

    except requests.exceptions.RequestException as error:

        return None, type(error).__name__


# Function to check whether a post is recent
def is_recent(published_date, days):

    try:

        published = datetime.fromisoformat(
            published_date.replace("Z", "+00:00")
        )

        if published.tzinfo is None:
            return False

        now = datetime.now(timezone.utc)

        cutoff = now - timedelta(days=days)

        return cutoff <= published <= now

    except (ValueError, TypeError, AttributeError):

        return False


# Function to validate public post URLs
def valid_url(url):

    if not isinstance(url, str):
        return False

    try:

        parsed = urlparse(url)

        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
        )

    except ValueError:

        return False


# Function to finalize retrieval results
def finalize_result(result, limit):

    result["posts"].sort(
        key=lambda post: datetime.fromisoformat(
            post["published_date"].replace(
                "Z", "+00:00"
            )
        ),
        reverse=True
    )

    # Record posts excluded by the final result limit
    result["filter_statistics"]["limit_excluded"] = max(
        0,
        len(result["posts"]) - limit
    )

    # Apply maximum result limit
    result["posts"] = result["posts"][:limit]

    result["filter_statistics"]["retained_posts"] = len(
        result["posts"]
    )

    # Determine final retrieval status
    if result["errors"]:

        result["status"] = (
            "partial_success"
            if result["posts"]
            else result["errors"][0]
        )

    else:

        result["status"] = (
            "success"
            if result["posts"]
            else "no_results"
        )

    return result


# Function to authenticate a Bluesky account
def authenticate_bluesky():

    global _bluesky_token

    # Automatically remove the @ symbol from the handle
    handle = os.getenv(
        "BLUESKY_HANDLE", ""
    ).strip().lstrip("@")

    app_password = os.getenv(
        "BLUESKY_APP_PASSWORD", ""
    ).strip()

    if not handle or not app_password:

        return None, "authentication_required"

    print("Authenticating Bluesky session...")

    data, error = request_json(
        "POST",
        BLUESKY_AUTH_URL
        + "com.atproto.server.createSession",

        json={
            "identifier": handle,
            "password": app_password
        }
    )

    if error:
        return None, error

    if not isinstance(data, dict):

        return None, "invalid_response"

    _bluesky_token = data.get("accessJwt")

    if not _bluesky_token:

        return None, "invalid_session"

    return _bluesky_token, None


# Function to retrieve public Bluesky posts
def retrieve_bluesky(query, limit=15, days=7):

    global _bluesky_token

    result = create_result(
        "Bluesky",
        "keyword_search",
        days
    )

    if not enabled("ENABLE_BLUESKY", "true"):

        result["status"] = "disabled"
        return result

    print("\nRetrieving Bluesky posts...")

    limit = max(1, min(int(limit), 30))

    # Generate a focused search query
    search_query = build_bluesky_query(query)

    if not search_query:

        result["status"] = "invalid_query"
        return result

    result["search_terms"] = [search_query]

    if (
        search_query.startswith('"')
        and search_query.endswith('"')
    ):

        result["search_mode"] = "phrase_search"

        result["relevance_method"] = (
            "provider_phrase_matching"
        )

    else:

        result["relevance_method"] = (
            "provider_keyword_matching"
        )

    print("Bluesky search query:", search_query)

    cutoff = datetime.now(timezone.utc) - timedelta(
        days=days
    )

    # Prepare API search parameters
    params = {
        "q": search_query,
        "sort": "latest",
        "limit": limit,
        "since": cutoff.strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    }

    endpoint = "app.bsky.feed.searchPosts"

    # Use authenticated session when available
    if _bluesky_token:

        data, error = request_json(
            "GET",
            BLUESKY_AUTH_URL + endpoint,
            params=params,
            headers={
                "Authorization": f"Bearer {_bluesky_token}"
            }
        )

    else:

        # Attempt public search
        data, error = request_json(
            "GET",
            BLUESKY_PUBLIC_URL + endpoint,
            params=params
        )

    # Authenticate if public search is unavailable
    if error == "authentication_required":

        _bluesky_token = None

        token, error = authenticate_bluesky()

        if not error:

            data, error = request_json(
                "GET",
                BLUESKY_AUTH_URL + endpoint,
                params=params,
                headers={
                    "Authorization": f"Bearer {token}"
                }
            )

    if error:

        result["errors"].append(error)

        return finalize_result(result, limit)

    if not isinstance(data, dict):

        result["errors"].append("invalid_response")

        return finalize_result(result, limit)

    posts = data.get("posts", [])

    if not isinstance(posts, list):

        result["errors"].append("invalid_response")

        return finalize_result(result, limit)

    stats = result["filter_statistics"]

    stats["candidates_received"] = len(posts)

    seen_urls = set()

    # Process individual posts
    for post in posts:

        if not isinstance(post, dict):

            stats["invalid_rejected"] += 1
            continue

        record = post.get("record") or {}

        if not isinstance(record, dict):

            stats["invalid_rejected"] += 1
            continue

        published_date = record.get("createdAt")

        # Reject outdated or undated posts
        if not is_recent(published_date, days):

            stats["freshness_rejected"] += 1
            continue

        # Convert AT Protocol URI into public post URL
        uri = post.get("uri") or ""

        if not isinstance(uri, str):

            stats["invalid_rejected"] += 1
            continue

        match = re.fullmatch(
            r"at://([^/]+)/app\.bsky\.feed\.post/([^/]+)",
            uri
        )

        if not match:

            stats["invalid_rejected"] += 1
            continue

        did, record_key = match.groups()

        post_url = (
            "https://bsky.app/profile/"
            + quote(did, safe=":")
            + "/post/"
            + quote(record_key, safe="")
        )

        if not valid_url(post_url):

            stats["invalid_rejected"] += 1
            continue

        if post_url in seen_urls:

            stats["duplicate_rejected"] += 1
            continue

        seen_urls.add(post_url)

        # Retain only reference metadata
        result["posts"].append({
            "platform": "Bluesky",
            "url": post_url,
            "published_date": published_date,
            "search_query": search_query,
            "ai_allowed": False
        })

    return finalize_result(result, limit)


# Function to retrieve public Mastodon posts
def retrieve_mastodon(query, limit=15, days=7):

    result = create_result(
        "Mastodon",
        "hashtag_timeline",
        days
    )

    result["relevance_method"] = (
        "exact_hashtag_matching"
    )

    if not enabled("ENABLE_MASTODON", "true"):

        result["status"] = "disabled"
        return result

    print("\nRetrieving Mastodon posts...")

    limit = max(1, min(int(limit), 30))

    instance = os.getenv(
        "MASTODON_INSTANCE",
        "https://mastodon.social"
    ).strip().rstrip("/")

    # Validate configured instance
    if not valid_url(instance):

        result["status"] = "invalid_instance"
        return result

    parsed_instance = urlparse(instance)

    if (
        parsed_instance.path
        or parsed_instance.query
        or parsed_instance.fragment
    ):

        result["status"] = "invalid_instance"
        return result

    # Optional authentication
    token = os.getenv(
        "MASTODON_ACCESS_TOKEN", ""
    ).strip()

    headers = {}

    if token:

        headers["Authorization"] = f"Bearer {token}"

    # Generate focused hashtags
    hashtags = extract_hashtags(query)

    result["search_terms"] = hashtags

    if not hashtags:

        result["status"] = "no_hashtags"
        return result

    seen_urls = set()

    stats = result["filter_statistics"]

    for hashtag in hashtags:

        print("Mastodon hashtag:", "#" + hashtag)

        endpoint = (
            instance
            + "/api/v1/timelines/tag/"
            + quote(hashtag, safe="")
        )

        data, error = request_json(
            "GET",
            endpoint,
            headers=headers,
            params={
                "limit": limit
            }
        )

        if error:

            result["errors"].append(error)

            if error in [
                "rate_limited",
                "authentication_required"
            ]:

                break

            continue

        if not isinstance(data, list):

            result["errors"].append("invalid_response")
            continue

        stats["candidates_received"] += len(data)

        for post in data:

            if not isinstance(post, dict):

                stats["invalid_rejected"] += 1
                continue

            # Only include public posts
            if post.get("visibility") != "public":

                stats["visibility_rejected"] += 1
                continue

            # Reject boosted copies of other posts
            if post.get("reblog"):

                stats["boosts_rejected"] += 1
                continue

            # Check the publication date
            published_date = post.get("created_at")

            if not is_recent(published_date, days):

                stats["freshness_rejected"] += 1
                continue

            # Validate provider-reported hashtags
            post_tags = {
                str(tag.get("name", "")).casefold()
                for tag in (post.get("tags") or [])
                if isinstance(tag, dict)
            }

            # Require the complete requested hashtag
            if hashtag.casefold() not in post_tags:

                stats["hashtag_mismatch_rejected"] += 1
                continue

            # Retrieve original reference URL
            post_url = post.get("url")

            if not valid_url(post_url):

                stats["invalid_rejected"] += 1
                continue

            if post_url in seen_urls:

                stats["duplicate_rejected"] += 1
                continue

            seen_urls.add(post_url)

            # Retain minimal reference metadata
            result["posts"].append({
                "platform": "Mastodon",
                "url": post_url,
                "published_date": published_date,
                "search_query": hashtag,
                "ai_allowed": False
            })

    return finalize_result(result, limit)


# Function to display social retrieval results
def display_social_results(result):

    print("\n" + "=" * 60)
    print(result["platform"].upper() + " RESULTS")
    print("=" * 60)

    print("Search mode:", result["search_mode"])

    print("Status:", result["status"])

    print("Search terms:", result["search_terms"])

    print(
        "Relevance method:",
        result["relevance_method"]
    )

    print(
        "Maximum age:",
        result["freshness_days"],
        "days"
    )

    print("Recent posts:", len(result["posts"]))

    if result["errors"]:

        print("Errors:", result["errors"])

    # Display filtering statistics
    print("\nSocial Filtering Statistics:")

    for key, value in result[
        "filter_statistics"
    ].items():

        print(key, ":", value)

    # Display individual references
    for number, post in enumerate(
        result["posts"],
        start=1
    ):

        print(f"\nPost {number}")

        print("Published:", post["published_date"])

        print("URL:", post["url"])

        print(
            "Matched search:",
            post["search_query"]
        )


# Function to format social output for JSON
def format_social_output(result):

    storage_enabled = enabled(
        "STORE_SOCIAL_LINKS"
    )

    post_links = []

    # Export eligible reference metadata
    if storage_enabled:

        for post in result["posts"]:

            post_links.append({
                "url": post["url"],
                "published_date": post["published_date"],
                "matched_search": post["search_query"]
            })

    return {
        "platform": result["platform"],

        "search_mode": result["search_mode"],

        "search_terms": result["search_terms"],

        "retrieval_status": result["status"],

        "relevance_method": result["relevance_method"],

        "freshness_days": result["freshness_days"],

        "posts_retrieved": len(result["posts"]),

        "filter_statistics": result["filter_statistics"],

        "links_exported": bool(post_links),

        "post_links": post_links,

        "ai_response": [],

        "generation_status": "not_enabled",

        "errors": result["errors"]
    }


# Test both social providers independently
if __name__ == "__main__":

    query = input(
        "Enter social media query: "
    ).strip()

    if query:

        bluesky = retrieve_bluesky(query)

        mastodon = retrieve_mastodon(query)

        display_social_results(bluesky)

        display_social_results(mastodon)

    else:

        print("Please enter a valid query.")