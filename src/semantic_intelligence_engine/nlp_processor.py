"""Lightweight NLP processing for search queries."""

from functools import lru_cache

import spacy


@lru_cache(maxsize=1)
def _get_nlp():
    """Load the English spaCy model once, when NLP is first needed."""
    try:
        return spacy.load("en_core_web_sm")
    except OSError as error:
        raise RuntimeError(
            "The spaCy English model is missing. Install it with: "
            "python -m spacy download en_core_web_sm"
        ) from error


def process_query(query):
    """Return named entities, useful keywords and common nouns."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must be a non-empty string.")

    doc = _get_nlp()(query.strip())

    entities = [
        {"text": entity.text, "label": entity.label_}
        for entity in doc.ents
    ]

    keywords = []
    seen_keywords = set()
    for token in doc:
        if token.is_stop or token.is_punct or token.is_space:
            continue
        if token.pos_ not in {"NOUN", "PROPN", "ADJ", "VERB"}:
            continue

        value = token.text.strip()
        normalized = value.casefold()
        if value and normalized not in seen_keywords:
            keywords.append(value)
            seen_keywords.add(normalized)

    nouns = []
    seen_nouns = set()
    for token in doc:
        if token.pos_ != "NOUN" or token.is_stop or token.ent_type_:
            continue

        value = (token.lemma_ or token.text).strip().casefold()
        if value and value not in seen_nouns:
            nouns.append(value)
            seen_nouns.add(value)

    return {
        "entities": entities,
        "keywords": keywords,
        "nouns": nouns,
    }
