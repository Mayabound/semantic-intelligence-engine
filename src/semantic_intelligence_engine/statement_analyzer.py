"""Analyze a research statement without performing the research itself.

The module converts a natural-language request into a small, validated
research brief. It deliberately does not retrieve sources or generate
search keywords; those responsibilities belong to later pipeline stages.
"""

from __future__ import annotations

import json
import re
from typing import Any


MAX_STATEMENT_LENGTH = 2000
MAX_TEXT_LENGTH = 500
MAX_LIST_ITEMS = 10

OBJECTIVE_TYPES = {
    "state_of_the_art",
    "comparison",
    "impact_analysis",
    "evaluation",
    "design_or_development",
    "policy_or_legal_analysis",
    "clinical_or_health_review",
    "patent_landscape",
    "historical_analysis",
    "general_research",
}

TEMPORAL_SCOPES = {"current", "historical", "future", "unspecified"}

SYSTEM_PROMPT = """You are the research-statement analysis component of a research discovery system.

Analyze the user's statement and return ONE valid JSON object only. Do not use
Markdown fences, commentary, citations, sources, URLs, or search results.

Return exactly these keys:
{
  "normalized_statement": "A concise, grammatically clear version of the request",
  "research_topic": "The central subject being researched",
  "research_objective": "What the user is trying to find out or accomplish",
  "objective_type": "one allowed value",
  "temporal_scope": "current, historical, future, or unspecified",
  "geographic_scope": "A named geography if explicit, otherwise unspecified",
  "disciplinary_context": "A short explanation of the context, without assigning the final domain",
  "constraints": ["Only constraints explicitly stated or clearly implied"],
  "clarification_needed": false,
  "clarification_question": "An essential question if the statement cannot be usefully interpreted; otherwise an empty string"
}

Allowed objective_type values:
- state_of_the_art
- comparison
- impact_analysis
- evaluation
- design_or_development
- policy_or_legal_analysis
- clinical_or_health_review
- patent_landscape
- historical_analysis
- general_research

Rules:
1. Preserve the user's meaning. Do not add facts, findings, locations, dates, or requirements.
2. Distinguish the research topic from the objective.
3. Treat words such as latest, recent, current, and emerging as a current-state request.
4. Use "unspecified" when geography or time period is not stated or reasonably implied.
5. Do not generate primary, secondary, or related keywords; a separate component will do that.
6. Do not recommend databases, journals, websites, or sources.
7. If the statement is broad but still interpretable, do not ask for clarification. Explain its breadth in disciplinary_context or constraints.
8. Keep values concise. Return valid JSON with no trailing commas.
"""


def _clean_text(value: Any, limit: int = MAX_TEXT_LENGTH) -> str:
    """Return a whitespace-normalized string, or an empty string."""
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()[:limit]


def _clean_list(value: Any, limit: int = MAX_LIST_ITEMS) -> list[str]:
    """Validate and de-duplicate a list of short strings."""
    if not isinstance(value, list):
        return []

    results: list[str] = []
    seen: set[str] = set()
    for item in value:
        text = _clean_text(item, 160)
        key = text.casefold()
        if text and key not in seen:
            seen.add(key)
            results.append(text)
        if len(results) >= limit:
            break
    return results


def _extract_json_object(raw_response: Any) -> dict[str, Any] | None:
    """Parse a JSON object from a direct or Markdown-fenced model response."""
    if not isinstance(raw_response, str) or not raw_response.strip():
        return None

    content = raw_response.strip()
    content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
    content = re.sub(r"\s*```$", "", content)

    candidates = [content]
    first_brace = content.find("{")
    last_brace = content.rfind("}")
    if first_brace >= 0 and last_brace > first_brace:
        candidates.append(content[first_brace:last_brace + 1])

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def _infer_objective_type(statement: str) -> str:
    text = statement.casefold()

    if re.search(r"\b(historical|history|historic|ancient|past decades|in the past)\b", text):
        return "historical_analysis"

    patterns = [
        ("patent_landscape", r"\b(patent|prior art|invention landscape|patent landscape)\b"),
        ("clinical_or_health_review", r"\b(clinical|patient|diagnosis|treatment|therapy|disease|medical trial|healthcare)\b"),
        ("policy_or_legal_analysis", r"\b(legislation|regulation|legal framework|law|policy|statute|court ruling)\b"),
        ("comparison", r"\b(compare|comparison|versus|\bvs\.?\b|difference between|contrast)\b"),
        ("impact_analysis", r"\b(impact|effect|influence|consequence|relationship between)\b"),
        ("evaluation", r"\b(evaluate|evaluation|assess|assessment|effectiveness|performance|efficiency)\b"),
        ("design_or_development", r"\b(design|develop|development|implement|implementation|build|optimi[sz]e|prototype)\b"),
        ("state_of_the_art", r"\b(latest|recent|current|emerging|advancement|advancements|state of the art|new developments|trends)\b"),
    ]
    for objective, pattern in patterns:
        if re.search(pattern, text):
            return objective
    return "general_research"


