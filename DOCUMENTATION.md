# CoursePal Documentation

**CS 410 Final Project** · Joshua Romauld (jroma27) · Sathvik Ganti (sganti6, coordinator)

Contents:
1. Overview
2. Installation
3. Usage
4. Implementation
5. Evaluation
6. Limitations and future work
7. Team contributions
8. Use of AI tools

---

## 1. Overview

CoursePal is a search engine and deadline extractor for course syllabi. You give it syllabus PDFs and it does two things:

1. **Answers questions with passages.** You type a question in plain English, such as "what is the late penalty?" or "can I use ChatGPT?". It returns the specific paragraph or table row that answers it, with its course, section and page. It does not return whole documents.
2. **Builds a calendar.** It finds deadlines, exams, drop dates and weekly office hours in every syllabus. It shows them in one month view and exports them as an `.ics` file for Google Calendar, Apple Calendar or Outlook.

### The problem it addresses

Keyword search (Ctrl+F) works poorly on syllabi for three reasons:

- **Vocabulary mismatch.** Professors describe the same policy in different words. One writes "late penalty," another "deduction," another "grace period." A student searching "late penalty" misses the other two.
- **Layout.** Schedules and grade weights are in tables. Some syllabi use two columns. Syllabi saved from Canvas have browser headers and footers on every page. Basic text extraction scrambles all of these.
- **Dates in many formats.** Deadlines appear as "Oct 2," "September 4, 2026," or "Friday of Week 5." The last kind needs the semester start date to resolve.

CoursePal combines lexical retrieval (BM25), semantic retrieval (sentence embeddings), rank fusion, layout-aware PDF parsing and rule-based date extraction to handle these.

### Main features

| Feature | Description |
|---|---|
| Passage-level search | Returns paragraphs and table rows, with the section header and page number |
| Four retrieval methods | Keyword baseline, BM25, semantic, and hybrid (Reciprocal Rank Fusion) |
| Query expansion | Syllabus thesaurus, e.g. "late" also matches "penalty," "deduction," "extension" |
| Course detection | "When is the exam in STAT 431?" searches only STAT 431 |
| No-match notice | Warns when none of the top results share any words with the question |
| Layout handling | Tables, two-column pages, section headers, repeated headers and footers |
| Date extraction | Explicit dates, "Friday of Week 5," "Wednesday of Weeks 3, 6, 9 and 12," times and time ranges |
| Office hours | Become weekly recurring events with person and location |
| Calendar export | Standard `.ics` file |
| Evaluation | 53 labelled questions; MRR, P@1, P@3, Hit@3, Hit@5 |

---

## 2. Installation

**Requirements:** Python 3.9 or newer, and about 1 GB of disk space for the libraries and the embedding model.

