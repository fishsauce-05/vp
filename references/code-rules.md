# Code rules

The code exists to prove the design, so a reader should be able to hold the layer diagrams in one hand and find every box and method in the code.

Design and code stay equal in both directions: every element of the diagrams exists in the code, or the report says why it does not; every part of the code that matters to the design is in the diagrams and in the report.

The system is built as **three separate tiers in three languages**: a Next.js frontend, a Java Spring Boot backend and a Python AI service. The tiers meet only at HTTP APIs. This is the biggest rule in this file: every other rule is read inside one tier.

## Stack

| Tier | Folder | Language and framework | Talks to |
|---|---|---|---|
| Frontend | `frontend/` | TypeScript, Next.js (App Router), React | the backend API only |
| Backend | `backend/` | Java 21+, Spring Boot 3, Maven (with wrapper) | answers the frontend; calls the AI service |
| AI | `ai/` | Python 3.11+, FastAPI | answers the backend only |

- Database: SQLite through `sqlite-jdbc`, owned by the backend alone. SQL is written with plain JDBC or `JdbcTemplate`, not JPA or Hibernate, so every statement stays visible inside a DAO. The connection pool holds one connection, because SQLite allows one writer and a transaction then runs on the connection that started it; the report states this limit. SQLite needs no server, so the project runs on any machine, and that is what makes real tests and real screenshots possible.
- Tests: JUnit 5, Mockito and Spring Boot Test for the backend; pytest with `httpx` for the AI service.
- CSS, product pictures and other assets live in `frontend/public/`.
- Use something else only when the user asks.

Any AI function runs offline, behind a DAO class of the AI tier (`ImageEncoder`), with no paid key: plain Python or `numpy`, or a small open model downloaded on first use (CLIP for image search). The model loads lazily, once, under a lock, so the first call is slow and later calls are not. The README and the report state the size of any download and the limits honestly.

## The three tiers and their borders

1. **Frontend never knows `ai/`, and `ai/` never knows the frontend.** The frontend's only outside address is the backend URL (`NEXT_PUBLIC_API_URL`). The AI service's address exists only in the backend configuration (`application.properties`). No frontend file contains the AI address, the AI's routes or its field names, and no AI file mentions the frontend, its origin or its pages.
2. **Communication goes through HTTP and JSON only.** No shared code, no shared package, no shared database file between tiers. A screen that needs an AI result calls the backend, and the backend calls the AI service. The backend starts every call to the AI service; the AI service never calls the backend, so anything it needs arrives in the request.
3. **The AI computes, the backend decides.** The AI service is stateless: it takes data in a request and returns a result (a vector, a label, a text, a transcript) and the version of the model that made it (`modelVersion`). It holds no business data and has no database. The backend stores AI results, compares and ranks them, applies thresholds and business rules, and decides what the customer sees. When the backend stores AI results (vectors, labels), it keeps the `modelVersion` beside them and has one operation that recomputes them all, because a new model makes the old ones wrong.
4. **The backend owns the data.** Only the backend opens the database. Frontend and AI hold no business data of their own beyond what a request carries.
5. **The borders are fixed in the design first.** The routes, the JSON fields (camelCase, equal to the attribute names of the model classes) and the error shapes of the two borders (frontend ↔ backend and backend ↔ AI) are fixed in the layer diagrams and in the request and response classes before any test is written. A tier is given only the diagrams and classes of the border it talks to. The tests on both sides name the JSON fields and the error shape literally, so a mismatch of a field name shows up in a test and not at run time.
6. **Errors have one shape.** Every API answers an error with a status code and a JSON body (`code`, `message`, and the data the client needs, such as the new total when a price changed). The status code tells the client the kind of failure; it never has to parse text. In the AI service a bad input is a 400 with its own `code`; 503 `MODEL_UNAVAILABLE` is only for a model that cannot load or run; any other exception is a 500 and is not renamed to hide the bug.
7. **Every use case that uses the AI says what happens when it is down.** Either it degrades to something that still works (text search falls back to keyword search) or the backend refuses with the code `AI_UNAVAILABLE` and a message the customer can act on. This is written in the use case, the backend implements it, and a test proves it. The backend uses a short connect timeout (a few seconds) so a missing service is noticed at once, and a long read timeout, because the first call loads the model.
8. **An outside call happens between transactions, never inside one.** The backend calls the AI service outside any database transaction.
9. **Every AI service has `GET /health`**, which answers `status` and the `modelVersion` of each model.
10. **Tuned numbers are configuration.** A threshold or margin that was measured (minimum similarity, for example) lives in `application.properties`, not in code, and the script that measured it is in `report/`.

