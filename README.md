# BrowserBridge

Open-source, job-based browser automation for AI assistants using GitHub Actions and Playwright.

## Quick start

Fork this repo or run locally: `pip install -r requirements.txt`, `python -m playwright install chromium`, then `python bridge.py`. On GitHub, edit jobs/request.json on main or start Actions → BrowserBridge → Run workflow.

**Public repository warning:** job inputs, logs, screenshots and artifacts can be public. Never submit passwords, tokens, private URLs, personal data or signed download URLs. Use a separate private copy (not a fork) for non-public work, but even there this version is intended for public, read-only sites, not account logins.

## Visible Chromium mode (2.1)

Set `"browser_mode": "visible"` at the top level of a job, alongside `id` and `steps`. The GitHub Pages editor also offers a mode selector. The default (`headless`) preserves the old behavior. Visible mode launches actual headed Chromium inside an isolated 1440 × 1000 Xvfb desktop on Linux and saves an extra `browser-NN.png` for each step, including the native tab strip and address bar. `step-NN.png` remains the page-only screenshot; click coordinates refer to the webpage, not the desktop. For local visible runs install Xvfb and Pillow (included in requirements). This is a screenshot mode, not a remote live desktop. Public-job and network restrictions still apply.

## Job protocol

A job has an id and an ordered steps array (max 40). Example: see jobs/request.json. Supported actions:
- open: url (public HTTPS host, standard port 443)
- click: selector (Playwright locator), or x/y coordinates
- fill: selector, text (public non-sensitive search terms only)
- press: selector, key
- scroll: dy
- back, forward, reload, screenshot, snapshot
- tab: index; new_tab; close_tab
- wait: ms (max 3000)
- download: selector, name (public permitted download)
- assert_text: text

The runner takes a screenshot and a page snapshot after each step; snapshots contain visible text, links and controls. Browser clicks can trigger navigation and open tabs. Use tab with the reported index to switch. Only GET/HEAD network requests are enabled. Forms that require POST, logins, CAPTCHA and protected downloads are not supported. No arbitrary JavaScript or shell commands are accepted as job inputs. Public HTTPS websites no longer require a domain allowlist. Browser and job downloads use a local outbound proxy that resolves and connects only to checked public IP addresses. Private, loopback and reserved destinations remain blocked. Respect site terms and asset licenses; do not bypass restrictions.

## Chat connector usage

1. Read jobs/request.json and its blob SHA using GitHub fetch_file.
2. Update the job with a new unique id using update_file, keeping the resulting commit SHA.
3. Query fetch_commit_workflow_runs with event push; inspect job logs and artifacts. If no run appears, manually dispatch in Actions.
4. Read BROWSERBRIDGE_RESULT from logs; download browserbridge-result via GitHub. Results include result.json, per-step PNG and JSON files, and optional files/ and assets.zip.
5. For a follow-up, replay previous steps with new steps appended. Jobs use a fresh browser; replay is not a persistent session and can diverge on dynamic pages. Screenshots are artifacts, not guaranteed directly viewable inside every chat connector. A user can download them from the run page.

The public repository is a software project and demonstration, not an unrestricted public browsing service. Only authorized repository writers can trigger runs. No secret inputs or credentials required. GitHub Actions availability and quotas apply. MIT license for the code; downloaded assets retain their own licenses.

## Optional GitHub Pages editor

Enable Settings → Pages → Deploy from a branch → main → /(root) → Save. The static index.html provides a visual job builder, clipboard copy and JSON export. It does not expose a token or directly trigger workflows. Commit the generated JSON to jobs/request.json in your own repository to run it. Fork users should use their own repository's job and Actions pages; the default UI links point to the upstream demonstration repository.

## Documentation / Anleitungen

- [Deutsch – Info_DE.txt](Info_DE.txt)
- [English – Info_EN.txt](Info_EN.txt)


## Direct file downloads (new)

Use `{"action":"download_url","url":"https://example.com/asset.glb","name":"asset.glb"}` with a real, authorized public direct file URL on a public HTTPS domain. A separate HTTP GET without browser cookies checks redirect targets, rejects HTML responses, enforces the byte budget while streaming and checks GLB header/length. Click-based downloads remain available. Snapshots now capture up to 200 controls, prioritizing the main content. Open a page first for a meaningful screenshot.

## Version 2.0

40 steps per job, 10 downloads, 250 MiB total saved downloads, 5 tabs, 15-minute workflow timeout. Direct downloads are bounded during transfer; click downloads are checked after retrieval. Existing job format remains compatible. New actions:

- `click_role` (role, name), `click_text` (text): exact accessible-name/text matching; ambiguous matches fail.
- `hover`, `check`, `uncheck`, `scroll_to`, `inspect`, `extract`, `screenshot_element`: selector.
- `select`: selector, value; `wait_for`: selector, ms (1–15000).
- `links`, `screenshot_full`: no additional fields.
- `optional: true` on any step records an error as a warning and continues; inspect warnings even when overall ok is true.

Extract/inspect/links return structured text, links, selected values and viewport coordinates (up to 100 matches or 200 links); result files extract-NN.json. Full-page and element screenshots are capped at 3000×16000 pixels. diagnostics.json records up to 100 browser errors. All snapshots and artifacts remain potentially public. No logins, arbitrary JavaScript, protected sources or write requests. The domain allowlist was subsequently removed for public HTTPS browsing; existing read-only restrictions remain. The separate v2 test workflow runs on code changes, leaving jobs/request.json untouched; ordinary jobs still trigger via a commit to that file. See jobs/selftest.json for an example. No persistent session.
