"""Offline and mocked tests for the combined SIE research-discovery pipeline."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from semantic_intelligence_engine import research_discovery as pipeline


PROJECT_DIR = Path(__file__).resolve().parents[1]
CATALOG_PATH = PROJECT_DIR / "data" / "source_catalog.json"


class ResearchDiscoveryPipelineTests(unittest.TestCase):
    def test_offline_pipeline_returns_all_stages(self):
        result = pipeline.discover_research(
            "Latest advancements in unmanned technology",
            use_llm=False,
            catalog_path=CATALOG_PATH,
        )

        self.assertIn("statement_analysis", result)
        self.assertIn("domain_classification", result)
        self.assertIn("keywords", result)
        self.assertIn("source_recommendations", result)
        self.assertIn("primary_keywords", result["keywords"])
        self.assertIn("secondary_keywords", result["keywords"])
        self.assertIn("related_keywords", result["keywords"])
        self.assertGreater(len(result["keywords"]["primary_keywords"]), 0)
        self.assertGreater(len(result["source_recommendations"]["recommendations"]), 0)

    def test_keyword_groups_are_not_confused_with_matched_keywords(self):
        result = pipeline.discover_research(
            "Drones", use_llm=False, catalog_path=CATALOG_PATH
        )
        groups = result["keywords"]
        self.assertIsInstance(groups["primary_keywords"], list)
        self.assertIsInstance(groups["secondary_keywords"], list)
        self.assertIsInstance(groups["related_keywords"], list)
        # Per-source matched_keywords are a separate relevance explanation.
        first_source = result["source_recommendations"]["recommendations"][0]
        self.assertIn("matched_keywords", first_source)
        self.assertNotEqual(groups, first_source.get("matched_keywords"))

    def test_counts_match_keyword_groups(self):
        result = pipeline.discover_research(
            "Drones", use_llm=False, catalog_path=CATALOG_PATH
        )
        groups = result["keywords"]
        counts = groups["keyword_counts"]
        self.assertEqual(counts["primary"], len(groups["primary_keywords"]))
        self.assertEqual(counts["secondary"], len(groups["secondary_keywords"]))
        self.assertEqual(counts["related"], len(groups["related_keywords"]))

    def test_step_outputs_are_passed_forward(self):
        analysis = {
            "research_topic": "sample topic",
            "objective_type": "general_research",
            "geographic_scope": "unspecified",
            "analysis_method": "mock",
        }
        domains = {
            "primary_domain": "engineering",
            "secondary_domains": ["robotics"],
            "subdomains": ["unmanned_systems"],
            "classification_method": "mock",
        }
        keywords = {
            "primary_keywords": ["sample topic"],
            "secondary_keywords": ["autonomous systems"],
            "related_keywords": ["robotics"],
            "keyword_method": "mock",
        }
        source_result = {
            "catalog_name": "Test catalogue",
            "catalog_version": "1.0",
            "total_catalog_sources": 1,
            "search_performed": False,
            "recommendations": [{"name": "Test source", "url": "https://example.org/"}],
        }

        with (
            patch.object(pipeline, "analyze_statement", return_value=analysis),
            patch.object(pipeline, "classify_domain", return_value=domains) as classify,
            patch.object(pipeline, "extract_keywords", return_value=keywords) as extract,
            patch.object(pipeline, "recommend_sources", return_value=source_result) as recommend,
        ):
            result = pipeline.discover_research("sample topic", use_llm=False)

        self.assertEqual(classify.call_args.kwargs["statement_analysis"], analysis)
        self.assertEqual(extract.call_args.kwargs["statement_analysis"], analysis)
        self.assertEqual(extract.call_args.kwargs["domain_classification"], domains)
        self.assertEqual(recommend.call_args.kwargs["keywords"], keywords)
        self.assertEqual(result["keywords"]["primary_keywords"], ["sample topic"])

    def test_pipeline_metadata_says_no_platform_search_was_performed(self):
        result = pipeline.discover_research(
            "Drones", use_llm=False, catalog_path=CATALOG_PATH
        )
        self.assertFalse(result["pipeline"]["source_search_performed"])
        self.assertFalse(result["source_recommendations"]["search_performed"])

    def test_source_recommendation_count_matches_list(self):
        result = pipeline.discover_research(
            "Drones", use_llm=False, catalog_path=CATALOG_PATH
        )
        source_block = result["source_recommendations"]
        self.assertEqual(
            source_block["selected_sources"],
            len(source_block["recommendations"]),
        )

    def test_max_recommendations_is_respected(self):
        result = pipeline.discover_research(
            "Drones", use_llm=False, catalog_path=CATALOG_PATH,
            max_recommendations=3,
        )
        self.assertLessEqual(
            len(result["source_recommendations"]["recommendations"]), 3
        )

    def test_empty_input_is_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.discover_research("   ", use_llm=False, catalog_path=CATALOG_PATH)

    def test_non_string_input_is_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.discover_research(None, use_llm=False, catalog_path=CATALOG_PATH) # type: ignore

    def test_long_input_is_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.discover_research("x" * 2001, use_llm=False, catalog_path=CATALOG_PATH)

    def test_invalid_recommendation_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.discover_research(
                "Drones", use_llm=False, catalog_path=CATALOG_PATH,
                max_recommendations=0,
            )

    def test_missing_catalogue_is_reported(self):
        with self.assertRaises(FileNotFoundError):
            pipeline.discover_research(
                "Drones", use_llm=False,
                catalog_path=PROJECT_DIR / "missing_catalog.json",
            )

    def test_output_is_json_serializable(self):
        import json

        result = pipeline.discover_research(
            "Latest advancements in unmanned technology",
            use_llm=False,
            catalog_path=CATALOG_PATH,
        )
        encoded = json.dumps(result, ensure_ascii=False)
        self.assertIn('"primary_keywords"', encoded)
        self.assertIn('"recommendations"', encoded)


if __name__ == "__main__":
    unittest.main(verbosity=2)
