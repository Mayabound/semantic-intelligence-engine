"""Orchestrate the Semantic Intelligence Engine research-discovery pipeline.

This module connects the existing Steps 3-5 without changing their standalone
responsibilities:
    1. Analyze the user's research statement.
    2. Classify its primary domain, secondary domains, and subdomains.
    3. Extract primary, secondary, and related keywords.
    4. Recommend matching sources from the curated local catalogue.

It does not search the recommended platforms or generate a research answer.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .statement_analyzer import analyze_statement
from .domain_classifier import classify_domain
from .keyword_extractor import extract_keywords
from .source_recommender import recommend_sources


MAX_STATEMENT_LENGTH = 2000
PIPELINE_NAME = "Semantic Intelligence Engine Research Discovery"
PIPELINE_VERSION = "1.0.0"
DEFAULT_RECOMMENDATIONS = 8


def _validate_statement(statement: Any) -> str:
    """Validate and normalize the user's research statement."""
    if not isinstance(statement, str):
        raise ValueError("Research statement must be a string.")

    normalized = " ".join(statement.split())
    if not normalized:
        raise ValueError("Research statement cannot be empty.")
    if len(normalized) > MAX_STATEMENT_LENGTH:
        raise ValueError(
            f"Research statement cannot exceed {MAX_STATEMENT_LENGTH} characters."
        )
    return normalized


def _safe_list(data: dict[str, Any], key: str) -> list[str]:
    """Return only non-empty string values for a keyword/domain list."""
    value = data.get(key, [])
    if not isinstance(value, list):
        return []

    output: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            continue
        item = " ".join(item.split())
        normalized = item.casefold()
        if item and normalized not in seen:
            seen.add(normalized)
            output.append(item)
    return output


def _require_dict(value: Any, stage_name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RuntimeError(f"The {stage_name} stage returned an invalid result.")
    return value


def discover_research(
    statement: str,
    *,
    use_llm: bool = True,
    catalog_path: str | Path | None = None,
    max_recommendations: int = DEFAULT_RECOMMENDATIONS,
) -> dict[str, Any]:
    """Run Steps 3-5 and return one combined research-discovery result.

    Args:
        statement: Natural-language research statement from the user.
        use_llm: Use the configured LLM for statement, domain, and keyword
            analysis. Set False for deterministic offline fallback operation.
        catalog_path: Optional path to the curated source_catalog.json file.
        max_recommendations: Number of source recommendations to return.

    Returns:
        A JSON-serializable dictionary containing statement analysis, domain
        classification, all three keyword groups, and ranked source
        recommendations.

    Notes:
        With use_llm=True, the pipeline can make up to three LLM requests:
        one each for statement analysis, domain classification, and keyword
        extraction. Source recommendation is local catalogue matching and
        does not make an LLM or network request.
    """
    user_statement = _validate_statement(statement)

    if isinstance(max_recommendations, bool) or not isinstance(max_recommendations, int):
        raise ValueError("max_recommendations must be an integer.")
    if not 1 <= max_recommendations <= 20:
        raise ValueError("max_recommendations must be between 1 and 20.")

    # Step 3A: interpret the statement and research objective.
    statement_result = _require_dict(
        analyze_statement(user_statement, use_llm=use_llm),
        "statement analysis",
    )

    # Step 3B: classify the disciplines using the statement context and the
    # same catalogue taxonomy that the recommender will later use.
    domain_result = _require_dict(
        classify_domain(
            user_statement,
            statement_analysis=statement_result,
            use_llm=use_llm,
            catalog_path=catalog_path,
        ),
        "domain classification",
    )

    # Step 4: extract three distinct groups and retain the extractor's method
    # and counts. Passing previous stage outputs avoids redundant analysis.
    keyword_result = _require_dict(
        extract_keywords(
            user_statement,
            statement_analysis=statement_result,
            domain_classification=domain_result,
            use_llm=use_llm,
        ),
        "keyword extraction",
    )

    primary_keywords = _safe_list(keyword_result, "primary_keywords")
    secondary_keywords = _safe_list(keyword_result, "secondary_keywords")
    related_keywords = _safe_list(keyword_result, "related_keywords")

    if not (primary_keywords or secondary_keywords or related_keywords):
        raise RuntimeError(
            "Keyword extraction returned no usable keywords. "
            "Check the LLM response or deterministic fallback."
        )

    # Step 5: source recommendation uses the same statement, domain and
    # keyword results. It only consults the local curated catalogue.
    source_result = _require_dict(
        recommend_sources(
            user_statement,
            statement_analysis=statement_result,
            domain_classification=domain_result,
            keywords=keyword_result,
            catalog_path=catalog_path,
            max_recommendations=max_recommendations,
        ),
        "source recommendation",
    )

    recommendations = source_result.get("recommendations", [])
    if not isinstance(recommendations, list):
        raise RuntimeError("The source recommender returned an invalid recommendations list.")

    # Explicitly expose keyword groups as a dedicated top-level object. This
    # avoids the previous ambiguity where users only saw per-source
    # 'matched_keywords' and could not see the complete extracted groups.
    return {
        "pipeline": {
            "name": PIPELINE_NAME,
            "version": PIPELINE_VERSION,
            "use_llm": use_llm,
            "source_search_performed": False,
        },
        "original_statement": user_statement,
        "statement_analysis": statement_result,
        "domain_classification": domain_result,
        "keywords": {
            "primary_keywords": primary_keywords,
            "secondary_keywords": secondary_keywords,
            "related_keywords": related_keywords,
            "keyword_method": keyword_result.get("keyword_method", "unknown"),
            "keyword_counts": {
                "primary": len(primary_keywords),
                "secondary": len(secondary_keywords),
                "related": len(related_keywords),
            },
        },
        "source_recommendations": {
            "catalog_name": source_result.get("catalog_name", ""),
            "catalog_version": source_result.get("catalog_version", "unknown"),
            "total_catalog_sources": source_result.get("total_catalog_sources", 0),
            "selected_sources": len(recommendations),
            "recommendation_method": source_result.get(
                "recommendation_method", "catalogue_metadata_matching"
            ),
            "search_performed": source_result.get("search_performed", False),
            "recommendations": recommendations,
            "notice": source_result.get("notice", ""),
        },
        "stage_methods": {
            "statement_analysis": statement_result.get("analysis_method", "unknown"),
            "domain_classification": domain_result.get("classification_method", "unknown"),
            "keyword_extraction": keyword_result.get("keyword_method", "unknown"),
        },
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the complete SIE research-discovery pipeline (Steps 3-5)."
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use deterministic local fallbacks instead of calling the configured LLM.",
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=None,
        help="Optional path to source_catalog.json (defaults to the project-root file).",
    )
    parser.add_argument(
        "--max-recommendations",
        type=int,
        default=DEFAULT_RECOMMENDATIONS,
        help=f"Maximum source recommendations (1-20; default {DEFAULT_RECOMMENDATIONS}).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to save the combined JSON result.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        statement = input("Enter your research statement: ").strip()
        result = discover_research(
            statement,
            use_llm=not args.offline,
            catalog_path=args.catalog,
            max_recommendations=args.max_recommendations,
        )
        rendered = json.dumps(result, indent=2, ensure_ascii=False)

        if args.output:
            output_path = args.output.expanduser().resolve()
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered + "\n", encoding="utf-8")
            print(f"Combined research-discovery result saved to: {output_path}")

        print(rendered)
        return 0
    except (ValueError, FileNotFoundError, RuntimeError) as error:
        print(f"Research-discovery error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nResearch discovery cancelled.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
