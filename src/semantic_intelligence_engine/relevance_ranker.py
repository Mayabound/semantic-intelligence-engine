"""Semantic relevance ranking for retrieved web evidence."""

from functools import lru_cache
import logging
import math

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_model():
    """Load the embedding model once, only when ranking is required."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as error:
        raise RuntimeError(
            "sentence-transformers is not installed. Run: "
            "python -m pip install -r requirements.txt"
        ) from error

    return SentenceTransformer(
        "sentence-transformers/all-MiniLM-L6-v2",
        device="cpu",
    )


def rank_articles(query, articles, threshold=0.35):
    """Return copies of relevant articles sorted by cosine similarity."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must be a non-empty string.")

    if not articles:
        return []

    try:
        threshold = float(threshold)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Threshold must be a number.") from error

    valid_articles = []
    article_texts = []

    for article in articles:
        if not isinstance(article, dict):
            continue

        title = article.get("title") or ""
        description = article.get("description") or ""
        if not isinstance(title, str):
            title = ""
        if not isinstance(description, str):
            description = ""

        text = f"{title} {description}".strip()
        if not text:
            continue

        valid_articles.append(article)
        article_texts.append(text)

    if not valid_articles:
        return []

    model = _get_model()
    query_embedding = model.encode(query.strip(), convert_to_tensor=True)
    article_embeddings = model.encode(
        article_texts,
        convert_to_tensor=True,
    )

    from sentence_transformers import util

    similarity_scores = util.cos_sim(
        query_embedding,
        article_embeddings,
    )[0]

    ranked_articles = []
    for article, raw_score in zip(valid_articles, similarity_scores):
        score = float(raw_score.item())
        if not math.isfinite(score) or score < threshold:
            continue

        ranked_article = article.copy()
        ranked_article["relevance_score"] = score
        ranked_articles.append(ranked_article)

    ranked_articles.sort(
        key=lambda item: item["relevance_score"],
        reverse=True,
    )
    return ranked_articles
