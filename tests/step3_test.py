"""Offline tests for Step 3 statement analysis and domain classification."""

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

from semantic_intelligence_engine import domain_classifier, statement_analyzer, llm_engine

PROJECT_CATALOG = PROJECT_ROOT / "data" / "source_catalog.json"


def mocked_llm(response):
    """Patch the real provider function so tests never make network calls."""
    return patch.object(llm_engine, "generate_response", return_value=response)


class StatementAnalyzerTests(unittest.TestCase):
    def test_latest_unmanned_topic(self):
        result = statement_analyzer.analyze_statement(
            "Latest advancements in unmanned technology", use_llm=False
        )
        self.assertEqual(result["objective_type"], "state_of_the_art")
        self.assertEqual(result["temporal_scope"], "current")
        self.assertIn("unmanned technology", result["research_topic"].casefold())
        self.assertEqual(result["analysis_method"], "fallback")

    def test_comparison_objective(self):
        result = statement_analyzer.analyze_statement(
            "Compare the effectiveness of solar and wind energy", use_llm=False
        )
        self.assertEqual(result["objective_type"], "comparison")

    def test_historical_objective(self):
        result = statement_analyzer.analyze_statement(
            "Historical development of quantum computing", use_llm=False
        )
        self.assertEqual(result["objective_type"], "historical_analysis")
        self.assertEqual(result["temporal_scope"], "historical")

    def test_patent_objective(self):
        result = statement_analyzer.analyze_statement(
            "Explore the patent landscape for AI medical devices", use_llm=False
        )
        self.assertEqual(result["objective_type"], "patent_landscape")

    def test_geography_is_not_invented(self):
        result = statement_analyzer.analyze_statement(
            "Latest advancements in robotics", use_llm=False
        )
        self.assertEqual(result["geographic_scope"], "unspecified")

    def test_explicit_geography(self):
        result = statement_analyzer.analyze_statement(
            "Impact of inflation on small businesses in India", use_llm=False
        )
        self.assertEqual(result["geographic_scope"], "India")
        self.assertEqual(result["objective_type"], "impact_analysis")

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            statement_analyzer.analyze_statement("   ", use_llm=False)
        with self.assertRaises(ValueError):
            statement_analyzer.analyze_statement(None, use_llm=False) # type: ignore

    def test_model_json_is_validated(self):
        model_json = '''```json
        {"normalized_statement":"Recent UAV developments",
         "research_topic":"unmanned aircraft",
         "research_objective":"Identify recent developments",
         "objective_type":"state_of_the_art",
         "temporal_scope":"current",
         "geographic_scope":"unspecified",
         "disciplinary_context":"Aerospace engineering",
         "constraints":[],
         "clarification_needed":false,
         "clarification_question":""}
        ```'''
        with mocked_llm(model_json):
            result = statement_analyzer.analyze_statement("Latest UAV developments")
        self.assertEqual(result["analysis_method"], "llm")
        self.assertEqual(result["objective_type"], "state_of_the_art")


class DomainClassifierTests(unittest.TestCase):
    def test_unmanned_technology(self):
        result = domain_classifier.classify_domain(
            "Latest advancements in unmanned technology", use_llm=False,
            catalog_path=PROJECT_CATALOG
        )
        self.assertEqual(result["primary_domain"], "engineering")
        self.assertIn("robotics", result["secondary_domains"])
        self.assertIn("aerospace", result["secondary_domains"])
        self.assertIn("technology", result["secondary_domains"])
        self.assertIn("unmanned_systems", result["subdomains"])

    def test_medical_topic(self):
        result = domain_classifier.classify_domain(
            "Recent clinical trials for diabetes treatment", use_llm=False,
            catalog_path=PROJECT_CATALOG
        )
        self.assertEqual(result["primary_domain"], "medicine")
        self.assertIn("clinical_research", result["subdomains"])

    def test_legal_topic(self):
        result = domain_classifier.classify_domain(
            "Legal framework for data privacy regulation", use_llm=False,
            catalog_path=PROJECT_CATALOG
        )
        self.assertEqual(result["primary_domain"], "law")
        self.assertIn("data_privacy", result["subdomains"])

    def test_business_economics_topic(self):
        result = domain_classifier.classify_domain(
            "Impact of inflation on small businesses", use_llm=False,
            catalog_path=PROJECT_CATALOG
        )
        self.assertIn(result["primary_domain"], {"business", "economics"})
        self.assertTrue(result["secondary_domains"])

    def test_ambiguous_topic_uses_multidisciplinary(self):
        result = domain_classifier.classify_domain(
            "A general overview of emerging topics", use_llm=False,
            catalog_path=PROJECT_CATALOG
        )
        self.assertEqual(result["primary_domain"], "multidisciplinary")

    def test_llm_output_is_restricted_to_catalogue_taxonomy(self):
        model_json = '''{"primary_domain":"engineering",
          "secondary_domains":["robotics","made_up_domain","aerospace"],
          "subdomains":["unmanned aircraft"],"confidence":1.2,
          "reasoning":"The topic concerns autonomous aircraft."}'''
        with mocked_llm(model_json):
            result = domain_classifier.classify_domain(
                "UAV research", catalog_path=PROJECT_CATALOG
            )
        self.assertEqual(result["classification_method"], "llm")
        self.assertEqual(result["primary_domain"], "engineering")
        self.assertNotIn("made_up_domain", result["secondary_domains"])
        self.assertEqual(result["confidence"], 1.0)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            domain_classifier.classify_domain("", use_llm=False, catalog_path=PROJECT_CATALOG)


if __name__ == "__main__":
    unittest.main(verbosity=2)
