"""Classify research statements into the domains in source_catalog.json.

LLM classifications are constrained to the catalogue's domain taxonomy.
When an LLM call is unavailable or returns invalid data, a deterministic
keyword-based fallback provides a useful, explicitly labelled result.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DEFAULT_CATALOG_PATH = Path(__file__).resolve().with_name("source_catalog.json")
MAX_STATEMENT_LENGTH = 2000
MAX_SECONDARY_DOMAINS = 5
MAX_SUBDOMAINS = 8

FALLBACK_TAXONOMY = {
    "multidisciplinary", "computer_science", "engineering", "electrical_engineering",
    "mechanical_engineering", "robotics", "aerospace", "medicine", "biomedical_sciences",
    "life_sciences", "public_health", "natural_sciences", "physics", "mathematics",
    "astronomy", "environmental_sciences", "climate_science", "ocean_science", "law",
    "intellectual_property", "economics", "business", "finance", "social_sciences",
    "public_policy", "agriculture", "data_statistics", "patents", "technology",
}

# Each phrase is matched as a whole phrase. More specific fields receive
# additional signals; parent disciplines are added separately below.
DOMAIN_RULES: dict[str, tuple[str, ...]] = {
    "engineering": (
        "engineering", "engineer", "unmanned", "drone", "drones", "uav", "uavs",
        "ugv", "ugvs", "uuv", "uuvs", "robot", "robotic", "robotics", "aerospace",
        "aircraft", "aviation", "propulsion", "mechanical", "electrical engineering",
        "electronics", "manufacturing", "embedded system", "control system", "sensor",
        "industrial design", "autonomous vehicle",
    ),
    "computer_science": (
        "computer science", "software", "programming", "algorithm", "artificial intelligence",
        "machine learning", "deep learning", "natural language processing", "computer vision",
        "cybersecurity", "data structure", "database", "cloud computing", "distributed system",
        "human computer interaction", "computing",
    ),
    "medicine": (
        "medicine", "medical", "healthcare", "clinical", "patient", "diagnosis", "treatment",
        "therapy", "disease", "drug discovery", "pharmacology", "vaccine", "nursing",
        "public health", "epidemiology", "clinical trial",
    ),
    "law": (
        "law", "legal", "legislation", "statute", "regulation", "court", "case law",
        "constitutional", "intellectual property", "patent law", "copyright", "trademark",
    ),
    "business": (
        "business", "management", "marketing", "entrepreneurship", "organization",
        "supply chain", "operations management", "accounting", "corporate strategy",
        "small business", "startup", "start-up",
    ),
    "economics": (
        "economics", "economic", "inflation", "gross domestic product", "gdp", "macroeconomics",
        "microeconomics", "labor market", "unemployment", "economic growth", "trade balance",
        "fiscal policy", "monetary policy",
    ),
    "finance": (
        "finance", "financial", "investment", "banking", "stock market", "portfolio",
        "asset pricing", "financial risk", "capital market", "cryptocurrency", "fintech",
    ),
    "natural_sciences": (
        "natural science", "science", "physics", "chemistry", "biology", "molecular biology",
        "genetics", "geology", "astronomy", "astrophysics", "mathematics", "quantum",
        "particle physics", "laboratory science",
    ),
    "environmental_sciences": (
        "environment", "environmental", "climate", "climate change", "global warming",
        "pollution", "ecosystem", "biodiversity", "renewable energy", "sustainability",
        "conservation", "oceanography", "marine science", "water quality",
    ),
    "social_sciences": (
        "social science", "sociology", "psychology", "education", "political science",
        "anthropology", "human behavior", "public opinion", "demographics", "social media",
    ),
    "public_policy": (
        "public policy", "government policy", "policy analysis", "governance", "public administration",
        "public sector", "regulatory policy",
    ),
    "agriculture": (
        "agriculture", "agricultural", "farming", "crop", "livestock", "soil science",
        "irrigation", "food production", "agronomy",
    ),
    "mathematics": (
        "mathematics", "mathematical", "statistics", "probability", "calculus", "algebra",
        "number theory", "optimization theory",
    ),
    "physics": (
        "physics", "quantum", "particle physics", "thermodynamics", "electromagnetism",
        "optics", "condensed matter",
    ),
    "astronomy": (
        "astronomy", "astrophysics", "planetary science", "exoplanet", "cosmology", "heliophysics",
    ),
    "life_sciences": (
        "life sciences", "biotechnology", "microbiology", "genomics", "cell biology", "ecology",
    ),
    "public_health": (
        "public health", "epidemiology", "health systems", "disease prevention", "health policy",
    ),
    "intellectual_property": (
        "intellectual property", "patent", "patents", "copyright", "trademark", "industrial design right",
    ),
    "patents": ("patent", "patents", "prior art", "patent landscape", "patent application"),
    "data_statistics": (
        "statistics", "dataset", "data analysis", "official statistics", "survey data", "data science",
    ),
    "technology": (
        "technology", "technological", "emerging technology", "innovation", "digital transformation",
        "autonomous system", "unmanned technology",
    ),
    "aerospace": (
        "aerospace", "aviation", "aircraft", "unmanned aircraft", "unmanned technology",
        "unmanned technologies", "satellite", "flight system",
        "space technology", "propulsion",
    ),
    "robotics": (
        "robotics", "robot", "robotic", "autonomous robot", "unmanned technology",
        "unmanned technologies", "unmanned system", "unmanned systems", "unmanned ground vehicle",
        "unmanned underwater vehicle",
    ),
    "electrical_engineering": (
        "electrical engineering", "electronics", "power system", "circuit design", "signal processing",
        "telecommunications", "embedded electronics",
    ),
    "mechanical_engineering": (
        "mechanical engineering", "mechanical design", "fluid mechanics", "thermodynamics",
        "machine design", "manufacturing process",
    ),
    "biomedical_sciences": (
        "biomedical", "biomedicine", "bioinformatics", "medical device", "molecular medicine",
    ),
    "climate_science": ("climate science", "climate change", "global warming", "climate model"),
    "ocean_science": ("ocean science", "oceanography", "marine science", "underwater"),
}

SUBDOMAIN_RULES: dict[str, tuple[str, ...]] = {
    "unmanned_systems": ("unmanned technology", "unmanned technologies", "unmanned system", "unmanned systems"),
    "unmanned_aircraft": ("unmanned aircraft", "uav", "uavs", "drone", "drones"),
    "unmanned_ground_vehicles": ("ugv", "ugvs", "unmanned ground vehicle"),
    "unmanned_underwater_vehicles": ("uuv", "uuvs", "unmanned underwater vehicle", "underwater robot"),
    "autonomous_systems": ("autonomous system", "autonomous systems", "autonomous vehicle", "autonomy"),
    "robotics": ("robot", "robotic", "robotics"),
    "aeronautics": ("aeronautics", "aircraft", "aviation"),
    "artificial_intelligence": ("artificial intelligence", " ai ", "machine learning", "deep learning"),
    "cybersecurity": ("cybersecurity", "cyber security", "information security"),
    "clinical_research": ("clinical research", "clinical trial", "clinical trials", "patient study"),
    "drug_discovery": ("drug discovery", "drug development", "pharmaceutical"),
    "public_health": ("public health", "epidemiology", "disease prevention"),
    "intellectual_property": ("intellectual property", "patent", "copyright", "trademark"),
    "data_privacy": ("data privacy", "privacy law", "personal data protection", "data protection"),
    "macroeconomics": ("macroeconomics", "inflation", "gdp", "economic growth"),
    "finance": ("finance", "financial", "investment", "banking"),
    "climate": ("climate", "global warming", "climate change"),
    "air_quality": ("air pollution", "air quality", "particulate matter"),
    "agriculture": ("agriculture", "farming", "crop", "irrigation"),
    "education": ("education", "teaching", "learning outcomes", "curriculum"),
}

SYSTEM_PROMPT = """You are the domain-classification component of a research discovery system.