```bash
cd coursepal-cs410
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Notes:
- On macOS, use `python3`. There is no `python` command until the virtual environment is activated.
- On first use, `sentence-transformers` downloads the `all-MiniLM-L6-v2` model (about 90 MB). The first search takes up to a minute while it downloads.
- Without internet access, or if PyTorch can't be installed, CoursePal falls back to an offline LSA model automatically (see 4.3). You can also force LSA with the `--lsa` flag or the sidebar checkbox.

### Dependencies

| Package | Used for |
|---|---|
| `pdfplumber` | Text, font and table extraction from PDFs |
| `rank_bm25` | Okapi BM25 index |
| `sentence-transformers` | MiniLM sentence embeddings |
| `scikit-learn` | Stop-word list; TF-IDF + truncated SVD for the LSA fallback |
| `numpy` | Score vectors and cosine similarity |
| `icalendar` | `.ics` export |
| `streamlit`, `pandas` | Web interface |
| `reportlab` | Only for regenerating the sample syllabi |

---

## 3. Usage

### 3.1 Web app

```bash
streamlit run app.py
```

Open http://localhost:8501 if it doesn't open by itself.

**Sidebar:**
- **Upload syllabus PDFs:** add your own syllabi.
- **Include sample syllabi:** index the four PDFs in `data/syllabi/`. Don't tick this and also upload a file that's already in the samples; it would be indexed twice.
- **First day of classes / Last day of finals:** used to resolve "Week N" dates and to set the date range for weekly office hours.
- **Retrieval method:** hybrid (default), bm25, semantic or keyword.
- **Results to show:** 1–10.
- **Offline semantic model (LSA):** use LSA instead of MiniLM.
- **Limit to courses:** restrict search and calendar to chosen courses.

**Tabs:**
- **Ask:** type a question. Each result shows course, section, page, source file and score, with query words and their expansions highlighted. **Compare all retrieval methods** shows the top 3 from all four methods side by side.
- **Calendar:** month grid of extracted events, color-coded by type (deadline, exam, admin, office hours). Hover over an event to see the syllabus sentence it came from. **Download .ics** exports the events.
- **Parsed passages:** every passage CoursePal extracted, with its section, page and kind (text or table). Use this to check how a PDF was parsed.

PDFs that can't be used are skipped with a warning instead of stopping the app. This covers files that aren't real PDFs (for example, a renamed Word document or a saved web page), damaged files, and scanned PDFs with no text layer.

### 3.2 Command line

```bash
python -m coursepal.cli search "can I get an extension in HIST 345"
python -m coursepal.cli search "late penalty" --method bm25 --k 3
python -m coursepal.cli calendar --start 2026-08-24 --end 2026-12-18 --ics fall2026.ics
python -m coursepal.cli passages
```

| Option | Applies to | Default | Meaning |
|---|---|---|---|
| `--data DIR` | all | `data/syllabi` | Folder of syllabus PDFs (put it before the subcommand) |
| `--method` | search | `hybrid` | `keyword`, `bm25`, `semantic` or `hybrid` |
| `--k` | search | 5 | Number of results |
| `--lsa` | search | off | Use the offline LSA encoder |
| `--start`, `--end` | calendar | 2026-08-24, 2026-12-18 | Semester dates (YYYY-MM-DD) |
| `--ics FILE` | calendar | none | Also write events to an `.ics` file |

### 3.3 Evaluation

```bash
python eval/evaluate.py --by-type
python eval/evaluate.py --failures hybrid
python eval/evaluate.py --course "STAT 431"
python eval/evaluate.py --no-expand
```

| Option | Meaning |
|---|---|
| `--by-type` | Also report MRR by question type |
| `--failures METHOD` | List questions where METHOD did not rank a relevant passage first |
| `--course C [C ...]` | Evaluate only these courses |
| `--no-expand` | Turn off query expansion (ablation) |
| `--lsa` | Use LSA instead of MiniLM |
| `--data DIR`, `--questions FILE` | Other syllabi or question set |
| `--out FILE` | Where to save the results table (default `eval/results.md`) |

Questions about courses that aren't in the data folder are skipped automatically.

### 3.4 Using CoursePal as a library

```python
from datetime import date
from coursepal.parse import parse_folder
from coursepal.retrieval import SearchEngine
from coursepal.dates import extract_events, to_ics

passages = parse_folder("data/syllabi")
engine = SearchEngine(passages)
for hit in engine.search("when are office hours for STAT 431", method="hybrid", k=3):
    print(hit.rank, hit.passage.course, hit.passage.section, hit.passage.text)

events = extract_events(passages, date(2026, 8, 24), date(2026, 12, 18))
open("calendar.ics", "wb").write(to_ics(events))
```

---

## 4. Implementation

### 4.1 Architecture

```
syllabus PDFs
     │
     ▼
parse.py ──────────► list[Passage] ──┬──► retrieval.py ──► ranked list[Hit] ──┐
 (layout, tables,                     │     keyword / BM25 / semantic / RRF    ├──► app.py (Streamlit)
  headers, chunking)                  │                                         │    cli.py
                                      └──► dates.py ─────► list[Event] ────────┘
                                            (dates, times, office hours)  └──► .ics file
```

| File | Lines | Responsibility |
|---|---|---|
| `coursepal/parse.py` | ~270 | PDF → passages |
| `coursepal/retrieval.py` | ~215 | Tokenizing, query expansion, four rankers, course detection |
| `coursepal/dates.py` | ~370 | Date, time and office-hour extraction; `.ics` export |
| `coursepal/cli.py` | ~50 | Command-line interface |
| `app.py` | ~235 | Streamlit interface |
| `eval/evaluate.py` | ~110 | Evaluation metrics and reports |
| `scripts/make_sample_syllabi.py` | ~160 | Generates the three synthetic test syllabi |

### 4.2 Parsing (`coursepal/parse.py`)

**Main data structure:**

```python
@dataclass
class Passage:
    pid: str        # "<file stem>#<n>"
    course: str     # e.g. "STAT 431"
    section: str    # nearest section header above the passage
    text: str
    page: int
    kind: str       # "text" or "table"
    source: str     # file name
    meta: dict      # for table rows: {"columns": [...], "row": [...]}
