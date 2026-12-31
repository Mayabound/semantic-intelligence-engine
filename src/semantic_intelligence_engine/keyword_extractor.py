"""Extract structured research keywords from a user's research statement.

The extractor produces three deliberately separate groups:
- primary_keywords: the central concepts that define the research topic;
- secondary_keywords: important aspects, methods, technologies, or populations;
- related_keywords: adjacent terminology useful for broadening discovery.

It can use the project's configured LLM through llm_engine.generate_response.
If the LLM is unavailable or returns invalid output, a deterministic local
fallback uses the Step 3 analysis and domain-classification results.
"""

from __future__ import annotations

import json
import re
from typing import Any

MAX_STATEMENT_LENGTH = 2000
MAX_KEYWORD_LENGTH = 100
MAX_KEYWORD_WORDS = 8
DEFAULT_LIMITS = {
    "primary": 5,
    "secondary": 8,
    "related": 10,
}

SYSTEM_PROMPT = """You are the keyword-extraction component of a research discovery system.

Extract useful academic and technical search terminology from the supplied
research statement, statement analysis, and domain classification. Return ONE
valid JSON object only. Do not include Markdown fences, commentary, sources,
URLs, citations, or search results.

Return exactly this structure:
{
  "primary_keywords": ["central concepts defining the research topic"],
  "secondary_keywords": ["important aspects, methods, applications, or subtopics"],
  "related_keywords": ["closely related terminology, synonyms, and adjacent concepts"]
}

Rules:
1. Primary keywords must capture the central subject, not the user's instruction
   (for example, do not use "latest advancements" as a keyword).
2. Secondary keywords should add meaningful detail such as technologies,
   methods, applications, materials, populations, mechanisms, or subtopics.
3. Related keywords should broaden discovery with genuine synonyms or adjacent
   research terminology, not unrelated concepts.
4. Preserve important acronyms and technical phrases. Include an expanded form
   where it is useful (for example, UAV and unmanned aerial vehicle).
5. Prefer concise noun phrases. Do not return sentences, questions, or Boolean
   search strings.
6. Do not invent a geographic scope, named entity, statistic, technology, or
   medical/legal claim that is not supported by the supplied context.
7. Do not repeat the same term across groups. Put the most central terms first.
8. Use the domain classification to guide terminology, but do not force every
   secondary domain into the keyword lists.
9. Return up to 5 primary, 8 secondary, and 10 related keywords. Empty lists are
   permitted only when the context genuinely provides no terms for that group.
10. Return valid JSON with no additional keys and no trailing commas.
"""

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "between", "by", "can",
    "for", "from", "in", "into", "is", "it", "of", "on", "or", "the",
    "their", "through", "to", "using", "use", "via", "with", "within",
    "about", "across", "after", "before", "during", "how", "what", "why",
    "which", "who", "whom", "whose", "where", "when", "whether", "versus",
    "vs", "latest", "recent", "current", "emerging", "new", "advancement",
    "advancements", "advance", "advances", "development", "developments",
    "trend", "trends", "research", "study", "studies", "review", "analysis",
    "analyze", "analyse", "explore", "examine", "investigate", "understand",
    "overview", "state", "art", "effect", "effects", "impact", "role",
    "comparison", "compare", "evaluate", "evaluation", "assess", "assessment",
    "effectiveness", "performance", "history", "historical", "future",
    "prospects", "applications", "application", "challenges", "challenge",
}

LEADING_INSTRUCTION_PATTERNS = (
    r"^(?:please\s+)?(?:research|investigate|study|explore|examine|analy[sz]e|identify|find|understand)\s+",
    r"^(?:legal|regulatory|policy)\s+(?:framework|analysis|review)\s+(?:for|of|on|in)\s+",
    r"^(?:latest|recent|current|ongoing)\s+(?:clinical\s+)?trials?\s+(?:for|of|on|in)\s+",
    r"^(?:latest|recent|current)\s+(?:studies|research|reviews)\s+(?:for|of|on|in)\s+",
    r"^(?:the\s+)?(?:latest|recent|current|emerging)\s+(?:advancements?|advances?|developments?|trends?|innovations?|research|studies)\s+(?:in|of|on|about|for)\s+",
    r"^(?:impact|effects?|effect|role|applications?|challenges?|future|history|analysis|review|comparison)\s+(?:of|in|on|for)\s+",
    r"^(?:compare|comparison\s+of|evaluate|evaluation\s+of|assess|assessment\s+of)\s+",
    r"^(?:what\s+is|what\s+are|how\s+does|how\s+do|why\s+does|why\s+do)\s+",
)

