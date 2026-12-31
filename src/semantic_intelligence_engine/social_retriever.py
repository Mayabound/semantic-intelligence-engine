"""Retrieve recent, related YouTube video metadata."""

from datetime import datetime, timedelta, timezone
import logging
import os

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"


def retrieve_youtube(query, limit=10, days=7):
    """Return normalized YouTube search results; videos are not RAG evidence."""
    if not isinstance(query, str) or not query.strip():
        return []

    try:
        limit = int(limit)
        days = int(days)
    except (TypeError, ValueError, OverflowError):
        logger.warning("Invalid YouTube limit or date range.")
        return []

    if not 1 <= limit <= 50 or not 1 <= days <= 365:
        logger.warning("YouTube limit must be 1-50 and days must be 1-365.")
        return []

    api_key = (os.getenv("YOUTUBE_API_KEY") or "").strip()
    if not api_key:
        logger.info("YouTube API key is not configured; skipping video search.")
        return []

    published_after = (
        datetime.now(timezone.utc) - timedelta(days=days)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    params = {
        "part": "snippet",
        "q": query.strip(),
        "type": "video",
        "maxResults": limit,
        "order": "relevance",
        "publishedAfter": published_after,
        "relevanceLanguage": "en",
        "key": api_key,
    }

    try:
        response = requests.get(
            YOUTUBE_SEARCH_URL,
            params=params,
            timeout=(5, 30),
        )
        if response.status_code == 429:
            logger.warning("YouTube API rate limit reached.")
            return []
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.JSONDecodeError:
        logger.warning("YouTube returned an invalid JSON response.")
        return []
    except requests.exceptions.RequestException as error:
        logger.warning("YouTube request failed (%s).", type(error).__name__)
        return []

    if not isinstance(data, dict):
        logger.warning("YouTube returned an unexpected response structure.")
        return []

    videos = []
    for item in data.get("items", []):
        if not isinstance(item, dict):
            continue

        video_metadata = item.get("id")
        if not isinstance(video_metadata, dict):
            continue
        video_id = video_metadata.get("videoId")
        if not isinstance(video_id, str) or not video_id.strip():
            continue

        snippet = item.get("snippet") or {}
        if not isinstance(snippet, dict):
            continue

        videos.append({
            "title": snippet.get("title"),
            "description": snippet.get("description"),
            "source": "YouTube",
            "author": snippet.get("channelTitle"),
            "published_date": snippet.get("publishedAt"),
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "category": [],
            "source_type": "social_media",
            "platform": "YouTube",
        })

    return videos


if __name__ == "__main__":
    search_query = input("Enter YouTube search query: ").strip()
    results = retrieve_youtube(search_query)
    print(f"\nYouTube results: {len(results)}")
    for number, video in enumerate(results, start=1):
        print(f"\n{number}. {video.get('title') or 'Untitled video'}")
        print("Channel:", video.get("author") or "Unknown")
        print("Published:", video.get("published_date") or "Unknown")
        print("URL:", video.get("url"))
