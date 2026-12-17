from news_retriever import retrieve_news


def aggregate_news(queries, max_queries=3, limit=10):

    # Store unique articles
    unique_articles = []

    # Store URLs that have already been retrieved
    seen_urls = set()

    # Count retrieved and duplicate articles
    total_retrieved = 0
    duplicate_count = 0
    missing_url_count = 0

    # Limit the number of search queries
    selected_queries = queries[:max_queries]

    for query in selected_queries:

        print("\nSearching for:", query)

        # Retrieve news for the current query
        articles = retrieve_news(query, limit=limit)

        total_retrieved += len(articles)

        print("Articles retrieved:", len(articles))

        for article in articles:

            article_url = article.get("url")

            # Skip articles without a source URL
            if not article_url:
                missing_url_count += 1
                continue

            # Check for duplicate articles
            if article_url in seen_urls:
                duplicate_count += 1
                continue

            # Record the URL
            seen_urls.add(article_url)

            # Record which query retrieved the article
            article["search_query"] = query

            # Store the unique article
            unique_articles.append(article)

    # Return articles and retrieval statistics
    return {
        "articles": unique_articles,
        "total_retrieved": total_retrieved,
        "duplicate_count": duplicate_count,
        "missing_url_count": missing_url_count
    }