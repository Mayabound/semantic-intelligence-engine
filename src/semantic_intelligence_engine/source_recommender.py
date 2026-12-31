"""Recommend research sources from the curated SIE source catalogue.

This module performs deterministic metadata matching. It does not query the
recommended platforms, generate source URLs, or claim that any search was run.

Expected inputs are the outputs from:
- statement_analyzer.analyze_statement
- domain_classifier.classify_domain
- keyword_extractor.extract_keywords

The catalogue is the authority for source names, URLs, access notes, and scope.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .paths import SOURCE_CATALOG_PATH

DEFAULT_CATALOG_PATH = SOURCE_CATALOG_PATH
MAX_STATEMENT_LENGTH = 2000
MAX_KEYWORD_LENGTH = 100
MAX_RECOMMENDATIONS = 20
DEFAULT_RECOMMENDATIONS = 8

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "between", "by", "for",
    "from", "in", "into", "is", "it", "of", "on", "or", "the", "to",
    "with", "within", "about", "across", "using", "via", "research",
    "study", "studies", "latest", "recent", "current", "new", "emerging",
    "development", "developments", "advancement", "advancements", "analysis",
}

# Broad discipline names are useful for matching sources, but usually weaken
# platform search phrases. Keep topic-specific terms instead.
GENERIC_DOMAIN_TERMS = {
    "engineering", "computer science", "electrical engineering",
    "mechanical engineering", "medicine", "law", "business", "economics",
    "finance", "natural sciences", "environmental sciences", "social sciences",
    "public policy", "agriculture", "mathematics", "physics", "astronomy",
    "technology", "intellectual property", "multidisciplinary", "patents",
}

# Objective-specific bonuses reward sources whose resource types match the
# research task. The bonus is deliberately metadata-based, not LLM-generated.
OBJECTIVE_RESOURCE_HINTS: dict[str, tuple[str, ...]] = {
    "state_of_the_art": (
        "journal_articles", "conference_papers", "preprints", "technical_reports",
        "research_articles", "books",
    ),
    "comparison": ("datasets", "statistics", "journal_articles", "conference_papers"),
    "impact_analysis": ("datasets", "statistics", "reports", "journal_articles"),
    "evaluation": ("datasets", "standards", "technical_reports", "journal_articles"),
    "design_or_development": ("technical_reports", "software", "patents", "conference_papers"),
    "policy_or_legal_analysis": ("legislation", "regulations", "case_law", "policy_reports"),
    "clinical_or_health_review": (
        "clinical_trials", "systematic_reviews", "medical_literature",
        "clinical_guidelines", "drug_trials", "interventional_studies",
    ),
    "patent_landscape": ("patents", "patent_applications", "prior_art", "inventions"),
    "historical_analysis": ("historical_records", "case_law", "books", "journal_articles"),
    "general_research": ("journal_articles", "books", "reports", "datasets"),
}

OBJECTIVE_CATEGORY_HINTS: dict[str, tuple[str, ...]] = {
    "patent_landscape": ("patent", "prior_art", "invention"),
    "clinical_or_health_review": ("clinical", "biomedical", "systematic_review", "medical"),
    "policy_or_legal_analysis": ("legislation", "case_law", "legal", "law", "policy"),
}


def _clean_string(value: Any, limit: int = 300) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()[:limit]


def _slug(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    text = value.casefold().strip()
    text = re.sub(r"[\s-]+", "_", text)
    text = re.sub(r"[^a-z0-9_]+", "", text)
    return text.strip("_")


def _as_string_list(value: Any, limit: int = 20, item_limit: int = 100) -> list[str]:
    if not isinstance(value, list):
        return []
    output: list[str] = []
    seen: set[str] = set()
    for item in value:
        item = _clean_string(item, item_limit)
        key = item.casefold()
        if item and key not in seen:
            seen.add(key)
            output.append(item)
        if len(output) >= limit:
            break
    return output


def _extract_catalog_records(catalog: Any) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if not isinstance(catalog, dict):
        raise ValueError("Source catalogue root must be a JSON object.")
    raw_sources = catalog.get("sources")
    if not isinstance(raw_sources, list) or not raw_sources:
        raise ValueError("Source catalogue must contain a non-empty 'sources' list.")

    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_sources, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"Source entry {index} must be a JSON object.")

        source_id = _clean_string(raw.get("source_id"), 100)
        name = _clean_string(raw.get("name"), 200)
        url = _clean_string(raw.get("url"), 1000)
        category = _clean_string(raw.get("category"), 120)
        parsed_url = urlparse(url)

        if not source_id or not name or not category:
            raise ValueError(f"Source entry {index} is missing source_id, name, or category.")
        if source_id in seen_ids:
            raise ValueError(f"Duplicate source_id in catalogue: {source_id}")
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname:
            raise ValueError(f"Source '{source_id}' has an invalid HTTP(S) URL.")
        if not isinstance(raw.get("domains", []), list):
            raise ValueError(f"Source '{source_id}' has an invalid domains field.")
        if not isinstance(raw.get("subdomains", []), list):
            raise ValueError(f"Source '{source_id}' has an invalid subdomains field.")
        if not isinstance(raw.get("resource_types", []), list):
            raise ValueError(f"Source '{source_id}' has an invalid resource_types field.")

        record = dict(raw)
        record["source_id"] = source_id
        record["name"] = name
        record["url"] = url
        record["category"] = category
        record["domains"] = _as_string_list(raw.get("domains", []), limit=60)
        record["subdomains"] = _as_string_list(raw.get("subdomains", []), limit=80)
        record["resource_types"] = _as_string_list(raw.get("resource_types", []), limit=80)
        record["geographic_scope"] = _as_string_list(raw.get("geographic_scope", []), limit=30)
        seen_ids.add(source_id)
        records.append(record)

    return catalog, records


def load_source_catalog(catalog_path: str | Path | None = None) -> dict[str, Any]:
    """Load and validate the curated source catalogue from disk."""
    path = Path(catalog_path) if catalog_path else DEFAULT_CATALOG_PATH
    if not path.is_file():
        raise FileNotFoundError(
            f"Could not find source catalogue at '{path}'. Place source_catalog.json in the project data/ directory."
        )
    try:
        with path.open("r", encoding="utf-8") as catalog_file:
            catalog = json.load(catalog_file)
    except json.JSONDecodeError as error:
        raise ValueError(f"Source catalogue contains invalid JSON: {error.msg}") from error
    metadata, sources = _extract_catalog_records(catalog)
    return {
        "catalog_name": _clean_string(metadata.get("catalog_name"), 200),
        "catalog_version": _clean_string(metadata.get("catalog_version"), 40) or "unknown",
        "schema_version": _clean_string(metadata.get("schema_version"), 40) or "unknown",
        "sources": sources,
    }


def _clean_search_phrase(value: Any) -> str:
    """Remove common request framing while preserving the research subject."""
    text = _clean_string(value, 300)
    if not text:
        return ""
    patterns = (
        r"^(?:latest|recent|current|emerging)\s+(?:advancements?|advances?|developments?|trends?|innovations?)\s+(?:in|of|on|about|for)\s+",
        r"^(?:patent|invention)\s+landscape(?:\s+(?:for|of|in|on)\s+|$)",
        r"^(?:legal|regulatory|policy)\s+(?:framework|analysis|review)\s+(?:for|of|on|in)\s+",
        r"^(?:latest|recent|current)\s+(?:clinical\s+)?trials?\s+(?:for|of|on|in)\s+",
        r"^(?:impact|effects?|effect|role|applications?|challenges?)\s+(?:of|in|on|for)\s+",
        r"^(?:historical\s+)?history\s+(?:of|in|on)\s+",
        r"^(?:research|study|investigation)\s+(?:on|into|of)\s+",
    )
    for pattern in patterns:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(?:in|on|of|for|about)\b", " ", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip(" .?!")[:MAX_KEYWORD_LENGTH]


def _normalize_keyword_groups(keywords: dict[str, Any] | None, topic: str) -> dict[str, list[str]]:
    keywords = keywords if isinstance(keywords, dict) else {}

    def clean_group(value: Any, limit: int) -> list[str]:
        raw_items = _as_string_list(value, limit=limit, item_limit=MAX_KEYWORD_LENGTH)
        output: list[str] = []
        seen: set[str] = set()
        for raw in raw_items:
            term = _clean_search_phrase(raw)
            key = term.casefold()
            if term and key not in seen:
                seen.add(key)
                output.append(term)
        return output

    primary = clean_group(keywords.get("primary_keywords", []), 5)
    secondary = clean_group(keywords.get("secondary_keywords", []), 8)
    related = clean_group(keywords.get("related_keywords", []), 10)
    if not primary and topic:
        cleaned_topic = _clean_search_phrase(topic)
        if cleaned_topic:
            primary = [cleaned_topic]
    # A term is shown only in its highest-priority group.
    used = {item.casefold() for item in primary}
    secondary = [item for item in secondary if item.casefold() not in used]
    used.update(item.casefold() for item in secondary)
    related = [item for item in related if item.casefold() not in used]
    return {"primary": primary, "secondary": secondary, "related": related}


def _tokens(value: str) -> set[str]:
    return {
        token for token in re.findall(r"[a-z0-9]+", value.casefold())
        if len(token) > 1 and token not in STOP_WORDS
    }


def _keyword_metadata_matches(source: dict[str, Any], keyword_groups: dict[str, list[str]]) -> list[str]:
    metadata_values: list[str] = []
    for field in ("name", "category", "domains", "subdomains", "resource_types"):
        value = source.get(field, [])
        if isinstance(value, list):
            metadata_values.extend(str(item).replace("_", " ") for item in value)
        elif isinstance(value, str):
            metadata_values.append(value.replace("_", " "))
    metadata_tokens = _tokens(" ".join(metadata_values))

    matches: list[str] = []
    all_keywords = keyword_groups["primary"] + keyword_groups["secondary"] + keyword_groups["related"]
    for keyword in all_keywords:
        keyword_tokens = _tokens(keyword)
        if not keyword_tokens:
            continue
        overlap = len(keyword_tokens & metadata_tokens) / len(keyword_tokens)
        if overlap >= 0.5:
            matches.append(keyword)
    return matches


def _objective_bonus(source: dict[str, Any], objective_type: str) -> tuple[int, str | None]:
    hints = OBJECTIVE_RESOURCE_HINTS.get(objective_type, ())
    resources = {_slug(item) for item in source.get("resource_types", [])}
    categories = _slug(source.get("category", ""))

    matched_resources = [hint for hint in hints if any(hint in item for item in resources)]
    category_hints = OBJECTIVE_CATEGORY_HINTS.get(objective_type, ())
    matched_categories = [hint for hint in category_hints if hint in categories]

    if objective_type == "patent_landscape" and (
        "patent" in categories or "patent" in resources or matched_resources or matched_categories
    ):
        return 34, "Its catalogue category or resource types are specifically relevant to patent and prior-art discovery."
    if objective_type == "clinical_or_health_review" and (matched_resources or matched_categories):
        return 18, "Its catalogue metadata includes clinical, biomedical, or evidence-review resources."
    if objective_type == "policy_or_legal_analysis" and (matched_resources or matched_categories):
        return 16, "Its catalogue metadata includes legislation, legal, case-law, or policy resources."
    if matched_resources:
        return 8, "Its resource types align with the stated research objective."
    return 0, None


def _category_fit_bonus(source: dict[str, Any], objective_type: str) -> tuple[int, str | None]:
    """Give a small preference to discovery-oriented platform categories."""
    category = _slug(source.get("category", ""))
    if category == "multidisciplinary_scholarly_search":
        return 6, "Useful as a broad first-pass scholarly search across disciplines."
    if category == "open_scholarly_catalog":
        return 4, "Useful for exploring related scholarly works and research metadata."
    if category == "scholarly_discovery_engine":
        return 4, "Useful for paper discovery and citation-connected exploration."
    if category == "preprint_repository" and objective_type in {"state_of_the_art", "general_research"}:
        return 4, "Useful for discovering recent preprints alongside peer-reviewed literature."
    return 0, None


def _objective_mismatch_penalty(source: dict[str, Any], objective_type: str) -> tuple[int, str | None]:
    """Down-rank clearly off-purpose specialist catalogues for focused tasks."""
    category = _slug(source.get("category", ""))
    source_domains = {_slug(item) for item in source.get("domains", [])}
    resources = {_slug(item) for item in source.get("resource_types", [])}
    is_patent_source = "patent" in category or "patent" in resources or "patents" in source_domains

    if objective_type == "patent_landscape" and not is_patent_source:
        # General scholarly and legal materials can be useful as supporting
        # context, but should not outrank patent search systems for a patent map.
        if "multidisciplinary" in source_domains or any(tag in category for tag in ("legal", "case_law", "legislation")):
            return -12, "Ranked below dedicated patent-search platforms for this patent-landscape objective."
    elif objective_type == "clinical_or_health_review" and is_patent_source:
        return -18, "Ranked lower because this request is for clinical/health evidence rather than patent discovery."
    elif objective_type == "policy_or_legal_analysis" and is_patent_source:
        return -10, "Ranked lower because this request is for legal/policy materials rather than patent discovery."
    return 0, None


def _score_source(
    source: dict[str, Any],
    primary_domain: str,
    secondary_domains: list[str],
    subdomains: list[str],
    keyword_groups: dict[str, list[str]],
    objective_type: str,
    geographic_scope: str,
    focus_is_override: bool = False,
) -> tuple[int, list[str], list[str]]:
    source_domains = {_slug(item) for item in source.get("domains", [])}
    source_subdomains = {_slug(item) for item in source.get("subdomains", [])}
    score = 0
    reasons: list[str] = []
    matched_domains: list[str] = []
    matched_subdomains: list[str] = []

    if primary_domain and primary_domain in source_domains:
        score += 32
        matched_domains.append(primary_domain)
        if focus_is_override and primary_domain == "patents":
            reasons.append("Matches the patent-discovery focus indicated by the research objective.")
        else:
            reasons.append(f"Matches the primary research domain: {primary_domain.replace('_', ' ')}.")

    for domain in secondary_domains:
        if domain in source_domains and domain not in matched_domains:
            matched_domains.append(domain)
    secondary_matches = [item for item in matched_domains if item != primary_domain]
    if secondary_matches:
        score += min(20, 10 * len(secondary_matches))
        labels = ", ".join(item.replace("_", " ") for item in secondary_matches)
        reasons.append(f"Also matches secondary domain(s): {labels}.")

    for subdomain in subdomains:
        if _slug(subdomain) in source_subdomains:
            matched_subdomains.append(_slug(subdomain))
    if matched_subdomains:
        score += min(18, 9 * len(set(matched_subdomains)))
        labels = ", ".join(dict.fromkeys(item.replace("_", " ") for item in matched_subdomains))
        reasons.append(f"Matches relevant subdomain(s): {labels}.")

    keyword_matches = _keyword_metadata_matches(source, keyword_groups)
    if keyword_matches:
        score += min(8, 2 * len(keyword_matches))
        reasons.append("Its indexed subject metadata overlaps with: " + ", ".join(keyword_matches[:4]) + ".")

    objective_score, objective_reason = _objective_bonus(source, objective_type)
    score += objective_score
    if objective_reason:
        reasons.append(objective_reason)

    category_score, category_reason = _category_fit_bonus(source, objective_type)
    score += category_score
    if category_reason:
        reasons.append(category_reason)

    mismatch_penalty, mismatch_reason = _objective_mismatch_penalty(source, objective_type)
    score += mismatch_penalty
    if mismatch_reason:
        reasons.append(mismatch_reason)

    geographic_values = {_slug(item) for item in source.get("geographic_scope", [])}
    requested_geo = _slug(geographic_scope)
    if requested_geo and requested_geo not in {"unspecified", "unknown", "none"}:
        if requested_geo in geographic_values:
            score += 7
            reasons.append(f"Matches the requested geographic scope: {geographic_scope}.")
        elif "global" in geographic_values:
            score += 3
            reasons.append("Has global geographic coverage.")

    if "multidisciplinary" in source_domains:
        score += 6
        reasons.append("Provides broad multidisciplinary discovery coverage.")

    score = min(100, score)
    if not reasons:
        return 0, [], []
    return score, reasons, keyword_matches


def _format_query_term(term: str) -> str:
    term = re.sub(r"\s+", " ", term).strip()
    if not term:
        return ""
    # Quote multi-word phrases, preserve common acronyms and punctuation.
    if " " in term:
        return f'"{term.replace(chr(34), "")}"'
    return term


def _suggested_queries(
    source: dict[str, Any],
    keyword_groups: dict[str, list[str]],
    objective_type: str,
    research_topic: str,
) -> list[str]:
    primary = keyword_groups["primary"] or ([research_topic] if research_topic else [])
    secondary = [
        term for term in keyword_groups["secondary"]
        if term.casefold() not in GENERIC_DOMAIN_TERMS
    ]
    related = [
        term for term in keyword_groups["related"]
        if term.casefold() not in GENERIC_DOMAIN_TERMS
    ]

    category = _slug(source.get("category", ""))
    resource_types = {_slug(item) for item in source.get("resource_types", [])}
    category_tokens = set(category.split("_"))
    objective_terms: list[str] = []
    if objective_type == "patent_landscape" and ("patent" in category_tokens or any("patent" in item for item in resource_types)):
        objective_terms = ["patent", "prior art"]
    elif objective_type == "clinical_or_health_review" and (
        "clinical" in category_tokens or "clinical_trials" in resource_types
    ):
        objective_terms = ["clinical trial", "clinical evidence"]
    elif objective_type == "policy_or_legal_analysis" and any(
        hint in category for hint in ("legislation", "case_law", "legal")
    ):
        objective_terms = ["legislation", "case law"] if "case_law" in category else ["legislation", "regulation"]
    elif "technical" in category_tokens or any("technical_report" in item for item in resource_types):
        objective_terms = ["technical report"]
    elif "statistics" in category_tokens or "data" in category_tokens:
        objective_terms = ["dataset", "statistics"]

    # The core topic comes first; task-specific terms are next, followed by
    # focused subtopics. Broad discipline labels are excluded from the phrases.
    first_candidates = primary[:1] + objective_terms[:2] + secondary[:2] + related[:1]
    first_terms: list[str] = []
    for term in first_candidates:
        key = term.casefold()
        if term and key not in {item.casefold() for item in first_terms}:
            first_terms.append(term)
        if len(first_terms) >= 4:
            break

    second_candidates = primary[:1] + related[:2] + secondary[:1] + objective_terms[:1]
    second_terms: list[str] = []
    for term in second_candidates:
        key = term.casefold()
        if term and key not in {item.casefold() for item in second_terms}:
            second_terms.append(term)
        if len(second_terms) >= 4:
            break

    queries: list[str] = []
    for terms in (first_terms, second_terms):
        query = " ".join(_format_query_term(term) for term in terms if term)
        if query and query.casefold() not in {item.casefold() for item in queries}:
            queries.append(query)
    return queries[:2]


def recommend_sources(
    statement: str,
    statement_analysis: dict[str, Any] | None = None,
    domain_classification: dict[str, Any] | None = None,
    keywords: dict[str, Any] | None = None,
    catalog_path: str | Path | None = None,
    max_recommendations: int = DEFAULT_RECOMMENDATIONS,
) -> dict[str, Any]:
    """Rank catalogue sources for a research statement and prepare search phrases.

    The function is deterministic and makes no LLM or network calls. All source
    names and URLs in the output are copied from the validated local catalogue.
    """
    if not isinstance(statement, str):
        raise ValueError("Research statement must be a string.")
    statement = re.sub(r"\s+", " ", statement).strip()
    if not statement:
        raise ValueError("Research statement cannot be empty.")
    if len(statement) > MAX_STATEMENT_LENGTH:
        raise ValueError(f"Research statement cannot exceed {MAX_STATEMENT_LENGTH} characters.")
    if isinstance(max_recommendations, bool) or not isinstance(max_recommendations, int):
        raise ValueError("max_recommendations must be an integer.")
    if not 1 <= max_recommendations <= MAX_RECOMMENDATIONS:
        raise ValueError(f"max_recommendations must be between 1 and {MAX_RECOMMENDATIONS}.")

    analysis = statement_analysis if isinstance(statement_analysis, dict) else {}
    domains = domain_classification if isinstance(domain_classification, dict) else {}
    topic = _clean_search_phrase(analysis.get("research_topic") or statement) or statement
    objective_type = _slug(analysis.get("objective_type")) or "general_research"
    geographic_scope = _clean_string(analysis.get("geographic_scope"), 100) or "unspecified"

    primary_domain = _slug(domains.get("primary_domain")) or "multidisciplinary"
    secondary_domains = [_slug(item) for item in _as_string_list(domains.get("secondary_domains", []), 8)]
    secondary_domains = [item for item in secondary_domains if item and item != primary_domain]
    subdomains = _as_string_list(domains.get("subdomains", []), 12, 100)
    keyword_groups = _normalize_keyword_groups(keywords, topic)

    catalog = load_source_catalog(catalog_path)
    # A patent-landscape request is primarily a patent-search task even when
    # the broad classifier labels it under law. Keep the classifier's original
    # output visible while using patents as the recommendation focus.
    recommendation_focus_domain = primary_domain
    scoring_secondary_domains = list(secondary_domains)
    focus_is_override = False
    if objective_type == "patent_landscape" and "patents" in secondary_domains:
        recommendation_focus_domain = "patents"
        scoring_secondary_domains = [item for item in secondary_domains if item != "patents"]
        if primary_domain != "patents":
            scoring_secondary_domains.append(primary_domain)
        focus_is_override = True

    scored: list[tuple[int, dict[str, Any], list[str], list[str]]] = []
    for source in catalog["sources"]:
        score, reasons, keyword_matches = _score_source(
            source,
            recommendation_focus_domain,
            scoring_secondary_domains,
            subdomains,
            keyword_groups,
            objective_type,
            geographic_scope,
            focus_is_override=focus_is_override,
        )
        if score > 0:
            scored.append((score, source, reasons, keyword_matches))

    # Prefer higher metadata fit. Use source_id as a stable tie-breaker so the
    # same inputs always produce the same ordering.
    scored.sort(key=lambda item: (-item[0], item[1]["source_id"]))

    # Do not let broad multidisciplinary indexes crowd out specialist sources.
    # Keep at most three of them when there are enough focused matches.
    selected: list[tuple[int, dict[str, Any], list[str], list[str]]] = []
    broad_selected = 0
    for item in scored:
        is_broad = "multidisciplinary" in {_slug(value) for value in item[1].get("domains", [])}
        if is_broad and broad_selected >= 3:
            continue
        selected.append(item)
        if is_broad:
            broad_selected += 1
        if len(selected) >= max_recommendations:
            break

    recommendations: list[dict[str, Any]] = []
    for score, source, reasons, keyword_matches in selected:
        recommendations.append({
            "rank": len(recommendations) + 1,
            "source_id": source["source_id"],
            "name": source["name"],
            "url": source["url"],
            "category": source["category"],
            "operator_type": source.get("operator_type", "unknown"),
            "access_model": source.get("access_model", "unknown"),
            "geographic_scope": source.get("geographic_scope", []),
            "domains": source.get("domains", []),
            "resource_types": source.get("resource_types", []),
            "relevance_score": score,
            "matched_keywords": keyword_matches,
            "match_reasons": reasons,
            "recommended_when": _clean_string(source.get("recommended_when"), 600),
            "limitations": _clean_string(source.get("limitations"), 600),
            "query_guidance": _clean_string(source.get("query_guidance"), 600),
            "suggested_search_queries": _suggested_queries(
                source, keyword_groups, objective_type, topic
            ),
        })

    return {
        "original_statement": statement,
        "research_topic": topic,
        "primary_domain": primary_domain,
        "secondary_domains": secondary_domains,
        "recommendation_focus_domain": recommendation_focus_domain,
        "objective_type": objective_type,
        "geographic_scope": geographic_scope,
        "catalog_name": catalog["catalog_name"],
        "catalog_version": catalog["catalog_version"],
        "recommendation_method": "catalogue_metadata_matching",
        "search_performed": False,
        "total_catalog_sources": len(catalog["sources"]),
        "selected_sources": len(recommendations),
        "recommendations": recommendations,
        "notice": "These are source recommendations based on catalogue metadata. No search has been performed on the listed platforms.",
    }


def recommend_sources_from_pipeline(statement: str, use_llm: bool = True, **kwargs: Any) -> dict[str, Any]:
    """Run Steps 3-5 together, then recommend sources.

    This convenience function is optional; individual modules remain usable
    independently. It calls the configured LLM for statement/domain/keyword
    processing when ``use_llm=True``, but source ranking itself is local.
    """
    from .statement_analyzer import analyze_statement
    from .domain_classifier import classify_domain
    from .keyword_extractor import extract_keywords

    analysis = analyze_statement(statement, use_llm=use_llm)
    domains = classify_domain(
        statement, statement_analysis=analysis, use_llm=use_llm,
        catalog_path=kwargs.get("catalog_path"),
    )
    extracted = extract_keywords(
        statement, statement_analysis=analysis,
        domain_classification=domains, use_llm=use_llm,
    )
    return recommend_sources(
        statement,
        statement_analysis=analysis,
        domain_classification=domains,
        keywords=extracted,
        catalog_path=kwargs.get("catalog_path"),
        max_recommendations=kwargs.get("max_recommendations", DEFAULT_RECOMMENDATIONS),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Recommend research sources from the SIE catalogue.")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use deterministic Steps 3 and 4 fallbacks instead of calling the configured LLM.",
    )
    args = parser.parse_args()

    user_statement = input("Enter a research statement: ").strip()
    try:
        result = recommend_sources_from_pipeline(user_statement, use_llm=not args.offline)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (ValueError, FileNotFoundError) as error:
        print("Input/configuration error:", error)
