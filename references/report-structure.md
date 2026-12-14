# Report structure

Follow the course sample (V5): about 90 pages, English, an unnumbered Introduction and **six chapters**. This also covers the lecturer's outline on the board.

This version is for a system of **three tiers in three languages** (a Next.js frontend, a Java Spring Boot backend, a Python AI service) built by `code-rules.md`. Where this file and the code rules disagree, the code rules win and this file is corrected. The report is written *after* the diagrams and the tests, and it describes what exists: every name in it equals a name in the diagrams and in the code. Design and code stay equal in both directions: every element of the diagrams exists in the code, or the report says why it does not; every part of the code that matters to the design is in the diagrams and in the report.

| Board | Where it goes |
|---|---|
| ANALYSIS: class diagram (analysis), activity diagram, context diagram | 2.1, 2.2, 2.3 |
| DATA MODEL: class diagram + multiplicity 1..* + labels + ORM; data model; database | 4.1, 4.2, 4.3, 4.4, 4.5 |
| DESIGN: class design (class, method); layers + relationships; database (revised) | 5.1, 5.3, 5.4, 5.5, and 4.5 / 5.2 for what the design changed |
| CODE: code ⟷ design; use the DB; ... | 5.6, Chapter 6 |

Every section earns its place by leading to the next. A problem in 1.4 leads to a need, a requirement, a use case, a class, a method in a tier, a route between tiers, a screen and a test. Say the links out loud with IDs (P1, SN01, FR08, NFR06, UC06, BR01), and keep the traceability tables true.

## Markup

`report.md` uses `#`, `##`, `###`, paragraphs, `- ` bullets, pipe tables, and a caption line above a table such as `Table 1.11: Use case catalogue`.

- `@figure ../diagrams/name.png | Figure 5.1: Class diagram in design: the Model.`
- `@figure screens/cart.png | Figure 6.9: The cart grouped by shop.`
- `@listing backend/src/main/java/<app>/controller/SearchController.java::SearchController.searchByKeyword | Listing 6.1: SearchController.searchByKeyword.`
- `@listing frontend/src/api/SearchApi.ts::SearchApi.searchByKeyword | Listing 6.2: SearchApi.searchByKeyword.`
- `@listing ai/<app>_ai/dao/ImageEncoder.py::ImageEncoder.encodeImage | Listing 6.3: ImageEncoder.encodeImage.`
- `@listing backend/db/schema.sql:47-61 | Listing 5.2: Product in backend/db/schema.sql.`
- `@output results/maven_test.txt | Listing 6.20: Result of the backend tests (mvn test).`
- `@output results/pytest.txt | Listing 6.21: Result of the AI service tests (pytest -v).`
- `{{Order.java::Order.addItem}}` inside text or a table becomes `Order.java L40–52`; the build stops if the method does not exist in that file
- `@appendix` prints all source code with line numbers, in the order frontend, backend, AI, run. It leaves out generated and downloaded files (`node_modules`, `.next`, `target`, `__pycache__`, `app.db`, `run.exe`).

Paths in `@figure` and `@output` are relative to `report/`; `@listing` paths are relative to `code/`. The `Class.method` form must find a method in Java, TypeScript and Python files; since each file holds one class named after the file, the file name is enough to find the class.

## Introduction (unnumbered)

What the system is, where it comes from (the group presentation, if any, and whose individual continuation this is), the three directions in which the essay goes further (depth, scope, code), and a sentence on each of the six chapters. It also says:

- the system is built as three tiers in three languages that meet only at HTTP and JSON, and that the code was written tests first;
- how the figures are made (descriptions drawn by VP into the `.vpp`, and by `render_svg.py` into the printed figures; red marks explained under each figure);
- that company figures are assumptions while the measurements of 3.5 and 6.10 are real.

## Chapter 1: Introduction and Requirements

1.1 Business Background · 1.2 Stakeholder Analysis (Table: stakeholders, roles, interests) · 1.3 Business Activity and Information Analysis (Table: information catalogue, the source of the analysis classes) · 1.4 Current Problems (Table: problem, cause, consequence; P1...) · 1.5 Proposed Information System (1.5.1 Purpose and Scope, 1.5.2 Objectives) · 1.6 Stakeholder Needs (SN...) · 1.7 Business Rules (BR...), with 1.7.1 Transaction States (Table: states and allowed transitions) · 1.8 Functional Requirements (FR...) · 1.9 Non-Functional Requirements (NFR..., measurable) · 1.10 Requirement Prioritization (MoSCoW)