```

`Passage.full_text` is `section + ". " + text`. This is what gets indexed, so a paragraph under a "Late Policy" header can match "late" even if the paragraph never uses the word.

**Entry points:** `parse_pdf(path, course=None) -> list[Passage]` and `parse_folder(folder) -> list[Passage]`.

**Processing steps for each PDF:**

1. **Course name** (`course_name_from`). Looks for a course code (`[A-Z]{2,5}` + 3 digits, e.g. "STAT 431" or "STAT431") in this order: the file name, the largest-font title on page 1, then the page-1 text. Lines containing "prerequisite" are skipped so "STAT 410" isn't picked up by mistake. Falls back to the title or file name.
2. **Repeated headers and footers** (`_boilerplate_lines`, `_is_boilerplate`). For documents of 3+ pages, each line is normalized (lowercased, digits replaced with `#`). Lines appearing on at least half the pages are dropped. Three patterns also catch the lines browsers add when saving a web page as PDF: a date-time stamp (`12/10/26, 6:07 PM …`), a URL followed by a page counter (`https://… 1/5`), and `Page 2 of 5`.
3. **Tables.** `pdfplumber`'s `find_tables()` locates tables. Each data row becomes its own passage, formatted as `Header: value | Header: value`, so "Midterm Exam | 20%" keeps its column names. Words inside table boxes are removed from the normal text flow.
4. **Two-column detection** (`_is_two_column`). A page is two-column when fewer than 2% of its words cross the vertical midline and each half holds at least max(15, 8%) of the words. The left column is then read fully before the right. Without this, extraction interleaves lines from both columns.
5. **Lines and headers** (`_group_lines`, `_is_header`). Words are grouped into lines by vertical position (3-point tolerance). A line is a header if it has at most 10 words and doesn't end in sentence punctuation, and meets one of these: font size ≥ 1.15× the page's median, all words bold, numbered ("3. Grading", "IV."), or short ALL-CAPS text.
6. **Sentence-aware chunking** (`_windows`). Text under one header is split into passages of about 90 words (`MAX_WORDS`). Splits happen only between sentences. The last sentence or two (up to `OVERLAP` = 25 words) are repeated at the start of the next passage. A single run-on "sentence" longer than 1.6 × 90 words, such as a list, is cut by word count.
7. **Cleanup.** Words hyphenated across lines are rejoined ("assign- ment" → "assignment"). Number ranges keep their hyphen ("3- 5" → "3-5", not "35").

### 4.3 Retrieval (`coursepal/retrieval.py`)

**Tokenizing** (`tokenize`). Lowercase, split on `[a-z0-9]+` (keeping `%`), remove scikit-learn's English stop words, and apply a light suffix stemmer (`ies→y`, `ing`, `ed`, `es`, `s`). A few words that matter for syllabus questions are kept even though they're stop words: `due, first, last, after, before, per, late, off, without`. Generic words such as `course, class, syllabus` are added to the stop list.

**Query expansion** (`SYNONYMS`, `expand_tokens`). A hand-built thesaurus of about 25 syllabus terms, e.g.:

| Query word | Also searches |
|---|---|
| late | penalty, deduction, extension, grace, deadline |
| worth | weight, percent, grade, count |
| office / hours | student, hours / office |
| midterm | exam, test |
| drop | withdraw, transcript |
| cheat | integrity, collaboration, plagiarism |

The thesaurus is made symmetric when loaded: if A lists B, B also lists A. Expansion terms are added after the original query terms.

**The four rankers.** All of them return one score per passage. `SearchEngine.search(query, method, k, courses, auto_course)` masks out other courses and returns the top k as `Hit(passage, score, rank, method)` objects.

