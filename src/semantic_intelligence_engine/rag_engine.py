from .prompt_builder import build_prompt

from .llm_engine import (
    generate_response,
    LLM_MODEL,
    cloud_evidence_allowed
)

from .citation_validator import validate_citations


# Function to generate evidence-based AI responses
def generate_rag_response(
    query,
    articles,
    max_sources=5,
    analysis_instructions=""
):

    # Initialize response structure
    result = {
        "status": "failed",
        "query": query,
        "response": None,
        "sources": {},
        "source_count": 0,
        "model": LLM_MODEL,
        "citation_validation": None,
        "cited_sources": {},
        "citation_count": 0,
        "generation_attempts": 0
    }

    # Validate user query
    if not isinstance(query, str) or not query.strip():

        result["response"] = "Invalid user query."
        return result

    print("\nPreparing RAG context...")

    # Construct evidence-based prompt
    prompt_result = build_prompt(
        query,
        articles,
        max_sources=max_sources,
        max_context_chars=5500
    )

    # Extract selected source references
    sources = prompt_result["sources"]

    source_count = prompt_result["source_count"]

    result["sources"] = sources

    result["source_count"] = source_count

    print("Available articles:", len(articles))

    print("Selected evidence sources:", source_count)

    # Prevent unsupported generation
    if source_count == 0:

        result["status"] = "insufficient_evidence"

        result["response"] = (
            "Insufficient eligible evidence is available "
            "to generate a reliable response."
        )

        return result

    # Check permission for cloud processing
    if not cloud_evidence_allowed():

        result["status"] = "cloud_evidence_disabled"

        result["response"] = (
            "Cloud processing of retrieved evidence "
            "is disabled in the environment configuration."
        )

        return result

    # Add citation formatting instructions
    system_prompt = (
        prompt_result["system_prompt"]
        + "\nUse separate citation markers such as [S1] [S2]."
        + "\nDo not combine citations inside one bracket."
        + "\nDo not include source URLs."
        + "\nOnly cite sources that support the answer."
    )

    # Add intent-specific instructions
    if analysis_instructions:

        system_prompt += (
            "\nSearch-specific instructions:\n"
            + analysis_instructions
        )

    # Generate response and retry once for invalid citations
    for attempt in range(1, 3):

        result["generation_attempts"] = attempt

        print("\nAI generation attempt:", attempt)

        attempt_prompt = system_prompt

        if attempt == 2:

            attempt_prompt += (
                "\nThe previous answer failed citation validation."
                "\nUse only the supplied source identifiers."
                "\nAttach citations to factual statements."
                "\nProduce a shorter, complete answer."
            )

        # Generate evidence-based response
        generated_response = generate_response(
            prompt_result["prompt"],
            system_prompt=attempt_prompt
        )

        # Handle unsuccessful LLM generation
        if not generated_response:

            result["response"] = (
                "Unable to generate an AI response."
            )

            return result

        # Validate generated citations
        print("\nValidating generated citations...")

        citation_result = validate_citations(
            generated_response,
            sources
        )

        result["citation_validation"] = citation_result

        print(
            "Valid citations:",
            citation_result["valid_citations"]
        )

        print(
            "Invalid citations:",
            citation_result["invalid_citations"]
        )

        print(
            "Generated URLs detected:",
            citation_result["contains_urls"]
        )

        # Accept responses passing citation validation
        if citation_result["is_valid"]:

            result["response"] = generated_response

            result["cited_sources"] = (
                citation_result["cited_sources"]
            )

            result["citation_count"] = (
                citation_result["citation_count"]
            )

            result["status"] = "success"

            print("Citation validation passed.")

            print("RAG response generated successfully.")

            return result

        print("Citation validation failed.")

        if attempt == 1:

            print("Retrying generation once...")

    # Withhold responses failing validation
    result["status"] = "citation_invalid"

    result["response"] = (
        "The generated response did not pass "
        "citation validation and has been withheld."
    )

    return result