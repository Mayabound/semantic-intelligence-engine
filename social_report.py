import os

from dotenv import load_dotenv

load_dotenv()

PLATFORMS = ["YouTube", "Bluesky", "Mastodon"]


# Function to check environment configuration
def enabled(name):

    return os.getenv(
        name, "false"
    ).strip().lower() == "true"


# Function to check social summary storage eligibility
def can_export_summary(platform, records, result):

    if not enabled("STORE_SOCIAL_SUMMARIES"):
        return False

    if result.get("status") != "success":
        return False

    if not result.get("response"):
        return False

    if not result.get("citations"):
        return False

    # Identify potentially processed platform records
    platform_records = [
        record for record in records
        if isinstance(record, dict)
        and record.get("platform") == platform
        and record.get("cloud_processing_allowed") is True
    ]

    if not platform_records:
        return False

    # Require storage permission for all potentially used records
    if not all(
        record.get("summary_storage_allowed") is True
        for record in platform_records
    ):
        return False

    # Verify citation URLs belong to supplied evidence
    allowed_urls = {
        record.get("url")
        for record in platform_records
        if isinstance(record.get("url"), str)
    }

    return all(
        source.get("url") in allowed_urls
        for source in result["citations"].values()
    )


# Function to initialize a platform report
def create_report(status="not_enabled"):

    return {
        "analysis_input": "authorized_social_evidence",
        "ai_response": [],
        "analysis_citations": [],
        "generation_status": status,
        "analysis_model": None,
        "analysis_source_count": 0,
        "analysis_citation_count": 0,
        "exported_analysis_citations": 0,
        "analysis_generation_attempts": 0,
        "analysis_statistics": {},
        "ai_response_exported": False
    }


# Function to execute and format social analysis
def generate_social_reports(query):

    reports = {
        platform.lower(): create_report()
        for platform in PLATFORMS
    }

    # Skip social generation when disabled
    if not enabled("ENABLE_SOCIAL_ANALYSIS"):
        return reports

    from social_analyzer import (
        load_social_evidence,
        analyze_platform,
        display_analysis
    )

    # Load evidence once for the current query
    records = load_social_evidence(query)

    # Avoid unnecessary processing and API calls
    if not records:

        print("\nNo authorized social evidence available.")

        for report in reports.values():

            report["generation_status"] = (
                "insufficient_evidence"
            )

        return reports

    # Process each platform independently
    for platform in PLATFORMS:

        report = reports[platform.lower()]

        try:

            # Reuse our existing analysis pipeline
            result = analyze_platform(
                query,
                platform,
                records
            )

            # Display the generated response in the terminal
            display_analysis(result)

            # Preserve generation information
            report["generation_status"] = result["status"]

            report["analysis_model"] = result["model"]

            report["analysis_source_count"] = (
                result["source_count"]
            )

            report["analysis_citation_count"] = (
                result["citation_count"]
            )

            report["analysis_generation_attempts"] = (
                result.get("generation_attempts", 0)
            )

            report["analysis_statistics"] = (
                result["evidence_statistics"]
            )

            # Check whether persistent export is permitted
            export_allowed = can_export_summary(
                platform,
                records,
                result
            )

            report["ai_response_exported"] = export_allowed

            if export_allowed:

                report["ai_response"].append(
                    result["response"]
                )

                for source_id, source in result[
                    "citations"
                ].items():

                    report["analysis_citations"].append({
                        "source_id": source_id,
                        **source
                    })

                report["exported_analysis_citations"] = len(
                    report["analysis_citations"]
                )

        except Exception as error:

            # Keep one platform failure from breaking the engine
            reports[platform.lower()] = create_report(
                "analysis_failed"
            )

            reports[platform.lower()]["error_type"] = (
                type(error).__name__
            )

            print(
                platform,
                "analysis failed:",
                type(error).__name__
            )

    return reports