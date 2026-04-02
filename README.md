# Timesheet Filler

Automates filling SharePoint time tracking entries using your daily notes and Jira ticket data.

## How It Works

1. You paste your daily notes into `notes.txt`
2. The script parses out Jira ticket keys and dates
3. Fetches ticket titles from the Jira API
4. Opens a browser and fills each entry into the SharePoint form automatically

## Setup (One Time)

### 1. Create virtual environment and install dependencies

```bash
cd timesheet_filler
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium
```

### 2. Configure Jira credentials

Generate an API token at: https://id.atlassian.com/manage-profile/security/api-tokens

Then set the environment variables:

```bash
export JIRA_EMAIL="your-email@company.com"
export JIRA_API_TOKEN="your-api-token"
export JIRA_DOMAIN="yourcompany.atlassian.net"
```

To make them permanent, add those lines to your `~/.zshrc`.

## Usage

### 1. Edit `notes.txt`

Paste your daily notes. Supported formats:

```
31.03.2026 (Tuesday)
- PROJ-101 (Fix login page validation)
- PROJ-202 (Update user profile API)

01.04.2026 (Wednesday)
* PROJ-101 (Continue login page work)
    * Sub-point details are ignored
* PROJ-303 (Refactor payment module)
- Personal development goal (course)   ← ignored, no ticket key
```

Rules:

- Date lines: `DD.MM.YYYY (DayName)`
- Only top-level bullets (`-` or `*`) with a Jira ticket key (e.g. `PROJ-101`) are picked up
- Sub-bullets (indented) are ignored
- Lines without a ticket key are ignored
- Hours are split evenly across tickets for each day (default: 8h/day)

### 2. Run the script

```bash
cd timesheet_filler
.venv/bin/python fill_timesheet.py
```

The script will:

- Show parsed entries for review
- Ask for the SharePoint list URL
- Optionally run in debug mode
- Ask for confirmation before filling
- Open a browser, navigate to the list, and fill each entry

On the first run, you'll need to log into SharePoint manually in the browser. The session is saved for future runs.

## Configuration

Edit `config.py` to change defaults:

```python
PROJECT = "Your Project Name"          # SharePoint Projects dropdown value
TASK = "Your Task Name"                 # SharePoint Task dropdown value
HOURS_PER_DAY = 8                        # Total hours per work day
```

## Files

| File                | Purpose                                   |
| ------------------- | ----------------------------------------- |
| `fill_timesheet.py` | Main script — browser automation          |
| `parser.py`         | Parses `notes.txt` into timesheet entries |
| `jira_client.py`    | Fetches Jira ticket titles via REST API   |
| `config.py`         | Fixed dropdown values and defaults        |
| `notes.txt`         | Your daily notes (edit before each run)   |
| `requirements.txt`  | Python dependencies                       |