## Structure: layered MVC with DAO, in every tier that has a back end

```text
code/
  frontend/                       Next.js, TypeScript
    src/app/                      route files only (page.tsx, layout.tsx): thin, they render a View class and nothing else
    src/view/                     View: one class per screen or component; rendering, no business rules
    src/controller/               Controller: one class per use case on the client (input checks, state, calls the api layer)
    src/api/                      API client classes: the only place that calls fetch, one class per backend resource
    src/model/                    Model: domain classes and their rules; imports nothing above it
    public/                       CSS, pictures
    tests/
    package.json  .env.example
  backend/                        Spring Boot, Java
    src/main/java/<app>/controller/   Controller: REST endpoints (@RestController), use case logic, transactions, query objects, AI client adapters
    src/main/java/<app>/dao/          DAO: an abstract DAO base and one DAO per table group; the only classes with SQL
    src/main/java/<app>/model/        Model: domain classes and their rules; imports nothing above it
    src/main/resources/               application.properties
    src/test/java/<app>/              unit/ and integration/
    db/schema.sql  db/app.db
    pom.xml
  ai/                             Python: one module, layered like the backend
    <app>_ai/controller/          Controller: FastAPI endpoints and the use case logic of the AI function
    <app>_ai/dao/                 DAO: an abstract DAO base and one DAO per model or resource; the only classes that load or run a model file
    <app>_ai/model/               Model: typed request and response classes, rules on the data, errors; imports nothing above it
    main.py                       createApp(): the one place where the concrete DAOs are chosen
    tests/                        unit/ and integration/
    requirements.txt
  run/                            starts all three tiers on any operating system
    run.c                         C source: checks the operating system and runs the matching script, nothing else
    run.bat                       Windows
    run.sh                        Linux
    run.command                   macOS (can be double-clicked in Finder)
  run.exe                         built from run/run.c, at the root of code/: the one file a user starts
  README.md
```

`<app>` is the system's name in lower case. The packages of each layer diagram are the folders above, so `gen_skeleton.py` makes exactly this tree for all three tiers.

### Generate and verify the code tree

Use one layer description per tier and the shared class description as the skeleton inputs:

```bash
python scripts/gen_skeleton.py design/design_layers_frontend.txt design/design_layers_backend.txt design/design_layers_ai.txt design/design_classes.txt code
```

The generated tree contains the classes and signatures from the diagrams, without feature logic. Build `code/backend/db/schema.sql` from the physical data model and keep its constraints aligned with the business rules. From the project root, run both checks and resolve errors before writing the report evidence:

```bash
python scripts/check_names.py code code/backend/db/schema.sql design/*.txt
python scripts/check_boundaries.py code
```

Save the final check output in `report/results/check_names.txt` and `report/results/check_boundaries.txt`; explain any remaining warnings.

Dependencies go only downwards inside a tier:

- Frontend: View → Controller → API client → Model.
- Backend: Controller → DAO → Model.
- AI: Controller → DAO → Model.

The AI tier has no database, so its DAO layer plays the same part as the backend's: it is the only layer that touches the outside resource, which here is a model file, a data file or an engine. The base `DAO` of the AI tier holds `loadModel` (lazy, once, under a lock) and `modelVersion`; each model gets one DAO that extends it (`ImageEncoder`, `SpeechToText`).

One class per file, with the file named after the class (`SearchController.java`, `SearchController.ts`, `ImageEncoder.py`). The backend base `DAO` holds `getConnection`, `executeQuery`, `executeUpdate`, and a transaction is opened with Spring's `@Transactional` or a `TransactionTemplate` on the controller method, so one transaction spans every DAO used in it.

## Running: the `run/` folder and `run.exe`

