---
name: vp
description: From a project idea (e-commerce, restaurant website, hotel booking, library, clinic...), produce a complete Information System Analysis and Design package - the six-chapter essay report (Word and PDF), real Visual Paradigm .vpp files for every diagram in it, and working three-tier code (Next.js frontend, Java Spring Boot backend, Python AI service) whose classes, methods and tables have exactly the names drawn in the diagrams. Use it whenever the user types /vp or asks to make the "tiểu luận", "báo cáo phân tích thiết kế hệ thống", use case / activity / class diagrams in Visual Paradigm together with code for a project, even if they only name the topic such as "/vp web nhà hàng".
---

# /vp: from a project idea to report, diagrams and code

The promise of this skill: **the report, the diagrams and the code tell one story.** Whatever name appears in a diagram appears in the code, and whatever the report quotes comes from a real file or a real run. A lecturer can open the report, the `.vpp` and the code side by side and find the same `searchText()` in all three, whether it sits in the TypeScript frontend, the Java backend or the Python AI service.

To get that, the diagram descriptions in `design/` are the single source of truth: the `.vpp` files, the code skeleton, and the name check are all produced from them.

## Inputs

The argument is the project idea. If it is missing, ask for it. Then confirm in one question the cover details, offering these as the default:

- Student Ngô Đức Mạnh, ID B23DCAT180, Group 03, Class E23TTNT01, Lecturer PGS.TS. Trần Đình Quế
- Report language English, as in the course samples, unless the user asks for Vietnamese

Everything else, decide yourself with a recommendation stated in the report, so the user is not stopped again until the tests are approved (step 4) and GitHub (step 7).

## Requirements

- Windows with Visual Paradigm in `C:\Program Files\Visual Paradigm 18.1`, Microsoft Word for the PDF.
- For the code (see `references/code-rules.md`): JDK 21+ (`javac`) with the Maven wrapper for the backend, Node.js for the frontend, Python 3.11+ for the AI service and the scripts, and `gcc` to build `run.exe`.
- The VP command line rejects paths containing spaces. Work in a folder without spaces; if the user's folder has them, use a temporary folder for step 3.
- Make a virtual environment in the project and install `python-docx pillow` there for the scripts, plus `ai/requirements.txt` for the AI service. Install the frontend packages with `npm install` in `frontend/`.

The scripts are in `scripts/` beside this file; run them with that environment's Python. Check first with `git status` or a listing that the output folder is empty or new, so nothing of the user's is overwritten.

## Output layout

```text
<project>/
  design/      diagram descriptions (*.txt), the source of truth
  vpp/         one .vpp per figure, img/ with the PNG exported from VP, generated/ with VP's own generator output
  diagrams/    the report's figures as SVG and PNG, from scripts/render_svg.py
  code/        three tiers that meet only at HTTP, plus the launcher (full tree in references/code-rules.md)
    frontend/  TypeScript, Next.js: src/view, src/controller, src/api, src/model, public/, tests/
    backend/   Java, Spring Boot: src/main/java/<app>/controller|dao|model, resources/, src/test/java, db/schema.sql, db/app.db, pom.xml
    ai/        Python, FastAPI: <app>_ai/controller|dao|model, main.py, tests/, requirements.txt
    run/       run.c, run.bat, run.sh, run.command
    run.exe    built from run/run.c
    README.md
  report/      report.md, config.json, the measuring scripts, screens/, results/, report.docx, report.pdf
  README.md
```

## Workflow

Keep a task list with these steps; they are long, and the user follows progress there.

### 1. Understand the business, and choose the slice

Write the Introduction and Chapters 1 to 3 of `report/report.md` following `references/report-structure.md`. Choose **one AI function** suited to the domain, and a **design slice**: the 3 to 4 use cases that make a complete, demonstrable flow (for a restaurant: search dishes, book a table, order and pay). The analysis covers the whole system, and the design and code cover the slice. Saying so openly in the report is what the sample does, and it is what makes the job feasible.

Figures, percentages and business facts about the imagined company are assumptions, so call them assumptions in Section 1.1. Do not present them as measured.

### 2. Write the diagram descriptions

Read `references/diagram-format.md` and the "three tiers and their borders" section of `references/code-rules.md`. Write one `design/*.txt` per figure, using the list in `references/report-structure.md`: general and detailed use cases, activity for each specified use case, analysis classes, context, ORM class diagrams, physical data model, design classes, layered architecture, sequence diagrams, and the excerpts for Chapter 6. Give every shape coordinates; an automatic layout rarely looks like a diagram a person would hand in.

