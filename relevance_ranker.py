from sentence_transformers import SentenceTransformer, util

# Load pretrained embedding model
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2",
    device="cpu"
)


def rank_articles(query, articles, threshold=0.35):

    # Handle empty article list
    if not articles:
        return []

    article_texts = []

    # Combine article title and description
    for article in articles:

        title = article.get("title") or ""
        description = article.get("description") or ""

        text = title + " " + description

        article_texts.append(text)

    # Convert original query into an embedding
    query_embedding = model.encode(
        query,
        convert_to_tensor=True
    )

    # Convert all articles into embeddings
    article_embeddings = model.encode(
        article_texts,
        convert_to_tensor=True
    )

    # Calculate cosine similarity
    similarity_scores = util.cos_sim(
        query_embedding,
        article_embeddings
    )[0]

    ranked_articles = []

    # Assign relevance score to each article
    for article, score in zip(articles, similarity_scores):

        score = float(score.item())

        # Retain only sufficiently relevant articles
        if score >= threshold:

            ranked_article = article.copy()

            ranked_article["relevance_score"] = score

            ranked_articles.append(ranked_article)

    # Sort articles from highest to lowest relevance
    ranked_articles.sort(
        key=lambda article: article["relevance_score"],
        reverse=True
    )

    return ranked_articles
# Testing the relevance ranking module independently
if __name__ == "__main__":

 from sentence_transformers import SentenceTransformer, util

# Load pretrained embedding model
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2",
    device="cpu"
)


def rank_articles(query, articles, threshold=0.35):

    # Handle empty article list
    if not articles:
        return []

    article_texts = []

    # Combine article title and description
    for article in articles:

        title = article.get("title") or ""
        description = article.get("description") or ""

        text = title + " " + description

        article_texts.append(text)

    # Convert original query into an embedding
    query_embedding = model.encode(
        query,
        convert_to_tensor=True
    )

    # Convert all articles into embeddings
    article_embeddings = model.encode(
        article_texts,
        convert_to_tensor=True
    )

    # Calculate cosine similarity
    similarity_scores = util.cos_sim(
        query_embedding,
        article_embeddings
    )[0]

    ranked_articles = []

    # Assign relevance score to each article
    for article, score in zip(articles, similarity_scores):

        score = float(score.item())

        # Retain only sufficiently relevant articles
        if score >= threshold:

            ranked_article = article.copy()

            ranked_article["relevance_score"] = score

            ranked_articles.append(ranked_article)

    # Sort articles from highest to lowest relevance
    ranked_articles.sort(
        key=lambda article: article["relevance_score"],
        reverse=True
    )

    return ranked_articles