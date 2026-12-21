"""Read-only export from Microsoft Intune (Microsoft Graph) to devices.csv and installs.csv.

Reads the Windows devices (name, primary user, OS version, model, free disk, management agent, last check-in), joins the
hardware readiness that Get-Win11Readiness.ps1 collected on each device, puts each device in its wave from the Entra ID
group of that wave, and lists which of the applications in apps.csv each device has. It only sends GET requests.

    export GRAPH_TOKEN=...      # an access token with DeviceManagementManagedDevices.Read.All and GroupMember.Read.All
    python scripts/export_intune.py --out data/ --readiness readiness.csv --apps data/apps.csv \
        --wave "W4=Win11 Wave 4 - Bilbao" --wave "W5=Win11 Wave 5 - Zaragoza"

Upgrade results (failed, rolled back) are not in these endpoints: add them to devices.csv from the Windows Update for
Business reports or the Configuration Manager deployment status (docs/intune-export.md). Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

GRAPH = "https://graph.microsoft.com/v1.0"
HEAD = ["Device", "User", "Site", "Department", "Manufacturer", "Model", "OSVersion", "TPM", "SecureBoot", "BootMode", "CPU", "CPUSupported", "RAMGB",
        "FreeDiskGB", "Management", "LastSeen", "Wave", "ESU", "UpgradeStatus", "UpgradeDate", "ErrorCode", "Attempts", "LastAttempt", "Role"]
AGENT = {"mdm": "Intune", "configurationManagerClientMdm": "Co-managed", "configurationManagerClientMdmEas": "Co-managed",
         "configurationManagerClient": "MECM", "intuneClient": "Intune", "easMdm": "Intune"}


def get(url: str, token: str) -> list[dict]:
    """Every page of a Graph collection."""
    out = []
    while url:
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.load(r)
        out += body.get("value", [])
        url = body.get("@odata.nextLink")
    return out


def readiness(path: Path | None) -> dict:
    if not path:
        return {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return {r["Device"].strip().lower(): r for r in csv.DictReader(fh) if r.get("Device")}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, default=Path("data"))
    p.add_argument("--readiness", type=Path, help="CSV collected from Get-Win11Readiness.ps1 on each device")
    p.add_argument("--apps", type=Path, help="apps.csv: only these applications go to installs.csv")
    p.add_argument("--wave", action="append", default=[], help="WAVE=Entra ID group name, once per wave")
    a = p.parse_args(argv)
    token = os.environ.get("GRAPH_TOKEN")
    if not token:
        print("error: set GRAPH_TOKEN to a Microsoft Graph access token (read-only scopes)", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    sel = "id,deviceName,userPrincipalName,operatingSystem,osVersion,manufacturer,model,freeStorageSpaceInBytes,physicalMemoryInBytes," \
          "managementAgent,lastSyncDateTime"
    devices = get(f"{GRAPH}/deviceManagement/managedDevices?$filter=" + urllib.parse.quote("operatingSystem eq 'Windows'") + f"&$select={sel}", token)
    waves = {}
    for spec in a.wave:
        wave, _, group = spec.partition("=")
        gs = get(f"{GRAPH}/groups?$filter=" + urllib.parse.quote(f"displayName eq '{group}'") + "&$select=id", token)
        for g in gs:
            for m in get(f"{GRAPH}/groups/{g['id']}/members/microsoft.graph.device?$select=displayName", token):
                waves[(m.get("displayName") or "").lower()] = wave
    ready = readiness(a.readiness)
    rows = []
    for x in devices:
        name = x.get("deviceName") or ""
        r = ready.get(name.lower(), {})
        ram = (x.get("physicalMemoryInBytes") or 0) / 2**30
        rows.append({"Device": name, "User": x.get("userPrincipalName") or "", "Manufacturer": x.get("manufacturer") or "", "Model": x.get("model") or "",
                     "OSVersion": x.get("osVersion") or "", "TPM": r.get("TPM", ""), "SecureBoot": r.get("SecureBoot", ""), "BootMode": r.get("BootMode", ""),
                     "CPU": r.get("CPU", ""), "CPUSupported": r.get("CPUSupported", ""), "RAMGB": r.get("RAMGB") or (f"{ram:.0f}" if ram else ""),
                     "FreeDiskGB": f"{(x.get('freeStorageSpaceInBytes') or 0) / 2**30:.0f}" if x.get("freeStorageSpaceInBytes") else r.get("FreeDiskGB", ""),
                     "Management": AGENT.get(x.get("managementAgent") or "", x.get("managementAgent") or ""), "LastSeen": (x.get("lastSyncDateTime") or "")[:19],
                     "Wave": waves.get(name.lower(), ""), "UpgradeStatus": "Upgraded" if (x.get("osVersion") or "").startswith("10.0.2") else ""})
    with open(a.out / "devices.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HEAD, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    if a.apps:
        with open(a.apps, encoding="utf-8-sig", newline="") as fh:
            wanted = {(r.get("App") or "").strip().lower(): r["App"].strip() for r in csv.DictReader(fh) if r.get("App")}
        installs = []
        for app in get(f"{GRAPH}/deviceManagement/detectedApps?$select=id,displayName", token):
            name = (app.get("displayName") or "").lower()
            hit = next((v for k, v in wanted.items() if k and name.startswith(k)), None)
            if hit:
                for m in get(f"{GRAPH}/deviceManagement/detectedApps/{app['id']}/managedDevices?$select=deviceName", token):
                    installs.append((m.get("deviceName") or "", hit))
        with open(a.out / "installs.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["Device", "App"])
            w.writerows(sorted(set(installs)))
    print(f"{len(rows)} Windows devices to {a.out / 'devices.csv'}" + (f", {len(waves)} in a wave" if waves else "")
          + (", installs.csv written" if a.apps else ""))
    print("Fill in Site, Department, ESU and the upgrade results before running the review (docs/intune-export.md).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