- 1.7: a business rule is written so that it can be turned into a model rule and, where it protects data, into a constraint (stock never negative, an order moves only along the allowed transitions).
- 1.9: include the measurable limits that later chapters test: response time of the main operations, behaviour when the AI service is down, running offline with no paid key, and the size of the first model download.

1.11 Use Case Diagram and Specifications:
- 1.11.1 Actor Analysis (Table) · 1.11.2 Actor and Use Case Identification (Table: use case catalogue, UC01...)
- 1.11.3 **General use case diagram** (`uc_general.txt`) · 1.11.4 one **detailed use case diagram** per module, with include/extend (`uc_*.txt`)
- 1.11.5 Use Case Specifications: 6 to 8 of them, each a Table (ID, actors, trigger, pre/postconditions, main flow, alternative flows, business rules, requirements). A use case with variants (search by keyword / voice / image) gets one table per variant. **A use case that uses the AI has an alternative flow "the AI is down"**: either it degrades to something that still works (text search falls back to keyword search) or the backend refuses with `AI_UNAVAILABLE` and a message the customer can act on. The flow is written here, implemented in the backend and proved by a test.
- 1.11.6 Supporting Processes · 1.11.7 Requirement Traceability (Table: need, requirement, use case) · 1.11.8 Requirement Validation (Table: problematic requirements and their revision)

## Chapter 2: Analysis

The analysis knows nothing about tiers, languages or HTTP: it is about the business.

- 2.1 **Class Diagram** in analysis (`analysis_classes.txt`): 2.1.1 identification of the classes from Table 1.2, figure with attributes without types; 2.1.2 Table of classes, attributes and responsibilities; 2.1.3 Table of relationships and why; 2.1.4 decisions visible in the model.
- 2.2 **Activity Diagrams**, one subsection per specified use case (`act_*.txt`), always with swimlanes (for a use case that uses the AI, a lane for the AI function), each followed by a paragraph on what it shows.
- 2.3 **Context Diagram** (`context.txt`) with a Table of information flows between the system and its environment. The system is one box: the three tiers are inside it, so the AI service does not appear as an outside actor.

## Chapter 3: AI Integration Analysis

3.1 Analytical Framework and Constraints (the AI runs offline behind the AI tier, with no paid key; the AI computes and the backend decides) · 3.2 Comparative Evaluation of AI Candidates (Tables: candidates and the data they need against what the classes of 2.1 hold; rule sufficiency, cost of error, cold start, cost to run offline) · 3.3 Selection of the AI Capability, with reasons · 3.4 Specification of the AI function:
- business problem, business and functional requirements, AI requirements (Table), data requirements (including the `modelVersion` kept beside every stored AI result), data flow, components, inputs and outputs (Table), non-functional requirements;
- **failure and fallback** (the "AI is down" flow of 1.11.5, the timeouts: a short connect timeout so a missing service is noticed at once and a long read timeout because the first call loads the model), risks, evaluation metrics;
- the first-use download: model name, size, and how long the first call takes. Details of the routes are in 5.4.

3.5 **Evaluation**: `@output` of a real script kept in `report/` (for example `evaluate_search.py`) that calls the running system on labelled data, with what the numbers do and do not show. A threshold or margin that this script measured (minimum similarity, for example) is quoted with its value and its place in `application.properties`.

## Chapter 4: Data Model

