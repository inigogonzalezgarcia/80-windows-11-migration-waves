"""Loading: every Windows device with its user, site, hardware, firmware, free disk, management, last check-in, wave,
Extended Security Updates and upgrade result (devices.csv); the migration waves with their dates, go/no-go and change
(waves.csv); the applications with their owner and Windows 11 test result (apps.csv); and which application is on which
device (installs.csv). Forgiving column names. devices.csv is required."""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

DEVICE_ALIASES = {"name": ["Device", "DeviceName", "Device name", "Name", "Hostname", "Computer"],
                  "user": ["User", "PrimaryUser", "Primary user", "UserPrincipalName", "UPN"], "site": ["Site", "Location", "Office"],
                  "dept": ["Department", "Dept", "Team"], "maker": ["Manufacturer", "Make", "Vendor"], "model": ["Model"],
                  "osversion": ["OSVersion", "OS version", "osVersion", "Version"], "os": ["OS", "OperatingSystem", "Operating system"],
                  "build": ["Build", "Release", "DisplayVersion", "Feature update"], "tpm": ["TPM", "TPMVersion", "TPM version"],
                  "secureboot": ["SecureBoot", "Secure Boot"], "boot": ["BootMode", "Boot mode", "Firmware", "BIOS mode"],
                  "cpu": ["CPU", "Processor"], "cpuok": ["CPUSupported", "CPU supported", "ProcessorSupported"],
                  "ram": ["RAMGB", "RAM", "Memory", "MemoryGB"], "disk": ["FreeDiskGB", "Free disk", "FreeGB", "FreeSpaceGB"],
                  "mgmt": ["Management", "ManagementAgent", "Managed by", "Agent"], "seen": ["LastSeen", "Last seen", "LastSync", "Last check-in", "lastSyncDateTime"],
                  "wave": ["Wave", "Ring", "Group"], "esu": ["ESU", "ESU active", "Extended Security Updates"],
                  "status": ["UpgradeStatus", "Upgrade status", "Status", "State"], "upgraded": ["UpgradeDate", "Upgrade date", "UpgradedOn"],
                  "error": ["ErrorCode", "Error", "Error code", "Result"], "attempts": ["Attempts", "Tries"],
                  "last_try": ["LastAttempt", "Last attempt", "AttemptDate"], "role": ["Role", "Usage", "Type"]}
WAVE_ALIASES = {"id": ["Wave", "ID", "Ring"], "name": ["Name", "Description"], "start": ["PlannedStart", "Start", "Planned start"],
                "end": ["PlannedEnd", "End", "Planned end"], "gonogo": ["GoNoGo", "Go/no-go", "Go no go"], "change": ["ChangeRef", "Change", "Ticket"],
                "owner": ["Owner", "Lead"], "pilot": ["Pilot"], "notes": ["Notes", "Comments"]}
APP_ALIASES = {"name": ["App", "Application", "Name"], "vendor": ["Vendor", "Publisher"], "version": ["Version"],
               "owner": ["Owner", "AppOwner", "App owner"], "critical": ["Critical", "Tier", "Business critical"],
               "result": ["Win11", "Windows 11", "Result", "TestResult", "Status"], "tested": ["TestedOn", "Tested on", "Tested"],
               "notes": ["Notes", "Comments"]}
INSTALL_ALIASES = {"device": ["Device", "DeviceName", "Computer"], "app": ["App", "Application", "Name"]}
FILES = {"devices.csv": "Devices", "waves.csv": "Waves", "apps.csv": "Applications", "installs.csv": "Installed applications"}
# Windows build numbers (the third part of the OS version) and the feature update they are
BUILDS = {10240: ("10", "1507"), 14393: ("10", "1607"), 17763: ("10", "1809"), 19041: ("10", "2004"), 19042: ("10", "20H2"), 19043: ("10", "21H1"),
          19044: ("10", "21H2"), 19045: ("10", "22H2"), 22000: ("11", "21H2"), 22621: ("11", "22H2"), 22631: ("11", "23H2"), 26100: ("11", "24H2"),
          26200: ("11", "25H2")}


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def yes(v) -> bool:
    return _norm(v) in {"yes", "y", "true", "1", "x", "on", "critical", "si", "enabled", "active", "supported", "ok"}


def parse_dt(v) -> datetime | None:
    s = str(v or "").strip().replace("Z", "")
    if "." in s and ("T" in s or ":" in s):
        s = s.split(".")[0]
    s = re.sub(r"[+-]\d\d:?\d\d$", "", s) if "T" in s else s
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d",
                "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def parse_d(v) -> date | None:
    x = parse_dt(v)
    return x.date() if x else None


