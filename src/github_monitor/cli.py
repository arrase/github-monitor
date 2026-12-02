import argparse
import json
from typing import Any

from github_monitor.github import Item, RepoStatus
from github_monitor.i18n import _


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="github-monitor",
        description="Monitor GitHub pull requests and unanswered issues.",
    )
    subparsers = parser.add_subparsers(dest="command")
    status_parser = subparsers.add_parser("status", help="Print pending pull requests and issues and exit.")
    status_parser.add_argument("--json", action="store_true", help="Output status as JSON.")
    return parser


def item_to_dict(item: Item) -> dict[str, Any]:
    return {"number": item.number, "title": item.title, "url": item.url}


def status_to_dict(status: RepoStatus) -> dict[str, Any]:
    return {
        "repo": status.repo,
        "pull_requests": [item_to_dict(item) for item in status.pull_requests],
        "issues": [item_to_dict(item) for item in status.issues],
        "error": status.error,
    }


def format_json(statuses: list[RepoStatus]) -> str:
    return json.dumps([status_to_dict(status) for status in statuses], indent=2, ensure_ascii=False)


def format_repo_text(status: RepoStatus) -> str:
    if status.error:
        return _("{repo}: error: {error}").format(repo=status.repo, error=status.error)
    lines = [status.repo]
    for title, items in ((_("Pull requests"), status.pull_requests), (_("Issues"), status.issues)):
        if items:
            lines.append(f"  {title}:")
            lines.extend(f"    #{item.number} {item.title} ({item.url})" for item in items)
    return "\n".join(lines)


def format_text(statuses: list[RepoStatus]) -> str:
    blocks = [format_repo_text(status) for status in statuses if status.pending or status.error]
    return "\n\n".join(blocks) if blocks else _("All clear")
