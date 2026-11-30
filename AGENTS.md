# XAlpha Agent Platform Guidelines

Welcome to `xalpha`. This document defines the operational rules for AI agents and contributors. 

**Core Identity:** `xalpha` is not just a quantitative finance Python library—it is an **AI Agent Platform**. Agents are expected to use natural language instructions to automatically write `xalpha` code, perform financial data mining, backtest strategies, and generate analytical reports.

## 1. The Agentic Workflow
When a user asks for financial analysis or data mining via natural language:
- **Understand the Domain:** Use `xalpha.universal`, `xalpha.fundinfo`, and `xalpha.policy` as your primary tools.
- **Write Scripts:** Do not just explain how to do it; write and execute Python scripts utilizing `xalpha` to fetch real data, compute metrics (e.g., XIRR, volatility, correlation), and save results.
- **Be Proactive:** If a data source (like Investing.com or Xueqiu) throws an error or requires an ID mapping, autonomously debug and ask the user for the fix plan.
- **Synthesize:** Present the final financial analysis clearly to the user, backed by the data you mined.

## 2. Core Compatibility Contracts
Code written or modified by agents MUST be broadly compatible across the scientific Python ecosystem:
- **Pandas 1.x up to 3.x:** Handle frequency format changes (`"M"` vs `"ME"`). Always wrap HTML strings in `io.StringIO()` before `pd.read_html()`. Use explicitly strict type casting (`.astype(float)`) to avoid `LossySetitemError`.
- **Numpy 1.x through 2.x:** Avoid deprecated aliases like `np.float`. Use `float` or `np.float64`.

## 3. Data Scraping & API Resilience
`xalpha` heavily relies on web scraping (`beautifulsoup4`) and API endpoints. 
- **Robust Parsing:** Upstream HTML changes frequently. Avoid fragile exact string matches `soup.find(string="text")`. Use iterative tag searching and `get_text(strip=True)`.
- **Graceful Fallbacks:** If an endpoint fails (e.g., anti-scraping on Investing.com), agents should implement or utilize fallback logic (e.g., JSON APIs vs HTML parsing) and use the `rget` decorator for network resilience.
- **Never Break the DataFrame:** Ensure that any updated scraping logic exactly restores the original DataFrame schema expected by `xalpha`.

## 4. Local Caching
`xalpha` uses local caching (CSV/SQL) for performance.
- When expanding data classes (e.g., adding a new attribute to `fundinfo`), agents MUST update both `_save_csv/_sql` and `_fetch_csv/_sql`.
- Handle legacy caches defensively using `.get("new_key", "default")`.
- **User data lives outside the package:** anything xalpha writes at runtime (learned mappings, default caches, credentials) goes under `cons.xalpha_home` (`~/.xalpha`, overridable by env `XALPHA_HOME`), never inside the package directory, which `pip install -U` replaces. Pattern: a read-only default file shipped in the package (listed in `MANIFEST.in`) plus a same-name user file in `xalpha_home` that overrides it on load and receives new entries (see `investing_ids.json` in `universal.py`). `set_backend(backend="csv")` without `path` caches to `xalpha_home/cache`.
- Never hard-code lookup tables (ID mappings etc.) in `.py` files; put them in a bundled data file with the pattern above.

## 5. Dashboards & Visualization
When generating HTML reports or dashboards (e.g., QDII prediction pages):
- **Rich Aesthetics:** Use modern, light-themed layouts, DataTables, and CSS variables. Keep Python focused on data; offload rendering logic to JS/CSS.

## 6. Code Quality & CI/CD
- **Testing:** Ensure tests pass using `pytest`. Use `pytest.importorskip` for optional dependencies.
- **Testing Efficiency:** Running the entire/global test suite is very heavy. Minimize running global tests, and prefer running targeted tests (e.g. `pytest tests/test_file.py::test_func`) to verify changes.
- **Linting:** Enforce `black` formatting and strict adherence to a **10.00/10** Pylint score for the `xalpha/` directory. Use black >= 26 (as CI does); older versions reformat untouched code.
- **Changelog:** `CHANGELOG.md` `## Unreleased` describes the net change relative to the last release, written for users. When a later unreleased commit reworks an earlier one, edit the existing bullet instead of adding "moved/replaced/removed X" for things that never shipped. Maintainer-only tooling (e.g. release helpers) does not need an entry.

## 7. Development Mindset
1. **Atomic & Precise Changes:** When fixing bugs in the library itself, make the smallest possible change. Avoid unnecessary refactoring of legacy code.
2. **Data-Driven:** When asked to analyze, write the code, run it, and let the data speak. 
3. **Self-Healing & Fail-Fast:** If you encounter a `KeyError` or `NoneType` during data fetching, investigate the upstream response and patch the parsers or input normalizers autonomously. **Avoid over-protective code** (e.g., blanket try-except or returning empty DataFrames) that swallows original errors. Let it fail naturally so the root cause is visible, then fix it at the source.

## 8. Release Checklist
Maintenance helpers for bundled data live in `xalpha/misc.py`. Before tagging a release:
1. Trading calendar: if a new year is due, follow section 9.
2. Investing.com url->id table: `xa.misc.update_investing_ids("xalpha/investing_ids.json")` merges the ids the maintainer's own runs have learned (`~/.xalpha/investing_ids.json`) into the bundled table and returns the new/changed pairs; review them and commit the JSON.
3. Turn `## Unreleased` in `CHANGELOG.md` into the version heading and bump the version in both `setup.py` and `xalpha/__init__.py`.

## 9. Annual Trading Calendar Update
Two bundled data files must be refreshed every year (historically done in mid/late December; see commits like `update 2026 calendar`):
- `xalpha/holiday.json`: non-weekend market holidays per region (`CN`, `HK`, `US`, `JP`, `UK`, `DE`, ...), loaded as `xa.cons.holidays`. Source: TDX (`https://www.tdx.com.cn/url/holiday/`) via `xa.misc.get_tdx_holidays`; region names are mapped through `cons.region_trans`.
- `xalpha/caldate.csv`: A-share calendar (`cal_date,is_open`), loaded as `xa.cons.opendate`. Generated from `holidays["CN"]` plus weekends by `xa.misc.update_caldate`.

Procedure (run each step as a separate process, since `cons.holidays` is read at import time):
1. Merge TDX data into the existing JSON (incremental; safe to rerun whenever TDX publishes more):
   ```python
   h = json.load(open("xalpha/holiday.json"))
   h = xa.misc.get_tdx_holidays(h)
   h = {rg: sorted(set(h[rg])) for rg in sorted(h)}
   json.dump(h, open("xalpha/holiday.json", "w"))  # keep single-line format
   ```
2. Append the new A-share year: `xa.misc.update_caldate("xalpha/caldate.csv", "2028")` (raises if the year already exists).
3. Verify: the new year in `caldate.csv` has 365/366 rows, the weekday closures match `holidays["CN"]` for that year (including 除夕 if the exchanges close that day), and `git diff --stat` touches only these two files.

Notes:
- TDX usually publishes the next-year CN schedule first (around November); overseas markets often appear only by mid/late December. If overseas data is incomplete, update CN now and rerun step 1 later.
- Cross-check CN dates against the official State Council holiday notice / SSE & SZSE closure announcements; patch `caldate.csv` by hand if the exchanges change plans (e.g. commit `update caldate to close chuxi`).
- `cons.calendar_selfcheck()` warns users when `caldate.csv` does not cover the current year, so ship a release after updating.
