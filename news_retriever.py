import requests
import os
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

# Load environment variables
load_dotenv()

# Retrieve API key
API_KEY = os.getenv("CURRENTS_API_KEY")


def retrieve_news(query, limit=5):

    if not API_KEY:
        print("Currents API key is missing.")
        return []

    url = "https://api.currentsapi.services/v1/search"

    # Calculate the date seven days ago
    start_date = (
        datetime.now(timezone.utc) - timedelta(days=7)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    # API parameters
    params = {
        "keywords": query,
        "language": "en",
        "page_size": limit,
        "start_date": start_date
    }

    # API authentication
    headers = {
        "Authorization": f"Bearer {API_KEY}"
    }

    try:

        # Send HTTP GET request
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=30
        )

        print("HTTP Status:", response.status_code)

        response.raise_for_status()

        # Convert JSON response into Python data
        data = response.json()

        if data.get("status") != "ok":
            print("Currents API returned an error.")
            return []

        articles = []

        # Extract relevant information
        for article in data.get("news", []):

            article_url = article.get("url") or ""

            articles.append({
                "title": article.get("title"),
                "description": article.get("description"),
                "url": article_url,
                "source": urlparse(article_url).netloc,
                "author": article.get("author"),
                "published_date": article.get("published"),
                "category": article.get("category")
            })

        return articles

    except requests.exceptions.JSONDecodeError:

        print("Invalid JSON response.")
        return []

    except requests.exceptions.RequestException as error:

        print("Error retrieving news:", error)
        return []