# Advanced Text Segment Analysis

A full-stack AI/NLP web application for segment-level text analysis: sentiment,
keyword extraction, topic modeling, and semantic similarity — with a
professional dashboard, role-based accounts, and downloadable PDF/DOCX reports.

Built with **FastAPI + SQLAlchemy + scikit-learn + NLTK**, with optional
**Transformers / Sentence-Transformers** for higher-quality sentiment and
embeddings (auto-detected; the app degrades gracefully and tells you which
method actually ran if those aren't available).

---

## 1. What this is (and isn't)

This is a complete, runnable local web application — **not** a hosted demo.
There's no server running anywhere for you to click into; you start it on
your own machine with the steps below. Everything (auth, database, NLP
pipeline, reports) is real and runs on your machine; nothing is mocked or
hard-coded.

To keep the initial build focused and honest, a few things from an
enterprise-scale version of this spec are intentionally simplified:

- **Background jobs** use FastAPI's built-in `BackgroundTasks` (in-process
  thread pool) rather than Celery/Redis. Fine for local/single-user use;
  swap in Celery for multi-worker production deployments.
- **Progress tracking** is a simple in-memory dict — would move to Redis
  in a multi-process deployment.
- **Sentiment & embeddings** try a real transformer model first
  (`distilbert-base-uncased-finetuned-sst-2-english` /
  `all-MiniLM-L6-v2` by default) and **automatically fall back** to
  NLTK VADER / TF-IDF cosine similarity if the model can't be downloaded
  (e.g., no internet on first run). The method actually used for each
  dataset is always recorded and shown in the Overview tab — never
  silently swapped without telling you.
- **Async status alerts / email notifications** from the original spec
  aren't included; in-app status (Datasets/History pages) covers the
  same need for a local tool.

Everything else — auth, roles, the full NLP pipeline, segment-level
results, search/filter/sort/paginate, CSV export, charts, word cloud,
PDF/DOCX report generation, and the admin panel — is implemented and
working end-to-end.

---

## 2. Setup

Requires **Python 3.11+**.

```bash
cd advanced-text-analysis
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# open .env and set SECRET_KEY to a random value:
python -c "import secrets; print(secrets.token_hex(32))"
```

First run will attempt to download NLTK data (stopwords, wordnet, punkt,
vader_lexicon) and, if you leave the defaults in `.env`, a sentiment/embedding
model from Hugging Face. If you're offline, this is fine — everything falls
back automatically (see above). To skip transformer downloads entirely, you
can leave `transformers`/`sentence-transformers`/`torch` out of your install;
the app will just use the VADER/TF-IDF fallback path for every analysis.

## 3. Run

```bash
python run.py
```

Then open **http://127.0.0.1:8000**

A demo admin and analyst account are created automatically on first run:

| Role    | Email               | Password       |
|---------|---------------------|----------------|
| Admin   | admin@demo.local    | ChangeMe123!   |
| Analyst | analyst@demo.local  | ChangeMe123!   |

**Change or remove these before deploying anywhere other people can reach.**

## 4. Try it

1. Log in, go to **New Analysis**.
2. Click **Try Sample Text** (or paste your own text, upload a `.txt`/`.csv`/`.json`
   file from `sample_data/`, or fetch a URL).
3. Click **Analyze Text** — you'll see a live progress screen.
4. Explore the results across all tabs: Overview, Segments (searchable/
   filterable/sortable table with CSV export), Sentiment, Keywords, Topics,
   Features, Similarity, Visualizations, and Reports.
5. From the **Reports** tab, generate a PDF or DOCX report built from the
   stored analysis.

## 5. Tests

```bash
pytest tests/ -v
```

`test_pipeline.py` exercises the core NLP logic directly (no server, no
model downloads needed). `test_auth.py` spins up the FastAPI app against
an isolated SQLite file and tests registration/login.

## 6. Project structure

```
app/
  main.py              FastAPI app, routing, startup/demo seeding
  config.py            Environment-based settings
  database.py          SQLAlchemy engine/session
  models.py            User, Dataset, Segment, Sentiment, Keyword, Topic, Report
  schemas.py           Pydantic request schemas (AnalysisConfig, etc.)
  security.py          Password hashing, JWT session tokens
  deps.py              Auth dependencies (require_user, require_admin)
  services/
    ingestion.py       TXT/CSV/JSON file + URL -> plain text
    preprocessing.py   Cleaning, stopwords, lemmatization
    segmentation.py    Sentence / paragraph / custom-size splitting
    tokenization.py    Word tokenization
    features.py        TF-IDF (scikit-learn)
    embeddings.py       Sentence-Transformers, TF-IDF cosine fallback
    sentiment.py        Transformer pipeline, VADER fallback
    keywords.py         TF-IDF-based keyword extraction
    topics.py           NMF/LDA topic modeling, dynamic topic labels
    pipeline.py         Orchestrates the full pipeline end-to-end
    visualization.py    Chart-ready JSON aggregation from stored results
    reports.py           PDF (reportlab) / DOCX (python-docx) generation
  routes/               auth, pages, analyze, api, datasets, reports, admin
  templates/            Jinja2 templates (dashboard, results, admin, etc.)
  static/               CSS + vanilla JS (Chart.js from CDN)
tests/                  pytest suite
sample_data/            Sample text for trying the app immediately
```

## 7. Security notes for going beyond local/demo use

- Sessions are stateless JWTs in an HTTP-only cookie; there's no server-side
  revocation list, so a leaked token stays valid until expiry. Add a
  revocation store (e.g., Redis) if you need instant logout-everywhere.
- Rate limiting, CSRF protection, and HTTPS termination are expected to be
  handled by your deployment environment (reverse proxy) — they aren't
  implemented in-app.
- The demo accounts' passwords are intentionally weak placeholders — change
  them immediately in any shared environment.
