import os
import requests
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone

# Load environment variables
load_dotenv()

# Retrieve YouTube API key
API_KEY = os.getenv("YOUTUBE_API_KEY")


# Function to retrieve YouTube videos
def retrieve_youtube(query, limit=10, days=7):

    # Validate API key
    if not API_KEY:
        print("YouTube API key is missing.")
        return []

    # YouTube search endpoint
    url = "https://www.googleapis.com/youtube/v3/search"

    # Calculate starting date
    published_after = (
        datetime.now(timezone.utc) - timedelta(days=days)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    # API parameters
    params = {
        "part": "snippet",
        "q": query,
        "type": "video",
        "maxResults": limit,
        "order": "relevance",
        "publishedAfter": published_after,
        "relevanceLanguage": "en",
        "key": API_KEY
    }

    try:

        # Send HTTP GET request
        response = requests.get(
            url,
            params=params,
            timeout=30
        )

        print("YouTube HTTP Status:", response.status_code)

        # Handle unsuccessful API requests
        if response.status_code != 200:
            print("YouTube API request failed.")
            return []

        # Convert JSON response into Python data
        data = response.json()

        videos = []

        # Extract video information
        for item in data.get("items", []):

            # Retrieve video ID
            video_id = item.get("id", {}).get("videoId")

            # Skip results without a valid video ID
            if not video_id:
                continue

            # Retrieve video metadata
            snippet = item.get("snippet", {})

            # Normalize video information
            videos.append({
                "title": snippet.get("title"),
                "description": snippet.get("description"),
                "source": "YouTube",
                "author": snippet.get("channelTitle"),
                "published_date": snippet.get("publishedAt"),
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "category": [],
                "source_type": "social_media",
                "platform": "YouTube"
            })

        return videos

    except requests.exceptions.JSONDecodeError:

        print("Invalid JSON response from YouTube.")
        return []

    except requests.exceptions.RequestException as error:

        # Display error type without exposing API credentials
        print("YouTube connection error:", type(error).__name__)
        return []


# Test YouTube retrieval independently
if __name__ == "__main__":

    query = input("Enter YouTube search query: ").strip()

    if not query:
        print("Please enter a valid query.")

    else:

        videos = retrieve_youtube(query)

        print("\nYouTube Search Results:")
        print("Total videos retrieved:", len(videos))

        for video in videos:

            print("\nTitle:", video["title"])
            print("Description:", video["description"])
            print("Platform:", video["platform"])
            print("Channel:", video["author"])
            print("Published:", video["published_date"])
            print("URL:", video["url"])

            print("-" * 50)