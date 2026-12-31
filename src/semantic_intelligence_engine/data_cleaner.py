"""Normalize text and metadata in retrieved web articles."""

import html
import re


def clean_text(value):
    """Decode HTML entities and normalize whitespace in a text value."""
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def clean_articles(articles):
    """Return cleaned article copies and counts of retained/discarded records."""
    cleaned_articles = []
    discarded_count = 0

    if not isinstance(articles, (list, tuple)):
        articles = []

    for article in articles:
        if not isinstance(article, dict):
            discarded_count += 1
            continue

        title = clean_text(article.get("title"))
        description = clean_text(article.get("description"))
        if not title and not description:
            discarded_count += 1
            continue

        cleaned_article = article.copy()
        cleaned_article["title"] = title
        cleaned_article["description"] = description
        cleaned_article["author"] = clean_text(article.get("author")) or "Unknown"
        cleaned_article["source"] = clean_text(article.get("source")) or "Unknown"
        cleaned_article["published_date"] = (
            clean_text(article.get("published_date")) or "Unknown"
        )
        cleaned_articles.append(cleaned_article)

    return {
        "articles": cleaned_articles,
        "discarded_count": discarded_count,
        "cleaned_count": len(cleaned_articles),
    }
