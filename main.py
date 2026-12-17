from search_service import execute_search


def main():

    query = input("Enter your query: ")
    query = query.strip()  ##inpuy cleaning

    if not query:
        print("Please enter a valid query.")
        return  ##for inout validation

    print("User query:", query)
    print("Character count:", len(query))

    words = query.split()
    print("Word count:", len(words)) #nlp using spaCy for it to be

    try:

        # Execute the complete search pipeline
        result = execute_search(query)

    except ValueError as error:

        print("Invalid query:", error)
        return

    except Exception as error:

        print(
            "Search execution failed:",
            type(error).__name__
        )

        return

    # Display search intent information
    print("\nSearch Intent:")

    intent = result["search_intent"]

    print("Detected intent:", intent["intent"])

    print("Search topic:", intent["search_topic"])

    print(
        "Classification method:",
        intent["classification_method"]
    )

    print(
        "Freshness required:",
        intent["freshness_required"]
    )

    # Display named entities
    print("\nNamed Entities:")

    for entity in result["nlp"]["entities"]:

        print(entity["text"], ":", entity["label"])

    # Display extracted keywords
    print("\nExtracted Keywords:")
    print(result["nlp"]["keywords"])

    # Display extracted common nouns
    print("\nExtracted Nouns:")
    print(result["nlp"]["nouns"])

    # Display intelligently expanded queries
    print("\nExpanded Search Queries:")

    for search_query in result["expanded_queries"]:

        print(search_query)

    # Extract retrieval and processing statistics
    statistics = result["statistics"]

    # Display retrieval statistics
    print("\nRetrieval Statistics:")

    print(
        "Total retrieved:",
        statistics["total_news_retrieved"]
    )

    print(
        "Duplicates removed:",
        statistics["duplicates_removed"]
    )

    print(
        "Missing URLs:",
        statistics["missing_urls"]
    )

    print(
        "Unique articles:",
        statistics["unique_articles"]
    )

    print(
        "YouTube videos retrieved:",
        statistics["youtube_videos"]
    )

    # Display data cleaning statistics
    print("\nData Cleaning Statistics:")

    print(
        "Articles discarded:",
        statistics["articles_discarded"]
    )

    print(
        "Cleaned articles:",
        statistics["cleaned_articles"]
    )

    # Display relevance ranking statistics
    print("\nRelevance Ranking Statistics:")

    print(
        "Articles before ranking:",
        statistics["articles_before_ranking"]
    )

    print(
        "Irrelevant articles removed:",
        statistics["irrelevant_articles_removed"]
    )

    print(
        "Relevant articles:",
        statistics["relevant_articles"]
    )

    # Extract AI-generated response
    ai_result = result["ai"]

    # Display evidence selection policy
    print("\n" + "=" * 60)
    print("EVIDENCE SELECTION POLICY")
    print("=" * 60)

    for key, value in ai_result.get(
        "evidence_policy",
        {}
    ).items():

        print(key, ":", value)

    # Display evidence selection statistics
    print("\n" + "=" * 60)
    print("EVIDENCE SELECTION STATISTICS")
    print("=" * 60)

    for key, value in ai_result.get(
        "evidence_statistics",
        {}
    ).items():

        print(key, ":", value)

    # Display AI-generated comment
    print("\n" + "=" * 60)
    print("AI GENERATED COMMENT")
    print("=" * 60)

    print(ai_result["response"])

    print(
        "\nEvidence provider:",
        ai_result["evidence_provider"]
    )

    print("Analysis is based on eligible retrieved evidence.")

    # Display generation statistics
    print("\nGeneration status:", ai_result["status"])

    print("Model:", ai_result["model"])

    print("Evidence sources:", ai_result["source_count"])

    print("Total citations:", ai_result["citation_count"])

    print(
        "Generation attempts:",
        ai_result.get("generation_attempts", 0)
    )

    # Display validated source citations
    print("\n" + "=" * 60)
    print("CITED SOURCES")
    print("=" * 60)

    if not ai_result["citations"]:

        print("No validated citations available.")

    for source_id, source in ai_result["citations"].items():

        print(f"\n[{source_id}] {source['title']}")

        print("Publisher:", source["source"])

        print("Published:", source["published_date"])

        print("URL:", source["url"])

        # Display individual evidence relevance scores
        print(
            "Semantic relevance:",
            source.get("semantic_score")
        )

        print(
            "Provider relevance:",
            source.get("provider_score")
        )

        print(
            "Title relevance:",
            source.get("title_relevance")
        )

        print(
            "Selection score:",
            source.get("selection_score")
        )

        print(
            "Age in days:",
            source.get("age_days")
        )

        print(
            "Date status:",
            source.get("date_status")
        )

        print(
            "Source class:",
            source.get("source_class")
        )

        print(
            "Selection reason:",
            source.get("selection_reason")
        )

        print("-" * 50)

    # Extract retrieved news articles
    articles = result["news"]

    # Display retrieved news
    print("\n" + "=" * 60)
    print("NEWS SEARCH RESULTS")
    print("=" * 60)

    if not articles:

        print("No sufficiently relevant articles found.")

    print("Total articles:", len(articles))

    for article in articles:

        print("\nTitle:", article["title"])

        print("Description:", article["description"])

        print("Source:", article["source"])

        print("Author:", article["author"])

        print("Published:", article["published_date"])

        print("Category:", article["category"])

        print("URL:", article["url"])

        # Display which search query retrieved the article
        print("Search query:", article["search_query"])

        # Display semantic relevance score
        print(
            "Relevance score:",
            round(article["relevance_score"], 4)
        )

        print("-" * 50)

    # Extract retrieved YouTube videos
    youtube_results = result["youtube"]

    # Display retrieved YouTube videos
    print("\n" + "=" * 60)
    print("YOUTUBE SEARCH RESULTS")
    print("=" * 60)

    if not youtube_results:

        print("No YouTube videos retrieved.")

    print("Total videos:", len(youtube_results))

    for video in youtube_results:

        print("\nTitle:", video["title"])

        print("Description:", video["description"])

        print("Platform:", video["platform"])

        print("Channel:", video["author"])

        print("Published:", video["published_date"])

        print("URL:", video["url"])

        print("-" * 50)

    # Display database storage information
    print("\n" + "=" * 60)
    print("DATABASE STORAGE")
    print("=" * 60)

    print(
        "Database status:",
        result["database"]["status"]
    )

    print(
        "Query saved:",
        result["database"]["query_saved"]
    )

    print(
        "Response saved:",
        result["database"]["response_saved"]
    )

    print(
        "Response eligible for storage:",
        ai_result.get("storage_allowed", False)
    )

    print("Query ID:", result["query_id"])

    print("Response ID:", result["response_id"])

    # Display overall search statistics
    print("\n" + "=" * 60)
    print("OVERALL SEARCH SUMMARY")
    print("=" * 60)

    print("Original query:", result["query"])

    print("Search intent:", intent["intent"])

    print(
        "Expanded queries:",
        len(result["expanded_queries"])
    )

    print(
        "Relevant news articles:",
        statistics["relevant_articles"]
    )

    print(
        "YouTube videos:",
        statistics["youtube_videos"]
    )

    print(
        "Total displayed results:",
        statistics["total_displayed_results"]
    )

    print("RAG evidence sources:", ai_result["source_count"])

    print("Validated citations:", ai_result["citation_count"])

    print("AI generation status:", ai_result["status"])

    # Display source attribution
    print("\nData Providers:")

    print("News:", result["providers"]["news"])
    print("https://currentsapi.services/")

    print(
        "Social Media:",
        result["providers"]["social_media"]
    )

    print("https://www.youtube.com/")

    print(
        "RAG Evidence:",
        result["providers"]["rag_evidence"]
    )

    # Display the actual evidence provider URL
    if ai_result["evidence_provider"] == "Tavily Web Search":

        print("https://tavily.com/")

    elif ai_result["evidence_provider"] == "Federal Register":

        print("https://www.federalregister.gov/")

    print("\nAI Model:", ai_result["model"])


if __name__ == "__main__":
    main()