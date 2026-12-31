from semantic_intelligence_engine.citation_validator import validate_citations


def main():

    # Synthetic source mapping
    sources = {
        "S1": {
            "title": "Solar energy development",
            "url": "https://example.com/solar"
        },
        "S2": {
            "title": "Wind energy research",
            "url": "https://example.com/wind"
        }
    }

    # Define citation validation test cases
    test_cases = [
        {
            "name": "Valid citations",
            "response": "Solar research [S1] and wind research [S2].",
            "expected": True
        },
        {
            "name": "Fabricated citation",
            "response": "Solar research [S1] and new research [S9].",
            "expected": False
        },
        {
            "name": "Missing citations",
            "response": "Renewable energy technology is developing.",
            "expected": False
        },
        {
            "name": "Duplicate valid citations",
            "response": "Solar research [S1] and improvements [S1].",
            "expected": True
        },
        {
            "name": "Generated URL",
            "response": "Solar research [S1]. https://example.com/fake",
            "expected": False
        },
        {
            "name": "Malformed citation",
            "response": "Renewable energy research [S1, S2].",
            "expected": False
        },
        {
            "name": "Empty response",
            "response": "",
            "expected": False
        }
    ]

    # Execute all validation tests
    for test in test_cases:

        result = validate_citations(
            test["response"],
            sources
        )

        assert result["is_valid"] == test["expected"], (
            f"Test failed: {test['name']}"
        )

        print("PASSED:", test["name"])

    print("\nAll citation validation tests passed.")


if __name__ == "__main__":
    main()