# Small, deliberately conservative expansions for common acronyms and concepts.
# The LLM can supply richer terminology; fallback expansions should remain safe.
RELATED_TERM_MAP: dict[str, tuple[str, ...]] = {
    "uav": ("unmanned aerial vehicle", "drone technology"),
    "uavs": ("unmanned aerial vehicle", "drone technology"),
    "unmanned aerial vehicle": ("UAV", "drone technology"),
    "drone": ("unmanned aerial vehicle", "autonomous flight"),
    "drones": ("unmanned aerial vehicle", "autonomous flight"),
    "ai": ("artificial intelligence", "machine learning"),
    "artificial intelligence": ("machine learning", "deep learning"),
    "machine learning": ("artificial intelligence", "deep learning"),
    "solar energy": ("photovoltaic systems", "solar power"),
    "wind energy": ("wind power", "wind turbine technology"),
    "climate change": ("climate adaptation", "greenhouse gas emissions"),
    "data privacy": ("personal data protection", "information privacy"),
    "inflation": ("consumer price index", "monetary policy"),
    "diabetes": ("glycemic control", "diabetes mellitus"),
}


def _normalize_text(value: Any, limit: int = MAX_STATEMENT_LENGTH) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()[:limit]


def _slug_to_phrase(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"[_-]+", " ", value).strip()