The layered architecture is drawn **per tier**, with the packages of that tier:

- Frontend: `<app>.view`, `<app>.controller`, `<app>.api`, `<app>.model`
- Backend: `<app>.controller`, `<app>.dao`, `<app>.model`
- AI service: `<app>_ai.controller`, `<app>_ai.dao`, `<app>_ai.model`

The two borders (frontend ↔ backend and backend ↔ AI) are fixed here too: the routes, the JSON fields (camelCase, equal to the attribute names of the model classes), the request and response classes and the error shape (`code`, `message`). Every use case that uses the AI also says what happens when the AI is down, and its sequence diagram shows that branch.

Names must be decided here once, in code form, and never reworded later: `searchText(text, limit)`, not "search by text" in one place and `search_text` in another. camelCase is kept in all three languages on purpose (a Python method is `encodeImage`, not `encode_image`), because identity with the diagram is the point.

Activity diagrams always have swimlanes, one `lane` per participant (Customer | System, plus any external system that acts, such as the AI service), as in the course samples. In use case diagrams the ellipses carry the name only ("Track Order"); the codes UC01, UC02... belong in the use case table and the text, as in the sample. Give the lines right-angled routes before drawing:

```bash
python scripts/route_usecase.py design/uc_*.txt
```

### 3. Draw with Visual Paradigm

