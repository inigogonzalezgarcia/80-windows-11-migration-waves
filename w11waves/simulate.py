"""The fictional demo: Litware, a made-up distributor with its head office in Madrid, offices in Barcelona and Bilbao and a
warehouse in Zaragoza, reviewing its Windows 11 migration on Monday 21 December 2026 at 09:00: 256 devices, seven waves
(a pilot, three done or running, three to come), eight applications and what is installed where. Everything is
fictional: the company, the people, the devices and the figures. The problems are placed on purpose (see the README)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

DEV_HEAD = ["Device", "User", "Site", "Department", "Manufacturer", "Model", "OSVersion", "TPM", "SecureBoot", "BootMode", "CPU", "CPUSupported", "RAMGB",
            "FreeDiskGB", "Management", "LastSeen", "Wave", "ESU", "UpgradeStatus", "UpgradeDate", "ErrorCode", "Attempts", "LastAttempt", "Role"]
WAVE_HEAD = ["Wave", "Name", "PlannedStart", "PlannedEnd", "GoNoGo", "ChangeRef", "Owner", "Pilot", "Notes"]
WAVES = [
    ("W0", "Pilot · IT", "2026-06-08", "2026-06-19", "2026-06-03", "CHG-2210", "Workplace engineering", "Yes", "23H2 image; production waves on 24H2"),
    ("W1", "Madrid · Finance and HR", "2026-10-05", "2026-10-16", "2026-09-28", "CHG-2391", "Migration lead", "No", ""),
    ("W2", "Madrid · Sales and Operations", "2026-11-02", "2026-11-20", "2026-10-26", "CHG-2433", "Migration lead", "No", ""),
    ("W3", "Barcelona office", "2026-11-30", "2026-12-18", "2026-11-23", "CHG-2480", "Migration lead", "No", ""),
    ("W4", "Bilbao office", "2027-01-11", "2027-01-22", "", "", "Migration lead", "No", "after the Christmas change freeze"),
    ("W5", "Zaragoza warehouse", "2027-01-25", "2027-02-05", "2027-01-18", "CHG-2517", "Migration lead", "No", "weekend slots for the shared PCs"),
    ("W6", "Madrid · Engineering", "2027-02-08", "2027-02-26", "2027-02-01", "CHG-2520", "Migration lead", "No", ""),
]
APP_HEAD = ["App", "Vendor", "Version", "Owner", "Critical", "Win11", "TestedOn", "Notes"]
APPS = [
    ("Microsoft 365 Apps", "Microsoft", "Current Channel", "Workplace engineering", "Yes", "Certified by vendor", "", ""),
    ("NetGate VPN", "NetGate", "6.2", "Network team", "Yes", "Tested with issues", "2026-11-26",
     "the profile does not survive the upgrade; reinstall it afterwards"),
    ("FinanzasPlus", "FinanzasPlus", "12.4", "Finance", "Yes", "Tested OK", "2026-09-15", ""),
    ("PlanoCAD", "Plano Software", "2024 SP2", "Engineering", "Yes", "Certified by vendor", "2026-11-03", ""),
    ("LabelPro", "LabelPro", "7.2", "Bilbao logistics", "No", "Failed", "2026-12-14",
     "prints blank labels with the Windows 11 print driver; the vendor's fix is due in the first quarter"),
    ("TransLog Client", "TransLog", "3.4", "Logistics IT", "Yes", "Not tested", "", ""),
    ("WMS Desk", "Almacen Sistemas", "5.2", "", "Yes", "Not tested", "", "runs on the warehouse shared PCs"),
    ("Timesheet Classic", "in-house", "2.1", "", "No", "Not tested", "", ""),
]
FIRST = ["Ana", "Luis", "Marta", "Javier", "Lucia", "Pablo", "Elena", "Diego", "Carmen", "Sergio", "Laura", "Raul", "Irene", "Hugo", "Nuria", "Ivan",
         "Sara", "Alberto", "Paula", "Mario", "Clara", "Adrian", "Rocio", "Oscar", "Teresa", "Victor", "Alba", "Jorge", "Eva", "Ruben", "Silvia"]
LAST = ["Garcia", "Martin", "Lopez", "Sanchez", "Romero", "Navarro", "Torres", "Dominguez", "Vazquez", "Ramos", "Gil", "Serrano", "Blanco", "Molina",
        "Morales", "Ortega", "Delgado", "Castro", "Ortiz", "Rubio", "Marin", "Sanz", "Iglesias", "Nunez", "Medina", "Garrido", "Cortes", "Santos"]
HW = {  # model -> manufacturer, CPU, CPU supported, RAM
    "ThinkPad T14 Gen 3": ("Lenovo", "Intel Core i5-1245U", "Yes", 16), "ThinkPad T14 Gen 2": ("Lenovo", "Intel Core i5-1145G7", "Yes", 16),
    "EliteBook 840 G8": ("HP", "Intel Core i5-1145G7", "Yes", 16), "EliteBook 840 G5": ("HP", "Intel Core i5-8350U", "Yes", 8),
    "ProBook 450 G7": ("HP", "Intel Core i5-10210U", "Yes", 8), "OptiPlex 7070 Micro": ("Dell", "Intel Core i5-9500T", "Yes", 8),
    "Precision 3660": ("Dell", "Intel Core i7-12700", "Yes", 32), "ThinkCentre M70q Gen 3": ("Lenovo", "Intel Core i5-12400T", "Yes", 8),
    "Surface Laptop 5": ("Microsoft", "Intel Core i5-1245U", "Yes", 16), "ThinkPad T470": ("Lenovo", "Intel Core i5-7300U", "No", 8),
    "OptiPlex 3050 Micro": ("Dell", "Intel Core i5-7500T", "No", 8), "EliteDesk 800 G3 Mini": ("HP", "Intel Core i5-6500T", "No", 8),
}
W10, W11_23, W11_24, W11_25 = "10.0.19045.6456", "10.0.22631.6276", "10.0.26100.7462", "10.0.26200.7462"
SITES = {"MAD": "Madrid HQ", "BCN": "Barcelona office", "BIO": "Bilbao office", "ZAZ": "Zaragoza warehouse"}
BOX = {"m365": "Microsoft 365 Apps", "vpn": "NetGate VPN", "fin": "FinanzasPlus", "cad": "PlanoCAD", "label": "LabelPro", "translog": "TransLog Client",
       "wms": "WMS Desk", "time": "Timesheet Classic"}


class _Gen:
    def __init__(self):
        self.rows, self.installs, self.n, self.u = [], [], 0, 0

    def user(self) -> str:
        self.u += 1
        return f"{FIRST[(self.u * 7) % len(FIRST)].lower()}.{LAST[(self.u * 11) % len(LAST)].lower()}@litware.example"

    def add(self, site, dept, model, os_, wave="", *, kind="L", user=None, tpm="2.0", sb="On", boot="UEFI", disk=None, mgmt="Intune",
            seen="2026-12-21 08:4{}", esu="", status=None, upgraded="", error="", attempts=0, last_try="", role="", apps=()):
        self.n += 1
        maker, cpu, cpuok, ram = HW[model]
        name = f"LW-{site}-{kind}{self.n:04d}"
        if os_ == W10:
            esu = esu or "Yes"
            status = status or ("Scheduled" if wave in ("W4", "W5", "W6") else "Not started")
        else:
            esu, status = "", status or "Upgraded"
        self.rows.append([name, "" if user == "" else user or self.user(), SITES[site], dept, maker, model, os_, tpm, sb, boot, cpu, cpuok, ram,
                          disk if disk is not None else 40 + (self.n * 37) % 160, mgmt, seen.format(self.n % 10), wave, esu, status, upgraded, error,
                          attempts, last_try, role])
        if os_ == W10 and status != "Upgraded":
            self.installs += [(name, BOX[a]) for a in ("m365",) + tuple(apps)]
        return name


def build() -> _Gen:
    g = _Gen()
    # Madrid: the pilot (ten devices left on 23H2), Finance and HR (the seven T470s taken out of the wave), Sales and Operations, Engineering to come
    for i in range(16):
        g.add("MAD", "IT", "ThinkPad T14 Gen 3", W11_23 if i < 10 else W11_24, "W0", upgraded="2026-06-1{}".format(i % 9))
    for i in range(33):
        g.add("MAD", "Finance" if i < 20 else "HR", "ThinkPad T14 Gen 2" if i % 2 else "EliteBook 840 G8", W11_24, "W1", upgraded=f"2026-10-{5 + i % 10:02d}")
    for i in range(7):
        g.add("MAD", "Finance", "ThinkPad T470", W10, "", esu="No", disk=60 + i)
    for i in range(46):
        seen = "2026-11-1{}" if i in (11, 30) else "2026-12-21 08:4{}"
        g.add("MAD", "Sales" if i < 28 else "Operations", "ThinkPad T14 Gen 2" if i % 3 else "EliteBook 840 G8", W11_24, "W2",
              upgraded=f"2026-11-{2 + i % 18:02d}", seen=seen)
    for i in range(30):
        if i < 8:
            g.add("MAD", "Engineering", "Precision 3660", W10, "W6", kind="D", disk=(18, 21)[i] if i < 2 else None, apps=("cad",))
        elif i < 13:
            g.add("MAD", "Engineering", "EliteBook 840 G5", W10, "W6", sb="Off", boot="Legacy", apps=("vpn", "cad", "time"))
        elif i < 15:
            g.add("MAD", "Engineering", "OptiPlex 7070 Micro", W10, "W6", kind="D", tpm="2.0 (disabled)", apps=("cad",))
        else:
            g.add("MAD", "Engineering", "ThinkPad T14 Gen 2", W10, "W6", disk=12 if i == 20 else None, apps=("vpn",))
    for i in range(5):
        g.add("MAD", "IT", "ThinkCentre M70q Gen 3", W10, "", kind="D", user="", role=("meeting room", "loan PC", "loan PC", "training room", "spare")[i])
    g.add("MAD", "Facilities", "EliteDesk 800 G3 Mini", W10, "", kind="K", user="", mgmt="None", esu="No", seen="2026-12-20 18:0{}", role="reception kiosk")
    g.add("MAD", "Facilities", "EliteDesk 800 G3 Mini", W10, "", kind="K", user="", mgmt="None", esu="No", seen="2026-12-19 19:1{}", role="visitor kiosk")
    g.add("MAD", "IT", "ThinkCentre M70q Gen 3", W10, "", kind="D", user="", mgmt="None", esu="No", seen="2026-12-18 17:2{}", role="boardroom PC")
    for i in range(10):
        g.add("MAD", ("Sales", "Operations", "HR")[i % 3], "Surface Laptop 5", W11_25, "", upgraded="")
    # Barcelona: the wave that ended on Friday
    for i in range(48):
        model = "ProBook 450 G7" if i % 2 else "ThinkPad T14 Gen 2"
        if i < 34:
            g.add("BCN", "Sales" if i % 3 else "Operations", model, W11_24, "W3", upgraded=f"2026-12-{1 + i % 17:02d}", apps=("vpn",))
        elif i < 38:
            g.add("BCN", "Sales", "ProBook 450 G7", W10, "W3", status="Failed", error="0xC1900101", attempts=2, last_try=f"2026-12-{9 + i % 3:02d} 10:15",
                  esu="No", apps=("vpn",))
        elif i < 40:
            g.add("BCN", "Operations", model, W10, "W3", status="Failed", error="0x80070070", attempts=1, last_try="2026-12-18 11:40", disk=9,
                  apps=("vpn",))
        elif i < 43:
            g.add("BCN", "Sales", model, W10, "W3", status="Rolled back", error="NetGate VPN would not connect", attempts=1,
                  last_try=f"2026-12-{14 + i % 3:02d} 09:30", apps=("vpn",))
        else:
            g.add("BCN", "Sales", model, W10, "W3", seen="2026-11-1{}" if i in (43, 44) else "2026-12-21 08:4{}", apps=("vpn",))
    g.add("BCN", "IT", "ThinkCentre M70q Gen 3", W11_24, "", kind="D", user="", role="meeting room")
    g.add("BCN", "IT", "ThinkCentre M70q Gen 3", W11_24, "", kind="D", user="", role="meeting room")
    g.add("BCN", "IT", "ThinkPad T14 Gen 2", W10, "", user="", role="spare")
    g.add("BCN", "IT", "ThinkPad T14 Gen 2", W10, "", user="", role="spare")
    # Bilbao: three weeks to go, a label printer app that fails and a critical app nobody has tested
    for i in range(28):
        apps = ("vpn",) + (("label",) if i < 9 else ()) + (("translog",) if i < 12 else ())
        g.add("BIO", "Logistics" if i < 12 else "Sales", "ThinkPad T14 Gen 2" if i % 4 else "OptiPlex 7070 Micro", W10, "W4", kind="L" if i % 4 else "D",
              apps=apps)
    g.add("BIO", "Sales", "Surface Laptop 5", W11_24, "")
    g.add("BIO", "Sales", "Surface Laptop 5", W11_24, "")
    # Zaragoza: the warehouse shared PCs cannot run Windows 11
    for i in range(24):
        if i < 14:
            g.add("ZAZ", "Warehouse", "OptiPlex 3050 Micro", W10, "W5", kind="D", user="", role="shared warehouse PC", apps=("wms",))
        else:
            g.add("ZAZ", "Warehouse office", "ThinkPad T14 Gen 2", W10, "W5", apps=("vpn", "wms"))
    return g


SETTINGS = {
    "organisation": "Litware",
    "review": "2026-12-21 09:00",
    "target_release": "24H2",
    "out_of_service": {"21H2": "2024-10-08", "22H2": "2025-10-14", "23H2": "2026-11-10"},
    "win10_end": "2025-10-14",
    "min_ram_gb": 8,
    "min_free_disk_gb": 25,
    "seen_days": 30,
    "lead_days": 42,
    "app_days": 30,
    "gonogo_days": 21,
    "retry_days": 3,
    "max_fail_rate": 5.0,
    "score_amber": 90.0,
    "score_red": 75.0,
    "previous_score": 60.5,
    "owners": {"workplace": "Workplace engineering", "desk": "Service desk", "apps": "Application owners", "assets": "IT asset management",
               "lead": "Migration lead"},
}


def _csv(path: Path, head: list[str], rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def write(folder: Path) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    g = build()
    _csv(folder / "devices.csv", DEV_HEAD, g.rows)
    _csv(folder / "waves.csv", WAVE_HEAD, WAVES)
    _csv(folder / "apps.csv", APP_HEAD, APPS)
    _csv(folder / "installs.csv", ["Device", "App"], g.installs)
    (folder / "settings.json").write_text(json.dumps(SETTINGS, indent=2) + "\n", encoding="utf-8")
