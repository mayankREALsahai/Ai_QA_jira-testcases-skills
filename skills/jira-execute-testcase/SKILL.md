---
name: jira-execute-testcase
description: Execute linked Jira Test cases by adding them to a Zephyr execution cycle (matching a reference test case or explicit version/cycle/folder), marking the main test case as PASS, and resolving them with a specified resolution using Playwright/Chromium. Use when executing and resolving Jira test cases linked to a story or epic.
disable-model-invocation: true
---

# Jira Execute & Resolve Test Cases

Add linked Jira `Test` issues to a Zephyr execution cycle, mark the main test case execution as **PASS**, and resolve them using Playwright/Chromium.

## Strict Rules

- **Strictly operate on `Test` issues only** (never modify Stories, Epics, Bugs, or Sub-tasks).
- **Filter strictly by Reporter** (default: `Mayank Sahai`, overridable via `--reporter` or `JIRA_REPORTER`).
- **Always add to the Execution Cycle and mark PASS *before* resolving.**
- **Pass only the main test case execution** — do NOT pass individual test steps.
- **Match the reference test case's exact Version, Execution Cycle, Folder (if any), and Resolution** when `--reference` is provided, unless explicitly overridden via CLI flags.
- **Report back a complete summary** of every action taken (every test case processed, cycle/version/folder, execution status, resolution, and any skipped/failed items).

## Configurable Placeholders & Defaults

| Parameter | CLI Flag | Env Var | Default |
|-----------|----------|---------|---------|
| **Target Jira (Story/Epic)** | `--target` | — | *(required)* |
| **Reference Test Case** | `--reference` | — | *(optional)* |
| **Reporter Filter** | `--reporter` | `JIRA_REPORTER` | `Mayank Sahai` |
| **Zephyr Version** | `--version` | `ZEPHYR_VERSION` | `CORP-27.3` (or from reference) |
| **Zephyr Execution Cycle** | `--cycle` | `ZEPHYR_CYCLE` | *(from reference if omitted)* |
| **Zephyr Folder** | `--folder` | `ZEPHYR_FOLDER` | *(from reference if present)* |
| **Resolution** | `--resolution` | `JIRA_RESOLUTION` | `Verified` |

## Workflow

1. **Confirm inputs**:
   - Target Jira key (e.g., `HIX-242665`).
   - Either a Reference Test Case key (e.g., `HIX-245655`) OR explicit `--version`, `--cycle`, and optional `--folder`.
   - Reporter filter (default: `Mayank Sahai`) and Resolution (default: `Verified`).

2. **Save Jira login session (first time only)**:
   ```bash
   python skills/jira-execute-testcase/scripts/execute_and_resolve.py --login
   ```

3. **Dry run first (recommended)**:
   ```bash
   python skills/jira-execute-testcase/scripts/execute_and_resolve.py \
     --target HIX-242665 \
     --reference HIX-245655 \
     --reporter "Mayank Sahai" \
     --resolution "Verified" \
     --dry-run
   ```
   Verify the discovered Version, Cycle, Folder, and the exact list of linked `Test` issues matching the Reporter.

4. **Execute & Resolve**:
   ```bash
   python skills/jira-execute-testcase/scripts/execute_and_resolve.py \
     --target HIX-242665 \
     --reference HIX-245655 \
     --reporter "Mayank Sahai" \
     --resolution "Verified"
   ```

5. **Report back to the user**:
   - Reference inspection results (Version, Cycle, Folder, Resolution).
   - List of all matching `Test` issues found on the target Jira.
   - For each test case: added to cycle, main execution set to `PASS`, and resolved as `Verified` (or configured resolution).
   - Any skipped issues (e.g., non-Test issue types or different reporter) or errors.
