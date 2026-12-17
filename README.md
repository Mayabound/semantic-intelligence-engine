# Semantic Intelligence Engine (SIE)

An intent-aware information retrieval and analysis engine that
understands natural language queries, retrieves information
from multiple sources, evaluates evidence relevance and
generates AI-powered responses with source citations.

## Overview

The Semantic Intelligence Engine combines Natural Language
Processing (NLP), semantic search, Retrieval-Augmented
Generation (RAG), and database management to transform
unstructured user queries into structured intelligence.

The system accepts single words, phrases, topics and questions.
It identifies the user's search intent, generates related
search queries, retrieves information and selects suitable
evidence for AI-generated analysis.

The final output contains generated responses, source URLs,
publication dates, relevance scores and retrieval statistics.

## Objectives

- Understand the semantic meaning of user queries.
- Identify the intention behind a search.
- Generate contextually relevant search queries.
- Retrieve information from multiple online sources.
- Filter irrelevant, duplicate and outdated web evidence.
- Generate evidence-grounded AI responses.
- Associate generated responses with real source references.
- Store structured results for subsequent analysis.
- Provide a reusable backend for future applications.

## Key Features

### Natural Language Processing

- Tokenization and linguistic processing.
- Keyword and common noun extraction.
- Named Entity Recognition (NER).
- Semantic interpretation of natural language input.

### Intelligent Search Intent Classification

The engine classifies queries into five categories:

- Recent news
- Current factual information
- General knowledge
- Historical information
- Public discussion

Classification combines predefined linguistic rules with
a locally hosted Large Language Model.

### Intelligent Query Expansion

The system generates up to five contextually related search
queries, including the original user query.

Query expansion adapts to the detected search intention.

### Multi-Source Information Retrieval

The system integrates multiple information providers:

- Currents News API for news retrieval.
- YouTube Data API for public video metadata.
- Tavily Search API for web evidence retrieval.
- Federal Register API for eligible US regulatory publications.

News and YouTube results are currently retrieved separately
from the web-based RAG analysis pipeline.

### Semantic Relevance Ranking

The engine uses Sentence Transformers and cosine similarity
to calculate semantic relevance between the original query
and retrieved information.

Embedding Model:

- all-MiniLM-L6-v2

The evidence-selection process considers:

- Semantic similarity.
- Title keyword relevance.
- Publication freshness.
- Publisher domain classification.
- Source diversity.

### Freshness-Aware Evidence Selection

Publication date filtering is applied according to the
detected search intention.

| Search Intent | Default Maximum Source Age |
|---------------|----------------------------|
| Recent News | 7 days |
| Current Facts | 30 days |
| General Knowledge | Unrestricted |
| Historical | Unrestricted |
| Public Discussion | 7 days |

Time-sensitive searches reject evidence with missing dates
or dates outside the configured freshness window.

Publication dates are provider-reported and are not
independently verified.

### Retrieval-Augmented Generation (RAG)

The system constructs evidence-grounded prompts using
selected web information.

The locally hosted language model generates a contextual
response using the supplied evidence.

Language Model:

- Qwen3 4B Instruct

Inference Platform:

- Ollama

The number of selected evidence sources depends on search
intent, relevance, freshness and available context space,
with a maximum of ten sources in the web RAG pipeline.

### Citation Validation

Generated responses reference evidence identifiers such
as [S1] and [S2].

The system validates citation identifiers and associates
them with the original retrieved source URLs.

Responses failing citation validation may be regenerated
once before being withheld.

Citation validation verifies reference structure and
source mapping, rather than independently fact-checking
every generated statement.

### Structured JSON Output

Search results are exported to search_output.json.

The output includes:

- Original user input.
- Search intent.
- Extracted keywords and entities.
- Expanded search queries.
- AI-generated response.
- Source citations.
- Semantic relevance scores.
- Provider relevance scores.
- Publication ages.
- Evidence selection statistics.
- Generation status.
- Database identifiers.

AI responses and citations are persisted only when the
application's storage eligibility checks permit export.

### Database Integration

MongoDB is used to maintain search history and eligible
AI-generated responses.

Database collections:

- queries
- articles
- search_results
- responses

Persistent storage of raw retrieved news and YouTube
content is disabled in the normal search pipeline.

### REST API

The system provides a FastAPI backend that supports
programmatic search execution and history retrieval.

The backend is intended for local development and
future frontend integration.

## Technology Stack

| Component | Technology |
|-----------|------------|
| Programming Language | Python |
| NLP | spaCy |
| Semantic Embeddings | Sentence Transformers |
| Embedding Model | all-MiniLM-L6-v2 |
| Similarity Measurement | Cosine Similarity |
| Language Model | Qwen3 4B Instruct |
| Local AI Inference | Ollama |
| AI Architecture | Retrieval-Augmented Generation |
| News Retrieval | Currents News API |
| Video Metadata Retrieval | YouTube Data API |
| Web Retrieval | Tavily Search API |
| Official Publications | Federal Register API |
| Database | MongoDB |
| Database Driver | PyMongo |
| Backend Framework | FastAPI |
| API Server | Uvicorn |
| Output Format | JSON |
| Configuration | Python Dotenv |
| Development Environment | Visual Studio Code |

## System Architecture

