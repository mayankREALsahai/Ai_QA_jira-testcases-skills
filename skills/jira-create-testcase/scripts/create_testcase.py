#!/usr/bin/env python3
"""Create Jira Test issues with Zephyr Test Details steps via Playwright/Chromium.

Strict rules enforced:
- Only populates the allowed fields (Project, Issue Type=Test, Summary, Component,
  Fix Version, Assignee, Reporter, Test Engineers, Description, Labels).
- Summary is formatted as "{prefix}{title}" (default prefix: "FS: ").
- Description contains ONLY "OBJECTIVES:" and "PRE REQUISITES:".
- Never sets Parent or Epic Link.
- Links Story/Epic strictly via Linked Issues with link type "Is Test Of".
- Adds all test steps inside the Zephyr Test Details section.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from playwright.sync_api import Page, sync_playwright

load_dotenv()

DEFAULT_LABELS = [
    "GA-27.3-TestCase",
    "VA-27.3-TestCase",
    "PA-27.3-TestCase",
    "MN-27.3-TestCase",
    "NM-27.3-TestCase",
    "NJ-27.3-TestCase",
    "IL-27.3-TestCase",
    "OR-27.3-TestCase",
]


def env_labels() -> list[str]:
    raw = os.getenv("JIRA_LABELS", "").strip()
    if not raw:
        return list(DEFAULT_LABELS)
    return [item.strip() for item in raw.split(",") if item.strip()]


def build_defaults(file_defaults: dict[str, Any]) -> dict[str, Any]:
    defaults = {
        "project": os.getenv("JIRA_PROJECT", "GHIX"),
        "issue_type": os.getenv("JIRA_ISSUE_TYPE", "Test"),
        "summary_prefix": os.getenv("JIRA_SUMMARY_PREFIX", "FS: "),
        "component": os.getenv("JIRA_COMPONENT", "Ticket Management"),
        "fix_version": os.getenv("JIRA_FIX_VERSION", "CORP-27.3"),
        "assignee": os.getenv("JIRA_ASSIGNEE", "Mayank Sahai"),
        "reporter": os.getenv("JIRA_REPORTER", "Mayank Sahai"),
        "test_engineers": os.getenv("JIRA_TEST_ENGINEERS", "Mayank Sahai"),
        "labels": env_labels(),
    }
    defaults.update({k: v for k, v in file_defaults.items() if v is not None})
    return defaults


def format_summary(title: str, prefix: str) -> str:
    clean = title.strip()
    if clean.startswith(prefix):
        return clean
    return f"{prefix}{clean}"


def format_description(objectives: str, prerequisites: str) -> str:
    return (
        f"OBJECTIVES:\n{objectives.strip()}\n\n"
        f"PRE REQUISITES:\n{prerequisites.strip()}"
    )


def validate_testcase(tc: dict[str, Any], defaults: dict[str, Any], index: int) -> dict[str, Any]:
    merged = {**defaults, **{k: v for k, v in tc.items() if v is not None}}
    errors: list[str] = []

    if merged.get("issue_type") != "Test":
        errors.append("issue_type must be 'Test'")
    if not str(merged.get("title", "")).strip():
        errors.append("title is required")
    if not str(merged.get("objectives", "")).strip():
        errors.append("objectives is required")
    if not str(merged.get("prerequisites", "")).strip():
        errors.append("prerequisites is required")
    steps = merged.get("steps") or []
    if not isinstance(steps, list) or len(steps) == 0:
        errors.append("at least one Zephyr test step is required")

    for banned in ("parent", "epic_link", "epic"):
        if banned in tc and tc[banned]:
            errors.append(f"'{banned}' is forbidden — use linked_issues with 'Is Test Of' only")

    if errors:
        raise ValueError(f"Test case #{index + 1} validation failed: {'; '.join(errors)}")

    merged["summary"] = format_summary(merged["title"], merged["summary_prefix"])
    merged["description"] = format_description(merged["objectives"], merged["prerequisites"])
    merged["linked_issues"] = [k.strip() for k in (merged.get("linked_issues") or []) if k.strip()]
    return merged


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


def fill_combobox_by_label(page: Page, label_text: str, value: str) -> None:
    """Fill a Jira single-select or multi-select combobox by its field label."""
    if not value:
        return
    field = page.get_by_label(label_text, exact=False).first
    field.click()
    field.fill(value)
    page.wait_for_timeout(500)
    page.keyboard.press("Enter")


def create_single_testcase(page: Page, base_url: str, tc: dict[str, Any]) -> dict[str, Any]:
    """Create one Jira Test issue, add 'Is Test Of' links, and populate Zephyr Test Details."""
    page.goto(base_url, wait_until="domcontentloaded")

    # Open Create Issue dialog
    create_btn = page.locator("#create_link, [data-testid='create-button'], button:has-text('Create')").first
    create_btn.click()
    page.wait_for_selector("#create-issue-dialog, [role='dialog']", timeout=15000)

    # Project & Issue Type
    fill_combobox_by_label(page, "Project", tc["project"])
    fill_combobox_by_label(page, "Issue Type", tc["issue_type"])

    # Summary
    summary_input = page.locator("#summary, input[name='summary']").first
    summary_input.fill(tc["summary"])

    # Component(s)
    fill_combobox_by_label(page, "Component", tc["component"])

    # Fix Version(s)
    fill_combobox_by_label(page, "Fix Version", tc["fix_version"])

    # Assignee, Reporter, Test Engineers
    fill_combobox_by_label(page, "Assignee", tc["assignee"])
    fill_combobox_by_label(page, "Reporter", tc["reporter"])
    fill_combobox_by_label(page, "Test Engineers", tc["test_engineers"])

    # Description (ONLY OBJECTIVES: and PRE REQUISITES:)
    desc_field = page.locator("#description, textarea[name='description']").first
    desc_field.fill(tc["description"])

    # Labels
    for label in tc["labels"]:
        fill_combobox_by_label(page, "Labels", label)

    # Submit Create Issue
    submit_btn = page.locator("#create-issue-submit, button[type='submit']:has-text('Create')").first
    submit_btn.click()
    page.wait_for_timeout(2500)

    # Extract created issue key from Jira flag/toast link
    issue_link = page.locator("a.issue-created-key, a[href*='/browse/']").first
    issue_key = issue_link.inner_text().strip()
    issue_url = f"{base_url.rstrip('/')}/browse/{issue_key}"

    # Navigate to the created Test issue
    page.goto(issue_url, wait_until="domcontentloaded")

    # Add Linked Issues strictly as "Is Test Of"
    for target_key in tc["linked_issues"]:
        more_or_link = page.locator("#link-issue, button:has-text('Link issue'), a:has-text('Link')").first
        more_or_link.click()
        page.wait_for_timeout(800)

        link_type_select = page.locator("#link-type, select[name='linkDesc']").first
        link_type_select.select_option(label="is a test of")

        issue_picker = page.locator("#jira-issue-keys-textarea, input[aria-label*='Issue']").first
        issue_picker.fill(target_key)
        page.wait_for_timeout(500)
        page.keyboard.press("Enter")

        link_submit = page.locator("#link-jira-issue-submit, button:has-text('Link')").first
        link_submit.click()
        page.wait_for_timeout(1200)

    # Populate Zephyr Test Details steps
    for step_item in tc["steps"]:
        step_text = step_item.get("step", "").strip()
        step_data = step_item.get("data", "").strip()
        step_expected = step_item.get("expected", "").strip()

        step_box = page.locator("textarea[name='step'], textarea[placeholder*='Test Step']").first
        step_box.fill(step_text)

        if step_data:
            data_box = page.locator("textarea[name='data'], textarea[placeholder*='Test Data']").first
            data_box.fill(step_data)

        expected_box = page.locator("textarea[name='result'], textarea[placeholder*='Expected']").first
        expected_box.fill(step_expected)

        add_step_btn = page.locator("button:has-text('Add'), input[value='Add']").first
        add_step_btn.click()
        page.wait_for_timeout(800)

    return {
        "key": issue_key,
        "url": issue_url,
        "summary": tc["summary"],
        "linked_issues": tc["linked_issues"],
        "link_type": "Is Test Of",
        "steps_count": len(tc["steps"]),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create Jira Test cases via Playwright/Chromium.")
    parser.add_argument("--login", action="store_true", help="Open Chromium to log in and save Jira session.")
    parser.add_argument("--input", type=Path, help="Path to JSON file with test cases.")
    parser.add_argument("--base-url", default=os.getenv("JIRA_BASE_URL", ""), help="Jira base URL.")
    parser.add_argument(
        "--storage-state",
        type=Path,
        default=Path(os.getenv("JIRA_STORAGE_STATE", ".playwright-jira-auth.json")),
        help="Path to Playwright storage state JSON.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate and print payloads without touching Jira.")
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

    if not args.input or not args.input.exists():
        print("Error: --input <file.json> is required and must exist.", file=sys.stderr)
        return 1

    raw = json.loads(args.input.read_text(encoding="utf-8"))
    defaults = build_defaults(raw.get("defaults") or {})
    raw_testcases = raw.get("testcases") or []
    if not raw_testcases:
        print("Error: No testcases found in input JSON.", file=sys.stderr)
        return 1

    validated = [validate_testcase(tc, defaults, idx) for idx, tc in enumerate(raw_testcases)]

    if args.dry_run:
        print(json.dumps({"dry_run": True, "count": len(validated), "testcases": validated}, indent=2))
        return 0

    if not args.base_url:
        print("Error: --base-url or JIRA_BASE_URL is required.", file=sys.stderr)
        return 1
    if not args.storage_state.exists():
        print(
            f"Error: Session file '{args.storage_state}' not found. Run with --login first.",
            file=sys.stderr,
        )
        return 1

    results: list[dict[str, Any]] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        context = browser.new_context(storage_state=str(args.storage_state))
        page = context.new_page()
        for tc in validated:
            results.append(create_single_testcase(page, args.base_url, tc))
        browser.close()

    print(json.dumps({"created": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
