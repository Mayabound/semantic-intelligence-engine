"""Offline tests for Step 4 structured keyword extraction."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

# Allow tests to run from a source checkout without relying on the current
# working directory or an editable install.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIRECTORY = PROJECT_ROOT / "src"
if SRC_DIRECTORY.is_dir() and str(SRC_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(SRC_DIRECTORY))

from semantic_intelligence_engine import keyword_extractor, llm_engine
from semantic_intelligence_engine.statement_analyzer import analyze_statement
from semantic_intelligence_engine.domain_classifier import classify_domain


class KeywordExtractorTests(unittest.TestCase):
    def setUp(self):
        self.unmanned_analysis = {
            "research_topic": "unmanned technology",
            "research_objective": "Identify recent developments and the current state of the topic.",
            "objective_type": "state_of_the_art",
            "temporal_scope": "current",
            "geographic_scope": "unspecified",
            "disciplinary_context": "Engineering and autonomous technology.",
        }
        self.unmanned_domains = {
            "primary_domain": "engineering",
            "secondary_domains": ["robotics", "aerospace", "technology"],
            "subdomains": ["unmanned_systems", "autonomous_systems", "robotics"],
        }

    def test_unmanned_topic_has_primary_and_domain_context(self):
        result = keyword_extractor.extract_keywords(
            "Latest advancements in unmanned technology",
            self.unmanned_analysis,
            self.unmanned_domains,
            use_llm=False,
        )
        self.assertIn("unmanned technology", [x.casefold() for x in result["primary_keywords"]])
        self.assertTrue(result["secondary_keywords"])
        self.assertTrue(result["related_keywords"])
        self.assertEqual(result["keyword_method"], "fallback")

    def test_medical_topic(self):
        result = keyword_extractor.extract_keywords(
            "Recent clinical trials for diabetes treatment",
            {"research_topic": "clinical trials for diabetes treatment"},
            {"primary_domain": "medicine", "secondary_domains": ["biomedical_sciences"],
             "subdomains": ["clinical_research", "drug_discovery"]},
            use_llm=False,
        )
        self.assertTrue(result["primary_keywords"])
        self.assertIn("clinical research", [x.casefold() for x in result["secondary_keywords"]])

    def test_legal_topic(self):
        result = keyword_extractor.extract_keywords(
            "Legal framework for data privacy regulation",
            {"research_topic": "data privacy regulation"},
            {"primary_domain": "law", "secondary_domains": ["public_policy"],
             "subdomains": ["data_privacy"]},
            use_llm=False,
        )
        self.assertIn("data privacy regulation", [x.casefold() for x in result["primary_keywords"]])

    def test_business_comparison(self):
        result = keyword_extractor.extract_keywords(
            "Compare the effectiveness of solar and wind energy",
            {"research_topic": "Compare the effectiveness of solar and wind energy"},
            {"primary_domain": "environmental_sciences", "secondary_domains": ["business"],
             "subdomains": ["renewable_energy"]},
            use_llm=False,
        )
        joined = " ".join(result["primary_keywords"] + result["secondary_keywords"]).casefold()
        self.assertIn("solar", joined)
        self.assertIn("wind", joined)
        self.assertNotIn("solar and wind", joined)


    def test_step3_to_step4_offline_pipeline(self):
        statement = "Latest advancements in unmanned technology"
        analysis = analyze_statement(statement, use_llm=False)
        domains = classify_domain(
            statement, statement_analysis=analysis, use_llm=False
        )
        result = keyword_extractor.extract_keywords(
            statement, analysis, domains, use_llm=False
        )
        self.assertEqual(domains["primary_domain"], "engineering")
        self.assertIn("unmanned technology", [x.casefold() for x in result["primary_keywords"]])
        self.assertTrue(result["secondary_keywords"])
        self.assertTrue(result["related_keywords"])

    def test_legal_and_clinical_prefaces_are_not_primary_keywords(self):
        legal = keyword_extractor.extract_keywords(
            "Legal framework for data privacy regulation",
            {"research_topic": "Legal framework for data privacy regulation"},
            {"primary_domain": "law", "secondary_domains": ["public_policy"],
             "subdomains": ["data_privacy"]},
            use_llm=False,
        )
        clinical = keyword_extractor.extract_keywords(
            "Recent clinical trials for diabetes treatment",
            {"research_topic": "Recent clinical trials for diabetes treatment"},
            {"primary_domain": "medicine", "secondary_domains": ["biomedical_sciences"],
             "subdomains": ["clinical_research"]},
            use_llm=False,
        )
        self.assertEqual(legal["primary_keywords"], ["data privacy regulation"])
        self.assertEqual(clinical["primary_keywords"], ["diabetes treatment"])

    def test_related_expansions_are_conservative(self):
        result = keyword_extractor.extract_keywords(
            "Research on UAV technology",
            {"research_topic": "UAV technology"},
            {"primary_domain": "engineering", "secondary_domains": ["robotics"],
             "subdomains": ["unmanned_aircraft"]},
            use_llm=False,
        )
        related = [x.casefold() for x in result["related_keywords"]]
        self.assertIn("unmanned aerial vehicle", related)

    def test_model_response_is_validated_and_deduplicated(self):
        response = '''```json
        {"primary_keywords":["UAV technology", "unmanned systems"],
         "secondary_keywords":["Unmanned Systems", "autonomous navigation", "a sentence with far too many words to be a keyword phrase"],
         "related_keywords":["autonomous navigation", "unmanned aerial vehicle", "UAV technology"]}
        ```'''
        with patch.object(llm_engine, "generate_response", return_value=response):
            result = keyword_extractor.extract_keywords(
                "Latest UAV technology", self.unmanned_analysis, self.unmanned_domains
            )
        self.assertEqual(result["keyword_method"], "llm")
        all_terms = result["primary_keywords"] + result["secondary_keywords"] + result["related_keywords"]
        self.assertEqual(len(all_terms), len({term.casefold() for term in all_terms}))
        self.assertNotIn("autonomous navigation", result["related_keywords"])

    def test_invalid_model_response_uses_fallback(self):
        with patch.object(llm_engine, "generate_response", return_value="not json"):
            result = keyword_extractor.extract_keywords(
                "Latest advancements in unmanned technology",
                self.unmanned_analysis,
                self.unmanned_domains,
            )
        self.assertEqual(result["keyword_method"], "fallback")
        self.assertTrue(result["primary_keywords"])

    def test_llm_can_be_disabled(self):
        with patch.object(llm_engine, "generate_response") as mocked_generate:
            result = keyword_extractor.extract_keywords(
                "Solar energy research", use_llm=False
            )
        self.assertEqual(result["keyword_method"], "fallback")
        mocked_generate.assert_not_called()

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            keyword_extractor.extract_keywords("  ", use_llm=False)
        with self.assertRaises(ValueError):
            keyword_extractor.extract_keywords(None, use_llm=False)# type: ignore #ignoreeeee please 
        with self.assertRaises(ValueError):
            keyword_extractor.extract_keywords("x" * 2001, use_llm=False)

    def test_limits_and_counts(self):
        result = keyword_extractor.extract_keywords(
            "Latest advancements in unmanned technology",
            self.unmanned_analysis,
            self.unmanned_domains,
            use_llm=False,
        )
        self.assertLessEqual(len(result["primary_keywords"]), 5)
        self.assertLessEqual(len(result["secondary_keywords"]), 8)
        self.assertLessEqual(len(result["related_keywords"]), 10)
        self.assertEqual(result["keyword_counts"]["primary"], len(result["primary_keywords"]))

    def test_no_duplicate_keywords_across_groups(self):
        result = keyword_extractor.extract_keywords(
            "Latest advancements in unmanned technology",
            self.unmanned_analysis,
            self.unmanned_domains,
            use_llm=False,
        )
        all_terms = result["primary_keywords"] + result["secondary_keywords"] + result["related_keywords"]
        self.assertEqual(len(all_terms), len({term.casefold() for term in all_terms}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
