## Running SIE

### Original Search and AI Analysis
python -m semantic_intelligence_engine.file_output

### Research Discovery
python -m semantic_intelligence_engine.research_discovery

### Run Tests
python -m unittest discover -s tests -p "step*_test.py" -v





# Semantic Intelligence Engine (SIE)

A Python-based intelligence and research discovery system that uses Natural Language Processing (NLP), Large Language Models (LLMs), semantic analysis and information retrieval to help users explore topics and discover relevant research resources.

## Features

### Research Discovery
- Analyses natural-language research statements.
- Identifies primary research domains and related disciplines.
- Extracts primary, secondary and related keywords.
- Recommends relevant academic databases, journals, patent repositories and research portals.
- Generates search queries tailored to individual research platforms.
- Uses a curated source catalogue to provide verified platform URLs.

### Information Retrieval and AI Analysis
- Processes user queries using spaCy.
- Classifies search intent and expands queries.
- Retrieves web information through Tavily.
- Retrieves YouTube video metadata and links through YouTube Data API.
- Generates evidence-based AI responses using Groq or Gemini.
- Validates citations and source references.
- Supports MongoDB-based search history and structured JSON output.

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| NLP | spaCy |
| Semantic ranking | Sentence Transformers |
| Embedding model | all-MiniLM-L6-v2 |
| AI inference | Groq / Gemini |
| AI architecture | Retrieval-Augmented Generation (RAG) |
| Web retrieval | Tavily API |
| Video retrieval | YouTube Data API v3 |
| Database | MongoDB |
| Backend | FastAPI |
| API server | Uvicorn |
| Data format | JSON |

## Project Structure

```text
semantic-intelligence-engine/
│
├── src/
│   └── semantic_intelligence_engine/
│       ├── __init__.py
│       ├── api.py
│       ├── file_output.py
│       ├── search_service.py
│       ├── research_discovery.py
│       │
│       ├── statement_analyzer.py
│       ├── domain_classifier.py
│       ├── keyword_extractor.py
│       ├── source_recommender.py
│       ├── paths.py
│       │
│       ├── nlp_processor.py
│       ├── intent_classifier.py
│       ├── query_expander.py
│       ├── relevance_ranker.py
│       ├── data_cleaner.py
│       │
│       ├── web_retriever.py
│       ├── social_retriever.py
│       │
│       ├── llm_engine.py
│       ├── prompt_builder.py
│       ├── rag_engine.py
│       ├── citation_validator.py
│       ├── evidence_policy.py
│       └── database.py
│
├── data/
│   └── source_catalog.json
│
├── tests/
│
├── docs/
│   └── SOURCE_CATALOG_GUIDE.md
│
├── outputs/
│
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Installation

### Prerequisites

Install the following before running the project:

- Python 3.13 (used during development).
- Git.
- MongoDB Community Server (required for local persistent search history).
- A Groq or Gemini API key for live AI analysis.
- Tavily API key for web retrieval.
- YouTube Data API key for video retrieval.

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd semantic-intelligence-engine
```

### 2. Create a virtual environment

Windows PowerShell:

```powershell
py -3.13 -m venv venv

.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip

python -m pip install -r requirements.txt

python -m pip install -e .
```

Install the spaCy English language model if it is not already installed:

```powershell
python -m spacy download en_core_web_sm
```

### 4. Configure environment variables

Create a local environment file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and enter your own API credentials.

Example configuration:

```env
LLM_PROVIDER=groq

GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b

GEMINI_API_KEY=your_gemini_api_key

TAVILY_API_KEY=your_tavily_api_key
YOUTUBE_API_KEY=your_youtube_api_key

MONGODB_URI=mongodb://localhost:27017/
MONGODB_DATABASE=semantic_intelligence_db
```

Use the variable names and optional settings provided in `.env.example`. Only credentials for the features you intend to use are necessary.

**Never upload your actual `.env` file or API credentials to GitHub.**

### 5. Start MongoDB

Start the MongoDB Community Server service on your computer.

The default local connection is:

```text
mongodb://localhost:27017/
```

MongoDB is used for persistent search history and eligible saved AI responses. The research-discovery workflow can also run without MongoDB.

## Running the Application

SIE currently provides two main workflows.

