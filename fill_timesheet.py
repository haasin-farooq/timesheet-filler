#!/usr/bin/env python3
"""
Timesheet Filler — automates SharePoint time tracking entries.

Usage:
    1. Paste your weekly notes into notes.txt
    2. Run: python fill_timesheet.py
    3. The script parses entries, fetches Jira titles, and fills the SharePoint form

Prerequisites:
    pip install -r requirements.txt
    playwright install chromium
    export JIRA_EMAIL="your-email@company.com"
    export JIRA_API_TOKEN="your-api-token"
"""

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, Page

SCRIPT_DIR = Path(__file__).parent.resolve()

from config import PROJECT, TASK, HOURS_PER_DAY, JIRA_DOMAIN
from parser import parse_notes, TimesheetEntry
from jira_client import get_ticket_title, get_ticket_url, set_jira_domain


def print_entries(entries: list[TimesheetEntry]):
    """Display parsed entries for confirmation."""
    print("\n📋 Parsed timesheet entries:\n")
    print(f"  {'Date':<12} {'Ticket':<12} {'Hours':<8} Title")
    print(f"  {'─'*12} {'─'*12} {'─'*8} {'─'*40}")
    for e in entries:
        title = get_ticket_title(e.ticket_key)
        print(f"  {e.date:<12} {e.ticket_key:<12} {e.hours:<8} {title}")
    print()


def dump_form_debug(page: Page):
    """Print all interactive elements in the form for debugging."""
    print("\n    🔍 DEBUG — Form elements found:")
    elements = page.evaluate("""() => {
        const dialog = document.querySelector('[role="dialog"]') || document.body;
        const inputs = dialog.querySelectorAll('input, select, button, [role="combobox"], [role="listbox"]');
        return Array.from(inputs).map((el, i) => ({
            index: i,
            tag: el.tagName,
            type: el.type || '',
            role: el.getAttribute('role') || '',
            ariaLabel: el.getAttribute('aria-label') || '',
            placeholder: el.placeholder || '',
            value: el.value || el.textContent?.substring(0, 50) || '',
            visible: el.offsetParent !== null
        }));
    }""")
    for el in elements:
        if el.get('visible'):
            print(f"      [{el['index']}] <{el['tag']}> type={el['type']} role={el['role']} "
                  f"aria-label=\"{el['ariaLabel']}\" value=\"{el['value']}\"")
    print()


def fill_single_entry(page: Page, entry: TimesheetEntry, sharepoint_url: str, project: str = PROJECT, task: str = TASK, debug: bool = False):
    """Fill and save a single timesheet entry in the SharePoint form."""
    title = get_ticket_title(entry.ticket_key)
    jira_url = get_ticket_url(entry.ticket_key)
    form_title = f"{title} ({entry.ticket_key})"

    print(f"  ✏️  Filling: {entry.date} | {entry.ticket_key} | {entry.hours}h")

    # Click "New" button to open the form
    new_btn = page.locator("button:has-text('New'), a:has-text('New')").first
    new_btn.click()
    page.wait_for_timeout(3000)

    if debug:
        dump_form_debug(page)

    # --- Title ---
    title_input = page.locator("input[aria-label*='Title' i]").first
    title_input.wait_for(state="visible", timeout=10000)
    title_input.click()
    title_input.fill(form_title)
    page.wait_for_timeout(300)

    # --- URL ---
    url_input = page.locator("input[aria-label*='URL' i]").first
    if url_input.is_visible():
        url_input.click()
        url_input.fill(jira_url)
    page.wait_for_timeout(300)

    # --- URL alt text ---
    alt_input = page.locator("input[aria-label*='Alternative' i]").first
    if alt_input.is_visible():
        alt_input.click()
        alt_input.fill(jira_url)
    page.wait_for_timeout(300)

    # --- Projects dropdown ---
    select_sharepoint_dropdown(page, "Projects", project)

    # --- Task dropdown ---
    select_sharepoint_dropdown(page, "Task", task)

    # --- Date ---
    date_input = page.locator("input[aria-label*='Date' i]").first
    date_input.click()
    # Select all existing text and replace
    date_input.press("Meta+a")
    date_input.type(entry.date, delay=30)
    date_input.press("Tab")
    page.wait_for_timeout(500)

    # --- Hours ---
    hours_input = page.locator("input[aria-label^='Hours']").first
    hours_input.click()
    hours_input.press("Meta+a")
    hours_input.type(str(entry.hours), delay=30)
    page.wait_for_timeout(300)

    # --- Save ---
    page.locator("button:has-text('Save')").first.click()
    page.wait_for_timeout(4000)

    print(f"  ✅ Saved: {form_title}")


