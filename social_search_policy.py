import re


# Function to extract the main topic from a query
def extract_topic(query):

    topic = query.strip()

    # Remove common question and search prefixes
    prefixes = (
        r"^(?:what is|what are|who is|who are|"
        r"tell me about|explain|define|"
        r"public opinion about|public reactions to|"
        r"latest news about|latest developments in|"
        r"recent developments in|recent news about)\s+"
    )

    topic = re.sub(
        prefixes,
        "",
        topic,
        flags=re.IGNORECASE
    )

    # Remove leading time-related search words
    topic = re.sub(
        r"^(?:the\s+)?(?:current|latest|recent)\s+",
        "",
        topic,
        flags=re.IGNORECASE
    )

    # Remove trailing search modifiers
    topic = re.sub(
        r"\s+(?:news|updates|today|this week|this month)$",
        "",
        topic,
        flags=re.IGNORECASE
    )

    return topic.strip(" \t\r\n?.!")


# Function to prepare a Bluesky search query
def build_bluesky_query(query):

    query = query.strip()

    # Preserve explicitly entered search syntax
    if "#" in query or '"' in query:
        return query

    topic = extract_topic(query)

    if not topic:
        return query

    words = topic.split()

    # Prefer phrase matching for short multi-word topics
    if 2 <= len(words) <= 5:

        return f'"{topic}"'

    # Preserve longer natural language searches
    return topic


# Function to prepare focused Mastodon hashtags
def extract_hashtags(query):

    # Prioritize hashtags explicitly provided by the user
    explicit_tags = re.findall(
        r"#(\w+)",
        query
    )

    if explicit_tags:

        return list(
            dict.fromkeys(
                tag.casefold()
                for tag in explicit_tags
            )
        )[:2]

    # Extract the main topic
    topic = extract_topic(query)

    words = re.findall(
        r"\w+",
        topic.casefold()
    )

    if not words:
        return []

    # Avoid generating excessively broad or lengthy hashtags
    if len(words) > 4:
        return []

    # Combine the complete topic into one hashtag
    hashtag = "".join(words)

    if not hashtag or len(hashtag) > 50:
        return []

    # Reject purely numerical hashtags
    if hashtag.isdigit():
        return []

    return [hashtag]