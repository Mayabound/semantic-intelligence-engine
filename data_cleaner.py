import re
import html


# Function to clean individual text values
def clean_text(text):

    # Handle missing or invalid text
    if not isinstance(text, str):
        return ""

    # Convert HTML encoded characters into normal characters
    text = html.unescape(text)

    # Replace multiple spaces, tabs and newlines with a single space
    text = re.sub(r"\s+", " ", text)

    # Remove leading and trailing spaces
    text = text.strip()

    return text


# Function to clean the entire article dataset
def clean_articles(articles):

    cleaned_articles = []
    discarded_count = 0

    for article in articles:

        # Clean title and description
        title = clean_text(article.get("title"))
        description = clean_text(article.get("description"))

        # Discard articles without meaningful text
        if not title and not description:
            discarded_count += 1
            continue

        # Create a cleaned copy of the article
        cleaned_article = article.copy()

        # Update cleaned text fields
        cleaned_article["title"] = title
        cleaned_article["description"] = description

        # Handle missing metadata
        cleaned_article["author"] = (
            clean_text(article.get("author")) or "Unknown"
        )

        cleaned_article["source"] = (
            clean_text(article.get("source")) or "Unknown"
        )

        cleaned_article["published_date"] = (
            clean_text(article.get("published_date")) or "Unknown"
        )

        # Store the cleaned article
        cleaned_articles.append(cleaned_article)

    # Return cleaned articles and statistics
    return {
        "articles": cleaned_articles,
        "discarded_count": discarded_count,
        "cleaned_count": len(cleaned_articles)
    }