- 4.1 **Class Diagram with Multiplicity, Labels and ORM** (`orm_*.txt`, nodes of kind `persistable`), split in two or three figures by area; Table of associations with role names and multiplicities at each end. What the word ORM means in this project is explained in 4.2.
- 4.2 **ORM, the VP Generator and the Data Access Technology**: a section of its own, so that the word ORM is never read as "the project uses Hibernate or JPA". It separates three things in one Table (what it is, where it appears in the report, which tool, what it does **not** mean):
  - the **ORM notation** of 4.1: how persistable classes map to tables, keys, multiplicities and role names; it is a way of drawing the model, not a library;
  - the **VP ORM generator**: the tool that wrote the first DDL from `vpp/data_model.vpp` (`@output results/vp_ddl.txt` in 5.2); it is used once, at design time;
  - the **data access technology of the delivered system**: SQLite through plain JDBC or `JdbcTemplate`, with every SQL statement inside a DAO; there is no JPA, no Hibernate and no runtime ORM. A DAO reads a row into a model object and writes it back with a parameterised statement by hand.
  - One Table follows one class through the three (class, table of 4.3, DAO, the method that reads, the method that writes), and a paragraph says what this costs (the mapping is written by hand) and what it gives (every statement is visible), and that the DAO tests against a temporary SQLite file keep the labels of the ORM diagram true.
- 4.3 **Data Model**: 4.3.1 tables, **physical data model** (`data_model.txt`) and Table of classes, tables, primary and foreign keys; one subsection on any inheritance mapping (for example one table per kind of product, joined by the key: why, how and what if); why each attribute is stored (Table: attribute and the rule that needs it); data deliberately not stored; 4.3.2 Table of business rules and the constraint in `schema.sql` that also protects them (CHECK, UNIQUE, foreign key, NOT NULL), because a program error must still not break a rule.
- 4.4 **Normalization**: Table of normal forms and how the model meets them, and any deliberate denormalization (a price copied into an order line).
- 4.5 **The Database, Revised by the Design**: Table of what changed from the presentation or from the first model, and why (for example stored AI results with their `modelVersion`, the idempotency key of an order, demo data only in the seed).

Tables are named after their class **without any prefix** (`Product`, `OrderItem`), and keys are `xID` (`Product.productID`), exactly as in the diagrams. A table whose name is an SQL reserved word (`Order`, `User`) is written in double quotes in `schema.sql` and in every DAO statement; the name itself does not change.

## Chapter 5: Design

- 5.1 **Class Design** (`design_classes.txt`), the Model of the backend: 5.1.1 types, visibility and multiplicity; 5.1.2 Table of the transformation from analysis, and revisions; 5.1.3 Table of the main methods and their responsibilities, with the rules that raise an error when broken (`Cart.addItem`, `Product.reserve`, the allowed order transitions as a constant in `Order`). The Model classes of the frontend and the request and response classes of the AI tier are drawn in 5.3 and 5.4. The public methods of every class are compared with the code in 5.6.3.
- 5.2 **Data Model to Database**: `@output results/vp_ddl.txt`, an excerpt of the DDL that VP's ORM generator really wrote from `vpp/data_model.vpp`; Table from the generated script to `backend/db/schema.sql` (what was added by hand, and why); `@listing` of one table of the schema; `@output results/db.txt`, the generated database read back with SQL (`report/dump_db.py`).
- 5.3 **Layers**, one diagram and one subsection per tier, only downward «use»:
  - 5.3.1 Frontend (`design_layers_frontend.txt`): `<app>.view`, `<app>.controller`, `<app>.api`, `<app>.model`; the route files of `src/app/` only hand over to a View class.
  - 5.3.2 Backend (`design_layers_backend.txt`): `<app>.controller`, `<app>.dao`, `<app>.model`; the abstract DAO and one DAO per table group; the AI client adapters sit in the controller layer.
  - 5.3.3 AI service (`design_layers_ai.txt`): `<app>_ai.controller`, `<app>_ai.dao`, `<app>_ai.model`; the base `DAO` holds `loadModel` (lazy, once, under a lock) and `modelVersion`.
  - 5.3.4 Table of layer responsibilities for the three tiers, and where the concrete classes are chosen (`createContainer()`, `AppConfig`, `createApp()`), with the «use» dependencies shown as constructor parameters.
  - 5.3.5 Concurrency and transactions: SQLite allows one writer, so the connection pool holds one connection and a transaction opened on the controller method (`@Transactional`) makes concurrent checkouts queue; the checkout runs in one transaction, stock can never go negative, a repeated request with the same idempotency key does nothing twice, and a total confirmed by the customer is compared again before the order is made. An outside call (to the AI service) happens between transactions, never inside one.
