import os
import re
import requests

from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse, quote
from dotenv import load_dotenv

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
def create_result(platform, mode):

    return {
        "platform": platform,
        "search_mode": mode,
        "status": "pending",
        "search_terms": [],
        "posts": [],
        "errors": []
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

        print("Social API HTTP Status:", response.status_code)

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


# Function to finalize retrieval status
def finalize_result(result, limit):

    result["posts"].sort(
        key=lambda post: datetime.fromisoformat(
            post["published_date"].replace("Z", "+00:00")
        ),
        reverse=True
    )

    result["posts"] = result["posts"][:limit]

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

    handle = os.getenv("BLUESKY_HANDLE", "").strip()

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
        "keyword_search"
    )

    if not enabled("ENABLE_BLUESKY", "true"):

        result["status"] = "disabled"
        return result

    print("\nRetrieving Bluesky posts...")

    limit = max(1, min(int(limit), 30))

    result["search_terms"] = [query]

    cutoff = datetime.now(timezone.utc) - timedelta(
        days=days
    )

    params = {
        "q": query,
        "sort": "latest",
        "limit": limit,
        "since": cutoff.strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    }

    endpoint = "app.bsky.feed.searchPosts"

    # Use existing authenticated session when available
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

    # Authenticate if the endpoint requires it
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

    seen_urls = set()

    for post in posts:

        if not isinstance(post, dict):
            continue

        record = post.get("record") or {}

        if not isinstance(record, dict):
            continue

        published_date = record.get("createdAt")

        # Reject outdated or undated posts
        if not is_recent(published_date, days):
            continue

        # Convert AT Protocol URI into a public post URL
        uri = post.get("uri") or ""

        if not isinstance(uri, str):
            continue

        match = re.fullmatch(
            r"at://([^/]+)/app\.bsky\.feed\.post/([^/]+)",
            uri
        )

        if not match:
            continue

        did, record_key = match.groups()

        post_url = (
            "https://bsky.app/profile/"
            + quote(did, safe=":")
            + "/post/"
            + quote(record_key, safe="")
        )

        if not valid_url(post_url):
            continue

        if post_url in seen_urls:
            continue

        seen_urls.add(post_url)

        # Retain minimal reference metadata
        result["posts"].append({
            "platform": "Bluesky",
            "url": post_url,
            "published_date": published_date,
            "search_query": query,
            "ai_allowed": False
        })

    return finalize_result(result, limit)


# Function to extract possible Mastodon hashtags
def extract_hashtags(query):

    # Prioritize explicitly entered hashtags
    explicit_tags = re.findall(r"#(\w+)", query)

    if explicit_tags:

        return list(
            dict.fromkeys(
                tag.casefold() for tag in explicit_tags
            )
        )[:2]

    # Remove generic question and search words
    stop_words = {
        "the", "and", "for", "about",
        "what", "who", "where", "when",
        "which", "why", "how", "is",
        "are", "of", "in", "on", "to",
        "latest", "recent", "news",
        "current", "today", "this",
        "week", "month", "developments",
        "updates", "explain", "history",
        "public", "opinion"
    }

    words = [
        word for word in re.findall(
            r"\w+", query.casefold()
        )
        if word not in stop_words
    ]

    if not words:
        return []

    # Generate a topic hashtag and a broader alternative
    tags = [
        "".join(words[:3]),
        words[0]
    ]

    return list(dict.fromkeys(tags))[:2]


# Function to retrieve public Mastodon posts
def retrieve_mastodon(query, limit=15, days=7):

    result = create_result(
        "Mastodon",
        "hashtag_timeline"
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

    # Validate configured server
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

    # Optional read-only access token
    token = os.getenv(
        "MASTODON_ACCESS_TOKEN", ""
    ).strip()

    headers = {}

    if token:

        headers["Authorization"] = f"Bearer {token}"

    # Identify relevant hashtags
    hashtags = extract_hashtags(query)

    result["search_terms"] = hashtags

    if not hashtags:

        result["status"] = "no_hashtags"
        return result

    seen_urls = set()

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

            # Avoid additional requests after access or rate failures
            if error in [
                "rate_limited",
                "authentication_required"
            ]:
                break

            continue

        if not isinstance(data, list):

            result["errors"].append("invalid_response")
            continue

        for post in data:

            if not isinstance(post, dict):
                continue

            # Only retrieve public posts
            if post.get("visibility") != "public":
                continue

            # Skip boosted copies of other posts
            if post.get("reblog"):
                continue

            published_date = post.get("created_at")

            if not is_recent(published_date, days):
                continue

            post_url = post.get("url")

            if not valid_url(post_url):
                continue

            if post_url in seen_urls:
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
    print("Recent posts:", len(result["posts"]))

    if result["errors"]:

        print("Errors:", result["errors"])

    for number, post in enumerate(
        result["posts"], start=1
    ):

        print(f"\nPost {number}")

        print("Published:", post["published_date"])
        print("URL:", post["url"])


# Function to format social output for JSON
def format_social_output(result):

    storage_enabled = enabled("STORE_SOCIAL_LINKS")

    return {
        "platform": result["platform"],
        "search_mode": result["search_mode"],
        "search_terms": result["search_terms"],
        "retrieval_status": result["status"],
        "posts_retrieved": len(result["posts"]),
        "links_exported": storage_enabled,
        "post_links": [
            {
                "url": post["url"],
                "published_date": post["published_date"]
            }
            for post in result["posts"]
        ] if storage_enabled else [],
        "ai_response": [],
        "generation_status": "not_enabled",
        "errors": result["errors"]
    }


# Test both platforms independently
if __name__ == "__main__":

    query = input("Enter social media query: ").strip()

    if query:

        bluesky = retrieve_bluesky(query)

        mastodon = retrieve_mastodon(query)

        display_social_results(bluesky)

        display_social_results(mastodon)

    else:

        print("Please enter a valid query.")