def select_sharepoint_dropdown(page: Page, field_label: str, target_value: str):
    """
    Handle SharePoint choice/dropdown fields.
    These are <div role="combobox"> elements with aria-label starting with the field name.
    Clicking them opens a listbox with role="option" items.
    """
    print(f"    Selecting '{target_value}' for {field_label}...")

    # SharePoint renders these as: <div role="combobox" aria-label="Projects, ..., field editor. ">
    combo = page.locator(f"div[role='combobox'][aria-label^='{field_label}']")
    if combo.count() > 0 and combo.first.is_visible():
        combo.first.click()
        page.wait_for_timeout(1000)

        # Look for the option in the opened dropdown
        option = page.locator(f"[role='option']:has-text('{target_value}')")
        if option.count() > 0:
            option.first.click()
            page.wait_for_timeout(500)
            print(f"    ✅ Selected '{target_value}' for {field_label}")
            return

        # If exact option not found, try scrolling through options
        all_options = page.locator("[role='option']")
        count = all_options.count()
        print(f"    Found {count} options in dropdown, looking for '{target_value}'...")
        for i in range(count):
            text = all_options.nth(i).inner_text()
            if target_value in text:
                all_options.nth(i).click()
                page.wait_for_timeout(500)
                print(f"    ✅ Selected '{text}' for {field_label}")
                return

        print(f"    ⚠ Option '{target_value}' not found in {field_label} dropdown")
        # Click away to close the dropdown
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
    else:
        print(f"    ⚠ Could not find {field_label} dropdown")


def main():
    notes_file = SCRIPT_DIR / "notes.txt"
    entries = parse_notes(str(notes_file), HOURS_PER_DAY)

    if not entries:
        print("❌ No entries found in notes.txt. Check the format.")
        sys.exit(1)

    jira_domain = input(f"🌐 Jira domain [{JIRA_DOMAIN}]: ").strip() or JIRA_DOMAIN
    # Strip protocol if user pastes a full URL
    jira_domain = jira_domain.replace("https://", "").replace("http://", "").strip("/")
    set_jira_domain(jira_domain)

    print_entries(entries)

    sharepoint_url = input("🔗 Paste the SharePoint list URL: ").strip()
    if not sharepoint_url:
        print("❌ No URL provided.")
        sys.exit(1)

    project = input(f"📁 Project name for dropdown [{PROJECT}]: ").strip() or PROJECT
    task = input(f"📋 Task name for dropdown [{TASK}]: ").strip() or TASK

    debug = input("🐛 Run in debug mode? (y/n): ").strip().lower() == "y"

    confirm = input(f"▶ Ready to fill {len(entries)} entries? (y/n): ").strip().lower()
    if confirm != "y":
        print("Cancelled.")
        sys.exit(0)

    print("\n🚀 Launching browser...\n")

    with sync_playwright() as p:
        user_data_dir = "/tmp/timesheet-browser-profile"
        browser = p.chromium.launch_persistent_context(
            user_data_dir,
            headless=False,
            slow_mo=300,
        )
        page = browser.pages[0] if browser.pages else browser.new_page()

        page.goto(sharepoint_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        print("⏳ Waiting for page to load... If you need to log in, do it now.")
        print("   Press Enter in this terminal once the list page is fully loaded.\n")
        input("   Press Enter to continue...")

        for entry in entries:
            try:
                fill_single_entry(page, entry, sharepoint_url, project=project, task=task, debug=debug)
            except Exception as e:
                print(f"  ❌ Error filling {entry.ticket_key} on {entry.date}: {e}")
                retry = input("   Retry this entry? (y/n): ").strip().lower()
                if retry == "y":
                    try:
                        page.goto(sharepoint_url, wait_until="domcontentloaded", timeout=60000)
                        page.wait_for_timeout(2000)
                        fill_single_entry(page, entry, sharepoint_url, project=project, task=task, debug=debug)
                    except Exception as e2:
                        print(f"  ❌ Retry failed: {e2}")

        print("\n🎉 All entries processed!")
        input("Press Enter to close the browser...")
        browser.close()


if __name__ == "__main__":
    main()
