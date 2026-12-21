# Jira Test Case AI Skills

Agent Skills (`SKILL.md` + Python Playwright scripts) for automating Jira & Zephyr test case creation, execution, and resolution using Chromium.

## Project Structure

```text
.
├── README.md
├── requirements.txt
├── .gitignore
├── .env.example
└── skills/
    ├── jira-create-testcase/
    │   ├── SKILL.md
    │   └── scripts/
    │       ├── create_testcase.py
    │       └── testcase_template.json
    └── jira-execute-testcase/
        ├── SKILL.md
        └── scripts/
            └── execute_and_resolve.py
```

## Skills Overview

| Skill | Purpose |
|-------|---------|
| `jira-create-testcase` | Creates Jira `Test` issues with strict field rules (`FS: {TITLE}`, `OBJECTIVES:` / `PRE REQUISITES:` only, `Is Test Of` links, and Zephyr Test Details steps). |
| `jira-execute-testcase` | Finds linked `Test` issues on a Jira Story/Epic for a given reporter, adds them to a Zephyr execution cycle (optionally mirroring a reference test case), marks the main execution as `PASS`, and resolves them (default: `Verified`). |

## Prerequisites

- Python 3.10+
- Playwright + Chromium

## Setup

1. **Install dependencies**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   playwright install chromium
   ```

2. **Configure environment variables**

   ```bash
   cp .env.example .env
   ```

   Update `JIRA_BASE_URL` (and any default fields you want to customize) in `.env`. All defaults can also be overridden via CLI flags or input JSON.

3. **Save your Jira login session (one-time SSO login)**

   ```bash
   python skills/jira-create-testcase/scripts/create_testcase.py --login
   ```

   A Chromium window will open. Log in to Jira (including SSO/MFA), then press Enter in the terminal to save the session to `.playwright-jira-auth.json` (git-ignored).

4. **Install the skills in Cursor**

   Copy the skill folders into your project or personal skills directory:

   ```bash
   # Personal (available across all projects)
   cp -r skills/jira-create-testcase ~/.cursor/skills/
   cp -r skills/jira-execute-testcase ~/.cursor/skills/

   # Or project-level
   mkdir -p .cursor/skills
   cp -r skills/jira-create-testcase .cursor/skills/
   cp -r skills/jira-execute-testcase .cursor/skills/
   ```

## Usage

### 1. Create Test Cases (`jira-create-testcase`)

Edit a JSON file based on `skills/jira-create-testcase/scripts/testcase_template.json`, then validate with `--dry-run` before creating:

```bash
# Validate payload & rules without touching Jira
python skills/jira-create-testcase/scripts/create_testcase.py \
  --input skills/jira-create-testcase/scripts/testcase_template.json \
  --dry-run

# Create test cases in Jira via Playwright/Chromium
python skills/jira-create-testcase/scripts/create_testcase.py \
  --input skills/jira-create-testcase/scripts/testcase_template.json
```

### 2. Execute & Resolve Test Cases (`jira-execute-testcase`)

```bash
# Dry run: inspect reference test case and list matching linked test cases
python skills/jira-execute-testcase/scripts/execute_and_resolve.py \
  --target HIX-242665 \
  --reference HIX-245655 \
  --reporter "Mayank Sahai" \
  --resolution "Verified" \
  --dry-run

# Execute (add to cycle + mark main test case PASS) and resolve
python skills/jira-execute-testcase/scripts/execute_and_resolve.py \
  --target HIX-242665 \
  --reference HIX-245655 \
  --reporter "Mayank Sahai" \
  --resolution "Verified"
```

You can also pass `--version`, `--cycle`, and `--folder` explicitly instead of `--reference`.

## Notes

- Never commit `.env` or `.playwright-jira-auth.json` — both are listed in `.gitignore`.
- Scripts run in headed Chromium by default so you can monitor progress or handle SSO prompts; pass `--headless` for unattended runs.
