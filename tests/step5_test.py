"""Offline tests for Step 5 source recommendation."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

# Allow tests to run from a source checkout without relying on the current
# working directory or an editable install.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIRECTORY = PROJECT_ROOT / "src"
if SRC_DIRECTORY.is_dir() and str(SRC_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(SRC_DIRECTORY))

from semantic_intelligence_engine.source_recommender import (
    load_source_catalog,
    recommend_sources,
    recommend_sources_from_pipeline,
)

CATALOG_PATH = PROJECT_ROOT / "data" / "source_catalog.json"


class SourceRecommenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_source_catalog(CATALOG_PATH)

    def _recommend(self, statement, analysis, domains, keywords, limit=8):
        return recommend_sources(
            statement,
            statement_analysis=analysis,
            domain_classification=domains,
            keywords=keywords,
            catalog_path=CATALOG_PATH,
            max_recommendations=limit,
        )

    def test_catalogue_loads_and_has_39_records(self):
        self.assertEqual(len(self.catalog["sources"]), 39)
        ids = [source["source_id"] for source in self.catalog["sources"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_unmanned_engineering_recommends_ieee_and_nasa(self):
        result = self._recommend(
            "Latest advancements in unmanned technology",
            {"research_topic": "unmanned technology", "objective_type": "state_of_the_art", "geographic_scope": "unspecified"},
            {"primary_domain": "engineering", "secondary_domains": ["robotics", "aerospace", "technology"], "subdomains": ["unmanned_systems", "robotics"]},
            {"primary_keywords": ["unmanned technology"], "secondary_keywords": ["autonomous systems", "robotics"], "related_keywords": ["UAV", "unmanned aerial vehicle"]},
        )
        ids = [item["source_id"] for item in result["recommendations"]]
        self.assertIn("ieee-xplore", ids)
        self.assertIn("nasa-ntrs", ids)
        self.assertFalse(result["search_performed"])

    def test_medical_research_recommends_biomedical_sources(self):
        result = self._recommend(
            "Recent clinical trials for diabetes treatment",
            {"research_topic": "diabetes treatment", "objective_type": "clinical_or_health_review", "geographic_scope": "unspecified"},
            {"primary_domain": "medicine", "secondary_domains": ["biomedical_sciences"], "subdomains": ["clinical_research", "drug_discovery"]},
            {"primary_keywords": ["diabetes treatment"], "secondary_keywords": ["clinical research", "drug discovery"], "related_keywords": ["diabetes mellitus"]},
        )
        ids = [item["source_id"] for item in result["recommendations"]]
        self.assertIn("pubmed", ids)
        self.assertIn("clinicaltrials-gov", ids)
        self.assertIn("cochrane-library", ids)

    def test_indian_legal_topic_rewards_india_code(self):
        result = self._recommend(
            "Legal framework for data privacy regulation in India",
            {"research_topic": "data privacy regulation", "objective_type": "policy_or_legal_analysis", "geographic_scope": "India"},
            {"primary_domain": "law", "secondary_domains": ["public_policy"], "subdomains": ["data_privacy"]},
            {"primary_keywords": ["data privacy regulation"], "secondary_keywords": ["personal data protection"], "related_keywords": ["privacy law"]},
        )
        ids = [item["source_id"] for item in result["recommendations"]]
        self.assertIn("india-code", ids)

    def test_patent_objective_recommends_patent_databases(self):
        result = self._recommend(
            "Patent landscape for unmanned aerial vehicle navigation",
            {"research_topic": "unmanned aerial vehicle navigation", "objective_type": "patent_landscape", "geographic_scope": "unspecified"},
            {"primary_domain": "patents", "secondary_domains": ["engineering", "technology"], "subdomains": ["unmanned_aircraft", "prior_art"]},
            {"primary_keywords": ["unmanned aerial vehicle navigation"], "secondary_keywords": ["autonomous navigation"], "related_keywords": ["UAV", "prior art"]},
        )
        ids = [item["source_id"] for item in result["recommendations"]]
        self.assertIn("google-patents", ids)
        self.assertIn("wipo-patentscope", ids)
        self.assertIn("espacenet", ids)

    def test_economics_recommends_economic_repositories(self):
        result = self._recommend(
            "Impact of inflation on Indian small businesses",
            {"research_topic": "inflation and small businesses", "objective_type": "impact_analysis", "geographic_scope": "India"},
            {"primary_domain": "economics", "secondary_domains": ["business", "finance"], "subdomains": ["macroeconomics"]},
            {"primary_keywords": ["inflation", "small businesses"], "secondary_keywords": ["macroeconomics"], "related_keywords": ["consumer price index"]},
        )
        ids = [item["source_id"] for item in result["recommendations"]]
        self.assertTrue({"nber", "ssrn", "imf-elibrary"}.intersection(ids))

    def test_multidisciplinary_fallback_is_available(self):
        result = self._recommend(
            "Explore an unfamiliar interdisciplinary topic",
            {"research_topic": "unfamiliar interdisciplinary topic", "objective_type": "general_research", "geographic_scope": "unspecified"},
            {"primary_domain": "multidisciplinary", "secondary_domains": [], "subdomains": []},
            {"primary_keywords": ["interdisciplinary topic"], "secondary_keywords": [], "related_keywords": []},
        )
        ids = [item["source_id"] for item in result["recommendations"]]
        self.assertTrue({"google-scholar", "openalex", "crossref-search"}.intersection(ids))

    def test_urls_are_copied_from_catalogue(self):
        result = self._recommend(
            "Recent robotics research",
            {"research_topic": "robotics", "objective_type": "state_of_the_art", "geographic_scope": "unspecified"},
            {"primary_domain": "engineering", "secondary_domains": ["robotics"], "subdomains": ["robotics"]},
            {"primary_keywords": ["robotics"], "secondary_keywords": ["autonomous systems"], "related_keywords": []},
        )
        url_by_id = {source["source_id"]: source["url"] for source in self.catalog["sources"]}
        for item in result["recommendations"]:
            self.assertEqual(item["url"], url_by_id[item["source_id"]])
            self.assertTrue(item["url"].startswith("https://"))

    def test_suggested_queries_use_supplied_keywords(self):
        result = self._recommend(
            "Latest advancements in unmanned technology",
            {"research_topic": "unmanned technology", "objective_type": "state_of_the_art", "geographic_scope": "unspecified"},
            {"primary_domain": "engineering", "secondary_domains": ["robotics"], "subdomains": ["robotics"]},
            {"primary_keywords": ["unmanned technology"], "secondary_keywords": ["autonomous systems"], "related_keywords": ["UAV"]},
        )
        self.assertTrue(result["recommendations"])
        self.assertTrue(any(item["suggested_search_queries"] for item in result["recommendations"]))
        flattened = " ".join(q for item in result["recommendations"] for q in item["suggested_search_queries"])
        self.assertIn("unmanned technology", flattened)

    def test_result_is_ranked_stably_and_limited(self):
        args = (
            "Unmanned technology",
            {"research_topic": "unmanned technology", "objective_type": "state_of_the_art"},
            {"primary_domain": "engineering", "secondary_domains": ["robotics"], "subdomains": ["robotics"]},
            {"primary_keywords": ["unmanned technology"], "secondary_keywords": ["robotics"], "related_keywords": []},
        )
        first = self._recommend(*args, limit=5)
        second = self._recommend(*args, limit=5)
        self.assertEqual(first["recommendations"], second["recommendations"])
        self.assertLessEqual(len(first["recommendations"]), 5)
        scores = [item["relevance_score"] for item in first["recommendations"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_access_limit_validation(self):
        with self.assertRaises(ValueError):
            self._recommend("topic", {}, {}, {}, limit=0)
        with self.assertRaises(ValueError):
            self._recommend("topic", {}, {}, {}, limit=21)

    def test_invalid_statement(self):
        with self.assertRaises(ValueError):
            recommend_sources("   ", catalog_path=CATALOG_PATH)
        with self.assertRaises(ValueError):
            recommend_sources(None, catalog_path=CATALOG_PATH) # type: ignore

    def test_bad_catalogue_is_rejected(self):
        bad_catalogue = {
            "catalog_version": "test",
            "sources": [{
                "source_id": "bad-source", "name": "Bad Source", "category": "test",
                "url": "javascript:alert(1)", "domains": [], "subdomains": [], "resource_types": [],
            }],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "bad.json"
            path.write_text(json.dumps(bad_catalogue), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_source_catalog(path)


    def test_full_steps_3_to_5_offline_unmanned_pipeline(self):
        result = recommend_sources_from_pipeline(
            "Latest advancements in unmanned technology",
            use_llm=False,
            catalog_path=CATALOG_PATH,
            max_recommendations=8,
        )
        ids = [item["source_id"] for item in result["recommendations"]]
        self.assertEqual(result["primary_domain"], "engineering")
        self.assertIn("ieee-xplore", ids)
        self.assertIn("nasa-ntrs", ids)
        self.assertTrue(result["recommendations"][0]["suggested_search_queries"])

    def test_full_steps_3_to_5_patent_focus_override(self):
        result = recommend_sources_from_pipeline(
            "Patent landscape for unmanned aerial vehicle navigation",
            use_llm=False,
            catalog_path=CATALOG_PATH,
            max_recommendations=8,
        )
        ids = [item["source_id"] for item in result["recommendations"]]
        self.assertEqual(result["recommendation_focus_domain"], "patents")
        self.assertIn("google-patents", ids[:5])
        self.assertIn("wipo-patentscope", ids[:5])
        self.assertEqual(result["research_topic"], "unmanned aerial vehicle navigation")

    def test_full_steps_3_to_5_offline_clinical_sources(self):
        result = recommend_sources_from_pipeline(
            "Recent clinical trials for diabetes treatment",
            use_llm=False,
            catalog_path=CATALOG_PATH,
            max_recommendations=8,
        )
        ids = [item["source_id"] for item in result["recommendations"]]
        self.assertIn("pubmed", ids)
        self.assertIn("clinicaltrials-gov", ids)
        self.assertIn("cochrane-library", ids)

    def test_search_is_not_claimed(self):
        result = self._recommend(
            "Latest advancements in unmanned technology",
            {"research_topic": "unmanned technology", "objective_type": "state_of_the_art"},
            {"primary_domain": "engineering", "secondary_domains": ["robotics", "aerospace"], "subdomains": ["robotics"]},
            {"primary_keywords": ["unmanned technology"], "secondary_keywords": ["robotics"], "related_keywords": ["UAV"]},
        )
        self.assertFalse(result["search_performed"])
        self.assertIn("No search has been performed", result["notice"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
