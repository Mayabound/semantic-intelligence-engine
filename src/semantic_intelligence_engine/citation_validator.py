import re


# Function to validate citations in generated responses
def validate_citations(response, sources):

    # Initialize validation result
    result = {
        "is_valid": False,
        "valid_citations": [],
        "invalid_citations": [],
        "cited_sources": {},
        "citation_count": 0,
        "has_citations": False,
        "contains_urls": False
    }

    # Validate generated response
    if not isinstance(response, str) or not response.strip():
        return result

    # Extract text enclosed within square brackets
    citation_markers = re.findall(
        r"\[([^\[\]\r\n]*)\]",
        response
    )

    # Process extracted citation markers
    for marker in citation_markers:

        marker = marker.strip()

        # Ignore brackets unrelated to source citations
        if not re.search(r"\bS\s*\d", marker, re.IGNORECASE):
            continue

        # Validate citation identifier format
        if not re.fullmatch(r"S[1-9]\d*", marker):

            if marker not in result["invalid_citations"]:
                result["invalid_citations"].append(marker)

            continue

        # Check whether the cited source exists
        if marker in sources:

            # Prevent duplicate citation identifiers
            if marker not in result["valid_citations"]:

                result["valid_citations"].append(marker)

                # Map citation to original source information
                result["cited_sources"][marker] = sources[marker]

        else:

            # Record fabricated source identifiers
            if marker not in result["invalid_citations"]:
                result["invalid_citations"].append(marker)

    # Calculate unique citation count
    result["citation_count"] = len(
        result["valid_citations"]
    )

    # Check whether valid citations are present
    result["has_citations"] = (
        result["citation_count"] > 0
    )

    # Detect URLs generated directly by the LLM
    result["contains_urls"] = bool(
        re.search(
            r"https?://|www\.",
            response,
            re.IGNORECASE
        )
    )

    # Determine overall citation validity
    result["is_valid"] = (
        result["has_citations"]
        and not result["invalid_citations"]
        and not result["contains_urls"]
    )

    return result