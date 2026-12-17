import os
import sys
import json

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

# Define the output file location
OUTPUT_FILE = Path(__file__).resolve().parent / "search_output.json"


# Function to load previously stored outputs
def load_outputs():

    if not OUTPUT_FILE.exists():
        return []

    with OUTPUT_FILE.open("r", encoding="utf-8") as file:
        outputs = json.load(file)

    if not isinstance(outputs, list):
        raise ValueError("Invalid output file structure.")

    if not all(isinstance(item, dict) for item in outputs):
        raise ValueError("Invalid output records.")

    return outputs


# Function to save structured JSON output
def save_outputs(outputs):

    temporary_file = OUTPUT_FILE.with_suffix(".json.tmp")

    with temporary_file.open("w", encoding="utf-8") as file:

        json.dump(
            outputs,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )

    temporary_file.replace(OUTPUT_FILE)


# Function to clear temporarily cached YouTube metadata
def clear_youtube_metadata(outputs):

    changed = False

    for record in outputs:

        youtube = record.get("youtube_analysis")

        if not isinstance(youtube, dict):
            continue

        if (
            youtube.get("videos")
            or youtube.get("metadata_status") == "temporary"
        ):

            youtube["videos"] = []
            youtube["links_exported"] = False
            youtube["metadata_status"] = "cleared"
            youtube["metadata_cached_at"] = None

            changed = True

    return changed


# Function to remove cached YouTube metadata from disk
def clear_youtube_cache():

    outputs = load_outputs()

    if clear_youtube_metadata(outputs):

        save_outputs(outputs)

        print("Temporary YouTube metadata cleared.")

    # Remove any temporary file remaining from an interrupted write
    temporary_file = OUTPUT_FILE.with_suffix(".json.tmp")

    if temporary_file.exists():
        temporary_file.unlink()

    return outputs


# Function to format individual YouTube results
def format_youtube_output(videos):

    storage_enabled = (
        os.getenv(
            "STORE_YOUTUBE_METADATA",
            "false"
        ).strip().lower() == "true"
    )

    video_details = []

    # Temporarily export video reference information
    if storage_enabled:

        for video in videos:

            video_details.append({
                "title": video.get("title"),
                "channel": video.get("author"),
                "published_date": video.get(
                    "published_date"
                ),
                "url": video.get("url")
            })

    if video_details:

        metadata_status = "temporary"

    elif not storage_enabled:

        metadata_status = "disabled"

    else:

        metadata_status = "no_results"

    return {
        "platform": "YouTube",

        "retrieval_status": (
            "success"
            if videos
            else "no_results_or_unavailable"
        ),

        "videos_retrieved": len(videos),

        "links_exported": bool(video_details),

        "metadata_status": metadata_status,

        "metadata_cached_at": (
            datetime.now(timezone.utc).isoformat()
            if video_details
            else None
        ),

        "videos": video_details,

        "ai_response": [],

        "generation_status": "not_enabled"
    }


