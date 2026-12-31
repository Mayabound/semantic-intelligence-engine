from semantic_intelligence_engine.relevance_ranker import rank_articles
from semantic_intelligence_engine.rag_engine import generate_rag_response


def main():

    # Sample user query
    query = "Recent developments in renewable energy"

    # Synthetic evidence for RAG testing
    articles = [
        {
            "title": "Solar energy technology development",
            "description": (
                "A fictional research team is developing "
                "solar panels with improved energy conversion "
                "efficiency and reduced manufacturing costs."
            ),
            "source": "Synthetic Test Source A",
            "published_date": "2026-12-16",
            "url": "https://example.com/solar",
            "ai_allowed": True
        },
        {
            "title": "Wind energy technology development",
            "description": (
                "A fictional engineering project focuses on "
                "improving wind turbine performance using "
                "advanced blade designs."
            ),
            "source": "Synthetic Test Source B",
            "published_date": "2026-12-16",
            "url": "https://example.com/wind",
            "ai_allowed": True
        },
        {
            "title": "New mobile gaming application",
            "description": (
                "A fictional software company has developed "
                "a new multiplayer mobile game."
            ),
            "source": "Synthetic Test Source C",
            "published_date": "2026-12-16",
            "url": "https://example.com/gaming",
            "ai_allowed": True
        }
    ]

    print("\nUser Query:", query)

    print("\nRanking available evidence...")

    # Filter sources approved for AI processing
    eligible_articles = [
        article for article in articles
        if article.get("ai_allowed") is True
    ]

    # Rank articles using semantic similarity
    ranked_articles = rank_articles(
        query,
        eligible_articles,
        threshold=0.35
    )

    # Display relevance ranking statistics
    print("\nRelevance Ranking Statistics:")
    print("Available articles:", len(articles))
    print("Relevant articles:", len(ranked_articles))

    # Display ranked evidence
    for article in ranked_articles:

        print("\nTitle:", article["title"])

        print(
            "Relevance score:",
            round(article["relevance_score"], 4)
        )

    # Generate the RAG response
    rag_result = generate_rag_response(
        query,
        ranked_articles,
        max_sources=5
    )

    # Display the generated AI response
    print("\n" + "=" * 60)
    print("AI GENERATED COMMENT")
    print("=" * 60)

    print(rag_result["response"])

    # Display original evidence sources
    print("\n" + "=" * 60)
    print("AVAILABLE EVIDENCE SOURCES")
    print("=" * 60)

    for source_id, source in rag_result["sources"].items():

        print(f"\n[{source_id}] {source['title']}")
        print("Publisher:", source["source"])
        print("Published:", source["published_date"])
        print("URL:", source["url"])

    # Display generation statistics
    print("\n" + "=" * 60)
    print("RAG GENERATION STATISTICS")
    print("=" * 60)

    print("Status:", rag_result["status"])
    print("Model:", rag_result["model"])
    print("Evidence sources:", rag_result["source_count"])

    print("\nNote: This test uses fictional evidence.")


if __name__ == "__main__":
    main()