| Method | Scoring |
|---|---|
| `keyword` | Count of distinct query words (unstemmed, stop words removed) that appear as whole words in the passage. No IDF, stemming or synonyms. Approximates Ctrl+F; this is the baseline. |
| `bm25` | Okapi BM25 (`k1 = 1.2`, `b = 0.75`) over stemmed tokens: `score = BM25(original terms) + 0.5 × BM25(expansion terms)`. |
| `semantic` | Cosine similarity between the query embedding and each passage's `full_text` embedding. |
| `hybrid` | Reciprocal Rank Fusion of the BM25 and semantic rankings. |

`keyword` and `bm25` only return passages with a score above zero. `semantic` and `hybrid` always return k results.

**Semantic encoder** (`SemanticEncoder`). It tries to load `sentence-transformers/all-MiniLM-L6-v2` (384-dimensional embeddings). If that fails, it uses **LSA**: TF-IDF over the same tokens (unigrams + bigrams, sublinear TF) reduced with truncated SVD to `min(100, n_passages − 1)` dimensions. Vectors are L2-normalized, so a dot product is cosine similarity. Query expansion is applied to LSA queries only; MiniLM handles synonyms on its own.

**Reciprocal Rank Fusion** (`_rrf`). For each passage *d*:

```
RRF(d) = 1 / (60 + rank_BM25(d)) + 1 / (60 + rank_semantic(d))
```

RRF combines ranks rather than raw scores. BM25 scores are unbounded and depend on the query, while cosine similarity is between −1 and 1. Adding them directly would need normalization and a tuned weight; RRF needs neither. The constant 60 is the standard value from Cormack et al. (2009).

**Course detection** (`detect_courses`). Course codes in the question ("hist 345", "ECE280") are compared with the indexed course names. If one matches, the search is restricted to that course and the code is removed from the query text.

**No-match check** (`weak_match`). After searching, the app checks whether any of the top 3 results share a token with the expanded query. If none do, it tells the user the syllabus may not cover the question.

### 4.4 Date extraction (`coursepal/dates.py`)

**Main data structure:**

```python
@dataclass
class Event:
    course: str
    title: str
    start: datetime
    end: datetime | None
    all_day: bool
    recurring_weekly: bool
    until: date | None      # last date for weekly events
    location: str
    source_pid: str         # passage the event came from
    source_text: str        # sentence shown on hover / in the .ics description
    kind: str               # "deadline", "exam", "admin" or "office_hours"
```

**Entry point:** `extract_events(passages, sem_start, sem_end) -> list[Event]`.

**Date patterns** (`find_dates`):

| Pattern | Examples | Resolution |
|---|---|---|
| Month + day (+ year) | "Oct 2", "September 4, 2026", "Dec. 14th" | If the year is missing, pick the year that puts the date inside the semester |
| Numeric | "10/14", "10/14/2026" | Same year rule |
| Day of week + week number | "Friday of Week 5", "Week 5 Friday" | See formula below |
| Day + list of weeks | "Wednesday of Weeks 3, 6, 9 and 12" | One date per week |

Week 1 is the week containing the first day of classes, with weeks starting on Monday:

```
week1_monday = sem_start − sem_start.weekday()
date         = week1_monday + (week − 1) weeks + weekday
```

With classes starting Monday, August 24, 2026, "Friday of Week 5" resolves to Friday, September 25, 2026.

**Times:** single times ("11:59 PM", "5 pm", "noon") and ranges ("2:00-3:30 PM", "from 7:00 to 10:00 PM", "10-11 AM"). In a range, an AM/PM written only at the end applies to the start too. A bare "3-4" with no AM/PM is ignored as ambiguous.

**Deadline and exam events.** A sentence (or a whole table row) is considered if it, or its section header, contains an event word: due, deadline, exam, midterm, final, quiz, drop, withdraw, proposal, paper, essay, presentation, project, HW*n*, MP*n*.
- **Schedule tables:** when a table has a **Due** column, only the date in that cell is used, not the lecture date in the same row.
- **Several dates in one sentence:** "Paper 1 is due Friday of Week 5. Paper 2 is due Friday of Week 9" is split into one clause per date (`_split_on_dates`), and each gets its own title.
- **Type** (`_classify`): drop/withdraw → `admin`; exam, midterm, final exam or quiz → `exam`; anything else → `deadline`.
- **Titles** (`_title_for`): for table rows, the Due, Assignment or Item cell. For sentences, the clause with dates, times and filler removed. If it's still longer than 10 words, a short label is used instead ("Exam," "Quizzes deadline," "Drop deadline," …).
- **Filtering:** events more than a week before the semester or two weeks after it are dropped.
- **Duplicates** (`_dedupe`): when the same exam or drop date appears twice (in the schedule table and in a paragraph), one is kept per course, date and type. The version with a time is preferred, then the shorter title.