def _infer_temporal_scope(statement: str) -> str:
    text = statement.casefold()
    if re.search(r"\b(future|upcoming|forecast|projection|prospect)\b", text):
        return "future"
    if re.search(r"\b(historical|history|historic|ancient|past decades|in the past)\b", text):
        return "historical"
    if re.search(r"\b(latest|recent|current|today|nowadays|modern|emerging|state of the art)\b", text):
        return "current"
    return "unspecified"


def _infer_geographic_scope(statement: str) -> str:
    """Detect only explicit, common geographic references."""
    patterns = [
        (r"\b(india|indian)\b", "India"),
        (r"\b(united states|u\.s\.?|usa|america)\b", "United States"),
        (r"\b(united kingdom|uk|britain)\b", "United Kingdom"),
        (r"\b(european union|eu)\b", "European Union"),
        (r"\b(china|chinese)\b", "China"),
        (r"\b(japan|japanese)\b", "Japan"),
        (r"\b(global|worldwide|international)\b", "Global"),
    ]
    text = statement.casefold()
    for pattern, label in patterns:
        if re.search(pattern, text):
            return label
    return "unspecified"


def _infer_topic(statement: str) -> str:
    """Produce a reasonable topic label for fallback operation."""
    topic = _clean_text(statement, MAX_STATEMENT_LENGTH)
    topic = re.sub(r"^[\s.!?]+|[\s.!?]+$", "", topic)
    topic = re.sub(
        r"^(?:please\s+)?(?:research|investigate|study|analy[sz]e|explore|examine|identify|find)\s+(?:the\s+)?",
        "",
        topic,
        flags=re.IGNORECASE,
    )
    topic = re.sub(
        r"^(?:what\s+is|what\s+are|how\s+does|how\s+do|why\s+does|why\s+do)\s+",
        "",
        topic,
        flags=re.IGNORECASE,
    )
    topic = re.sub(
        r"^(?:the\s+)?(?:latest|recent|current|emerging)\s+(?:advancements?|advances?|developments?|trends?|innovations?|research|studies|study|trials)\s+(?:in|of|on|about|for)\s+",
        "",
        topic,
        flags=re.IGNORECASE,
    )
    topic = re.sub(
        r"^(?:impact|effects?|role|applications?|challenges?|future|history|analysis|review|comparison|state\s+of\s+the\s+art)\s+(?:of|in|on|for)\s+",
        "",
        topic,
        flags=re.IGNORECASE,
    )
    topic = re.sub(r"^(?:in|on|about|regarding)\s+", "", topic, flags=re.IGNORECASE)
    return topic.strip(" .?!") or _clean_text(statement, MAX_TEXT_LENGTH)


