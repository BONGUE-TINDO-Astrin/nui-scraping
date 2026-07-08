# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

Python desktop application that automates lookup of NIU (Numéro d'Identifiant Unique — Cameroon tax ID) values from the DGI teledeclaration portal (`teledeclaration-dgi.cm`). Given an Excel file with `nom` (and optionally `datenaissance`) columns, it drives a real Chromium browser via Playwright to search each person on the site, scrapes the resulting NIU, and writes an enriched Excel file back out. The UI is a Tkinter/ttk desktop window with start/pause/stop controls, live stats, and a scrollable log.

The app is meant to be frozen into a standalone Windows installer (see `build.ps1` / `installer.iss`) so it runs on any machine with no Python or dependency installation required by the end user.

## File layout

- `nui-scraping.py` — entry point. Sets `PLAYWRIGHT_BROWSERS_PATH` (when frozen) before anything else, then builds the Tkinter root and `DGIScraperProApp`. Keep this file thin; it exists mainly to guarantee the browsers-path env var is set before any module imports `playwright.sync_api`.
- `config.py` — `DEFAULT_CONFIG` (selectors/timeouts/URL), `load_config()` (merges an optional `nui_scraping_config.json` sitting next to the script/exe on top of the defaults), `STATUTS_DEJA_TRAITES_EXCLUS`.
- `scraper_engine.py` — `NIUScraperEngine`, the Playwright-driving logic. Has no Tkinter dependency; talks to the UI only through callbacks (`log`, `should_stop`, `should_pause`), which makes it usable/testable without a display.
- `ui.py` — `DGIScraperProApp`, the Tkinter UI. Owns the `NIUScraperEngine` instance and the background thread, and is the only place that touches Tkinter widgets.
- `build.ps1` — reproducible build: fresh venv, installs `requirements.txt` exactly, runs PyInstaller, then runs `playwright install chromium` straight into `dist\browsers` using that same venv. See "Playwright/Chromium version pinning" below for why this matters.
- `installer.iss` — Inno Setup script that packages `dist\NUI-Automate.exe` + `dist\browsers\` into a Windows installer with Start Menu/desktop shortcuts and an uninstaller.

## Running / building

```bash
python nui-scraping.py
```

Dependencies are pinned in `requirements.txt` (`playwright==1.61.0`, `pandas==3.0.3`, `openpyxl==3.1.5`, etc.). Playwright's Chromium must be installed once via `playwright install chromium` for local dev.

To produce a distributable installer: run `build.ps1` (produces `dist\NUI-Automate.exe` + `dist\browsers\`), then compile `installer.iss` with Inno Setup (`iscc installer.iss`).

There are no lint or automated test commands configured for this project.

## Architecture

- **UI / threading** (`ui.py`): `start_processing` validates the selected Excel file (must have a `nom` column), then spawns `run_scraper` on a background `threading.Thread` so the Tkinter mainloop stays responsive. Pause/stop are cooperative flags (`pause_requested`, `stop_requested`) polled inside `NIUScraperEngine.process`'s per-row loop — there's no thread cancellation. `log()` and `update_stats()` are callable from any thread: they always marshal the actual widget update onto the main thread via `root.after(0, ...)`, since Tkinter widgets must only be touched from the main thread.

- **Scraping engine** (`scraper_engine.py`): `NIUScraperEngine.process()` launches a Chromium context, logs into the portal with retry (`connect()`, using `MAX_RETRY_CONNEXION`), then iterates the DataFrame. For each row, `search_niu()` fills the name/date fields, clicks search, and tries two result strategies in order: (1) a direct NIU field (`SEL_RESULTAT_NIU`), (2) a fallback link in a "neighbors" results table (`SEL_RESULTAT_VOISIN`) when the direct field doesn't populate in time. After each search it clears the form fields via `page.evaluate` JS to avoid stale state leaking into the next row. If the first full-name search fails, `process()` retries once with just the first two words of the name. Rows whose `NIU` column already holds a real value (not `NON TROUVÉ`/`ERREUR`/`NOM MANQUANT`/empty — see `STATUTS_DEJA_TRAITES_EXCLUS` in `config.py`) are skipped, so relaunching a partially-processed file doesn't redo completed work.

- **Date normalization** (`scraper_engine.py`): `to_french_date(val, best_effort=False)` is the single place that converts whatever pandas/Excel produced (`Timestamp`, ISO string, French `JJ/MM/AAAA`, etc.) into `JJ/MM/AAAA` strings — critical because DGI's date field expects French format and pandas silently reformats dates when reading/writing Excel. `normalize_date()` (used before searching) and the export path in `ui.py`'s `save_excel_safe` (`best_effort=True`, adds a last-resort `pd.to_datetime` attempt) both call into it — don't reintroduce a second copy of this logic.

- **Output files** (`ui.py`): `generate_unique_output_path` derives an output filename (`<name>_ENRICHI.xlsx`, incrementing `_R1`, `_R2`, ... if a file already exists) so reruns never overwrite prior results. `save_excel_safe` writes the enriched DataFrame periodically (every `auto_save_interval` rows) and once more at the end, so a crash mid-run doesn't lose completed work.

- **Config file override** (`config.py`): `load_config()` reads an optional `nui_scraping_config.json` next to the script (or the exe, in frozen mode) and merges it over `DEFAULT_CONFIG`, so selectors/timeouts can be tweaked in the field (e.g. if DGI changes their markup) without a rebuild.

## Playwright/Chromium version pinning (important)

Each version of the `playwright` pip package expects one specific Chromium build revision. If the `browsers/` folder shipped next to the exe doesn't match the `playwright` version bundled inside that exe, launching fails with a "browser not found"-style error — this is the actual cause behind "navigateur introuvable" reports in the field (not Windows updates, which don't touch this bundled, isolated Chromium). `NIUScraperEngine._check_browser_available()` turns that failure into a clear `BrowserNotFoundError` instead of a raw Playwright stack trace.

The fix is at the build level, not runtime: **always regenerate `browsers/` in the same build pass as the exe**, from the same venv (this is exactly what `build.ps1` does — never hand-copy a `browsers` folder from a different environment/version into a build).

## Key things to know when modifying

- Selectors, timeouts, and retry counts live in `DEFAULT_CONFIG` (`config.py`) — prefer changing values there (or via `nui_scraping_config.json`) over hardcoding new ones inline.
- The site interaction is stateful per-row: the "clear fields" JS block at the end of `search_niu` must run even on the fallback/no-result path, or subsequent searches will read stale values.
- `datenaissance` and `nom` are the only expected input columns; `NIU` is created if missing and always the output column.
- `scraper_engine.py` must stay free of Tkinter imports — it's what makes it possible to reason about/test the scraping logic without a display.