- 5.4 **Borders between the Tiers** (`design_borders.txt`: the request and response classes of both borders). These are fixed here, before any test, and every later chapter follows them.
  - 5.4.1 Frontend ↔ backend: Table of routes (route, method, request fields, response fields, errors, use case).
  - 5.4.2 Backend ↔ AI service: the same Table, including `GET /health`, which answers `status` and the `modelVersion` of each model. JSON fields equal the attribute names of the model classes (camelCase).
  - 5.4.3 Errors have one shape: Table of codes (`code`, `message`, the data the client needs, the status code), with `AI_UNAVAILABLE`, `MODEL_UNAVAILABLE` (503, only for a model that cannot load or run), a bad input (400) and any other exception (500, not renamed to hide a bug).
  - 5.4.4 The rules of the borders (the frontend never knows the AI address, the AI never knows the frontend, no shared code or database file, the backend starts every call to the AI) and how `check_boundaries.py` enforces them.
- 5.5 **Sequence Diagrams** (`seq_*.txt`): one per main flow of the slice, with lifelines from the View through the API client, across the HTTP border to the backend Controller and DAO, and across the second border to the AI service when the flow uses it. They include the AI request with its fallback (an `alt` fragment) and show that the AI call is outside the transaction. Every call in a sequence diagram is a real call in the code, between the same classes, in the same order, with the same alternative flows (the AI-down branch included). Each diagram is followed by the steps, and each step names its method with `{{Class.ext::Class.method}}`, so the report cannot name a method that does not exist.
- 5.6 **Code Generated from the Design and Checked against It**:
  - 5.6.1 Table of technology mapping (View, Controller, API client, DAO, Model, database, tests) for the three tiers.
  - 5.6.2 The skeleton: `gen_skeleton.py` makes the tree of the three tiers from the diagrams (classes, method signatures that throw "not implemented", `schema.sql`); `@output results/skeleton_tree.txt` and a Table of how a model class appears in Java, TypeScript and Python (names unchanged). If the course requires the output of VP's Instant Generator, add `@output results/vp_instant_<Class>.txt` for the backend Model classes (kept in `vpp/generated/`) and a Table of what VP writes, what the delivered code has, and why it differs.
  - 5.6.3 Checking code against diagrams: `@output results/check_names.txt` (class, method, attribute, table and column names equal the diagrams, character for character, in all three languages) and `@output results/check_boundaries.txt`; why camelCase is kept even in Python (`encodeImage`, not `encode_image`); the helpers not drawn (private helpers, exception classes, the database seeder) and why; a Table of the public methods against the diagrams (class, method, parameters, return type, visibility, in the diagram, in the code): `check_names.py` compares names, parameter names and order, and visibility, and the types and return types are compared by hand once per feature; every difference is a change of the diagram, the code and the report together.

## Chapter 6: Implementation

6.1 Prototype Overview: Table of the stack with versions (Next.js, Java 21+, Spring Boot 3, Python 3.11+, SQLite), the project structure, how to run (`run.exe` calls the script for the operating system in `run/` and starts the AI service on 8000, then the backend on 8080, then the frontend on 3000, all in one console showing the output of all three), how to run the tests of each tier, repository link.

6.2 Demo Setup and Data: the demo customer and accounts, which exist only in the seed data (`DatabaseSeeder`, run with a flag and not at normal start); the first-use model download and its size.

6.3 Development Process: Tests First: Table of the five steps (design and skeleton; the complete tests written; stop and ask; implement until the approved tests pass; changes go back to the tests) and what each produced in this project, with the approved test list as evidence.

Then **one section per feature of the slice**, built the same way:
- what the feature does and in which steps;
- `@listing` of the methods **tier by tier in the order of the request**: View, Controller and API client in the frontend; Controller and DAO in the backend; Controller and DAO in the AI service when the feature uses it; and the model rule that decides;
- one excerpt of the layer diagram **per tier involved**, with the classes of the feature (`excerpt_<feature>_<tier>.txt`, a smaller description with the same names);
- a real screenshot with numbered marks tied to methods and requirements;
- an alternative flow with its own screen or response: an invalid input, a changed price, a declined card, and, for a feature that uses the AI, **the AI down** (the fallback result or `AI_UNAVAILABLE`).

