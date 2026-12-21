"""The review. First the devices of the waves to come: hardware that cannot run Windows 11 (to replace), firmware
settings to switch on, free disk. Then the applications on those devices: blockers, untested critical apps, apps with
no owner. Then the waves already running: progress against the plan, failure rate, failed upgrades nobody retried and
rollbacks, and the go/no-go of the next ones. Then what keeps every device supported and reachable: Windows 10 without
Extended Security Updates, Windows 11 releases out of servicing, devices with no wave, stale or unmanaged. Each finding
has a severity, an owner and a due date; a score; decisions."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .model import Data, Device, Wave, _norm, parse_d, release_key

AREAS = {"readiness": "Device readiness", "apps": "Applications", "waves": "Waves and upgrades", "support": "Support and reach"}
SEV = {"RED": 0, "AMBER": 1}
# setup and Windows Update result codes seen in feature updates, and what they usually mean
ERRORS = {"0xc1900101": "a driver", "0x80070070": "not enough disk space", "0xc1900208": "an incompatible app",
          "0xc1900200": "hardware below the minimum", "0xc1900223": "could not download the update", "0x8007042b": "setup ended unexpectedly",
          "0xc190020e": "not enough disk space", "0x800f0922": "a VPN, proxy or reserved partition problem"}


@dataclass
class Finding:
    code: str
    severity: str
    area: str
    subject: str
    text: str
    owner: str = ""
    due: datetime | None = None
    action: str = ""
    brief: str = ""


@dataclass
class Review:
    findings: list[Finding] = field(default_factory=list)
    devices: list[dict] = field(default_factory=list)
    waves: list[dict] = field(default_factory=list)
    apps: list[dict] = field(default_factory=list)
    replacements: list[dict] = field(default_factory=list)
    decisions: list[dict] = field(default_factory=list)
    score: float = 0.0
    status: str = "GREEN"
    clean: int = 0
    total: int = 0
    on11: int = 0
    planned: float = 0.0
    wave_done: int = 0


def pl(n: float, word: str, plural: str | None = None) -> str:
    return f"{n:g} {word if n == 1 else plural or word + 's'}"


def _list(xs, n: int = 6) -> str:
    xs = list(xs)
    return ", ".join(xs[:n]) + (f" and {len(xs) - n} more" if len(xs) > n else "")


def pct(a: float, b: float) -> float:
    return round(100 * a / b, 1) if b else 0.0


def workday(x: datetime) -> datetime:
    while x.weekday() >= 5:
        x += timedelta(days=1)
    return x


def incompatible(x: Device, min_ram: float) -> list[str]:
    """Why a device cannot run Windows 11 without new hardware."""
    why = []
    if x.tpm in ("none", "1.2"):
        why.append("no TPM 2.0" if x.tpm == "none" else "TPM 1.2")
    if x.cpuok is False:
        why.append(f"CPU not supported{' (' + x.cpu + ')' if x.cpu else ''}")
    if x.secureboot == "unsupported":
        why.append("no Secure Boot")
    if x.ram is not None and x.ram < min_ram:
        why.append(f"{x.ram:g} GB RAM")
    return why


def fixable(x: Device) -> list[str]:
    """Firmware settings to switch on before the upgrade."""
    why = []
    if x.tpm == "2.0-off":
        why.append("TPM off")
    if x.boot == "legacy":
        why.append("legacy BIOS boot")
    if x.secureboot == "off":
        why.append("Secure Boot off")
    return why


def error_text(code: str) -> str:
    c = code.strip().lower()
    return f"{code} ({ERRORS[c]})" if c in ERRORS else code


def review(d: Data) -> Review:
    s, own = d.settings, d.settings.owners
    rv = Review()
    now = s.review
    today = now.date()
    bad = defaultdict(set)
    waves = {_norm(w.id): w for w in d.waves}
    win10_end = parse_d(s.win10_end)
    target = release_key(s.target_release)

    def add(f: Finding, names=(), days: int | None = None):
        f.due = workday(datetime.combine(today + timedelta(days=days if days is not None else 1 if f.severity == "RED" else 10), time(17, 0)))
        rv.findings.append(f)
        for n in names:
            bad[n].add(f.code)

    def wave_of(x: Device) -> Wave | None:
        return waves.get(_norm(x.wave))

    def until(w: Wave | None) -> int | None:
        return (w.start - today).days if w and w.start else None

    def wlabel(w: Wave | None) -> str:
        return w.label if w else "no wave"

    def dev(x: Device, extra: str = "") -> str:
        return f"{x.name}{' (' + extra + ')' if extra else ''}"

    w10 = [x for x in d.devices if x.ver == "10"]
    pending = [x for x in w10 if x.status != "upgraded"]

    # --- device readiness, wave by wave
    by_wave = defaultdict(list)
    for x in pending:
        by_wave[_norm(x.wave)].append(x)
    for key, xs in sorted(by_wave.items(), key=lambda kv: (waves[kv[0]].start or date.max) if kv[0] in waves else date.max):
        w = waves.get(key)
        left = until(w)
        soon = w is not None and left is not None and left <= s.lead_days
        repl = [x for x in xs if incompatible(x, s.min_ram_gb)]
        if repl:
            models = Counter(x.model or "?" for x in repl)
            when = (f"the wave starts on {w.start:%a %d %b %Y}, in {pl(left, 'day')}" if w and left is not None and left >= 0 else
                    "the wave has started" if w else "they are in no wave and stay on Windows 10")
            add(Finding("HW-REPLACE", "RED" if soon else "AMBER", "readiness", wlabel(w),
                        f"{wlabel(w)}: {pl(len(repl), 'device')} cannot run Windows 11 ({_list(f'{n} × {m}' for m, n in models.most_common())}: "
                        + _list(sorted({r for x in repl for r in incompatible(x, s.min_ram_gb)}), 4) + f"); {when}", own["assets"], None,
                        "Order the replacements now (or move the devices to a later wave), and keep them on Extended Security Updates until they go",
                        f"{wlabel(w)}: {pl(len(repl), 'device')} to replace"), [x.name for x in repl], 5 if soon else 20)
        fix = [x for x in xs if not incompatible(x, s.min_ram_gb) and fixable(x)]
        if fix:
            red = w is not None and left is not None and left <= 7
            add(Finding("HW-FIRMWARE", "RED" if red else "AMBER", "readiness", wlabel(w),
                        f"{wlabel(w)}: {pl(len(fix), 'device')} with a firmware setting to switch on before the upgrade: "
                        + _list(dev(x, ', '.join(fixable(x))) for x in fix), own["workplace"], None,
                        "Switch them on remotely (the BIOS tool of the manufacturer, or a remediation script) and convert the disk to GPT with MBR2GPT "
                        "where the boot is legacy; check them again before the wave", f"{wlabel(w)}: {pl(len(fix), 'firmware fix', 'firmware fixes')}"),
                [x.name for x in fix], 2 if red else 20)
        low = [x for x in xs if x.disk is not None and x.disk < s.min_free_disk_gb and not incompatible(x, s.min_ram_gb)]
        if low and w:
            red = left is not None and left <= 7
            add(Finding("DISK-LOW", "RED" if red else "AMBER", "readiness", wlabel(w),
                        f"{wlabel(w)}: {pl(len(low), 'device')} with less than {s.min_free_disk_gb:g} GB free: " + _list(dev(x, f'{x.disk:g} GB') for x in low),
                        own["desk"], None, "Clean them up with the users (OneDrive Files On-Demand, old profiles, temporary files) before the wave",
                        f"{wlabel(w)}: {pl(len(low), 'device')} short of disk"), [x.name for x in low], 2 if red else 20)
    nowave = [x for x in pending if not x.wave and not incompatible(x, s.min_ram_gb) and x.mgmt != "none"]
    for site in sorted({x.site for x in nowave}):
        xs = [x for x in nowave if x.site == site]
        add(Finding("NO-WAVE", "AMBER", "readiness", site or "?", f"{site or '?'}: {pl(len(xs), 'Windows 10 device')} that could run Windows 11 but "
                    "are in no wave: " + _list(dev(x, x.role or x.dept or x.user) for x in xs), own["lead"], None,
                    "Put each one in a wave, or retire it if nobody uses it", f"{site}: {pl(len(xs), 'device')} in no wave"), [x.name for x in xs])

    # --- applications on the devices still to upgrade
    on = defaultdict(list)
    for x in pending:
        for a in d.installs.get(_norm(x.name), ()):
            on[a].append(x)

    def first_wave(xs):
        ws = {_norm(x.wave): wave_of(x) for x in xs if wave_of(x) and wave_of(x).start}
        return sorted(ws.values(), key=lambda w: w.start)

    for a in d.apps:
        xs = on.get(_norm(a.name), [])
        if not xs:
            continue
        ws = first_wave(xs)
        left = until(ws[0]) if ws else None
        close = left is not None and left <= s.app_days
        where = (f"on {pl(len(xs), 'device')} still to upgrade, in " + _list(f"{w.label} ({w.start:%d %b})" for w in ws)) if ws else \
                f"on {pl(len(xs), 'device')} still to upgrade, in no wave"
        if a.result == "failed":
            add(Finding("APP-BLOCKER", "RED" if close else "AMBER", "apps", a.name,
                        f"{a.name}{' ' + a.version if a.version else ''} failed its Windows 11 test{' on ' + format(a.tested, '%d %b') if a.tested else ''}"
                        f"{': ' + a.notes if a.notes else ''}; it is {where}", a.owner or own["apps"], None,
                        "Get the vendor's Windows 11 version or a workaround before the wave, or take these devices out of it until there is one",
                        f"{a.name}: blocks {pl(len(xs), 'device')}"), [x.name for x in xs], 5 if close else 15)
        elif a.result == "untested":
            red = a.critical and close
            add(Finding("APP-UNTESTED", "RED" if red else "AMBER", "apps", a.name,
                        f"{a.name}{' ' + a.version if a.version else ''}{' (critical)' if a.critical else ''} has not been tested on Windows 11; it is {where}",
                        a.owner or own["apps"], None, "Test it on a pilot device with its key users and record the result",
                        f"{a.name}: untested on {pl(len(xs), 'device')}"), [x.name for x in xs], 7 if red else 15)
        elif a.result == "issues":
            add(Finding("APP-ISSUES", "AMBER", "apps", a.name,
                        f"{a.name}{' ' + a.version if a.version else ''} works on Windows 11 with issues{': ' + a.notes if a.notes else ''}; it is {where}",
                        a.owner or own["apps"], None, "Write the workaround in the wave's communication and the service desk notes, or fix it first",
                        f"{a.name}: works with issues"), (), 15)
    noowner = [a for a in d.apps if not a.owner and on.get(_norm(a.name))]
    if noowner:
        add(Finding("APP-NO-OWNER", "AMBER", "apps", "Applications", f"{pl(len(noowner), 'application')} on devices still to upgrade with no owner to "
                    "test and sign off: " + _list(f"{a.name} ({pl(len(on[_norm(a.name)]), 'device')})" for a in noowner), own["lead"], None,
                    "Name an owner for each one (the department that uses it), or remove it if nobody does", f"{pl(len(noowner), 'app')} with no owner"))

    # --- waves and upgrades
    for w in d.waves:
        members = [x for x in d.devices if _norm(x.wave) == _norm(w.id)]
        if not members:
            continue
        st = Counter("upgraded" if x.ver == "11" and x.status != "rolled back" else x.status for x in members)
        done = st["upgraded"]
        expected = 0.0
        if w.start and w.start <= today:
            span = max(1, (w.end - w.start).days) if w.end else 1
            expected = 100.0 if not w.end or today >= w.end else round(100 * (today - w.start).days / span, 1)
        got = pct(done, len(members))
        if expected and got < expected - 10:
            past = bool(w.end and today >= w.end)
            add(Finding("WAVE-BEHIND", "RED" if past else "AMBER", "waves", w.label,
                        f"{w.label}: {done} of {len(members)} devices upgraded ({got:g} %)" + (f", and the wave ended on {w.end:%a %d %b}" if past else
                        f", {expected:g} % planned by today") + f"; {st['failed']} failed, {st['rolled back']} rolled back, "
                        f"{st['not started'] + st['scheduled']} not started", own["lead"], None,
                        "Agree a catch-up date with the site, retry the failed devices and book the users not yet upgraded", f"{w.label}: {got:g} % done"),
                (), 3)
        tried = done + st["failed"] + st["rolled back"]
        rate = pct(st["failed"] + st["rolled back"], tried)
        if tried and rate > s.max_fail_rate:
            codes = Counter(x.error.strip().lower() for x in members if x.status == "failed" and x.error)
            add(Finding("WAVE-FAILURES", "RED" if rate > 2 * s.max_fail_rate else "AMBER", "waves", w.label,
                        f"{w.label}: {rate:g} % of the {tried} devices tried failed or rolled back (limit {s.max_fail_rate:g} %)"
                        + (": " + _list(f"{n} × {error_text(c)}" for c, n in codes.most_common()) if codes else ""), own["workplace"], None,
                        "Find the common cause (the model, the driver or the app in the error) and fix it in the deployment before the next wave",
                        f"{w.label}: {rate:g} % failed"), (), 5)
        failed = [x for x in members if x.status == "failed" and (not x.last_try or (now - x.last_try).days > s.retry_days)]
        if failed:
            add(Finding("UPG-FAILED", "AMBER", "waves", w.label, f"{w.label}: {pl(len(failed), 'failed upgrade')} not retried for more than "
                        f"{pl(s.retry_days, 'day')}: " + _list(dev(x, error_text(x.error) if x.error else x.model) for x in failed), own["desk"], None,
                        "Fix the cause on each one (driver, disk, app) and retry; three failures on the same device mean a rebuild with Autopilot",
                        f"{w.label}: {pl(len(failed), 'failed upgrade')}"), [x.name for x in failed], 5)
        back = [x for x in members if x.status == "rolled back"]
        if back:
            add(Finding("UPG-ROLLBACK", "AMBER", "waves", w.label, f"{w.label}: {pl(len(back), 'device')} rolled back to Windows 10: "
                        + _list(dev(x, x.error or x.user) for x in back), own["workplace"], None,
                        "Ask each user why, fix it, and upgrade again within the 10 days Windows keeps the old version",
                        f"{w.label}: {pl(len(back), 'rollback')}"), [x.name for x in back], 5)
        left = until(w)
        if left is not None and 0 < left <= s.gonogo_days and (not w.gonogo or not w.change):
            miss = " and ".join(m for m, v in (("no go/no-go date", w.gonogo), ("no change", w.change)) if not v)
            add(Finding("WAVE-GONOGO", "AMBER", "waves", w.label, f"{w.label}: starts on {w.start:%a %d %b} ({pl(left, 'day')}) with {miss}",
                        own["lead"], None, "Book the go/no-go with the site and the app owners a week before, and raise the change",
                        f"{w.label}: {miss}"), (), 3)

    # --- support and reach
    if win10_end and today > win10_end:
        noesu = [x for x in pending if not x.esu]
        for site in sorted({x.site for x in noesu}):
            xs = [x for x in noesu if x.site == site]
            add(Finding("W10-NO-ESU", "RED", "support", site or "?", f"{site or '?'}: {pl(len(xs), 'Windows 10 device')} with no Extended Security "
                        f"Updates: no security updates since {win10_end:%d %b %Y} (" + _list(dev(x, x.model) for x in xs) + ")", own["workplace"], None,
                        "Enrol them in ESU now (the licence and the activation key), or upgrade or isolate them this week",
                        f"{site}: {pl(len(xs), 'device')} with no ESU"), [x.name for x in xs], 1)
    for rel in sorted({x.rel for x in d.devices if x.ver == "11" and x.rel}):
        xs = [x for x in d.devices if x.ver == "11" and x.rel == rel and x.status != "rolled back"]
        end = parse_d(s.out_of_service.get(rel, ""))
        if end and today > end:
            add(Finding("OS-OUT-OF-SERVICE", "RED", "support", f"Windows 11 {rel}", f"{pl(len(xs), 'device')} on Windows 11 {rel}, out of servicing "
                        f"since {end:%d %b %Y}: " + _list(dev(x, x.site) for x in xs), own["workplace"], None,
                        f"Move them to {s.target_release} now (the feature update policy, or check why they were left out of it)",
                        f"Windows 11 {rel}: {pl(len(xs), 'device')}"), [x.name for x in xs], 2)
        elif target and release_key(rel) and release_key(rel) < target:
            add(Finding("OS-BEHIND", "AMBER", "support", f"Windows 11 {rel}", f"{pl(len(xs), 'device')} on Windows 11 {rel}, below the "
                        f"{s.target_release} the organisation deploys: " + _list(dev(x, x.site) for x in xs), own["workplace"], None,
                        f"Add them to the {s.target_release} feature update policy", f"Windows 11 {rel}: {pl(len(xs), 'device')}"), [x.name for x in xs], 20)
    stale = [x for x in d.devices if x.seen and (now - x.seen).days > s.seen_days]
    if stale:
        add(Finding("STALE", "AMBER", "support", "Devices", f"{pl(len(stale), 'device')} not seen for more than {s.seen_days} days, so no wave can reach "
                    "them: " + _list(dev(x, f"{x.site}, {x.seen:%d %b}") for x in stale), own["desk"], None,
                    "Find each one with its user (leave, a drawer, a spare); bring it in or retire it from the inventory",
                    f"{pl(len(stale), 'device')} not seen"), [x.name for x in stale])
    unmanaged = [x for x in d.devices if x.mgmt == "none"]
    if unmanaged:
        add(Finding("UNMANAGED", "AMBER", "support", "Devices", f"{pl(len(unmanaged), 'device')} managed by neither Intune nor Configuration Manager, so "
                    "the upgrade cannot be pushed: " + _list(dev(x, f"{x.site}, {x.role or x.os}") for x in unmanaged), own["workplace"], None,
                    "Enrol them (or join them to co-management), or replace them if they are kiosks or room devices on an old image",
                    f"{pl(len(unmanaged), 'unmanaged device')}"), [x.name for x in unmanaged])

    # --- tables
    for x in d.devices:
        w = wave_of(x)
        rv.devices.append({"device": x.name, "user": x.user, "site": x.site, "department": x.dept, "model": f"{x.maker} {x.model}".strip(), "os": x.os,
                           "tpm": x.tpm, "secure_boot": x.secureboot, "boot": x.boot, "cpu_supported": "" if x.cpuok is None else "yes" if x.cpuok else "no",
                           "ram_gb": "" if x.ram is None else f"{x.ram:g}", "free_disk_gb": "" if x.disk is None else f"{x.disk:g}", "management": x.mgmt,
                           "last_seen": f"{x.seen:%Y-%m-%d}" if x.seen else "", "wave": x.wave, "wave_start": f"{w.start:%Y-%m-%d}" if w and w.start else "",
                           "esu": "yes" if x.esu else "no" if x.ver == "10" else "", "status": "upgraded" if x.ver == "11" and x.status != "rolled back" else x.status,
                           "error": x.error, "findings": " ".join(sorted(bad[x.name]))})
    for w in d.waves:
        members = [x for x in d.devices if _norm(x.wave) == _norm(w.id)]
        st = Counter("upgraded" if x.ver == "11" and x.status != "rolled back" else x.status for x in members)
        apps_ = sorted({a.name for a in d.apps if a.result in ("failed", "untested") for x in members if x.ver == "10"
                        and _norm(a.name) in d.installs.get(_norm(x.name), ())})
        expected = 0.0
        if w.start and w.start <= today:
            expected = 100.0 if not w.end or today >= w.end else round(100 * (today - w.start).days / max(1, (w.end - w.start).days), 1)
        rv.waves.append({"wave": w.id, "name": w.name, "start": f"{w.start:%Y-%m-%d}" if w.start else "", "end": f"{w.end:%Y-%m-%d}" if w.end else "",
                         "go_no_go": f"{w.gonogo:%Y-%m-%d}" if w.gonogo else "", "change": w.change, "devices": len(members), "upgraded": st["upgraded"],
                         "failed": st["failed"], "rolled_back": st["rolled back"], "not_started": st["not started"] + st["scheduled"],
                         "done_pct": pct(st["upgraded"], len(members)), "planned_pct": expected,
                         "to_replace": sum(1 for x in members if x.ver == "10" and incompatible(x, s.min_ram_gb)), "apps_to_clear": "; ".join(apps_),
                         "findings": " ".join(sorted({f.code for f in rv.findings if f.subject == w.label}))})
    for a in d.apps:
        xs = on.get(_norm(a.name), [])
        rv.apps.append({"app": a.name, "vendor": a.vendor, "version": a.version, "owner": a.owner, "critical": "yes" if a.critical else "no",
                        "windows_11": a.result, "tested_on": f"{a.tested:%Y-%m-%d}" if a.tested else "", "devices_to_upgrade": len(xs),
                        "waves": "; ".join(w.id for w in first_wave(xs)), "notes": a.notes,
                        "findings": " ".join(sorted({f.code for f in rv.findings if f.subject == a.name}))})
    for x in pending:
        why = incompatible(x, s.min_ram_gb)
        if why:
            w = wave_of(x)
            order = (w.start - timedelta(days=s.lead_days)) if w and w.start else None
            rv.replacements.append({"device": x.name, "user": x.user, "site": x.site, "department": x.dept, "model": f"{x.maker} {x.model}".strip(),
                                    "reason": "; ".join(why), "wave": x.wave, "wave_start": f"{w.start:%Y-%m-%d}" if w and w.start else "",
                                    "order_by": f"{max(order, today):%Y-%m-%d}" if order else "", "esu": "yes" if x.esu else "no"})
    rv.replacements.sort(key=lambda r: (r["order_by"] or "9999", r["site"], r["device"]))

    # --- score, progress and decisions
    rv.total = len(d.devices)
    rv.clean = sum(1 for x in d.devices if not bad[x.name])
    rv.score = pct(rv.clean, rv.total) if rv.total else 100.0
    rv.on11 = sum(1 for x in d.devices if x.ver == "11" and x.status != "rolled back")
    rv.planned = round(sum(r["devices"] * r["planned_pct"] / 100 for r in rv.waves), 1)
    rv.wave_done = sum(r["upgraded"] for r in rv.waves if r["planned_pct"])

    def has(*codes):
        return [f for f in rv.findings if f.code in codes]

    def dec(t, fs, owner_, days_):
        if fs:
            rv.decisions.append({"decision": t, "detail": "; ".join(f.brief for f in fs), "owner": owner_,
                                 "due": workday(datetime.combine(today + timedelta(days=days_), time(17, 0)))})
    dec("Keep every device that stays behind supported", has("W10-NO-ESU", "OS-OUT-OF-SERVICE", "OS-BEHIND"), own["workplace"], 2)
    dec("Recover the late wave and its failed upgrades", has("WAVE-BEHIND", "WAVE-FAILURES", "UPG-FAILED", "UPG-ROLLBACK"), own["lead"], 5)
    dec("Clear the applications before the next waves", has("APP-BLOCKER", "APP-UNTESTED", "APP-ISSUES", "APP-NO-OWNER", "WAVE-GONOGO"), own["apps"], 14)
    dec("Order the replacements", has("HW-REPLACE"), own["assets"], 7)
    dec("Fix firmware and disk before each wave", has("HW-FIRMWARE", "DISK-LOW"), own["workplace"], 20)
    dec("Find the devices the plan cannot reach", has("NO-WAVE", "STALE", "UNMANAGED"), own["desk"], 10)

    red = any(f.severity == "RED" for f in rv.findings)
    amber = any(f.severity == "AMBER" for f in rv.findings)
    rv.status = "RED" if red or rv.score < s.score_red else "AMBER" if amber or rv.score < s.score_amber else "GREEN"
    rv.findings.sort(key=lambda f: (SEV[f.severity], list(AREAS).index(f.area)))
    return rv


def summary(d: Data, rv: Review) -> dict:
    codes = {r["device"]: set(r["findings"].split()) for r in rv.devices}
    return {"status": rv.status, "score": rv.score, "previous": d.settings.previous_score, "items": rv.total, "clean": rv.clean,
            "devices": len(d.devices), "sites": sorted({x.site for x in d.devices if x.site}), "waves": len(d.waves),
            "on11": rv.on11, "on11_pct": pct(rv.on11, len(d.devices)), "planned": rv.planned, "wave_done": rv.wave_done,
            "replace": len(rv.replacements), "blocked": sum(1 for c in codes.values() if c & {"APP-BLOCKER"}),
            "unsupported": sum(1 for c in codes.values() if c & {"W10-NO-ESU", "OS-OUT-OF-SERVICE"}),
            "red": sum(1 for f in rv.findings if f.severity == "RED"), "amber": sum(1 for f in rv.findings if f.severity == "AMBER"),
            "decisions": len(rv.decisions)}
