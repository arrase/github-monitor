import sys

from PyQt6.QtWidgets import QApplication

from github_monitor.cli import build_parser, format_json, format_text
from github_monitor.config import CONFIG_PATH, Config, ConfigError, load_config
from github_monitor.github import create_session, fetch_all
from github_monitor.tray import TrayIcon


def run_tray(config: Config) -> None:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    tray = TrayIcon(config)
    tray.show()
    tray.refresh()
    sys.exit(app.exec())


def run_status(config: Config, *, as_json: bool) -> None:
    with create_session(config.token) as session:
        statuses = fetch_all(config, session)
    output = format_json(statuses) if as_json else format_text(statuses)
    sys.stdout.write(f"{output}\n")


def main() -> None:
    args = build_parser().parse_args()
    try:
        config = load_config(CONFIG_PATH)
    except ConfigError as exc:
        sys.exit(f"github-monitor: {exc}")

    if args.command == "status":
        run_status(config, as_json=args.json)
    else:
        run_tray(config)


if __name__ == "__main__":
    main()