def num(v) -> float | None:
    s = str(v or "").strip().replace(" ", "").replace("\u00a0", "")
    s = re.sub(r"(?i)\s*gb$", "", s)
    if not s:
        return None
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def windows(osversion: str = "", os_: str = "", build: str = "") -> tuple[str, str]:
    """('10' or '11' or '', feature update such as '22H2' or '24H2') from '10.0.26100.2605', or from 'Windows 11' and '24H2'."""
    m = re.search(r"10\.0\.(\d{5})", str(osversion or ""))
    if m:
        b = int(m.group(1))
        if b in BUILDS:
            return BUILDS[b]
        return ("11", "") if b >= 22000 else ("10", "")
    n = _norm(os_)
    ver = "11" if "11" in n else "10" if "10" in n else ""
    rel = str(build or "").strip().upper()
    return ver, rel


def release_key(rel: str) -> tuple:
    """'24H2' -> (24, 2), for comparing feature updates."""
    m = re.fullmatch(r"(\d\d)H(\d)", str(rel or "").strip().upper())
    return (int(m.group(1)), int(m.group(2))) if m else ()


def tpm(v) -> str:
    """'2.0', '2.0-off' (present but disabled), '1.2' or 'none'."""
    n = _norm(v)
    if not n or n in {"none", "no", "absent", "not present", "0", "false"}:
        return "none"
    if "1.2" in n:
        return "1.2"
    if any(w in n for w in ("disabled", "off", "not ready", "inactive", "not enabled")):
        return "2.0-off"
    return "2.0"


def secureboot(v) -> str:
    """'on', 'off' (capable, not switched on) or 'unsupported'."""
    n = _norm(v)
    if n in {"on", "yes", "true", "enabled", "1"}:
        return "on"
    if any(w in n for w in ("unsupported", "not supported", "n/a", "legacy")):
        return "unsupported"
    return "off" if n else "on"


def mgmt(v) -> str:
    """'intune', 'co-managed', 'mecm' or 'none'."""
    n = _norm(v)
    if not n or n in {"none", "unmanaged", "no", "-"}:
        return "none"
    if "co" in n and ("manag" in n or "mdm" in n) or ("configurationmanager" in n.replace(" ", "") and "mdm" in n):
        return "co-managed"
    if any(w in n for w in ("mecm", "sccm", "configmgr", "configuration manager", "configurationmanager")):
        return "mecm"
    return "intune"


def status(v) -> str:
    """'upgraded', 'failed', 'rolled back', 'scheduled' or 'not started'."""
    n = _norm(v)
    if any(w in n for w in ("rolled", "rollback", "reverted")):
        return "rolled back"
    if any(w in n for w in ("fail", "error")):
        return "failed"
    if any(w in n for w in ("upgraded", "done", "complete", "success", "migrated")):
        return "upgraded"
    if any(w in n for w in ("schedul", "pending", "in progress", "offered", "download")):
        return "scheduled"
    return "not started"


def result(v) -> str:
    """App test result: 'certified', 'ok', 'issues', 'failed' or 'untested'."""
    n = _norm(v)
    if "certif" in n or "vendor" in n:
        return "certified"
    if "fail" in n or "block" in n or "not compatible" in n or "incompatible" in n:
        return "failed"
    if "issue" in n or "workaround" in n or "partial" in n:
        return "issues"
    if n in {"ok", "pass", "passed", "tested ok", "works", "compatible", "yes"} or "tested ok" in n or "pass" in n:
        return "ok"
    return "untested"


@dataclass
class Device:
    name: str
    user: str = ""
    site: str = ""
    dept: str = ""
    maker: str = ""
    model: str = ""
    ver: str = ""
    rel: str = ""
    tpm: str = "2.0"
    secureboot: str = "on"
    boot: str = "uefi"
    cpu: str = ""
    cpuok: bool | None = None
    ram: float | None = None
    disk: float | None = None
    mgmt: str = "intune"
    seen: datetime | None = None
    wave: str = ""
    esu: bool = False
    status: str = "not started"
    upgraded: date | None = None
    error: str = ""
    attempts: int = 0
    last_try: datetime | None = None
    role: str = ""

    @property
    def os(self) -> str:
        return f"Windows {self.ver} {self.rel}".strip() if self.ver else "?"


@dataclass
class Wave:
    id: str
    name: str = ""
    start: date | None = None
    end: date | None = None
    gonogo: date | None = None
    change: str = ""
    owner: str = ""
    pilot: bool = False
    notes: str = ""

    @property
    def label(self) -> str:
        return f"{self.id} {self.name}".strip()


@dataclass
class App:
    name: str
    vendor: str = ""
    version: str = ""
    owner: str = ""
    critical: bool = False
    result: str = "untested"
    tested: date | None = None
    notes: str = ""


