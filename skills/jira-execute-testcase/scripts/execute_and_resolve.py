#!/usr/bin/env python3
"""Add linked Jira Test cases to a Zephyr execution cycle, mark PASS, and resolve via Playwright/Chromium.

Strict rules enforced:
- Only processes linked issues whose Issue Type is strictly "Test" and whose Reporter matches --reporter.
- Optionally inspects a --reference Jira Test issue to mirror its Version, Execution Cycle, Folder, and Resolution.
- Adds each matching test case to the execution cycle and marks ONLY the main test case execution as PASS
  (does not pass individual steps).
- Resolves each test case with --resolution (default: "Verified") AFTER passing execution.
- Prints a structured summary of everything performed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from playwright.sync_api import Page, sync_playwright

load_dotenv()


def save_login_session(base_url: str, storage_state: Path) -> None:
    print(f"Opening Chromium at {base_url} for Jira login...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()
        page.goto(base_url, wait_until="domcontentloaded")
        input("Complete Jira login (including SSO/MFA) in Chromium, then press Enter here to save session...")
        context.storage_state(path=str(storage_state))
        browser.close()
    print(f"Saved Playwright session to {storage_state}")


def inspect_reference_testcase(page: Page, base_url: str, ref_key: str) -> dict[str, str]:
    """Read Version, Execution Cycle, Folder, and Resolution from a reference Jira Test issue."""
    url = f"{base_url.rstrip('/')}/browse/{ref_key}"
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(1500)

    info = {"reference_key": ref_key, "version": "", "cycle": "", "folder": "", "resolution": ""}

    res_el = page.locator("#resolution-val, [data-testid*='resolution']").first
    if res_el.count() > 0:
        info["resolution"] = res_el.inner_text().strip()

    # Inspect Zephyr Test Executions table on the reference test case
    exec_row = page.locator("#zephyr-je-block-executions tr, table[id*='execution'] tbody tr").first
    if exec_row.count() > 0:
        cells = [c.inner_text().strip() for c in exec_row.locator("td").all()]
        # Typical Zephyr Squad columns: Cycle, Folder (optional), Version, Executed By, Status...
        if len(cells) >= 1:
            info["cycle"] = cells[0]
        if len(cells) >= 2:
            info["version"] = cells[1]
        if len(cells) >= 3 and cells[2] not in ("PASS", "FAIL", "WIP", "UNEXECUTED", "BLOCKED"):
            info["folder"] = cells[2]

    return info


def collect_linked_issue_keys(page: Page, base_url: str, target_key: str) -> list[str]:
    """Collect all linked issue keys from the target Jira issue."""
    url = f"{base_url.rstrip('/')}/browse/{target_key}"
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(1500)

    links = page.locator("#linkingmodule a.issue-link, [data-testid*='issue-links'] a[href*='/browse/']").all()
    keys: list[str] = []
    seen: set[str] = set()
    key_pattern = re.compile(r"\b([A-Z][A-Z0-9]+-\d+)\b")

    for link in links:
        href = link.get_attribute("href") or ""
        text = link.inner_text().strip()
        match = key_pattern.search(href) or key_pattern.search(text)
        if match:
            key = match.group(1)
            if key != target_key and key not in seen:
                seen.add(key)
                keys.append(key)
    return keys


def get_issue_metadata(page: Page, base_url: str, issue_key: str) -> dict[str, str]:
    """Return issue_type, reporter, and current status for a Jira issue."""
    url = f"{base_url.rstrip('/')}/browse/{issue_key}"
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(1200)

    issue_type = ""
    type_el = page.locator("#type-val, [data-testid*='issue-type']").first
    if type_el.count() > 0:
        issue_type = type_el.inner_text().strip()

    reporter = ""
    rep_el = page.locator("#reporter-val, [data-testid*='reporter']").first
    if rep_el.count() > 0:
        reporter = rep_el.inner_text().strip()

    status = ""
    status_el = page.locator("#status-val, [data-testid*='status']").first
    if status_el.count() > 0:
        status = status_el.inner_text().strip()

    return {"key": issue_key, "issue_type": issue_type, "reporter": reporter, "status": status}


def add_to_cycle_and_pass(
    page: Page,
    base_url: str,
    issue_key: str,
    version: str,
    cycle: str,
    folder: str,
) -> None:
    """Add test case to Zephyr execution cycle (version/cycle/folder) and set main status to PASS."""
    url = f"{base_url.rstrip('/')}/browse/{issue_key}"
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(1200)

    # Open Zephyr "Add to Test Cycle(s)" / "Execute" action
    add_cycle_btn = page.locator(
        "button:has-text('Add to Test Cycle'), a:has-text('Add to Test Cycle'), #zephyr-je-add-execute"
    ).first
    add_cycle_btn.click()
    page.wait_for_timeout(1000)

    if version:
        version_select = page.locator("select[name='version'], select[id*='version']").first
        if version_select.count() > 0:
            version_select.select_option(label=version)

    if cycle:
        cycle_select = page.locator("select[name='cycle'], select[id*='cycle']").first
        if cycle_select.count() > 0:
            cycle_select.select_option(label=cycle)

    if folder:
        folder_select = page.locator("select[name='folder'], select[id*='folder']").first
        if folder_select.count() > 0:
            folder_select.select_option(label=folder)

    # Confirm adding to cycle / execute
    confirm_btn = page.locator("button:has-text('Add'), button:has-text('Execute'), input[value='Add']").first
    confirm_btn.click()
    page.wait_for_timeout(1500)

    # Mark ONLY the main test case execution status as PASS (do not pass individual steps)
    status_dropdown = page.locator(
        "[id*='execution-status'] select, select[name='status'], button:has-text('UNEXECUTED')"
    ).first
    if status_dropdown.count() > 0:
        tag = status_dropdown.evaluate("el => el.tagName.toLowerCase()")
        if tag == "select":
            status_dropdown.select_option(label="PASS")
        else:
            status_dropdown.click()
            page.locator("li:has-text('PASS'), a:has-text('PASS')").first.click()
    page.wait_for_timeout(1000)


def resolve_issue(page: Page, base_url: str, issue_key: str, resolution: str) -> None:
    """Resolve the Jira Test issue with the specified resolution (e.g., Verified)."""
    url = f"{base_url.rstrip('/')}/browse/{issue_key}"
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(1000)

    resolve_btn = page.locator(
        "a:has-text('Resolve Issue'), button:has-text('Resolve'), a:has-text('Resolve')"
    ).first
    resolve_btn.click()
    page.wait_for_timeout(1000)

    res_select = page.locator("#resolution, select[name='resolution']").first
    if res_select.count() > 0 and resolution:
        res_select.select_option(label=resolution)

    submit_btn = page.locator(
        "#issue-workflow-transition-submit, button:has-text('Resolve'), input[value='Resolve']"
    ).first
    submit_btn.click()
    page.wait_for_timeout(1500)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Execute linked Jira Test cases in Zephyr and resolve them via Playwright/Chromium."
    )
    parser.add_argument("--login", action="store_true", help="Open Chromium to log in and save Jira session.")
    parser.add_argument("--target", help="Target Jira Story/Epic key (e.g., HIX-242665).")
    parser.add_argument("--reference", default="", help="Reference Jira Test key to mirror cycle/folder/resolution.")
    parser.add_argument("--reporter", default=os.getenv("JIRA_REPORTER", "Mayank Sahai"), help="Reporter filter.")
    parser.add_argument("--version", default=os.getenv("ZEPHYR_VERSION", ""), help="Zephyr Version.")
    parser.add_argument("--cycle", default=os.getenv("ZEPHYR_CYCLE", ""), help="Zephyr Execution Cycle.")
    parser.add_argument("--folder", default=os.getenv("ZEPHYR_FOLDER", ""), help="Zephyr Folder (optional).")
    parser.add_argument("--resolution", default=os.getenv("JIRA_RESOLUTION", "Verified"), help="Jira Resolution.")
    parser.add_argument("--base-url", default=os.getenv("JIRA_BASE_URL", ""), help="Jira base URL.")
    parser.add_argument(
        "--storage-state",
        type=Path,
        default=Path(os.getenv("JIRA_STORAGE_STATE", ".playwright-jira-auth.json")),
        help="Path to Playwright storage state JSON.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Inspect & list matching test cases without modifying.")
    parser.add_argument("--headless", action="store_true", help="Run Chromium in headless mode.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.login:
        if not args.base_url:
            print("Error: --base-url or JIRA_BASE_URL is required for --login.", file=sys.stderr)
            return 1
        save_login_session(args.base_url, args.storage_state)
        return 0

    if not args.target:
        print("Error: --target <JIRA_KEY> is required.", file=sys.stderr)
        return 1
    if not args.base_url:
        print("Error: --base-url or JIRA_BASE_URL is required.", file=sys.stderr)
        return 1
    if not args.storage_state.exists():
        print(
            f"Error: Session file '{args.storage_state}' not found. Run with --login first.",
            file=sys.stderr,
        )
        return 1

    report: dict[str, Any] = {
        "target": args.target,
        "reporter_filter": args.reporter,
        "dry_run": args.dry_run,
        "reference": None,
        "execution_config": {},
        "processed": [],
        "skipped": [],
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        context = browser.new_context(storage_state=str(args.storage_state))
        page = context.new_page()

        version = args.version
        cycle = args.cycle
        folder = args.folder
        resolution = args.resolution

        if args.reference:
            ref_info = inspect_reference_testcase(page, args.base_url, args.reference)
            report["reference"] = ref_info
            version = version or ref_info.get("version", "")
            cycle = cycle or ref_info.get("cycle", "")
            folder = folder or ref_info.get("folder", "")
            resolution = resolution or ref_info.get("resolution", "Verified")

        report["execution_config"] = {
            "version": version,
            "cycle": cycle,
            "folder": folder,
            "execution_status": "PASS",
            "resolution": resolution,
        }

        linked_keys = collect_linked_issue_keys(page, args.base_url, args.target)
        for key in linked_keys:
            meta = get_issue_metadata(page, args.base_url, key)
            if meta["issue_type"].lower() != "test":
                report["skipped"].append({**meta, "reason": "Not a Test issue"})
                continue
            if args.reporter.lower() not in meta["reporter"].lower():
                report["skipped"].append({**meta, "reason": f"Reporter mismatch ({meta['reporter']})"})
                continue

            if args.dry_run:
                report["processed"].append({**meta, "action": "would_execute_pass_and_resolve"})
                continue

            add_to_cycle_and_pass(page, args.base_url, key, version, cycle, folder)
            resolve_issue(page, args.base_url, key, resolution)
            report["processed"].append(
                {
                    **meta,
                    "version": version,
                    "cycle": cycle,
                    "folder": folder,
                    "execution_status": "PASS",
                    "resolution": resolution,
                }
            )

        browser.close()

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