def _extract_json_object(raw_response: Any) -> dict[str, Any] | None:
    """Parse direct JSON or a JSON object wrapped in Markdown fences/text."""
    if not isinstance(raw_response, str) or not raw_response.strip():
        return None
    content = raw_response.strip()
    content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
    content = re.sub(r"\s*```$", "", content)
    candidates = [content]
    left, right = content.find("{"), content.rfind("}")
    if left >= 0 and right > left:
        candidates.append(content[left:right + 1])
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def _clean_keyword(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    term = re.sub(r"\s+", " ", value).strip(" \t\r\n.,;:!?\"'`[]{}()")
    if not term or len(term) > MAX_KEYWORD_LENGTH:
        return ""
    words = term.split()
    if len(words) > MAX_KEYWORD_WORDS:
        return ""
    if not re.search(r"[A-Za-z0-9]", term):
        return ""
    # Reject sentence-like output while preserving technical punctuation.
    if any(mark in term for mark in ("\n", "?", "!")):
        return ""
    return term


def _clean_keyword_list(value: Any, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for item in value:
        term = _clean_keyword(item)
        key = term.casefold()
        if term and key not in seen:
            seen.add(key)
            result.append(term)
        if len(result) >= limit:
            break
    return result


def _validate_model_keywords(data: dict[str, Any]) -> dict[str, Any] | None:
    primary = _clean_keyword_list(data.get("primary_keywords"), DEFAULT_LIMITS["primary"])
    secondary = _clean_keyword_list(data.get("secondary_keywords"), DEFAULT_LIMITS["secondary"])
    related = _clean_keyword_list(data.get("related_keywords"), DEFAULT_LIMITS["related"])

    # De-duplicate across groups, preserving the priority order.
    seen = {item.casefold() for item in primary}
    secondary = [item for item in secondary if item.casefold() not in seen]
    seen.update(item.casefold() for item in secondary)
    related = [item for item in related if item.casefold() not in seen]

    if not primary:
        return None

    return {
        "primary_keywords": primary,
        "secondary_keywords": secondary,
        "related_keywords": related,
        "keyword_method": "llm",
        "keyword_counts": {
            "primary": len(primary),
            "secondary": len(secondary),
            "related": len(related),
        },
    }


def _strip_instruction_prefix(statement: str) -> str:
    text = statement.strip(" .?!")
    for pattern in LEADING_INSTRUCTION_PATTERNS:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)
    return text.strip(" .?!")


def _split_concept_segments(text: str) -> list[str]:
    """Split at connector words so phrases do not join unrelated concepts."""
    segments = re.split(
        r"\b(?:and|or|versus|vs\.?|with|between|among|in|of|on|for|about|through|using|across|within|from|by|to)\b|[,;:()\[\]]",
        text,
        flags=re.IGNORECASE,
    )
    cleaned: list[str] = []
    for segment in segments:
        segment = re.sub(r"[^A-Za-z0-9+.#/-]+", " ", segment)
        words = [word for word in segment.split() if word.casefold() not in STOP_WORDS]
        phrase = " ".join(words).strip()
        if phrase:
            cleaned.append(phrase)
    return cleaned


def _candidate_phrases(text: str, max_items: int = 20) -> list[str]:
    candidates: list[str] = []
    seen: set[str] = set()
    for segment in _split_concept_segments(text):
        words = segment.split()
        # Prefer longer noun-like phrases, then their smaller component phrases.
        for size in range(min(4, len(words)), 1, -1):
            for start in range(0, len(words) - size + 1):
                phrase = " ".join(words[start:start + size])
                key = phrase.casefold()
                if key not in seen and len(phrase) > 2:
                    seen.add(key)
                    candidates.append(phrase)
        for word in words:
            key = word.casefold()
            if key not in seen and len(word) > 2:
                seen.add(key)
                candidates.append(word)
        if len(candidates) >= max_items:
            break
    return candidates[:max_items]


def _fallback_topic(statement: str, statement_analysis: dict[str, Any]) -> str:
    topic = _normalize_text(statement_analysis.get("research_topic"), 300)
    if topic:
        # Step 3's deterministic brief may retain framing phrases such as
        # "legal framework for" or "clinical trials for". Remove those before
        # using the topic as a search keyword.
        cleaned_topic = topic
        for pattern in LEADING_INSTRUCTION_PATTERNS:
            cleaned_topic = re.sub(pattern, "", cleaned_topic, flags=re.IGNORECASE)
        # The Step 3 deterministic analyser sometimes preserves a comparison
        # verb; let the comparison splitter below process the original prompt.
        if cleaned_topic and not re.match(
            r"^(?:compare|evaluate|assess|examine|analyze|analyse|study|research)\b",
            cleaned_topic,
            flags=re.IGNORECASE,
        ):
            return cleaned_topic.strip(" .?!")
    stripped = _strip_instruction_prefix(statement)
    # Remove common objective phrases that can remain after the prefix.
    stripped = re.sub(
        r"^(?:the\s+)?(?:effectiveness|performance|impact|effects?|role|applications?|challenges?)\s+(?:of|for|in|on)\s+",
        "",
        stripped,
        flags=re.IGNORECASE,
    )
    return stripped or statement



def _comparison_primary_topics(
    statement: str, topic: str, statement_analysis: dict[str, Any]
) -> list[str]:
    """Separate the compared subjects instead of treating them as one phrase."""
    objective_type = statement_analysis.get("objective_type")
    looks_like_comparison = (
        objective_type == "comparison"
        or re.match(r"^(?:compare|comparison|differences? between)\b", statement, re.IGNORECASE)
        or re.search(r"\b(?:versus|vs\.? )\b", statement, re.IGNORECASE)
    )
    if not looks_like_comparison:
        return []

    subject_text = _strip_instruction_prefix(statement)
    subject_text = re.sub(
        r"^(?:the\s+)?(?:effectiveness|performance|efficiency|differences?|similarities)\s+(?:of|between)\s+",
        "",
        subject_text,
        flags=re.IGNORECASE,
    )
    parts = re.split(r"\b(?:and|versus|vs\.?|compared\s+with|compared\s+to)\b", subject_text, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) != 2:
        # Some statements are labelled comparison by the analyser but do not
        # expose two cleanly separable subjects. Retain the best topic phrase.
        return [topic] if _clean_keyword(topic) else []

    left = re.sub(r"^[\s,;:]+|[\s,;:.?!]+$", "", parts[0]).strip()
    right = re.sub(r"^[\s,;:]+|[\s,;:.?!]+$", "", parts[1]).strip()
    if not left or not right:
        return [topic] if _clean_keyword(topic) else []

    # Resolve common shared-head wording: "solar and wind energy" becomes
    # "solar energy" and "wind energy". Do not apply this to multiword terms.
    left_words, right_words = left.split(), right.split()
    if len(left_words) == 1 and len(right_words) >= 2:
        shared_head = right_words[-1]
        if shared_head.casefold() in {"energy", "power", "systems", "technology", "vehicles"}:
            left = f"{left} {shared_head}"

    subjects = _clean_keyword_list([left, right], 2)
    return subjects or ([topic] if _clean_keyword(topic) else [])

def _fallback_keywords(
    statement: str,
    statement_analysis: dict[str, Any],
    domain_classification: dict[str, Any],
) -> dict[str, Any]:
    topic = _fallback_topic(statement, statement_analysis)
    primary = _comparison_primary_topics(statement, topic, statement_analysis)
    if not primary and _clean_keyword(topic):
        primary = [topic]

    secondary_candidates: list[str] = []
    # Subdomains are useful and already grounded in the Step 3 classification.
    subdomains = domain_classification.get("subdomains", [])
    if isinstance(subdomains, list):
        secondary_candidates.extend(_slug_to_phrase(item) for item in subdomains)

    # Add concise phrases extracted from the topic and statement.
    secondary_candidates.extend(_candidate_phrases(topic, max_items=16))
    secondary_candidates.extend(
        _candidate_phrases(_strip_instruction_prefix(statement), max_items=16)
    )

    secondary = _clean_keyword_list(secondary_candidates, DEFAULT_LIMITS["secondary"] + 8)
    primary_terms = {item.casefold() for item in primary}
    primary_words = {word.casefold() for item in primary for word in item.split()}
    secondary = [
        item for item in secondary
        if item.casefold() not in primary_terms
        and not (len(item.split()) == 1 and item.casefold() in primary_words)
    ]
    # Avoid cluttering the list with single words already represented by a
    # more useful multiword phrase in the same secondary group.
    secondary_phrase_words = {
        word.casefold()
        for item in secondary if len(item.split()) > 1
        for word in item.split()
    }
    secondary = [
        item for item in secondary
        if len(item.split()) > 1 or item.casefold() not in secondary_phrase_words
    ]
    secondary = secondary[:DEFAULT_LIMITS["secondary"]]

    related_candidates: list[str] = []
    secondary_domains = domain_classification.get("secondary_domains", [])
    if isinstance(secondary_domains, list):
        related_candidates.extend(_slug_to_phrase(item) for item in secondary_domains)
    related_candidates.extend(_slug_to_phrase(item) for item in subdomains if isinstance(item, str))

    # Add conservative adjacent terminology for explicit topic terms only.
    keyword_context = " ".join([topic, *primary]).casefold()
    topic_terms = {
        item.casefold()
        for phrase in [topic, *primary]
        for item in _candidate_phrases(phrase, max_items=20)
    }
    for term, expansions in RELATED_TERM_MAP.items():
        if term in keyword_context or term in topic_terms:
            related_candidates.extend(expansions)

    related = _clean_keyword_list(related_candidates, DEFAULT_LIMITS["related"] + 8)
    used = {item.casefold() for item in primary + secondary}
    related = [item for item in related if item.casefold() not in used]
    related = related[:DEFAULT_LIMITS["related"]]

    if not primary:
        # Last-resort useful non-empty term from the input.
        primary = _clean_keyword_list(_candidate_phrases(statement, max_items=1), 1)

    return {
        "primary_keywords": primary,
        "secondary_keywords": secondary,
        "related_keywords": related,
        "keyword_method": "fallback",
        "keyword_counts": {
            "primary": len(primary),
            "secondary": len(secondary),
            "related": len(related),
        },
    }


def extract_keywords(
    statement: str,
    statement_analysis: dict[str, Any] | None = None,
    domain_classification: dict[str, Any] | None = None,
    use_llm: bool = True,
) -> dict[str, Any]:
    """Extract validated primary, secondary, and related research keywords.

    Missing Step 3 context is generated with deterministic local fallbacks,
    avoiding additional LLM calls. Set ``use_llm=False`` for fully offline use.

    Raises:
        ValueError: If the research statement is empty, not a string, or too long.
    """
    if not isinstance(statement, str):
        raise ValueError("Research statement must be a string.")
    statement = re.sub(r"\s+", " ", statement).strip()
    if not statement:
        raise ValueError("Research statement cannot be empty.")
    if len(statement) > MAX_STATEMENT_LENGTH:
        raise ValueError(f"Research statement cannot exceed {MAX_STATEMENT_LENGTH} characters.")

    if not isinstance(statement_analysis, dict):
        try:
            from .statement_analyzer import analyze_statement
            statement_analysis = analyze_statement(statement, use_llm=False)
        except Exception:
            statement_analysis = {"research_topic": _strip_instruction_prefix(statement)}

    if not isinstance(domain_classification, dict):
        try:
            from .domain_classifier import classify_domain
            domain_classification = classify_domain(
                statement,
                statement_analysis=statement_analysis,
                use_llm=False,
            )
        except Exception:
            domain_classification = {
                "primary_domain": "multidisciplinary",
                "secondary_domains": [],
                "subdomains": [],
            }

    if use_llm:
        try:
            from .llm_engine import generate_response

            context = {
                "original_statement": statement,
                "statement_analysis": statement_analysis,
                "domain_classification": domain_classification,
            }
            prompt = (
                "Extract research keyword groups from this JSON context. "
                "Return only the required JSON object.\n\n"
                + json.dumps(context, ensure_ascii=False, indent=2)
            )
            raw_response = generate_response(prompt, system_prompt=SYSTEM_PROMPT)
            parsed = _extract_json_object(raw_response)
            if parsed is not None:
                validated = _validate_model_keywords(parsed)
                if validated is not None:
                    return validated
        except Exception as error:  # Continue with a deterministic local fallback.
            print("Keyword extraction used fallback:", type(error).__name__)

    return _fallback_keywords(statement, statement_analysis, domain_classification)


if __name__ == "__main__":
    user_statement = input("Enter a research statement: ").strip()
    try:
        result = extract_keywords(user_statement)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except ValueError as error:
        print("Input error:", error)
