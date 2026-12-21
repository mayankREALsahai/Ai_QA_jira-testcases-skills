---
name: jira-create-testcase
description: Create Jira Test issues with Zephyr test steps using Playwright/Chromium following strict field, naming, linking, and description rules. Use when creating test cases in Jira for a story, epic, or feature.
disable-model-invocation: true
---

# Jira Create Test Case

Create Jira `Test` issues with Zephyr **Test Details** steps using Playwright/Chromium.

## Strict Rules

- **ONLY touch the fields listed below — nothing extra, nothing less.**
- **If anything is unclear or missing, ask the user first before creating anything.**
- **NEVER set Parent or Epic Link.** Link stories/epics ONLY under **Linked Issues**.
- **Link Type MUST be `Is Test Of`** (never `has test` or `is tested by`).
- **Use simple, plain layman words everywhere** — no unnecessary jargon. Titles can be slightly longer to explain the test scenario clearly.
- **Description MUST contain ONLY `OBJECTIVES:` and `PRE REQUISITES:`** — no extra sections.
- **All test steps MUST go inside the Zephyr `Test Details` section**, not in the Description.

## Field Mapping & Defaults

All fields below have defaults (overridable via `.env`, CLI flags, or the input JSON):

| Field | Default Value | Notes |
|-------|---------------|-------|
| **Project** | `GHIX` | Override via `JIRA_PROJECT` or JSON `project` |
| **Issue Type** | `Test` | Always `Test` |
| **Summary** | `FS: {TITLE}` | Clear, understandable layman title; always prefixed with `FS: ` |
| **Component** | `Ticket Management` | Override via `JIRA_COMPONENT` or JSON `component` |
| **Fix Version** | `CORP-27.3` | Override via `JIRA_FIX_VERSION` or JSON `fix_version` |
| **Assignee** | `Mayank Sahai` | Override via `JIRA_ASSIGNEE` or JSON `assignee` |
| **Reporter** | `Mayank Sahai` | Override via `JIRA_REPORTER` or JSON `reporter` |
| **Test Engineers** | `Mayank Sahai` | Override via `JIRA_TEST_ENGINEERS` or JSON `test_engineers` |
| **Description** | `OBJECTIVES:` + `PRE REQUISITES:` | ONLY these two headings |
| **Labels** | `GA-27.3-TestCase`, `VA-27.3-TestCase`, `PA-27.3-TestCase`, `MN-27.3-TestCase`, `NM-27.3-TestCase`, `NJ-27.3-TestCase`, `IL-27.3-TestCase`, `OR-27.3-TestCase` | Override via `JIRA_LABELS` or JSON `labels` |
| **Linked Issues** | Link type `Is Test Of` -> Story & Epic (if present) | Strictly `Is Test Of` in Linked Issues only |
| **Test Details** | Zephyr test steps (`step`, `data`, `expected`) | Concrete UI/functional steps |

## Workflow

1. **Gather real steps from available context**:
   - Inspect the codebase, Confluence pages, Jira story/epic, or one-pagers available to you to determine the exact user flow (e.g., Login -> navigate to Manage Member -> search -> click button -> verify result).
   - Write every step in simple, clear layman language.

2. **Prepare the test case JSON**:
   - Follow the schema in `scripts/testcase_template.json`.
   - Confirm any overridden placeholders (Fix Version, Component, Labels, Story/Epic keys, Assignee/Reporter/Test Engineers) with the user if not explicitly provided.

3. **Validate with `--dry-run`**:
   ```bash
   python skills/jira-create-testcase/scripts/create_testcase.py --input <path-to-json> --dry-run
   ```
   Verify:
   - Summary starts with `FS: `
   - Description contains ONLY `OBJECTIVES:` and `PRE REQUISITES:`
   - Linked issues use `Is Test Of` only (no Parent/Epic Link)
   - Zephyr `steps` are populated and concrete

4. **Create test cases in Jira via Playwright/Chromium**:
   - First-time login (saves SSO session):
     ```bash
     python skills/jira-create-testcase/scripts/create_testcase.py --login
     ```
   - Run creation:
     ```bash
     python skills/jira-create-testcase/scripts/create_testcase.py --input <path-to-json>
     ```

5. **Report back**:
   - List each created Jira Test key, URL, Summary, Linked Issues (`Is Test Of`), and step count.