**Office hours** (`_office_hours`). Passages whose section header or text mentions office, student, drop-in, help, consultation or open hours become weekly events from the first matching weekday after the semester starts until the last day of finals. Each group of days gets the time range that follows it, so "Wednesday, 10:30-11:30 AM, and Friday, 8:30-9:30 AM" gives each day its own time. The person comes from a Who/Staff/Instructor column, the section header ("Instructor," "TA") or a name in the sentence. The location comes from a Where/Location/Room column or a phrase like "in Gregory Hall 309" or ", 161 Computing Applications Building."

**Export** (`to_ics`). One VEVENT per event: all-day events use DATE values, timed events use DATETIME, and office hours get `RRULE:FREQ=WEEKLY;UNTIL=<last day>`. The summary is `[COURSE] title` and the description holds the source sentence.

### 4.5 Interface (`app.py`)

The Streamlit app caches the parsed passages and search engine with `st.cache_resource`, keyed by the uploaded file bytes and the LSA setting, so changing a question doesn't re-parse PDFs. Search results are highlighted with HTML `<mark>` tags. The calendar month grid is an HTML table generated from the events, with weekly events expanded to individual dates.

### 4.6 Data (`data/syllabi/`)

| File | Source | What it tests |
|---|---|---|
| `STAT431_syllabus.pdf` | Real UIUC syllabus (Fall 2026), saved from Canvas | Browser headers and footers, borderless tables, "Drop-In Hours," real wording |
| `DATA210_syllabus.pdf` | Synthetic | Grading, office-hour and schedule tables; explicit dates |
| `HIST345_syllabus.pdf` | Synthetic | Two-column layout; "Friday of Week 5"; "deduction"/"extension" wording; "student hours" |
| `ECE280_syllabus.pdf` | Synthetic | Numbered headers; "grace period"; "Wednesday of Weeks 3, 6, 9 and 12"; ProctorU |

The synthetic syllabi use fictional courses and staff. `python scripts/make_sample_syllabi.py` regenerates them.

---

## 5. Evaluation

### 5.1 Method

`eval/questions.json` has 53 questions: 15 about STAT 431 and 38 about the synthetic syllabi. Each entry has:

```json
{"q": "can I use ChatGPT", "course": "STAT 431",
 "relevant": ["Generative AI tools may be permitted", "using generative AI for this course"],
 "type": "synonym"}
```

A passage is **relevant** if it belongs to the question's course and contains one of the `relevant` phrases (case-insensitive). Labelling by answer phrase instead of passage ID keeps the labels valid when chunking changes. Each question is searched within its own course, retrieving the top 10.

**Question types:** policy (9), synonym (13), grading (10), deadline (10), logistics (7), schedule (2), admin (2). *Synonym* questions are worded differently from the syllabus text, e.g. "can I use ChatGPT" against "Generative AI tools may be permitted."

**Metrics:**
- **MRR:** mean of 1 / (rank of the first relevant passage), 0 if none in the top 10
- **P@1, P@3:** fraction of the top 1 / top 3 results that are relevant
- **Hit@3, Hit@5:** fraction of questions with at least one relevant passage in the top 3 / top 5

Most questions have only one relevant passage, so the highest possible P@3 is about 0.33. MRR and Hit@K are the more informative metrics.

### 5.2 Results

The results below use the offline LSA encoder (`--lsa`). Running without `--lsa` uses MiniLM; those numbers will differ.

**All 53 questions:**

| Method | MRR | P@1 | P@3 | Hit@3 | Hit@5 |
|---|---|---|---|---|---|
| keyword (baseline) | 0.761 | 0.698 | 0.296 | 0.811 | 0.849 |
| bm25 | 0.923 | 0.868 | 0.352 | 0.981 | 1.000 |
| semantic | 0.942 | 0.906 | 0.346 | 0.962 | 0.981 |
| **hybrid** | **0.943** | **0.906** | **0.346** | **0.962** | **1.000** |

