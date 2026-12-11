# CoursePal: Smart Syllabus & Deadline Retrieval Engine

**CS 410 Final Project** · Joshua Romauld (jroma27) · Sathvik Ganti (sganti6, coordinator)

CoursePal indexes course syllabus PDFs and answers natural-language questions ("What is the late penalty?", "When are TA office hours?") with **passage-level** results instead of whole documents. It also pulls deadlines, exams, drop dates and office hours out of the syllabi and builds a combined calendar you can export to Google, Apple or Outlook calendars as an `.ics` file.

Full documentation, covering installation, usage, implementation details and evaluation, is in **[DOCUMENTATION.md](DOCUMENTATION.md)**.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py                                    # opens http://localhost:8501
```

The app loads three sample syllabi by default. Upload your own PDFs in the sidebar and set the semester's first day of classes, which is used to resolve dates like "Friday of Week 5".

Command line:

```bash
python -m coursepal.cli search "can I get an extension in HIST 345"
python -m coursepal.cli calendar --start 2026-08-24 --end 2026-12-18 --ics fall2026.ics
python -m coursepal.cli passages            # see how the PDFs were chunked
python eval/evaluate.py --by-type           # run the evaluation
```

The first run downloads the `all-MiniLM-L6-v2` sentence-transformer (about 90 MB). Without internet, CoursePal falls back to an offline LSA model automatically, or you can force that with `--lsa` or the sidebar checkbox.

## Architecture

```
PDFs ──► parse.py ──► passages ──► retrieval.py ──► ranked passages ──► app.py / cli.py
                         │              ├─ keyword baseline (Ctrl+F-style)
                         │              ├─ BM25 (+ query expansion)
                         │              ├─ semantic (MiniLM or LSA fallback)
                         │              └─ hybrid = Reciprocal Rank Fusion(BM25, semantic)
                         └──► dates.py ──► events ──► calendar view + .ics export