# Function to format structured search output
def format_output(result, iteration):

    from public_social_retriever import format_social_output

    ai_result = result["ai"]

    statistics = result["statistics"]

    intent_result = result["search_intent"]

    ai_response = []

    citations = []

    cited_sources = ai_result["citations"]

    # Check web AI response storage eligibility
    export_allowed = (
        ai_result.get("storage_allowed") is True
        and ai_result["status"] == "success"
        and bool(cited_sources)
    )

    if export_allowed:

        ai_response.append(ai_result["response"])

        # Export citations and calculated evidence metadata
        for source_id, source in cited_sources.items():

            citations.append({
                "source_id": source_id,
                "title": source["title"],
                "publisher": source["source"],
                "published_date": source["published_date"],
                "url": source["url"],
                "semantic_score": source.get(
                    "semantic_score"
                ),
                "provider_score": source.get(
                    "provider_score"
                ),
                "title_relevance": source.get(
                    "title_relevance"
                ),
                "selection_score": source.get(
                    "selection_score"
                ),
                "age_days": source.get(
                    "age_days"
                ),
                "date_status": source.get(
                    "date_status"
                ),
                "source_class": source.get(
                    "source_class"
                ),
                "selection_reason": source.get(
                    "selection_reason"
                )
            })

    # Format separate social media sections
    youtube_output = format_youtube_output(
        result["youtube"]
    )

    bluesky_output = format_social_output(
        result["bluesky"]
    )

    mastodon_output = format_social_output(
        result["mastodon"]
    )

    # Confirm whether social media links were exported
    bluesky_output["links_exported"] = bool(
        bluesky_output["post_links"]
    )

    mastodon_output["links_exported"] = bool(
        mastodon_output["post_links"]
    )

    # Construct iteration-wise output
    output = {
        "iteration": iteration,

        "input": result["query"],

        "search_intent": {
            "intent": intent_result["intent"],
            "search_topic": intent_result["search_topic"],
            "classification_method": (
                intent_result["classification_method"]
            ),
            "freshness_required": (
                intent_result["freshness_required"]
            )
        },

        "keywords": result["nlp"]["keywords"],

        "nouns": result["nlp"]["nouns"],

        "entities": result["nlp"]["entities"],

        "expanded_queries": result["expanded_queries"],

        # Web AI analysis
        "ai_response": ai_response,

        "citations": citations,

        # Independent social media sections
        "youtube_analysis": youtube_output,

        "bluesky_analysis": bluesky_output,

        "mastodon_analysis": mastodon_output,

        # Retrieval statistics
        "statistics": {
            "news_retrieved": statistics[
                "total_news_retrieved"
            ],

            "duplicates_removed": statistics[
                "duplicates_removed"
            ],

            "relevant_news": statistics[
                "relevant_articles"
            ],

            "youtube_videos": statistics[
                "youtube_videos"
            ],

            "bluesky_posts": statistics[
                "bluesky_posts"
            ],

            "mastodon_posts": statistics[
                "mastodon_posts"
            ],

            "total_social_results": statistics[
                "total_social_results"
            ],

            "evidence_sources": ai_result[
                "source_count"
            ],

            "validated_citations": ai_result[
                "citation_count"
            ],

            "exported_citations": len(citations)
        },

        "evidence_policy": ai_result.get(
            "evidence_policy",
            {}
        ),

        "evidence_statistics": ai_result.get(
            "evidence_statistics",
            {}
        ),

        "generation_attempts": ai_result.get(
            "generation_attempts",
            0
        ),

        "generation_status": ai_result["status"],

        "ai_response_exported": export_allowed,

        "model": ai_result["model"],

        "evidence_provider": ai_result[
            "evidence_provider"
        ],

        "query_id": result["query_id"],

        "response_id": result["response_id"],

        "database_status": result["database"]["status"],

        "created_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    return output


# Function to display web AI analysis
def display_web_analysis(result):

    ai_result = result["ai"]

    print("\n" + "=" * 60)
    print("WEB AI GENERATED COMMENT")
    print("=" * 60)

    print(ai_result["response"])

    print(
        "\nEvidence provider:",
        ai_result["evidence_provider"]
    )

    print("Model:", ai_result["model"])

    print("\n" + "=" * 60)
    print("WEB CITED SOURCES")
    print("=" * 60)

    cited_sources = ai_result["citations"]

    if not cited_sources:
        print("No validated citations available.")

    for source_id, source in cited_sources.items():

        print(f"\n[{source_id}] {source['title']}")

        print("Publisher:", source["source"])
        print("Published:", source["published_date"])
        print("URL:", source["url"])

        print(
            "Semantic relevance:",
            source.get("semantic_score")
        )

        print(
            "Provider relevance:",
            source.get("provider_score")
        )

        print(
            "Title relevance:",
            source.get("title_relevance")
        )

        print(
            "Selection score:",
            source.get("selection_score")
        )

        print(
            "Age in days:",
            source.get("age_days")
        )

        print(
            "Source class:",
            source.get("source_class")
        )

        print(
            "Selection reason:",
            source.get("selection_reason")
        )

        print("-" * 50)


# Function to display individual YouTube results
def display_youtube_results(videos):

    print("\n" + "=" * 60)
    print("YOUTUBE RESULTS")
    print("=" * 60)

    print("Videos retrieved:", len(videos))

    if not videos:
        print("No available video results.")

    for number, video in enumerate(videos, start=1):

        print(f"\nVideo {number}")

        print("Title:", video.get("title"))

        print("Channel:", video.get("author"))

        print(
            "Published:",
            video.get("published_date")
        )

        print("URL:", video.get("url"))

        print("-" * 50)


# Main function for continuous query processing
def main():

    # Clear metadata remaining from a previous session
    try:

        outputs = clear_youtube_cache()

    except (OSError, ValueError, TypeError) as error:

        print("Unable to load output file:", error)

        print("Existing output file has not been overwritten.")

        return

    # Import the search engine after cache cleanup
    from search_service import execute_search

    from public_social_retriever import (
        display_social_results
    )

    iteration = len(outputs) + 1

    session_count = 0

    print("\n" + "=" * 60)
    print("SEMANTIC INTELLIGENCE ENGINE")
    print("MULTI-SOURCE INTELLIGENCE SYSTEM")
    print("=" * 60)

    print("Previously saved iterations:", len(outputs))

    print("Type 'exit' to terminate the program.")

    try:

        while True:

            print("\nIteration:", iteration)

            query = input("Enter your query: ")

            query = query.strip()  ##inpuy cleaning

            if query.lower() == "exit":
                break

            if not query:

                print("Please enter a valid query.")

                continue  ##for inout validation

            if len(query) > 500:

                print("Query cannot exceed 500 characters.")

                continue

            print("\nProcessing query...")

            # Execute the complete search pipeline
            try:

                result = execute_search(query)

                output = format_output(
                    result,
                    iteration
                )

                # Display web analysis
                display_web_analysis(result)

                # Display all social media results
                display_youtube_results(
                    result["youtube"]
                )

                display_social_results(
                    result["bluesky"]
                )

                display_social_results(
                    result["mastodon"]
                )

            except Exception as error:

                print(
                    "Search execution failed:",
                    type(error).__name__
                )

                output = {
                    "iteration": iteration,
                    "input": query,
                    "generation_status": "search_failed",
                    "error_type": type(error).__name__,
                    "created_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                }

            # Remove old YouTube metadata before saving
            clear_youtube_metadata(outputs)

            # Append the current iteration
            updated_outputs = outputs + [output]

            try:

                save_outputs(updated_outputs)

            except (OSError, ValueError, TypeError) as error:

                print("Unable to save output:", error)

                print("Previous output records are preserved.")

                break

            outputs = updated_outputs

            # Display final iteration summary
            print("\n" + "=" * 60)
            print("ITERATION SUMMARY")
            print("=" * 60)

            print("Input:", query)

            intent = output.get("search_intent", {})

            stats = output.get("statistics", {})

            print(
                "Detected intent:",
                intent.get("intent", "Unavailable")
            )

            print(
                "Search mode:",
                intent.get("search_topic", "Unavailable")
            )

            print(
                "Web generation status:",
                output["generation_status"]
            )

            print(
                "AI response exported:",
                output.get("ai_response_exported", False)
            )

            print(
                "Citations exported:",
                len(output.get("citations", []))
            )

            print(
                "YouTube videos:",
                stats.get("youtube_videos", 0)
            )

            print(
                "Bluesky posts:",
                stats.get("bluesky_posts", 0)
            )

            print(
                "Mastodon posts:",
                stats.get("mastodon_posts", 0)
            )

            print(
                "Total social results:",
                stats.get("total_social_results", 0)
            )

            print(
                "Database status:",
                output.get(
                    "database_status",
                    "Unavailable"
                )
            )

            print("\nEvidence Selection Statistics:")

            for key, value in output.get(
                "evidence_statistics", {}
            ).items():

                print(key, ":", value)

            print("\nOutput saved successfully.")

            print("Output file:", OUTPUT_FILE)

            iteration += 1

            session_count += 1

    except (KeyboardInterrupt, EOFError):

        print("\nProgram interrupted.")

    finally:

        # Clear temporary YouTube metadata on program exit
        try:

            clear_youtube_cache()

        except (OSError, ValueError, TypeError):

            print("Unable to clear temporary YouTube metadata.")

            print("Run the cache cleanup command after stopping.")

    print("\n" + "=" * 60)
    print("EXECUTION SUMMARY")
    print("=" * 60)

    print(
        "Iterations completed this session:",
        session_count
    )

    print("Total stored iterations:", len(outputs))

    print("Output file:", OUTPUT_FILE)

    print("\nProgram terminated.")


if __name__ == "__main__":

    # Allow cache cleanup without running the search engine
    if "--clear-youtube-cache" in sys.argv:

        try:

            clear_youtube_cache()

            print("Cache cleanup completed.")

        except (OSError, ValueError, TypeError) as error:

            print("Cache cleanup failed:", error)

    else:

        main()