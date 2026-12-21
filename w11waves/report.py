"""Outputs: report.html (score, progress and tiles, decisions, every finding by area, the waves, the applications and the
devices to replace), waves-pack.md (one page for the weekly migration review) and the CSVs: devices, waves, apps,
replacements, findings and actions."""
from __future__ import annotations

import csv
import html
from pathlib import Path

from .checks import AREAS, Review, pl, summary
from .model import FILES, Data

e = html.escape


def write_csv(path: Path, rows: list[dict], header: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows([{k: ("" if r.get(k) is None else r.get(k)) for k in header} for r in rows])


def _when(x) -> str:
    return "" if not x else f"{x:%a %d %b %Y}"


def write_findings(rv: Review, path: Path) -> None:
    write_csv(path, [{"severity": f.severity, "area": AREAS[f.area], "code": f.code, "subject": f.subject, "finding": f.text, "owner": f.owner,
                      "due": f.due.strftime("%Y-%m-%d") if f.due else "", "action": f.action} for f in rv.findings],
              ["severity", "area", "code", "subject", "finding", "owner", "due", "action"])


def write_actions(rv: Review, path: Path) -> None:
    write_csv(path, [{"ref": f"A{n:03d}", "severity": f.severity, "action": f.action, "subject": f.subject, "owner": f.owner,
                      "due": f.due.strftime("%Y-%m-%d") if f.due else "", "done": ""} for n, f in enumerate(rv.findings, 1)],
              ["ref", "severity", "action", "subject", "owner", "due", "done"])


def _trend(d: Data, rv: Review) -> str:
    p = d.settings.previous_score
    if p is None:
        return ""
    diff = round(rv.score - p, 1)
    return f"{'+' if diff >= 0 else ''}{diff} points on the last review ({p} %)"


def pack_md(d: Data, rv: Review, title: str) -> str:
    s, sm = d.settings, summary(d, rv)
    out = [f"# {title}", "", f"Review of {s.review:%a %d %b %Y %H:%M} · {pl(sm['devices'], 'device')} in {', '.join(sm['sites'])} · "
           f"{pl(sm['waves'], 'wave')} · target Windows 11 {s.target_release}", "",
           f"**Result: {rv.status}** · devices with nothing to fix **{rv.score} %** ({sm['clean']} of {sm['items']})"
           + (f" · {_trend(d, rv)}" if _trend(d, rv) else ""), "",
           f"On Windows 11: **{sm['on11']} of {sm['devices']} ({sm['on11_pct']} %)** · in the waves due by today: {sm['wave_done']} of {sm['planned']:g} upgraded", "",
           "## Decisions", ""]
    out += [f"{n}. **{x['decision']}** — {x['detail']} · {x['owner']} · by {_when(x['due'])}" for n, x in enumerate(rv.decisions, 1)] or ["None this time."]
    out += ["", "## Red findings", ""]
    out += [f"- **{f.code}** · {f.subject}: {f.text} → {f.action} · {f.owner} · by {_when(f.due)}" for f in rv.findings if f.severity == "RED"] or ["None."]
    out += ["", "## Amber findings", ""]
    out += [f"- **{f.code}** · {f.subject}: {f.text}" for f in rv.findings if f.severity == "AMBER"] or ["None."]
    out += ["", "## Waves", "", "| Wave | Dates | Devices | Upgraded | Failed | Rolled back | Not started | Done | Planned | To replace | Apps to clear |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    out += [f"| {w['wave']} {w['name']} | {w['start']} → {w['end']} | {w['devices']} | {w['upgraded']} | {w['failed']} | {w['rolled_back']} | "
            f"{w['not_started']} | {w['done_pct']:g} % | {w['planned_pct']:g} % | {w['to_replace']} | {w['apps_to_clear']} |" for w in rv.waves]
    apps = [a for a in rv.apps if a["findings"]]
    out += ["", "## Applications to clear", "", "| Application | Owner | Windows 11 | Devices to upgrade | Waves |", "|---|---|---|---:|---|"]
    out += [f"| {a['app']} {a['version']} | {a['owner'] or '(none)'} | {a['windows_11']} | {a['devices_to_upgrade']} | {a['waves']} |" for a in apps] \
        or ["| None | | | | |"]
    out += ["", "## Headlines", "",
            f"- {sm['on11']} of {sm['devices']} devices on Windows 11 ({sm['on11_pct']} %); {sm['wave_done']} of the {sm['planned']:g} devices of the waves due by today upgraded.",
            f"- {pl(sm['replace'], 'device')} to replace before {'its' if sm['replace'] == 1 else 'their'} wave, or kept on Extended Security Updates.",
            f"- {pl(sm['blocked'], 'device')} waiting for an application that failed its Windows 11 test.",
            f"- {pl(sm['unsupported'], 'device')} with no security updates (Windows 10 with no ESU, or a Windows 11 release out of servicing).",
            f"- {sm['red']} red and {sm['amber']} amber findings, {pl(sm['decisions'], 'decision')}."]
    out += ["", "## Sources", ""] + [f"- {FILES[k]} ({k}): {v} rows" for k, v in d.files.items()]
    out += ["", "## Notes", "", "- The score is the share of devices with no finding; wave and application findings name the devices they hold back.",
            "- Every device: devices.csv; the waves: waves.csv; the applications: apps.csv; what to order and by when: replacements.csv; every finding "
            "and action: findings.csv and actions.csv.", ""]
    return "\n".join(out)


CSS = """
:root{--bg:#f2eee6;--card:#fbf8f3;--ink:#0e1a24;--muted:#5d6670;--line:#e2dccf;--ok:#1e7a4c;--warn:#a46200;--bad:#b42318;--track:#e8e2d6}
@media (prefers-color-scheme:dark){:root{--bg:#0e1a24;--card:#142331;--ink:#f2eee6;--muted:#a9b3bb;--line:#24364a;--ok:#4cc38a;
--warn:#f0a83a;--bad:#f2685c;--track:#2b333b}}
*{box-sizing:border-box}body{border-top:4px solid #c4672b}h1{font-weight:800;letter-spacing:-.025em;text-transform:uppercase;line-height:1.05}h1::before{content:"IGG · IT Ops toolkit";display:block;font:600 11px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.14em;text-transform:uppercase;color:#c4672b;margin-bottom:10px}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:28px 18px 60px}h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:34px 0 12px}
.muted{color:var(--muted)}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:20px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}.tile b{display:block;font-size:24px;white-space:nowrap}
.overall{display:inline-block;margin-top:14px;padding:6px 14px;border-radius:99px;font-weight:700;border:2px solid currentColor}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}tr:last-child td{border-bottom:0}.wrap{overflow-x:auto}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.pill{display:inline-block;white-space:nowrap;padding:1px 8px;border-radius:99px;font-size:12px;font-weight:600;border:1px solid currentColor}
.red{color:var(--bad)}.amber{color:var(--warn)}.green{color:var(--ok)}.grey{color:var(--muted)}td.fix{font-size:13px;color:var(--muted);min-width:200px;max-width:340px}
.bar{display:inline-block;width:90px;height:8px;border-radius:4px;background:var(--track);vertical-align:middle;margin-right:8px;overflow:hidden}
.code{white-space:nowrap;font-size:13px}.subj{min-width:110px;overflow-wrap:normal;white-space:nowrap}.bar i{display:block;height:100%}.brk{overflow-wrap:anywhere;word-break:break-word}footer{margin-top:40px;font-size:13px}
"""


COLOUR = {"yes": "green", "no": "red", "RED": "red", "AMBER": "amber", "GREEN": "green", "upgraded": "green", "failed": "red", "rolled back": "amber", "certified": "green",
          "ok": "green", "issues": "amber", "untested": "grey"}


def _codes(x: str) -> str:
    return " ".join(f"<span class='code'>{e(c)}</span>" for c in x.split())


def _pill(x: str) -> str:
    return f"<span class='pill {COLOUR.get(x, 'grey')}'>{e(x)}</span>"


def _bar(done: float, planned: float) -> str:
    c = "green" if done >= planned - 10 else "amber" if done >= planned - 25 else "red"
    return (f"<span class='bar'><i style='width:{min(100, done):g}%;background:var(--{'ok' if c == 'green' else 'warn' if c == 'amber' else 'bad'})'>"
            f"</i></span>{done:g} %")


def _table(head: list[str], rows: list[str], empty: str = "Nothing to show.") -> str:
    if not rows:
        rows = [f"<tr><td colspan='{len(head)}'>{e(empty)}</td></tr>"]
    return "<div class='wrap'><table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>" + "".join(rows) + "</table></div>"


def render_html(d: Data, rv: Review, title: str) -> str:
    s, sm = d.settings, summary(d, rv)
    h = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>{e(title)}</title><style>{CSS}</style></head><body><main>",
         f"<h1>{e(title)}</h1><p class='muted'>Review of {s.review:%a %d %b %Y %H:%M} · {e(', '.join(sm['sites']))} · target Windows 11 "
         f"{e(s.target_release)} · " + ", ".join(f"{FILES[k]} ({v})" for k, v in d.files.items()) + "</p>",
         f"<span class='overall {rv.status.lower()}'>{rv.status} · {rv.score} % of the devices with nothing to fix</span>"
         + (f" <span class='muted'>{e(_trend(d, rv))}</span>" if _trend(d, rv) else ""), "<div class='tiles'>"]
    tiles = [("Devices", sm["devices"]), ("On Windows 11", f"{sm['on11']} ({sm['on11_pct']:g} %)"), ("Waves due: done", f"{sm['wave_done']} of {sm['planned']:g}"),
             ("Nothing to fix", f"{sm['clean']} of {sm['items']}"), ("To replace", sm["replace"]), ("Blocked by an app", sm["blocked"]),
             ("No security updates", sm["unsupported"]), ("Red / amber", f"{sm['red']} / {sm['amber']}"), ("Decisions", sm["decisions"])]
    h += [f"<div class='tile'><span class='muted'>{e(k)}</span><b>{e(str(v))}</b></div>" for k, v in tiles] + ["</div>"]
    h.append("<h2>Decisions</h2>")
    h.append(_table(["Decision", "Detail", "Owner", "Due"], [f"<tr><td><b>{e(x['decision'])}</b></td><td class='brk'>{e(x['detail'])}</td>"
                    f"<td>{e(x['owner'])}</td><td class='num'>{e(_when(x['due']))}</td></tr>" for x in rv.decisions], "No decisions this time."))
    h.append("<h2>Waves</h2>")
    h.append(_table(["Wave", "Dates", "Devices", "Done", "Planned", "Failed / rolled back", "Not started", "To replace", "Apps to clear"],
                    [f"<tr><td class='subj'><b>{e(w['wave'])}</b><br><span class='muted'>{e(w['name'])}</span></td><td class='num'>{e(w['start'][5:])} → "
                     f"{e(w['end'][5:])}</td><td class='num'>{w['devices']}</td><td class='num'>{_bar(w['done_pct'], w['planned_pct'])}</td>"
                     f"<td class='num'>{w['planned_pct']:g} %</td><td class='num'>{w['failed']} / {w['rolled_back']}</td><td class='num'>{w['not_started']}</td>"
                     f"<td class='num'>{w['to_replace']}</td><td class='brk'>{e(w['apps_to_clear'])}</td></tr>" for w in rv.waves]))
    for area, label in AREAS.items():
        fs = [f for f in rv.findings if f.area == area]
        h.append(f"<h2>{e(label)} <span class='muted'>({len(fs)})</span></h2>")
        h.append(_table(["", "Code", "Subject", "Finding", "Action", "Owner", "Due"], [f"<tr><td>{_pill(f.severity)}</td><td class='code'>{e(f.code)}</td>"
                        f"<td class='subj'><b>{e(f.subject)}</b></td><td class='brk'>{e(f.text)}</td><td class='fix'>{e(f.action)}</td><td>{e(f.owner)}</td>"
                        f"<td class='num'>{e(_when(f.due))}</td></tr>" for f in fs], "Nothing to report."))
    h.append("<h2>Applications</h2>")
    h.append(_table(["Application", "Owner", "Windows 11", "Tested", "Devices to upgrade", "Waves", "Findings"],
                    [f"<tr><td><b>{e(a['app'])}</b> <span class='muted'>{e(a['version'])}</span>{' · critical' if a['critical'] == 'yes' else ''}</td>"
                     f"<td>{e(a['owner']) or '<span class=red>none</span>'}</td><td>{_pill(a['windows_11'])}</td><td class='num'>{e(a['tested_on'])}</td>"
                     f"<td class='num'>{a['devices_to_upgrade']}</td><td>{e(a['waves'])}</td><td>{_codes(a['findings'])}</td></tr>" for a in rv.apps]))
    h.append(f"<h2>Devices to replace <span class='muted'>({len(rv.replacements)})</span></h2>")
    h.append(_table(["Device", "Site", "Model", "Why", "Wave", "Order by", "ESU"],
                    [f"<tr><td class='subj'><b>{e(r['device'])}</b><br><span class='muted'>{e(r['department'])}</span></td><td>{e(r['site'])}</td>"
                     f"<td>{e(r['model'])}</td><td class='brk'>{e(r['reason'])}</td><td>{e(r['wave']) or 'none'}</td><td class='num'>{e(r['order_by'])}</td>"
                     f"<td>{_pill('yes' if r['esu'] == 'yes' else 'no')}</td></tr>" for r in rv.replacements], "Nothing to replace."))
    h.append("<p class='muted'>Every device is in devices.csv, with its hardware, its wave, its upgrade result and its findings.</p>")
    h.append("<footer class='muted'>Read from Intune and Configuration Manager exports, a readiness script on each device, the wave plan and the "
             "application test log. The limits, the target release and the owners are this organisation's own (settings.json).</footer>"
             "</main></body></html>")
    return "\n".join(h)