- `run/` holds one start script per operating system: `run.bat` (Windows), `run.sh` (Linux) and `run.command` (macOS). All of them do the same thing in the same order: start the AI service on 8000, then the backend on 8080, then the frontend on 3000. The AI service goes first so that stored AI results can be built at once.
- **One console window.** Every script starts the three tiers inside the console that it was started from and opens no other window. The tiers run side by side, and the output of all three appears in that console.
- **Full output.** The scripts do not hide or cut the output of the tiers: everything each tier prints (standard output and standard error) is shown in the console as it comes, so a reader can follow what happens and not only see that it runs. The log goes to the console only; no log files are written.
- `run/run.c` is a single C file whose whole logic is: find out which operating system it was built for (`_WIN32`, `__APPLE__`, `__linux__`), run the matching script with `system()`, and return the script's exit code. On any other system it prints a short message and exits with a non-zero code. It holds no tier knowledge, no ports and no paths beyond the script names. It is the only C file in the project and is outside the object-oriented rules below, because it has no business logic.
- `run.exe` is built from `run/run.c` and sits at the root of `code/` (`gcc run/run.c -o run.exe`). It is started from the root of `code/`. It is kept built in the repository, so a lecturer without a C compiler can still run the system, and it is built again whenever `run.c` changes. On Linux or macOS the file is built as `run.out` (`gcc run/run.c -o run.out`, because a file called `run` would clash with the folder `run/`); the scripts in `run/` can also be started directly.
- `run/` is not a tier: it contains no application code, only the commands that start the tiers. `check_boundaries.py` does not treat it as a tier.

## Names

- Class, method, parameter, attribute, table and column names equal the diagrams, character for character, including camelCase, in all three languages (a Python method is `encodeImage`, not `encode_image`). Tables are named after their class **without any prefix** (`Product`, `Cart`), and keys are `xID` (`Product.productID`). `check_names.py` enforces this across Java, TypeScript and Python, and a difference means changing the code or redrawing, not explaining it away.
- A table name that is an SQL reserved word (`Order`, `User`) is written in double quotes in `schema.sql` and in every DAO statement. The name itself does not change.
- JSON fields of the APIs use the attribute names of the model classes.
- Constructor parameters carry the «use» dependencies of the layer diagram. Choosing the concrete DAOs, adapters and API clients happens in one place per tier: the Spring configuration class `AppConfig` (backend), `createApp()` in `ai/main.py`, and one `createContainer()` in `frontend/src/` (frontend). `createApp()` takes the DAOs as optional parameters, so a test passes small fakes instead of the real models.
- A private helper starts with `_` (Python), is `private` (Java) or is `#private` (TypeScript), so it is free to exist without a diagram. A public helper is shown in the diagram, or the report says it supports a method and why it is not drawn. Exception classes (`model/errors`) and the database seeder are the usual exception, and `check_names.py` lists them as warnings.
- Every public method of a diagram class appears in the code with the same name, the same parameters (names and order), the same return type and the same visibility, and every public method in the code appears in the diagram, except the helpers that the rule above allows. A change to a signature changes the diagram first, then the code, then the report. `check_names.py` compares names, parameter names and order, and visibility; types are compared by hand against the diagram once per feature, at step 4 of the work order.
- Every call shown in a sequence diagram is a real call in the code between the same classes, in the same order, with the same alternative flows, the "AI is down" branch included. The report names each method with `{{Class.ext::Class.method}}`, so that the report build fails when a named method does not exist. A change of flow changes the diagram first.
- `check_boundaries.py` checks the borders: it fails if `frontend/` mentions the AI address or `ai/`, if `ai/` mentions `frontend/` or imports anything from it, or if one tier imports files of another.

## Object-oriented code

- **Frontend:** all logic is in TypeScript classes (View, Controller, API client, Model). React function components are allowed only as a thin shell that creates or receives a class instance and renders what it returns; they hold no business rule, no `fetch`, and no logic beyond layout. Next.js files that the framework requires to export functions (`page.tsx`, `layout.tsx`) only hand over to a View class.
- **AI (Python):** every function lives in a class. There are no free-standing logic functions; the only module-level code is `createApp()` and the entry point. Requests and responses are typed model classes (Pydantic), never a bare `dict`.
- **Backend:** Java is object-oriented by nature, and the same rule holds: a class per diagram box, no static utility classes carrying business rules. The backend reads an AI answer into a typed class (a record), never into a `Map`.

## Behaviour

