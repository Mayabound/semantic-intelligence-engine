from data_aggregator import aggregate_news
from social_retriever import retrieve_youtube

from public_social_retriever import (
    retrieve_bluesky,
    retrieve_mastodon
)


# Function to retrieve information from multiple providers
def retrieve_all_sources(
    query,
    expanded_queries,
    max_queries=5,
    news_limit=10,
    youtube_limit=15,
    youtube_days=7,
    bluesky_limit=15,
    mastodon_limit=15,
    social_days=7
):

    # Retrieve news articles
    print("\nRetrieving news articles...")

    news_result = aggregate_news(
        expanded_queries,
        max_queries=max_queries,
        limit=news_limit
    )

    # Retrieve YouTube videos
    print("\nRetrieving YouTube videos...")

    youtube_results = retrieve_youtube(
        query,
        limit=youtube_limit,
        days=youtube_days
    )

    # Retrieve Bluesky posts
    bluesky_result = retrieve_bluesky(
        query,
        limit=bluesky_limit,
        days=social_days
    )

    # Retrieve Mastodon posts
    mastodon_result = retrieve_mastodon(
        query,
        limit=mastodon_limit,
        days=social_days
    )

    # Return results from all direct providers
    return {
        "news": news_result,
        "youtube": youtube_results,
        "bluesky": bluesky_result,
        "mastodon": mastodon_result
    }