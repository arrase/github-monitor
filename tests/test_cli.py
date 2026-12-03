import json
import sys
from pathlib import Path
from typing import Any

import pytest
import requests

import github_monitor.__main__ as entrypoint
from github_monitor.cli import build_parser, format_json, format_text
from github_monitor.config import Config, ConfigError
from github_monitor.github import Item, RepoStatus

CONFIG = Config(
    token="secret",
    repositories=["org/app", "org/quiet"],
    maintainers=frozenset({"arrase"}),
    poll_interval_minutes=5,
)


def forbid_qapplication(*_args: Any, **_kwargs: Any) -> None:
    pytest.fail("QApplication must not be instantiated for CLI commands")


def test_parser_no_args() -> None:
    args = build_parser().parse_args([])
    assert args.command is None


@pytest.mark.parametrize(
    ("argv", "expected_json"),
    [(["status"], False), (["status", "--json"], True)],
)
def test_parser_status(argv: list[str], *, expected_json: bool) -> None:
    args = build_parser().parse_args(argv)
    assert args.command == "status"
    assert args.json is expected_json


def test_format_json() -> None:
    statuses = [
        RepoStatus(
            repo="org/app",
            pull_requests=[Item("org/app", 1, "Fix café", "https://github.com/org/app/pull/1")],
            issues=[Item("org/app", 2, "Issue 日本語", "https://github.com/org/app/issues/2")],
        ),
        RepoStatus(repo="org/quiet"),
        RepoStatus(repo="org/broken", error="Not found"),
    ]

    output = format_json(statuses)

    assert "Fix café" in output
    assert "Issue 日本語" in output
    assert json.loads(output) == [
        {
            "repo": "org/app",
            "pull_requests": [{"number": 1, "title": "Fix café", "url": "https://github.com/org/app/pull/1"}],
            "issues": [{"number": 2, "title": "Issue 日本語", "url": "https://github.com/org/app/issues/2"}],
            "error": "",
        },
        {
            "repo": "org/quiet",
            "pull_requests": [],
            "issues": [],
            "error": "",
        },
        {
            "repo": "org/broken",
            "pull_requests": [],
            "issues": [],
            "error": "Not found",
        },
    ]


def test_format_text_with_pending_and_errors() -> None:
    statuses = [
        RepoStatus(
            repo="org/both",
            pull_requests=[Item("org/both", 1, "Add CLI", "https://github.com/org/both/pull/1")],
            issues=[Item("org/both", 2, "Bug report", "https://github.com/org/both/issues/2")],
        ),
        RepoStatus(
            repo="org/prs",
            pull_requests=[Item("org/prs", 3, "Bump deps", "https://github.com/org/prs/pull/3")],
        ),
        RepoStatus(
            repo="org/issues",
            issues=[Item("org/issues", 4, "Question", "https://github.com/org/issues/4")],
        ),
        RepoStatus(repo="org/quiet"),
        RepoStatus(repo="org/broken", error="Not found"),
    ]

    expected = "\n".join(
        [
            "org/both",
            "  Pull requests:",
            "    #1 Add CLI (https://github.com/org/both/pull/1)",
            "  Issues:",
            "    #2 Bug report (https://github.com/org/both/issues/2)",
            "",
            "org/prs",
            "  Pull requests:",
            "    #3 Bump deps (https://github.com/org/prs/pull/3)",
            "",
            "org/issues",
            "  Issues:",
            "    #4 Question (https://github.com/org/issues/4)",
            "",
            "org/broken: error: Not found",
        ]
    )
    assert format_text(statuses) == expected


def test_format_text_all_clear() -> None:
    assert format_text([RepoStatus(repo="org/quiet")]) == "All clear"
    assert format_text([]) == "All clear"


def test_main_status_text(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    statuses = [
        RepoStatus(
            repo="org/app",
            pull_requests=[Item("org/app", 5, "Update README", "https://github.com/org/app/pull/5")],
        ),
        RepoStatus(repo="org/quiet"),
    ]
    seen: list[tuple[Config, str]] = []

    def fake_load_config(_path: Path) -> Config:
        return CONFIG

    def fake_fetch_all(config: Config, session: requests.Session) -> list[RepoStatus]:
        seen.append((config, str(session.headers["Authorization"])))
        return statuses

    monkeypatch.setattr(sys, "argv", ["github-monitor", "status"])
    monkeypatch.setattr(entrypoint, "load_config", fake_load_config)
    monkeypatch.setattr(entrypoint, "fetch_all", fake_fetch_all)
    monkeypatch.setattr(entrypoint, "QApplication", forbid_qapplication)

    entrypoint.main()

    assert seen == [(CONFIG, "Bearer secret")]
    assert capsys.readouterr().out == (
        "org/app\n  Pull requests:\n    #5 Update README (https://github.com/org/app/pull/5)\n"
    )


def test_main_status_json(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    statuses = [
        RepoStatus(
            repo="org/app",
            issues=[Item("org/app", 9, "Crash on start", "https://github.com/org/app/issues/9")],
        ),
        RepoStatus(repo="org/quiet"),
    ]

    def fake_load_config(_path: Path) -> Config:
        return CONFIG

    def fake_fetch_all(_config: Config, _session: requests.Session) -> list[RepoStatus]:
        return statuses

    monkeypatch.setattr(sys, "argv", ["github-monitor", "status", "--json"])
    monkeypatch.setattr(entrypoint, "load_config", fake_load_config)
    monkeypatch.setattr(entrypoint, "fetch_all", fake_fetch_all)
    monkeypatch.setattr(entrypoint, "QApplication", forbid_qapplication)

    entrypoint.main()

    assert json.loads(capsys.readouterr().out) == [
        {
            "repo": "org/app",
            "pull_requests": [],
            "issues": [{"number": 9, "title": "Crash on start", "url": "https://github.com/org/app/issues/9"}],
            "error": "",
        },
        {
            "repo": "org/quiet",
            "pull_requests": [],
            "issues": [],
            "error": "",
        },
    ]


def test_main_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_load_config(_path: Path) -> Config:
        raise ConfigError("missing token")

    monkeypatch.setattr(sys, "argv", ["github-monitor", "status"])
    monkeypatch.setattr(entrypoint, "load_config", failing_load_config)

    with pytest.raises(SystemExit, match="github-monitor: missing token"):
        entrypoint.main()


def test_main_default_runs_tray(monkeypatch: pytest.MonkeyPatch) -> None:
    launched: list[Config] = []

    def fake_load_config(_path: Path) -> Config:
        return CONFIG

    monkeypatch.setattr(sys, "argv", ["github-monitor"])
    monkeypatch.setattr(entrypoint, "load_config", fake_load_config)
    monkeypatch.setattr(entrypoint, "run_tray", launched.append)

    entrypoint.main()

    assert launched == [CONFIG]
