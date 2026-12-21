"""Command line: `demo` writes the fictional Litware data to sample_data/ and builds the outputs; `review` runs on your
own files."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import report, simulate
from .checks import pl, review, summary
from .model import load

OUTPUTS = ("report.html", "waves-pack.md", "devices.csv", "waves.csv", "apps.csv", "replacements.csv", "findings.csv", "actions.csv")


def run(data: Path, out: Path, title: str | None = None) -> dict:
    d = load(data)
    rv = review(d)
    title = title or f"{d.settings.organisation} · Windows 11 migration waves"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(report.render_html(d, rv, title), encoding="utf-8")
    (out / "waves-pack.md").write_text(report.pack_md(d, rv, title), encoding="utf-8")
    report.write_csv(out / "devices.csv", rv.devices, ["device", "user", "site", "department", "model", "os", "tpm", "secure_boot", "boot", "cpu_supported",
                                                       "ram_gb", "free_disk_gb", "management", "last_seen", "wave", "wave_start", "esu", "status", "error",
                                                       "findings"])
    report.write_csv(out / "waves.csv", rv.waves, ["wave", "name", "start", "end", "go_no_go", "change", "devices", "upgraded", "failed", "rolled_back",
                                                   "not_started", "done_pct", "planned_pct", "to_replace", "apps_to_clear", "findings"])
    report.write_csv(out / "apps.csv", rv.apps, ["app", "vendor", "version", "owner", "critical", "windows_11", "tested_on", "devices_to_upgrade", "waves",
                                                 "notes", "findings"])
    report.write_csv(out / "replacements.csv", rv.replacements, ["device", "user", "site", "department", "model", "reason", "wave", "wave_start", "order_by",
                                                                 "esu"])
    report.write_findings(rv, out / "findings.csv")
    report.write_actions(rv, out / "actions.csv")
    return summary(d, rv)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="w11waves", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    dm = sub.add_parser("demo", help="write the fictional data to sample_data/ and build the outputs")
    dm.add_argument("--data", type=Path, default=Path("sample_data"))
    dm.add_argument("--out", type=Path, default=Path("output"))
    rv = sub.add_parser("review", help="build the outputs from your own files")
    rv.add_argument("data", type=Path, help="folder with devices.csv, and optionally waves.csv, apps.csv, installs.csv and settings.json")
    rv.add_argument("--out", type=Path, default=Path("output"))
    rv.add_argument("--title", help="title of the report and the pack")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            simulate.write(a.data)
            sm = run(a.data, a.out)
        else:
            sm = run(a.data, a.out, a.title)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"{sm['status']}: {sm['score']} % of the devices with nothing to fix ({sm['clean']} of {sm['items']}), {sm['on11']} on Windows 11 "
          f"({sm['wave_done']} of the {sm['planned']:g} due by today), {pl(sm['replace'], 'device')} to replace, {pl(sm['blocked'], 'device')} blocked by an app, "
          f"{pl(sm['unsupported'], 'device')} with no security updates, {sm['red']} red and {sm['amber']} amber findings, {pl(sm['decisions'], 'decision')}")
    print(f"outputs in {a.out}/: {', '.join(OUTPUTS)}")
    return 0