def _fallback_analysis(statement: str) -> dict[str, Any]:
    objective_type = _infer_objective_type(statement)
    temporal_scope = _infer_temporal_scope(statement)
    research_topic = _infer_topic(statement)

    objective_descriptions = {
        "state_of_the_art": "Identify recent developments and the current state of the topic.",
        "comparison": "Compare the specified subjects using relevant criteria.",
        "impact_analysis": "Examine the effects or influence of the topic or relationship.",
        "evaluation": "Assess the topic using relevant performance or effectiveness criteria.",
        "design_or_development": "Investigate design, development, implementation, or optimization approaches.",
        "policy_or_legal_analysis": "Examine relevant legal, regulatory, or policy frameworks.",
        "clinical_or_health_review": "Review health-related or clinical evidence and context.",
        "patent_landscape": "Explore inventions, patent activity, and potentially relevant prior art.",
        "historical_analysis": "Examine the historical development and context of the topic.",
        "general_research": "Explore and understand the stated research topic.",
    }

    return {
        "original_statement": statement,
        "normalized_statement": _clean_text(statement, MAX_STATEMENT_LENGTH),
        "research_topic": research_topic,
        "research_objective": objective_descriptions[objective_type],
        "objective_type": objective_type,
        "temporal_scope": temporal_scope,
        "geographic_scope": _infer_geographic_scope(statement),
        "disciplinary_context": "Not assigned yet; domain classification is a separate pipeline stage.",
        "constraints": [],
        "clarification_needed": False,
        "clarification_question": "",
        "analysis_method": "fallback",
    }


def _validate_model_analysis(data: dict[str, Any], statement: str) -> dict[str, Any]:
    objective_type = _clean_text(data.get("objective_type"), 80).lower()
    if objective_type not in OBJECTIVE_TYPES:
        objective_type = _infer_objective_type(statement)

    temporal_scope = _clean_text(data.get("temporal_scope"), 40).lower()
    if temporal_scope not in TEMPORAL_SCOPES:
        temporal_scope = _infer_temporal_scope(statement)

    geographic_scope = _clean_text(data.get("geographic_scope"), 100) or "unspecified"
    if geographic_scope.casefold() in {"none", "unknown", "not specified", "n/a"}:
        geographic_scope = "unspecified"

    clarification_needed = data.get("clarification_needed") is True
    clarification_question = _clean_text(data.get("clarification_question"), 300)
    if not clarification_needed:
        clarification_question = ""

    return {
        "original_statement": statement,
        "normalized_statement": _clean_text(data.get("normalized_statement"), MAX_STATEMENT_LENGTH) or statement,
        "research_topic": _clean_text(data.get("research_topic"), 300) or _infer_topic(statement),
        "research_objective": _clean_text(data.get("research_objective"), 400)
        or _fallback_analysis(statement)["research_objective"],
        "objective_type": objective_type,
        "temporal_scope": temporal_scope,
        "geographic_scope": geographic_scope,
        "disciplinary_context": _clean_text(data.get("disciplinary_context"), 400),
        "constraints": _clean_list(data.get("constraints")),
        "clarification_needed": clarification_needed,
        "clarification_question": clarification_question,
        "analysis_method": "llm",
    }


def analyze_statement(statement: str, use_llm: bool = True) -> dict[str, Any]:
    """Analyze a research statement and return a validated research brief.

    Args:
        statement: User's natural-language research request (1-2,000 chars).
        use_llm: When False, use deterministic local fallback rules only.

    Returns:
        A JSON-serializable dictionary. Raises ValueError for invalid input.
    """
    if not isinstance(statement, str):
        raise ValueError("Research statement must be a string.")

    statement = re.sub(r"\s+", " ", statement).strip()
    if not statement:
        raise ValueError("Research statement cannot be empty.")
    if len(statement) > MAX_STATEMENT_LENGTH:
        raise ValueError(f"Research statement cannot exceed {MAX_STATEMENT_LENGTH} characters.")

    if use_llm:
        try:
            # Import lazily so this module can be used in offline tests and
            # does not initialize the LLM client during application startup.
            from .llm_engine import generate_response

            prompt = (
                "Analyze this research statement and return the required JSON object.\n\n"
                f"USER STATEMENT:\n{statement}"
            )
            raw_response = generate_response(prompt, system_prompt=SYSTEM_PROMPT)
            parsed = _extract_json_object(raw_response)
            if parsed is not None:
                return _validate_model_analysis(parsed, statement)
        except Exception as error:  # Fail closed to deterministic analysis.
            print("Statement analysis used fallback:", type(error).__name__)

    return _fallback_analysis(statement)


if __name__ == "__main__":
    user_statement = input("Enter a research statement: ").strip()
    try:
        print(json.dumps(analyze_statement(user_statement), indent=2, ensure_ascii=False))
    except ValueError as error:
        print("Input error:", error)
