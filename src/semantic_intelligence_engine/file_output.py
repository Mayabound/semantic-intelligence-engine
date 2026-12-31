"""Run searches from the terminal and append compact records to search_output.json."""

import json
import os
import sys
from pathlib import Path
from shutil import get_terminal_size
from textwrap import fill

from dotenv import load_dotenv

from .paths import ENV_FILE, OUTPUT_DIR

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = OUTPUT_DIR / "search_output.json"
load_dotenv(ENV_FILE)


def update_history(new_record=None):
    """Keep existing searches, clearing temporary video details before each save."""
    records = []
    if OUTPUT_FILE.exists():
        records = json.loads(OUTPUT_FILE.read_text(encoding="utf-8-sig"))
        if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
            raise ValueError("Expected a JSON list of search records.")

    changed = False
    for record in records:
        if record.get("youtube"):
            record["youtube"] = []
            changed = True

        # Previous versions kept temporary videos in a nested section.
        old = record.get("youtube_analysis")
        if isinstance(old, dict) and (old.get("videos") or old.get("metadata_status") == "temporary"):
            old.update(videos=[], links_exported=False, metadata_status="cleared",
                       metadata_cached_at=None)
            changed = True

    if new_record is not None:
        records.append(new_record)
        changed = True

    # Replace the original only after the complete JSON has been written.
    temp = OUTPUT_FILE.with_suffix(".json.tmp")
    try:
        if changed:
            with temp.open("w", encoding="utf-8") as file:
                json.dump(records, file, indent=2, ensure_ascii=False, allow_nan=False)
                file.write("\n")
            temp.replace(OUTPUT_FILE)
    finally:
        temp.unlink(missing_ok=True)


def has_answer(ai):
    return ai["status"] == "success" and bool(ai["response"]) and bool(ai["citations"])


def format_output(result):
    """Export only permitted answers, cited sources and temporary video details."""
    ai = result["ai"]
    export = has_answer(ai) and ai.get("storage_allowed") is True
    sources = []
    if export:
        for label, source in ai["citations"].items():
            sources.append({
                "id": label,
                "title": source["title"],
                "publisher": source.get("source"),
                "published": source.get("published_date"),
                "url": source["url"],
            })

    videos = []
    if os.getenv("STORE_YOUTUBE_METADATA", "false").strip().lower() == "true":
        for video in result["youtube"]:
            videos.append({
                "title": video.get("title"),
                "channel": video.get("author") or video.get("channel"),
                "published": video.get("published_date"),
                "url": video.get("url"),
            })

    return {
        "query": result["query"],
        "searched_at": result["searched_at"],
        "ai_response": [ai["response"]] if export else [],
        "sources": sources,
        "youtube": videos,
    }


def display_result(result):
    """Show the cited answer and related videos without internal scores or logs."""
    ai = result["ai"]
    width = max(30, min(92, get_terminal_size().columns - 2))
    if has_answer(ai):
        print("\nAnswer")
        for line in ai["response"].splitlines():
            print(fill(line, width=width))
        print("\nSources")
        for label, source in ai["citations"].items():
            print(fill(f"[{label}] {source['title']}", width=width, subsequent_indent="    "))
            print("   ", source["url"])
        if ai.get("storage_allowed") is not True:
            print("The answer and sources are shown in the terminal only.")
    else:
        message = {
            "insufficient_evidence": "No eligible web sources were found.",
            "citation_invalid": "The answer failed citation validation.",
        }
        print(message.get(ai["status"], "No verified citations available."))

    print("\nYouTube")
    if not result["youtube"]:
        print("No videos available.")
    for number, video in enumerate(result["youtube"], 1):
        channel = video.get("author") or video.get("channel") or "YouTube"
        title = video.get("title") or "Untitled video"
        print(fill(f"{number}. {title} ({channel})", width=width, subsequent_indent="   "))
        print("  ", video.get("url") or "Link unavailable")


def main():
    # Clear any video details left by an interrupted session.
    update_history()
    if "--clear-youtube-cache" in sys.argv:
        print("YouTube cache cleared.")
        return

    from .search_service import execute_search

    print("Semantic Intelligence Engine | Type exit to quit.")
    try:
        while True:
            query = input("\nEnter your query: ").strip()
            if query.lower() == "exit":
                break
            if not query or len(query) > 500:
                print("Enter a query of 1 to 500 characters.")
                continue

            try:
                result = execute_search(query)
                record = format_output(result)
            except Exception as error:
                print(f"Search failed ({type(error).__name__}). No record added.")
                continue

            display_result(result)
            update_history(record)
            print(f"\nSaved to {OUTPUT_FILE.name}.")
            if record["youtube"]:
                print("Video details clear on the next saved search or exit.")
            elif result["youtube"]:
                print("Video details are shown in the terminal only.")
    finally:
        update_history()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print()
    except (OSError, ValueError, TypeError) as error:
        sys.exit(f"Check {OUTPUT_FILE.name}. History update failed: {error}")