```mermaid
flowchart TD

    A[User Query] --> B[NLP Processing]

    B --> C[Intent Classification]

    C --> D[Query Expansion]

    D --> E[Currents News API]
    D --> F[YouTube Data API]
    D --> G[Tavily Search API]

    E --> H[News Cleaning and Ranking]
    F --> I[Video Metadata Results]

    G --> J[Web Cleaning and Deduplication]

    J --> K[Semantic Relevance Ranking]

    K --> L[Freshness and Source Assessment]

    L --> M[Evidence Selection]

    M --> N[RAG Prompt Construction]

    O[Federal Register Conditional Fallback] --> N

    N --> P[Qwen3 Local LLM]

    P --> Q[Citation Validation]

    Q --> R[Structured Search Result]

    H --> R
    I --> R

    R --> S[JSON Output]
    R --> T[MongoDB]
    R --> U[FastAPI Response]
```

## Project Modules

| File | Responsibility |
|------|----------------|
| main.py | Single-query terminal interface |
| file_output.py | Continuous search and JSON export |
| api.py | REST API endpoints |
| search_service.py | Central search orchestration |
| nlp_processor.py | Natural language processing |
| intent_classifier.py | Search intent classification |
| query_expander.py | Intelligent query expansion |
| news_retriever.py | News retrieval |
| social_retriever.py | YouTube metadata retrieval |
| web_retriever.py | Web search and evidence processing |
| multi_source_retriever.py | Multi-provider retrieval |
| live_rag.py | Official publication retrieval |
| data_aggregator.py | News aggregation and deduplication |
| data_cleaner.py | Information cleaning |
| relevance_ranker.py | Semantic relevance ranking |
| evidence_policy.py | Freshness and evidence assessment |
| prompt_builder.py | Evidence context construction |
| llm_engine.py | Local LLM communication |
| rag_engine.py | Evidence-based response generation |
| citation_validator.py | Citation validation |
| database.py | MongoDB operations |

## Installation

### Prerequisites

- Python
- MongoDB Community Server
- Ollama
- Git
- API credentials for the configured information providers

Python 3.13 was used during project development.

### 1. Clone the Repository

Clone the project repository and open its root directory
in Visual Studio Code.

### 2. Create a Virtual Environment

Windows PowerShell:

```powershell
python -m venv venv

.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Install the spaCy Language Model

```powershell
python -m spacy download en_core_web_sm
```

### 5. Configure Ollama

Install Ollama and download the language model.

```powershell
ollama pull qwen3:4b-instruct
```

Ensure Ollama is running locally.

The semantic embedding model may be downloaded
automatically during the first execution.

### 6. Configure MongoDB

Install and start MongoDB Community Server.

Default local connection:

```text
mongodb://localhost:27017/
```

Database name:

```text
semantic_intelligence_db
```

### 7. Configure Environment Variables

Copy the example configuration.

```powershell
Copy-Item .env.example .env
```

Populate the required API credentials in the .env file.

Never commit actual API keys to a public repository.

## Running the Project

### Continuous Search and JSON Output

```powershell
python file_output.py
```

Enter a word, topic, phrase or question.

Type exit to terminate the application.

Results are saved to:

```text
search_output.json
```

### Single-Query Terminal Interface

```powershell
python main.py
```

This interface displays detailed retrieval results,
AI-generated analysis, citations and processing statistics.

### Run the REST API

```powershell
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | / | API information |
| GET | /health | Server health |
| POST | /search | Execute a search |
| GET | /history | Retrieve search history |
| GET | /history/{query_id} | Retrieve a specific search |

Example search request:

```json
{
    "query": "Latest developments in artificial intelligence"
}
```

## Example Queries

- Artificial intelligence
- Flowers
- Latest developments in renewable energy
- Who is the current Prime Minister of India?
- Explain quantum computing
- History of machine learning
- Public opinion about electric vehicles

## Evidence Evaluation

The engine evaluates web evidence using a heuristic
ranking formula:

Selection Score =
0.85 × Semantic Similarity
+ 0.10 × Title Relevance
+ Authority Bonus

The authority bonus is applied to government-domain
sources for current factual queries.

The ranking score indicates selection relevance.
It is not a probability of factual correctness.

## Testing

Individual project modules can be tested using the
existing test scripts.

```powershell
python citation_test.py

python rag_test.py

python database_test.py
```

Integrated execution:

```powershell
python file_output.py
```

Testing should cover different search intents, missing
evidence, invalid citations, database connectivity and
API retrieval failures.

## Current Limitations

- Language model responses depend on retrieved evidence
  and the capabilities of the local model.
- Search intent classification can produce errors.
- Publication dates depend on available provider metadata.
- Domain classification does not establish source credibility.
- Citation validation does not guarantee factual accuracy.
- API usage is subject to provider limits and availability.
- Direct social media analysis remains limited.
- Not every search will retrieve ten eligible evidence sources.
- Ranking thresholds require further empirical evaluation.
- The REST API is intended for local development and
  does not currently implement production authentication.

## Data Handling and Responsible Usage

The project respects configurable storage restrictions.

Raw news and YouTube content are not persistently stored
during normal search execution.

Web-derived summaries and citation metadata should only
be stored where permitted by the applicable provider
terms and original content owners' rights.

External content is treated as untrusted evidence
rather than executable instructions.

## Future Enhancements

- Broader permitted social media integration.
- Advanced source credibility assessment.
- Claim-level factual verification.
- Improved multilingual query processing.
- Performance benchmarking.
- Interactive frontend interface.
- Production deployment and API authentication.

## Conclusion

The Semantic Intelligence Engine demonstrates the integration
of natural language understanding, information retrieval,
semantic ranking, local language models, evidence-grounded
generation and structured database storage within a modular
intelligence-processing architecture.