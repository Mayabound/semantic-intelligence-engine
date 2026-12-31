from semantic_intelligence_engine.prompt_builder import build_prompt


def main():

    # Sample user query
    query = "Recent developments in renewable energy"

    # Synthetic evidence for prompt construction testing
    articles = [
        {
            "title": "Solar energy development",
            "description": (
                "Researchers are investigating improvements "
                "in solar panel efficiency."
            ),
            "source": "Synthetic Test Source",
            "published_date": "2026-12-16",
            "url": "https://example.com/solar",
            "relevance_score": 0.85,
            "ai_allowed": True
        },
        {
            "title": "Wind energy research",
            "description": (
                "Research is focused on improving "
                "wind turbine performance."
            ),
            "source": "Synthetic Test Source",
            "published_date": "2026-12-16",
            "url": "https://example.com/wind",
            "relevance_score": 0.79,
            "ai_allowed": True
        }
    ]

    # Construct the LLM prompt
    result = build_prompt(
        query,
        articles,
        max_sources=5
    )

    # Display system instructions
    print("\n" + "=" * 60)
    print("SYSTEM PROMPT")
    print("=" * 60)

    print(result["system_prompt"])

    # Display constructed user prompt
    print("\n" + "=" * 60)
    print("CONSTRUCTED USER PROMPT")
    print("=" * 60)

    print(result["prompt"])

    # Display source mapping
    print("\n" + "=" * 60)
    print("SOURCE MAPPING")
    print("=" * 60)

    for source_id, source in result["sources"].items():

        print("\nSource ID:", source_id)
        print("Title:", source["title"])
        print("Publisher:", source["source"])
        print("URL:", source["url"])

    # Display context statistics
    print("\n" + "=" * 60)
    print("CONTEXT STATISTICS")
    print("=" * 60)

    print("Available articles:", len(articles))
    print("Selected sources:", result["source_count"])
    print("User prompt characters:", len(result["prompt"]))

    # Verify source construction
    assert result["source_count"] == 2

    assert result["sources"]["S1"]["url"] == (
        "https://example.com/solar"
    )

    assert result["sources"]["S2"]["url"] == (
        "https://example.com/wind"
    )

    print("\nPrompt construction test passed.")


if __name__ == "__main__":
    main()