- Rules belonging to one object live in its model class and raise an error when broken (`Cart.addItem`, `Product.reserve`, the allowed order transitions as a constant in `Order`). Rules protecting data are also constraints in `schema.sql`, so a program error still cannot break them. The frontend may repeat a rule to answer faster, but the backend decides.
- A kind of a thing with its own attributes (a product that is a Watch or Footwear) is a subclass in the model and a table of its own joined by the key; the DAO returns an object of the right kind.
- A checkout-like operation runs in one transaction, stock can never go negative, a repeated request with the same idempotency key does nothing twice, and a total confirmed by the customer is compared again before the order is made.
- Validate input at the backend controller (Bean Validation plus the rules above) and in the AI service's model classes (size, emptiness, format); parameterise every SQL statement (`PreparedStatement` or `?` placeholders); hash passwords with a salted algorithm (BCrypt). Demo accounts and passwords exist only in the seed data (`DatabaseSeeder`, run with a flag, not at normal start).

## Work order: tests first, then the user decides

Features are built in this order, and a step does not start before the one before it is finished.

1. **Design.** The generated skeleton (classes, method signatures that throw "not implemented", `schema.sql`) is made from the diagrams. This is the only code allowed before the tests are approved, and it holds no feature logic.
2. **Write the complete tests.** For every use case, main and alternative flows, write the unit and integration tests described below, before any feature code. Run them once to show they compile and fail for the right reason (the feature is missing, not a typo).
3. **Stop and ask.** Give the user the test list (test name → use case → what it proves) and the result of that run. **Do not write feature code until the user says the tests are approved.** Silence, or approval of something else, is not approval.
4. **Implement.** After approval, write the feature code until the approved tests pass. The approved tests are not edited to make them pass. If a test turns out to be wrong or missing, stop, say so, and ask before changing it.
5. **Changes start again at step 2.** A new feature, or a change that touches the meaning of an approved test, brings new or changed tests back to the user for approval first.

## Tests

The backend and the AI service each have **both** kinds of test, and both are complete before the code exists.

- **Unit tests** check one class alone, with its neighbours replaced by fakes: model rules (`Cart.addItem`, `Product.reserve`, the order transitions), controller logic with the DAOs mocked (Mockito), DAOs against a temporary SQLite file, and in the AI service each controller class with fake DAOs and each DAO with a small fixed input. Fake models make the AI unit tests run in seconds.
- **Integration tests** check classes working together through the real border. In the backend: Spring Boot Test with MockMvc or `TestRestTemplate`, a database dropped and rebuilt from `schema.sql` and the seed before every test, and the AI service replaced by a fake HTTP server that follows the request and response classes of the AI client (WireMock or a small JDK server) and answers with results chosen so that the expected ranking is known in advance. A flag on the fake lets a test switch the AI "off" to prove the fallback. In the AI service: pytest with `httpx` against the FastAPI app built by `createApp()` with fake DAOs, checking the field names and the error shape of each response against the response classes of the AI tier. One test per model may use the real model; it is marked slow and is not part of the quick run.
- One end-to-end flow test (an integration test at the backend API) per main and alternative flow of the specified use cases, named after what it proves (`aChangedPriceIsRefusedWithTheNewTotal`, or in Python `test_an_unreadable_image_is_refused`), plus model tests of the rules. Every use case that uses the AI has a test for "the AI is down".
- Include at least one test of a business rule refusing bad input, and one of two customers competing for the last units (two threads against the backend, exactly one wins).
- Frontend tests are not required by these rules. When the user asks for them, the classes are tested with Vitest and the API client against the response classes of the backend.
- The Chapter 6 tables link each test to its use case. Each test carries the ID of its use case (`@Tag("UC06")` in JUnit, a marker `uc06` in pytest), so that the table of all tests is made from the code.

## Scripts for the report

Keep in `report/` the scripts that produce what the report quotes, so a reader can run them again: `dump_db.py` (the database read back), `evaluate_search.py` (quality of the AI function and the values of the tuned thresholds, calling the running system), `measure_time.py` (response times through the backend), `capture_screens.py` (screens of the Next.js frontend with numbered red marks, through Playwright on the installed Edge). Their output goes to `report/results/` and `report/screens/`. These scripts are the only code that may know more than one tier, and they only call HTTP addresses.

## README

Author, topic, the versions needed (Java, Node.js, Python), how to run on localhost in as few commands as possible (`run.exe` calls the script of the operating system in `run/` and starts the AI service on 8000, then the backend on 8080, then the frontend on 3000; the AI service goes first so that stored AI results can be built at once), how to run the tests of each tier, demo accounts or the demo customer, the project structure, and the limits (size of the first model download, what happens when the AI service is down, the one-connection database, results ranked in memory). It should work for a lecturer who has never seen the project, so try the commands from the README yourself once.