Then **Testing** (the Table of all tests links each test to its use case):
- Table of the scenarios and what must be true afterwards; the Table of the two levels of testing below.
- Unit tests: model rules, controller logic with the DAOs mocked, DAOs against a temporary SQLite file, and in the AI service each controller with fake DAOs and each DAO with a small fixed input.
- Integration tests: the backend with MockMvc or `TestRestTemplate`, a database rebuilt from `schema.sql` and the seed before every test, and a fake AI server with an "off" switch; the AI service through `createApp()` with fake DAOs; one slow test per model with the real model.
- Flow tests at the backend API (integration tests), one per main and alternative flow of the specified use cases, named after what they prove, a business rule refusing bad input, two customers competing for the last units (exactly one wins), and "the AI is down" for every use case that uses the AI.
- Table of all tests (tier, class, test name, use case, what it proves); `@listing` of the most telling tests; `@output results/maven_test.txt` and `@output results/pytest.txt`; `@output results/timing.txt` from `report/measure_time.py` for the response-time requirements, called an indication and not a load test.
- Frontend tests are written only if the user asked for them; if there are none, the limits section says so.
- Each test carries the ID of its use case (`@Tag("UC06")` in JUnit, a marker `uc06` in pytest), so that the Table of all tests is made from the code.

The two levels of testing, in one Table with the evidence of each:

| Level | What it is in this project | Evidence |
|---|---|---|
| Unit | model rules, controllers with mocked DAOs, DAOs on a temporary SQLite file, and in the AI tier the controllers with fake DAOs and the DAOs with a small fixed input | `maven_test.txt`, `pytest.txt` |
| Integration | MockMvc or `TestRestTemplate` with a database rebuilt from `schema.sql` and the seed and a fake AI server, including the flow tests (one per main and alternative flow); `httpx` against the app made by `createApp()` with fake DAOs | `maven_test.txt`, `pytest.txt` |

A flow test uses a fake AI, so it does not test the three real tiers together. Only the scripts run on the live system (`measure_time.py`, `capture_screens.py`) use the three real tiers together; they produce measurements and screenshots, not tests, and the report says so.


Last, **Mapping to the Design and Limits**: Table of each feature, its design operations in each tier and its requirements; a Table that checks every FR and NFR against a test, a measurement or a screenshot; and the honest limits of the prototype: the size of the first model download, what happens when the AI service is down, the database with one connection, results ranked in memory, and what is not tested.

Then Conclusion and Future Work, References (real, verifiable sources only), Appendix A: Source Code with `@appendix`.

## Scripts that feed the report

Kept in `report/`, so a reader can run them again; their output goes to `report/results/` and `report/screens/`. They are the only code that may know more than one tier, and they only call HTTP addresses.

| Script | Produces | Used in |
|---|---|---|
| `dump_db.py` | the database read back | 5.2 |
| `evaluate_search.py` | quality of the AI function and the values of the tuned thresholds | 3.5 |
| `measure_time.py` | response times through the backend | Chapter 6, Testing |
| `capture_screens.py` | screens of the Next.js frontend with numbered red marks (Playwright on the installed Edge) | Chapter 6, features |
| `render_svg.py` | the printed figures from the diagram descriptions | all figures |

## Checks before the report is finished

- Every name in a figure, a Table or a listing equals the name in the diagrams and in the code (`check_names.py` is clean or its warnings are explained).
- Every FR and NFR leads to a use case; every specified use case leads to a class in 2.1, a method in a tier in 5.x, a route in 5.4 where it crosses a border, a screen in Chapter 6 and at least one test.
- Every use case that uses the AI has its "AI is down" flow in 1.11.5, in the sequence diagram of 5.5, in the feature section of Chapter 6 and in a test.
- Tables are named after their class without a prefix, keys are `xID`, and reserved words are quoted.
- Every figure and Table has a caption with its number and is mentioned in the text; every listing and output exists in the project and is the real one.
- Numbers (Success@1, response times) appear only if a script kept in `report/` computed them.
- Every element of the diagrams exists in the code or the report says why not, and every part of the code that matters to the design is in the diagrams and in the report.
- The chapters and sections of this file are all present, and the chain from problem to test has no gap.

Cite only what exists, and do not invent results: quality numbers such as Success@1 appear only when you really computed them with a script kept in the project.