All lines are right-angled (VP's orthogonal style). Write `route` as the layout of class, layer, ORM and ERD descriptions so VP routes their lines itself; activity, use case and DFD descriptions keep `none` and their own routes.

```bash
python scripts/vp_draw.py vpp design/*.txt
```

The `.vpp` files are the deliverable the user opens in VP. The figures of the report are drawn separately, from the same descriptions, as vector SVG (with a PNG beside each for old Word readers):

```bash
python scripts/render_svg.py diagrams design/*.txt
```

Point every `@figure` in `report.md` at `../diagrams/<name>.png`; `build_report.py` embeds the SVG next to it, so the PDF keeps the diagram as vectors. This also keeps the report free of the "evaluation copy" text that an unlicensed VP prints on its own exports. Never remove that text from VP's images; say in the report that the figures are drawn by `render_svg.py`.

**Look at every picture in `diagrams/` and `vpp/img/`** and fix the description when you see crossing lines, cut text, overlapping labels or arrows the wrong way, then redraw that file. Problems are invisible in the log, and a person will notice them first in the report.

Visual Paradigm's own generators run from the command line on the drawn projects, and their real output belongs in Chapter 5 (5.2 and 5.5.2), compared with the final code and schema (what was added by hand, and why). The backend layers are generated as Java and the AI layers as Python; the frontend is generated only if the installed VP offers a TypeScript target, and otherwise the report says that it was not generated:

```bash
"C:/Program Files/Visual Paradigm 18.1/scripts/GenerateORM.bat" -project <abs>/vpp/data_model.vpp -out <abs>/vpp/generated/orm -db 22 -ddl
"C:/Program Files/Visual Paradigm 18.1/scripts/InstantGenerator.bat" -project <abs>/vpp/design_layers_backend.vpp -out <abs>/vpp/generated/backend -lang Java -all
"C:/Program Files/Visual Paradigm 18.1/scripts/InstantGenerator.bat" -project <abs>/vpp/design_layers_ai.vpp -out <abs>/vpp/generated/ai -lang Python3 -all
"C:/Program Files/Visual Paradigm 18.1/scripts/InstantGenerator.bat" -project <abs>/vpp/design_classes.vpp -out <abs>/vpp/generated/model -lang Java -all
```

Run them through `vp_draw.run_bat` (they must start in VP's scripts folder) with Windows paths, not /c/... paths. Database 22 is SQLite. Keep the output in `vpp/generated/`, and copy into `report/results/` an excerpt of the DDL (`vp_ddl.txt`, saying how many CREATE TABLE statements there are and which are shown) and one generated class (`vp_instant_<Class>.txt`).

### 4. Code, tests first

Read `references/code-rules.md` in full before writing any code: it is the contract for the three tiers, the names, the borders, the tests and the work order. Then:

1. **Skeleton.** Generate the tree for all three tiers from the diagrams. The skeleton holds classes and signatures that throw "not implemented", and no feature logic:

   ```bash
   python scripts/gen_skeleton.py design/design_layers_*.txt design/design_classes.txt code
   ```

   Write `backend/db/schema.sql` from the data model, and the request and response classes of both borders.

2. **Write the complete tests**, before any feature code: unit and integration tests for the backend (JUnit 5, Mockito, Spring Boot Test, with a fake HTTP server in place of the AI service) and for the AI service (pytest with `httpx`), each carrying its use case ID (`@Tag("UC06")`, marker `uc06`). Run them once to show they fail for the right reason.

3. **Stop and ask the user.** Give them the test list (test name → use case → what it proves) and the result of that run. Do not write feature code until the user says the tests are approved; silence is not approval.

4. **Implement** the backend, the AI service and the frontend until the approved tests pass. The approved tests are not edited to make them pass. Add a helper only if it is private (in Java, written out with the `private` keyword); a new public class or method means going back to step 2, redrawing, and continuing, so the design stays true.

5. Write the seed data (`DatabaseSeeder`, run with a flag), the `run/` scripts, `run/run.c` and the README as `references/code-rules.md` describes, and build `run.exe` (`gcc run/run.c -o run.exe`).

Run both checks until they report 0 errors, and read the warnings; save the final output in `report/results/check_names.txt` and `report/results/check_boundaries.txt`:

```bash
python scripts/check_names.py code code/backend/db/schema.sql design/*.txt
python scripts/check_boundaries.py code
```

### 5. Run it for real

Run the tests of each tier and save the output in `report/results/` (`mvn test` in `backend/` as `maven_test.txt`, `pytest -v` in `ai/` as `pytest.txt`). Start the whole system with `run.exe` (AI service on 8000, backend on 8080, frontend on 3000), go through each flow in the browser, and save the screenshots of the Next.js frontend in `report/screens/` (`report/capture_screens.py` with Playwright and its numbered red marks). With the system running, use the scripts in `report/`, which may only call HTTP addresses, and save in `report/results/` the database read back from `backend/db/app.db` by `dump_db.py` (`db.txt`), the evaluation of the AI function and the values of the tuned thresholds by `evaluate_search.py` (`search_eval.txt`), and the response times through the backend by `measure_time.py` (`timing.txt`). Also run and record the "AI is down" case of each use case that uses the AI.

Nothing is written in the report as passed, measured or shown unless it happened. If something fails, fix the code; if it cannot be fixed, the report says so. This is the rule that gives the report its value, and it is easy to break by accident when a chapter is drafted before the run, so write results into the report only now.

### 6. Finish the report

Complete Chapters 4, 5 and 6, the conclusion, references and the appendix, then build:

```bash
python scripts/build_report.py report/report.md report/config.json code report/report
```

`@listing` and `{{file::Symbol}}` take code and line numbers from the real files, and methods are named as `{{Class.ext::Class.method}}` (for example `{{SearchController.java::SearchController.searchText}}`), so the build stops if a symbol or a picture is missing. Chapter 6 links each test to its use case from the tags in the code. Rebuild after any code change, or the line numbers go stale. Open the PDF and look at the cover, the contents and at least ten pages across the chapters: Word sometimes needs a picture to be resized or a table to be narrowed.

### 7. Ask about GitHub

Tell the user the work is ready, with test results and anything unverified, and **ask whether to upload it to GitHub, and whether the repository should be private or public** (a lecturer can only open a public one, or one that invites them). Do not create a repository or push before they answer: publishing belongs to them. Use `gh`, with a `.gitignore` that leaves out the virtual environment, `__pycache__`, `node_modules`, `.next` and the Maven `target/` folder. Keep the built `run.exe` in the repository, so a lecturer without a C compiler can run it. When the repository exists, add its link to Section 6.1 and rebuild the report.

### 8. Hand over

Copy `report.pdf`, `report.docx` and the `vpp/` folder to the location the user wants (Downloads by default, without overwriting). Then state what was produced, the check and test results, the assumptions, and what was not verified.

## When work is not the student's own

This skill writes new analysis for the user's topic. If the user supplies another student's report and asks to pass it off with a changed name, say plainly that it would be submitted as someone else's work and ask whether that is allowed; samples are to learn the structure from, so never copy their sentences or results.
