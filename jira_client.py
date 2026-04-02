"""
Fetches Jira ticket titles using the REST API.
Requires JIRA_EMAIL and JIRA_API_TOKEN environment variables.
Generate a token at: https://id.atlassian.com/manage-profile/security/api-tokens
"""

import os
import requests
from functools import lru_cache

from config import JIRA_DOMAIN as DEFAULT_JIRA_DOMAIN

# Module-level domain, can be overridden at runtime
_jira_domain = DEFAULT_JIRA_DOMAIN


def set_jira_domain(domain: str):
    global _jira_domain
    _jira_domain = domain
    get_ticket_title.cache_clear()


@lru_cache(maxsize=128)
def get_ticket_title(ticket_key: str) -> str:
    """Fetch the summary (title) of a Jira ticket."""
    email = os.environ.get("JIRA_EMAIL")
    token = os.environ.get("JIRA_API_TOKEN")

    if not email or not token:
        print(f"  ⚠ JIRA_EMAIL/JIRA_API_TOKEN not set, using ticket key as title")
        return ticket_key

    url = f"https://{_jira_domain}/rest/api/3/issue/{ticket_key}?fields=summary"
    resp = requests.get(url, auth=(email, token))

    if resp.status_code == 200:
        return resp.json()["fields"]["summary"]
    else:
        print(f"  ⚠ Failed to fetch {ticket_key} (HTTP {resp.status_code}), using key as title")
        return ticket_key


def get_ticket_url(ticket_key: str) -> str:
    """Build the Jira browse URL for a ticket."""
    return f"https://{_jira_domain}/browse/{ticket_key}"