### A. Research Discovery

This workflow analyses a research statement and recommends suitable platforms.

Start live AI mode:

```powershell
python -m semantic_intelligence_engine.research_discovery
```

Example input:

```text
Latest advancements in unmanned technology
```

The output contains:

1. Statement analysis.
2. Primary and secondary research domains.
3. Research subdomains.
4. Primary keywords.
5. Secondary keywords.
6. Related keywords.
7. Ranked research source recommendations.
8. Suggested search queries for each source.

Example recommended platforms:

- IEEE Xplore
- NASA Technical Reports Server
- ACM Digital Library
- Google Scholar
- Google Patents
- WIPO PATENTSCOPE

To run without calling an external LLM:

```powershell
python -m semantic_intelligence_engine.research_discovery --offline
```

To save the result as JSON:

```powershell
python -m semantic_intelligence_engine.research_discovery --output outputs/research_discovery_output.json
```

**Note:** The research-discovery workflow currently recommends sources from the local catalogue. It does not automatically search those platforms or download research papers.

### B. Existing Search and AI Analysis

Launch the continuous terminal application:

```powershell
python -m semantic_intelligence_engine.file_output
```

Enter a topic, phrase or question when prompted.

The existing retrieval workflow can:
- Process the query using NLP.
- Identify its search intent.
- Expand the original query.
- Retrieve web information using Tavily.
- Retrieve related YouTube video metadata.
- Rank and filter available evidence.
- Generate an AI response using the configured LLM.
- Validate citations and source references.
- Export structured search results.

Type `exit` to terminate the application.

## Retrieving Previous and Recent Data

SIE supports local JSON output and MongoDB-based search history.

### 1. JSON output

The terminal application stores structured search output in the project's output location.

Check the `outputs/` directory for the generated JSON records.

These records can be opened using:
- Visual Studio Code.
- Any JSON editor.
- Python or other applications that support JSON.

The output can contain the original query, search status, AI response where eligible for export, citations, retrieval statistics and identifiers.

Research-discovery output can also be saved explicitly:

```powershell
python -m semantic_intelligence_engine.research_discovery --output outputs/research_discovery_output.json
```

### 2. Retrieve previous searches through MongoDB

Start the FastAPI server:

```powershell
python -m uvicorn semantic_intelligence_engine.api:app --host 127.0.0.1 --port 8000
```

Open the interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

Available history endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/history` | Retrieve recent search history |
| GET | `/history/{query_id}` | Retrieve a specific previous search |
| GET | `/health` | Check API health |
| POST | `/search` | Submit a new search |

Example:

```text
GET http://127.0.0.1:8000/history?limit=10
```

This retrieves the ten most recent saved query records.

To retrieve a particular query:

```text
GET http://127.0.0.1:8000/history/QUERY_ID
```

Replace `QUERY_ID` with the identifier returned by the history endpoint.

Only data that was successfully saved and permitted by the application's storage configuration can be retrieved this way.

### 3. Retrieving YouTube video links

The existing YouTube integration uses YouTube Data API v3 to retrieve public video metadata.

Depending on the returned records, this can include:
- Video title.
- Channel information.
- Video URL.
- Publication details.
- Other available video metadata.

The current normal workflow treats retrieved video details as temporary CLI data. They are not guaranteed to be preserved as permanent YouTube history in MongoDB after the next saved search or application exit.

Save or export the links you need before they are cleared.

### 4. YouTube AI summaries

Individual AI-generated summaries based on video transcripts are not currently part of the verified implementation.

The existing RAG response is generated from selected web evidence; it should not be interpreted as a summary of every retrieved YouTube video.

Persistent YouTube link history, transcript extraction and individual video summarisation are potential future improvements.

## Testing

The project includes automated tests for individual modules and research-discovery functionality.

Run the Step 3–5 test suites:

```powershell
python -m unittest discover -s tests -p "step*_test.py" -v
```

The 45 Step 3–5 tests have passed in the development environment.

Compile the application and test files:

```powershell
python -m compileall -q src tests
```

Additional tests may require a running MongoDB instance, API credentials or external network access.

## Current Limitations

- Research sources are recommended using catalogue metadata; direct searches across every recommended database are not yet integrated