Classify the research statement using ONLY domain identifiers from the supplied
allowed taxonomy. Return one valid JSON object and no Markdown or commentary.

Required JSON structure:
{
  "primary_domain": "one taxonomy identifier",
  "secondary_domains": ["zero to five other taxonomy identifiers"],
  "subdomains": ["specific research areas or technical themes"],
  "confidence": 0.0,
  "reasoning": "A brief explanation grounded in the statement"
}

Rules:
1. Choose the broadest useful primary academic/professional discipline. Use a
   specific field as a secondary domain when appropriate.
2. For example, unmanned technology may have engineering as its primary domain,
   with robotics, aerospace, and technology as secondary domains.
3. Do not force unrelated secondary domains. Return an empty list when appropriate.
4. Subdomains should be concise research areas, not full sentences.
5. Do not invent a domain identifier. Only select from the supplied taxonomy.
6. Confidence must be a number between 0 and 1.
7. Do not recommend sources or generate search keywords.
"""


def _slug(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    value = value.strip().casefold()
    value = re.sub(r"[\s-]+", "_", value)
    value = re.sub(r"[^a-z0-9_]+", "", value)
    return value.strip("_")


def load_domain_taxonomy(catalog_path: str | Path | None = None) -> list[str]:
    """Load taxonomy identifiers from the catalogue and source metadata."""
    path = Path(catalog_path) if catalog_path else DEFAULT_CATALOG_PATH
    domains = set(FALLBACK_TAXONOMY)

    try:
        with path.open("r", encoding="utf-8") as catalog_file:
            catalog = json.load(catalog_file)
        if isinstance(catalog, dict):
            declared = catalog.get("domain_taxonomy", [])
            if isinstance(declared, list):
                domains.update(_slug(item) for item in declared if _slug(item))
            sources = catalog.get("sources", [])
            if isinstance(sources, list):
                for source in sources:
                    if not isinstance(source, dict):
                        continue
                    source_domains = source.get("domains", [])
                    if isinstance(source_domains, list):
                        domains.update(_slug(item) for item in source_domains if _slug(item))
    except (OSError, json.JSONDecodeError, TypeError) as error:
        print("Domain taxonomy loaded with built-in fallback:", type(error).__name__)

    return sorted(domains)


def _extract_json_object(raw_response: Any) -> dict[str, Any] | None:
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
            result = json.loads(candidate)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(result, dict):
            return result
    return None


def _phrase_present(text: str, phrase: str) -> bool:
    phrase = phrase.casefold().strip()
    if not phrase:
        return False
    if phrase.startswith(" ") or phrase.endswith(" "):
        return phrase in f" {text} "
    pattern = r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])"
    return re.search(pattern, text) is not None


def _fallback_classification(statement: str, taxonomy: list[str]) -> dict[str, Any]:
    text = re.sub(r"\s+", " ", statement.casefold()).strip()
    scores: dict[str, int] = {}

    for domain, phrases in DOMAIN_RULES.items():
        if domain not in taxonomy:
            continue
        hits = sum(1 for phrase in phrases if _phrase_present(text, phrase))
        if hits:
            # One phrase gives a base score; multiple distinct clues increase it.
            scores[domain] = min(8, hits * 2)

    # Parent disciplines receive a modest score when a strongly related
    # subfield is detected, but they remain the preferred broad label.
    parent_map = {
        "robotics": "engineering",
        "aerospace": "engineering",
        "electrical_engineering": "engineering",
        "mechanical_engineering": "engineering",
        "computer_science": "computer_science",
        "biomedical_sciences": "medicine",
        "public_health": "medicine",
        "life_sciences": "natural_sciences",
        "physics": "natural_sciences",
        "mathematics": "natural_sciences",
        "astronomy": "natural_sciences",
        "climate_science": "environmental_sciences",
        "ocean_science": "environmental_sciences",
        "intellectual_property": "law",
        "patents": "law",
        "economics": "business",
        "data_statistics": "social_sciences",
    }
    for child, parent in parent_map.items():
        if scores.get(child, 0) and parent in taxonomy and parent != child:
            scores[parent] = max(scores.get(parent, 0), scores[child] + 1)

    broad_priority = [
        "engineering", "computer_science", "medicine", "law", "business",
        "natural_sciences", "environmental_sciences", "social_sciences",
        "economics", "finance", "public_policy", "agriculture",
        "mathematics", "physics", "astronomy",
    ]
    broad_candidates = [domain for domain in broad_priority if scores.get(domain, 0)]

    if broad_candidates:
        primary = max(
            broad_candidates,
            key=lambda domain: (scores.get(domain, 0), -broad_priority.index(domain)),
        )
    elif scores:
        primary = max(scores, key=scores.get)
    else:
        primary = "multidisciplinary" if "multidisciplinary" in taxonomy else taxonomy[0]

    secondary = [
        domain for domain, _score in sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        if domain != primary
    ][:MAX_SECONDARY_DOMAINS]

    subdomains = [
        label for label, phrases in SUBDOMAIN_RULES.items()
        if any(_phrase_present(text, phrase) for phrase in phrases)
    ][:MAX_SUBDOMAINS]

    if scores:
        max_score = max(scores.values())
        confidence = min(0.88, 0.52 + (max_score * 0.045) + (0.04 if len(scores) > 1 else 0))
        reasoning = (
            f"Matched topic indicators associated with {primary.replace('_', ' ')}; "
            "secondary fields are included only where the statement contains supporting terms."
        )
    else:
        confidence = 0.30
        reasoning = "The statement does not contain enough specific discipline indicators; multidisciplinary is a cautious fallback."

    return {
        "primary_domain": primary,
        "secondary_domains": secondary,
        "subdomains": subdomains,
        "confidence": round(confidence, 2),
        "reasoning": reasoning,
        "classification_method": "fallback",
    }


def _validate_model_classification(
    data: dict[str, Any], taxonomy: list[str], statement: str
) -> dict[str, Any] | None:
    allowed = set(taxonomy)
    primary = _slug(data.get("primary_domain"))
    if primary not in allowed:
        return None

    raw_secondary = data.get("secondary_domains", [])
    secondary: list[str] = []
    if isinstance(raw_secondary, list):
        for item in raw_secondary:
            domain = _slug(item)
            if domain in allowed and domain != primary and domain not in secondary:
                secondary.append(domain)
            if len(secondary) >= MAX_SECONDARY_DOMAINS:
                break

    raw_subdomains = data.get("subdomains", [])
    subdomains: list[str] = []
    if isinstance(raw_subdomains, list):
        seen: set[str] = set()
        for item in raw_subdomains:
            if not isinstance(item, str):
                continue
            label = re.sub(r"\s+", " ", item).strip()[:80]
            key = label.casefold()
            if label and key not in seen:
                seen.add(key)
                subdomains.append(label)
            if len(subdomains) >= MAX_SUBDOMAINS:
                break

    try:
        confidence = float(data.get("confidence", 0.6))
    except (TypeError, ValueError):
        confidence = 0.6
    confidence = round(max(0.0, min(1.0, confidence)), 2)

    reasoning = data.get("reasoning")
    if not isinstance(reasoning, str) or not reasoning.strip():
        reasoning = f"The statement was classified primarily as {primary.replace('_', ' ')}."

    return {
        "primary_domain": primary,
        "secondary_domains": secondary,
        "subdomains": subdomains,
        "confidence": confidence,
        "reasoning": re.sub(r"\s+", " ", reasoning).strip()[:400],
        "classification_method": "llm",
    }


def classify_domain(
    statement: str,
    statement_analysis: dict[str, Any] | None = None,
    use_llm: bool = True,
    catalog_path: str | Path | None = None,
) -> dict[str, Any]:
    """Identify the primary domain, secondary domains, and subdomains.

    Args:
        statement: Original user statement.
        statement_analysis: Optional output from analyze_statement(). This
            gives the classifier extra context without requiring another parse.
        use_llm: Set False for offline deterministic classification.
        catalog_path: Optional path to source_catalog.json.

    Returns:
        A JSON-serializable classification dictionary.
    """
    if not isinstance(statement, str):
        raise ValueError("Research statement must be a string.")
    statement = re.sub(r"\s+", " ", statement).strip()
    if not statement:
        raise ValueError("Research statement cannot be empty.")
    if len(statement) > MAX_STATEMENT_LENGTH:
        raise ValueError(f"Research statement cannot exceed {MAX_STATEMENT_LENGTH} characters.")

    taxonomy = load_domain_taxonomy(catalog_path)
    contextual_parts = [statement]
    if isinstance(statement_analysis, dict):
        for key in ("research_topic", "research_objective", "disciplinary_context"):
            value = statement_analysis.get(key)
            if isinstance(value, str) and value.strip():
                contextual_parts.append(value.strip()[:300])
    context = "\n".join(contextual_parts)

    if use_llm:
        try:
            from .llm_engine import generate_response

            prompt = (
                "Classify the following research request. Use only identifiers from this taxonomy.\n\n"
                f"ALLOWED DOMAIN IDENTIFIERS:\n{', '.join(taxonomy)}\n\n"
                f"RESEARCH STATEMENT AND CONTEXT:\n{context}"
            )
            raw_response = generate_response(prompt, system_prompt=SYSTEM_PROMPT)
            parsed = _extract_json_object(raw_response)
            if parsed is not None:
                validated = _validate_model_classification(parsed, taxonomy, statement)
                if validated is not None:
                    return validated
        except Exception as error:  # Fail closed to deterministic classification.
            print("Domain classification used fallback:", type(error).__name__)

    return _fallback_classification(context, taxonomy)


if __name__ == "__main__":
    user_statement = input("Enter a research statement: ").strip()
    try:
        print(json.dumps(classify_domain(user_statement), indent=2, ensure_ascii=False))
    except ValueError as error:
        print("Input error:", error)
