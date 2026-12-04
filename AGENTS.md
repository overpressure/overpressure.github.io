# AGENTS.md

**overpressure/overpressure.github.io** is [overpressure.org](https://overpressure.org), the landing page of
[overpressure](https://github.com/overpressure/overpressure): what the project is, the app's download for each
system, the headsets and where to ask. One static page in `page/`, filled in by `landing/build.py` with the newest
release from GitHub and deployed to GitHub Pages by the Pages workflow. How it works: [README.md](README.md).

The project's rules for issues, documents, code and changes:
[conventions](https://github.com/overpressure/overpressure/blob/main/docs/develop/conventions.md).

## Setup and commands

Python 3.12 or newer through [uv](https://docs.astral.sh/uv/), from the repository root
([building it](README.md#building-it)):

```sh
uv run python -m landing --out _site                   # from GitHub's API (GH_TOKEN raises its rate limit)
uv run python -m landing --data site.json --out _site  # from an earlier build's data, offline
uv run python -m http.server -d _site 8000             # look at it on http://localhost:8000
uv run python -m unittest                              # the tests, against fake releases
uv run ruff format --check . && uv run ruff check . && uv run ty check
python OVERPRESSURE/scripts/check-docs.py --repo .              # links, AGENTS.md; OVERPRESSURE: a checkout of it
python OVERPRESSURE/scripts/check-private.py --repo . --history # nothing private in any commit
```

## Layout

- `page/`: `index.html` (the text), `style.css` (the app's colours, Inter, tiles, dark and light), `download.js`
  (the visitor's system first), `assets/` (icons, fonts, the logo and headset drawings, the app's screenshots).
- `landing/build.py`: the release and the headsets' state filled into the page. `headsets.json`: the headsets in
  the page's order. `tests/`: unittest.
- `.github/workflows/pages.yml`: tests on a pull request; build and deploy on `main` and hourly when the page's
  data changed. `_site/`: the build's output, ignored.

## Hard rules

- **Copies stay copies:** the logo and the headsets' drawings come from
  [overpressure/brand](https://github.com/overpressure/brand) and overpressure's app; a change goes there first.
- **Downloads link to the release's files on GitHub**, never into this repository. The page offers the newest
  stable release, and the newest beta only while there is none, saying so.
- **The page works without JavaScript** and on a phone: every system listed alike.

## Testing policy

Tests are a maintenance liability unless they provide meaningful regression protection.

- Write the minimum number of tests necessary to verify meaningful behavior.
- Test behavior and contracts, not implementation details.
- Do not test static text, labels, constants, styling, or hardcoded configuration unless explicitly required by a
  specification.
- Do not write tests asserting the absence of intentionally removed features, files, functions, or fields unless
  their absence is an active security or compatibility requirement.
- Remove obsolete tests when their corresponding functionality is intentionally removed.
- Do not test private helpers, trivial getters, or framework functionality without a concrete reason.
- Do not duplicate coverage already provided by existing tests.
- Do not reproduce production logic inside test assertions.
- Do not add tests solely to increase coverage metrics.
- Prefer extending or consolidating existing tests over creating new ones.
- Never remove or weaken tests merely to make a failing build pass.

Before adding a test, answer:

1. What concrete regression would this test detect?
2. Would this regression matter to a user or system consumer?
3. Is this behavior already covered?
4. Would the test survive a behavior-preserving refactor?

If a test cannot be justified, do not write it. Adding zero tests is an acceptable outcome. Before completing a task,
review all new and modified tests and remove unnecessary, redundant, brittle, or obsolete assertions.

## Changes

A branch and a pull request against `main`, titled as a conventional commit; merged by rebase or squash once `ci`
(tests, lint, links, private data) passes and the code owners approved
([conventions](https://github.com/overpressure/overpressure/blob/main/docs/develop/conventions.md#changes)). A
merge deploys at once; every hour the workflow rebuilds and deploys when a release or a headset changed.