@dataclass
class Settings:
    organisation: str = "Your organisation"
    review: datetime = field(default_factory=datetime.now)
    target_release: str = "24H2"              # the Windows 11 feature update this organisation deploys
    out_of_service: dict = field(default_factory=lambda: {"21H2": "2024-10-08", "22H2": "2025-10-14", "23H2": "2026-11-10"})  # Enterprise and Education
    win10_end: str = "2025-10-14"             # end of support of Windows 10, after which only ESU devices get security updates
    min_ram_gb: float = 4                     # Windows 11's own minimum; many organisations set 8
    min_free_disk_gb: float = 25              # free space the feature update needs in practice
    seen_days: int = 30                       # a device not seen for this long is stale
    lead_days: int = 42                       # time to buy and prepare a replacement before its wave
    app_days: int = 30                        # an app blocker or an untested critical app this close to a wave is red
    gonogo_days: int = 21                     # a wave starting within this many days needs its go/no-go date and change
    retry_days: int = 3                       # a failed upgrade not retried for this long
    max_fail_rate: float = 5.0                # % of the attempted devices of a wave that failed or rolled back
    score_amber: float = 90.0
    score_red: float = 75.0
    previous_score: float | None = None
    owners: dict = field(default_factory=lambda: {"workplace": "Workplace engineering", "desk": "Service desk", "apps": "Application owners",
                                                  "assets": "IT asset management", "lead": "Migration lead"})


@dataclass
class Data:
    devices: list[Device]
    waves: list[Wave] = field(default_factory=list)
    apps: list[App] = field(default_factory=list)
    installs: dict = field(default_factory=dict)      # device name -> set of app names
    settings: Settings = field(default_factory=Settings)
    files: dict = field(default_factory=dict)


def _read(path: Path) -> list[dict]:
    raw = path.read_bytes()
    text = raw.decode("utf-16") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8-sig")
    lines = [ln for ln in text.splitlines() if not ln.startswith("#TYPE")]
    head = lines[0] if lines else ""
    delim = "," if head.count(",") >= head.count(";") else ";"
    return list(csv.DictReader(lines, delimiter=delim))


def _rows(path: Path, aliases: dict) -> list[dict]:
    rows = _read(path)
    fields = list(rows[0].keys()) if rows else []
    lower = {_norm(f): f for f in fields if f}
    pick = {}
    for k, names in aliases.items():
        for n in names:
            if _norm(n) in lower:
                pick[k] = lower[_norm(n)]
                break
    return [{k: str(r.get(col) or "").strip() for k, col in pick.items()} for r in rows]


def _settings(path: Path) -> Settings:
    s = Settings()
    if not path.exists():
        return s
    for k, v in json.loads(path.read_text(encoding="utf-8")).items():
        if k == "review":
            s.review = parse_dt(v) or s.review
        elif k == "owners" and isinstance(v, dict):
            s.owners.update(v)
        elif hasattr(s, k):
            setattr(s, k, v)
    return s


def load(folder: Path) -> Data:
    folder = Path(folder)
    if not (folder / "devices.csv").exists():
        raise FileNotFoundError(f"{folder / 'devices.csv'} not found: see docs/data-format.md")
    d = Data(devices=[], settings=_settings(folder / "settings.json"))
    for r in _rows(folder / "devices.csv", DEVICE_ALIASES):
        if not r.get("name"):
            continue
        ver, rel = windows(r.get("osversion", ""), r.get("os", ""), r.get("build", ""))
        if r.get("build") and ver:
            rel = r["build"].strip().upper()
        cpuok = None if not r.get("cpuok") else yes(r["cpuok"])
        boot = "legacy" if any(w in _norm(r.get("boot")) for w in ("legacy", "csm", "bios")) else "uefi"
        d.devices.append(Device(r["name"], r.get("user", ""), r.get("site", ""), r.get("dept", ""), r.get("maker", ""), r.get("model", ""), ver, rel,
                                tpm(r.get("tpm")), secureboot(r.get("secureboot")), boot, r.get("cpu", ""), cpuok, num(r.get("ram")), num(r.get("disk")),
                                mgmt(r.get("mgmt")), parse_dt(r.get("seen")), r.get("wave", ""), yes(r.get("esu")), status(r.get("status")),
                                parse_d(r.get("upgraded")), r.get("error", ""), int(num(r.get("attempts")) or 0), parse_dt(r.get("last_try")),
                                r.get("role", "")))
    d.files = {"devices.csv": len(d.devices)}
    f = folder / "waves.csv"
    if f.exists():
        for r in _rows(f, WAVE_ALIASES):
            if r.get("id"):
                d.waves.append(Wave(r["id"], r.get("name", ""), parse_d(r.get("start")), parse_d(r.get("end")), parse_d(r.get("gonogo")),
                                    r.get("change", ""), r.get("owner", ""), yes(r.get("pilot")), r.get("notes", "")))
        d.files["waves.csv"] = len(d.waves)
    f = folder / "apps.csv"
    if f.exists():
        for r in _rows(f, APP_ALIASES):
            if r.get("name"):
                d.apps.append(App(r["name"], r.get("vendor", ""), r.get("version", ""), r.get("owner", ""), yes(r.get("critical")),
                                  result(r.get("result")), parse_d(r.get("tested")), r.get("notes", "")))
        d.files["apps.csv"] = len(d.apps)
    f = folder / "installs.csv"
    if f.exists():
        n = 0
        for r in _rows(f, INSTALL_ALIASES):
            if r.get("device") and r.get("app"):
                d.installs.setdefault(_norm(r["device"]), set()).add(_norm(r["app"]))
                n += 1
        d.files["installs.csv"] = n
    return d