```

### 1. Parsing and chunking (`coursepal/parse.py`)
- **Tables:** detected with `pdfplumber`. Every table row becomes its own passage, written as `Header: value | Header: value`, so "Midterm Exam | 20%" stays together and keeps its column names.
- **Two-column layouts:** a page counts as two-column when almost no words cross the vertical midline and both halves contain text. The left column is then read fully before the right. Naive extraction interleaves the two columns line by line (see `HIST345_syllabus.pdf`).
- **Section headers:** found from font size (≥1.15× the body text), bold fonts, numbered headings ("3. Grading") or short ALL-CAPS lines. Each passage keeps its header, and the header is indexed with the passage text, so a "Late Policy" header helps match a paragraph that never says "late".
- **Running headers/footers:** lines that repeat on at least half the pages, and the date/URL/page-number lines browsers print on saved web pages (e.g. Canvas), are removed.
- **Course name:** taken from a course code ("STAT 431") in the file name, the title, or the first page, skipping prerequisite lines.
- **Sentence-aware windows:** long sections are split into ~90-word passages that only break between sentences, with a sentence or two of overlap.

### 2. Retrieval (`coursepal/retrieval.py`)
| Method | Description |
|---|---|
| `keyword` | Baseline. Counts exact query words present in the passage, with no stemming, IDF or synonyms. Roughly what Ctrl+F gives you. |
| `bm25` | Okapi BM25 (k1 = 1.2, b = 0.75) over stemmed, stop-word-filtered tokens. |
| `semantic` | Cosine similarity of MiniLM sentence embeddings (LSA fallback: TF-IDF uni+bigrams → truncated SVD). |
| `hybrid` | **Reciprocal Rank Fusion:** `score(d) = Σ 1/(60 + rank_r(d))` over BM25 and semantic. It works on ranks, not raw scores, so BM25 scores and cosine similarities never need to be normalised or weighted against each other. |

Extras:
- **Query expansion:** a small, symmetric syllabus thesaurus (late → penalty/deduction/extension, worth → weight/percent, office hours → student hours, drop → withdraw, …). Expansion terms are added to BM25 at half weight.
- **No-match notice:** if none of the top results share a word with the question (after expansion), the app says the syllabus may not cover it.
- **Course detection:** a course code in the question ("…in ECE 280") automatically limits the search to that course.

### 3. Date extraction (`coursepal/dates.py`)
- Explicit dates: `Oct 2`, `September 4, 2026`, `10/14/2026`. When the year is missing, it is inferred from the semester.
- Relative dates: `Friday of Week 5`, `Week 5 Friday`, `Wednesday of Weeks 3, 6, 9 and 12`. Week 1 is the week containing the first day of classes.
- Times and ranges: `11:59 PM`, `2:00-3:30 PM`, `from 7:00 to 10:00 PM`, `10-11 AM`.
- Office hours ("office hours", "student hours", "drop-in hours", …) become weekly recurring events (`RRULE:FREQ=WEEKLY`), with the person and location read from table columns, the section header or the sentence. In "Wednesday 10:30-11:30 AM and Friday 8:30-9:30 AM", each day gets its own time.
- In schedule tables, the date in the **Due** column is used, not the lecture date.
- Each event keeps the syllabus sentence it came from (hover over it in the calendar, or check the `.ics` description).

## Evaluation

`eval/questions.json` contains **53 hand-labelled questions**:
- 38 about the three synthetic sample syllabi
- 15 about a real UIUC syllabus (STAT 431, Fall 2026), saved from its Canvas page

Questions are tagged by type, including 13 "synonym" questions whose wording differs from the syllabus (e.g. "can I use ChatGPT" vs. "Generative AI tools may be permitted"). A passage counts as relevant if it is from the right course and contains one of the labelled answer phrases. Each question is searched within its course.

All 53 questions, offline LSA encoder (`python eval/evaluate.py --lsa --by-type`):

| Method | MRR | P@1 | P@3 | Hit@3 | Hit@5 |
|---|---|---|---|---|---|
| keyword (baseline) | 0.761 | 0.698 | 0.296 | 0.811 | 0.849 |
| bm25 | 0.923 | 0.868 | 0.352 | 0.981 | 1.000 |
| semantic | 0.942 | 0.906 | 0.346 | 0.962 | 0.981 |
| **hybrid** | **0.943** | **0.906** | **0.346** | **0.962** | **1.000** |

MRR on the 13 **synonym** questions: keyword 0.545 → BM25 0.910 → semantic 1.000 → **hybrid 1.000**.

**Real syllabus only** (STAT 431, 15 questions, `--course "STAT 431"`): keyword MRR 0.644 → BM25 0.878 → **hybrid 0.933**. The gap over the keyword baseline is larger on the real syllabus than on the synthetic ones.

**Ablation without query expansion** (`--no-expand`, saved in `eval/results_no_expansion.md`): hybrid MRR falls from 0.943 to 0.825. Most of the gain on vocabulary mismatch comes from the thesaurus plus the semantic signal.

**Effect of sentence-aware chunking:** with fixed 90-word windows, sentences were cut in half at window edges. Hybrid MRR on the STAT 431 questions was 0.747. Breaking passages only at sentence boundaries raised it to 0.917, and making the thesaurus symmetric (so "midterm" also finds "exam") raised it to 0.933.

P@3 is low for every method because most questions have only one relevant passage, so the maximum possible P@3 is about 0.33. MRR and Hit@K are the more informative metrics here. Re-run without `--lsa` to get numbers with the MiniLM encoder.

**Remaining failure cases** (`--failures hybrid`): "When is the final exam?" can rank the grade-weight row ("Final Exam | 15%") above the schedule row, and "When are quizzes due?" ranks the general assessment overview above the sentence with the quiz deadline. Detecting question intent ("when" → prefer passages containing dates) would address both.

## Limitations
- Scanned (image-only) PDFs aren't supported, since that would need OCR.
- Dates relative to other events ("24 hours after lecture", "within 48 hours of opening") and recurring deadlines ("every Sunday") are not turned into calendar events. They are still searchable.
- Header detection is heuristic. Syllabi that style headings the same as body text fall back to fixed-size windows.
- `STAT431_syllabus.pdf` is a real course syllabus. The other three in `data/syllabi/` are **synthetic** (fictional courses and staff), generated by `scripts/make_sample_syllabi.py`. They were designed to cover the layout and vocabulary problems described in the proposal.

## Repository layout
```
DOCUMENTATION.md             full usage and implementation documentation
app.py                       Streamlit UI (Ask · Calendar · Parsed passages)
coursepal/parse.py           PDF parsing, table rows, column detection, chunking
coursepal/retrieval.py       keyword / BM25 / semantic / hybrid RRF, query expansion
coursepal/dates.py           date + office-hour extraction, .ics export
coursepal/cli.py             command-line interface
eval/questions.json          ground-truth questions
eval/evaluate.py             MRR, P@K, Hit@K, per-type breakdown, failure listing
eval/results*.md             saved evaluation output
scripts/make_sample_syllabi.py  regenerates the sample PDFs
data/syllabi/                sample syllabi
```

## Use of AI tools
We used an AI coding assistant (Claude) as an agentic AI tool to assist in building the frontend application, working off of our proposal and design. We defined the project and approach, tested the system on real UIUC syllabi, found problems and directed the fixes (e.g. Canvas-exported PDFs, office hour formats, number ranges), and we ran the evaluations. The CS 410 MPs were used as a foundation for the ranking and evaluation work, helping us build the overall retrieval approach used for CoursePal. The above documentation was generated with Claude and validated by Sathvik and Joshua. All code was tested and validated locally before being pushed to GitHub. Collaboration was done through file sharing services and in-person handoff.

## Team contributions
- **Joshua Romauld:** PDF parsing and passage chunking, date/time extraction, ground-truth question set and evaluation scripts.
- **Sathvik Ganti:** BM25 and semantic retrieval, rank fusion, Streamlit interface.