**MRR by subset:**

| Subset | keyword | bm25 | hybrid |
|---|---|---|---|
| Synonym questions (13) | 0.545 | 0.910 | 1.000 |
| STAT 431, real syllabus (15) | 0.644 | 0.878 | 0.933 |

**Ablations (hybrid MRR):**

| Change | Result |
|---|---|
| Query expansion turned off (`--no-expand`), all 53 questions | 0.943 → 0.825 |
| Fixed 90-word windows instead of sentence-aware chunks, STAT 431 | 0.917 → 0.747 |
| One-way thesaurus instead of symmetric, all 53 questions | 0.943 → 0.922 |

### 5.3 Discussion

- **Most of the gain is on vocabulary mismatch.** The keyword baseline drops to 0.545 MRR on synonym questions, while hybrid ranks the right passage first for all 13.
- **The gap is bigger on the real syllabus** (0.644 → 0.933) than on the synthetic ones. The synthetic syllabi were written for this project and tend to repeat question words.
- **Both expansion and semantic retrieval contribute.** Turning off expansion costs 0.12 MRR.
- **Chunking matters.** Fixed-size windows cut policy sentences in half. On STAT 431, the quiz deadline sentence was split across two passages, and neither half ranked well.
- **Caveat:** the question set is small and was written by the project team, so these numbers are best read as relative comparisons between methods, not as accuracy on syllabi in general.

**Known failure cases** (`--failures hybrid`):
- "When is the final exam?" can rank the grade-weight row (Final Exam | 15%) above the schedule row with the date.
- "When are quizzes due?" (STAT 431) can rank the general assessment overview above the sentence with the quiz deadline.
- "How many midterms are there?" (STAT 431 has one "Exam" and never says "midterm") ranks the exam passage second with LSA, because "test" also matches "hypothesis testing" in the course description.

---

## 6. Limitations and future work

**Limitations:**
- Scanned PDFs (images with no text layer) are not supported; they would need OCR.
- Borderless tables aren't always detected as tables. Their rows are then indexed as plain text, which still works for search but loses column names.
- Header detection is heuristic. Syllabi whose headings look like body text fall back to fixed-length passages without section names.
- Dates relative to other events ("24 hours after lecture," "within 48 hours of opening") and recurring deadlines ("every Sunday") are searchable but not added to the calendar.
- The no-match notice only triggers when there is no word overlap at all. Questions sharing a generic word with an unrelated passage (e.g. "required") don't trigger it.
- The thesaurus is hand-built and small.

**Future work:**
- **Question intent:** detect "when" questions and boost passages containing dates. This would fix the first two failure cases above.
- **Answer extraction:** highlight the exact sentence or phrase that answers the question, not just the passage.
- **Learned fusion weights,** or a cross-encoder re-ranker on the top 10 results.
- **OCR** for scanned syllabi.
- **Direct import** from Canvas or course websites instead of saving PDFs.

---

## 7. Team contributions

Each member was responsible for the areas below: directing the implementation (written largely with the AI assistant, see section 8), reviewing and testing it.

| Member | Responsibilities |
|---|---|
| Joshua Romauld | PDF parsing and passage chunking; date/time and office-hour extraction; evaluation question set and metrics |
| Sathvik Ganti | BM25 and semantic retrieval; rank fusion and query expansion; Streamlit interface |
| Both | Testing on real syllabi, evaluation runs, documentation, presentation video |

---

## 8. Use of AI tools

We used an AI coding assistant (Claude) as an agentic AI tool to assist in building the frontend application, working off of our proposal and design. We defined the project and approach, tested the system on real UIUC syllabi, found problems and directed the fixes (e.g. Canvas-exported PDFs, office hour formats, number ranges), and we ran the evaluations. The CS 410 MPs were used as a foundation for the ranking and evaluation work, helping us build the overall retrieval approach used for CoursePal. The above documentation was generated with Claude and validated by Sathvik and Joshua. All code was tested and validated locally before being pushed to GitHub. Collaboration was done through file sharing services and in-person handoff.
