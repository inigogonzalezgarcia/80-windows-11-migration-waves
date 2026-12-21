import csv
import json
from pathlib import Path

from w11waves import simulate
from w11waves.checks import review, summary
from w11waves.cli import main, run
from w11waves.model import load, mgmt, num, parse_dt, release_key, result, secureboot, status, tpm, windows

DEV = ["Device", "User", "Site", "Department", "Manufacturer", "Model", "OSVersion", "TPM", "SecureBoot", "BootMode", "CPU", "CPUSupported", "RAMGB",
       "FreeDiskGB", "Management", "LastSeen", "Wave", "ESU", "UpgradeStatus", "UpgradeDate", "ErrorCode", "Attempts", "LastAttempt", "Role"]
W10, W11 = "10.0.19045.6456", "10.0.26100.7462"


def _csv(path: Path, head: list[str], rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def device(**kw) -> dict:
    r = {"Device": "PC1", "User": "a.user@example.com", "Site": "HQ", "Department": "Sales", "Manufacturer": "Lenovo", "Model": "ThinkPad T14 Gen 2",
         "OSVersion": W10, "TPM": "2.0", "SecureBoot": "On", "BootMode": "UEFI", "CPU": "Intel Core i5-1145G7", "CPUSupported": "Yes", "RAMGB": 16,
         "FreeDiskGB": 120, "Management": "Intune", "LastSeen": "2026-12-21 08:00", "Wave": "W2", "ESU": "Yes", "UpgradeStatus": "Scheduled",
         "UpgradeDate": "", "ErrorCode": "", "Attempts": 0, "LastAttempt": "", "Role": ""}
    r.update(kw)
    return r


WAVES = [("W1", "Done", "2026-11-02", "2026-11-13", "2026-10-26", "CHG-1"), ("W2", "Next", "2027-03-01", "2027-03-12", "2027-02-22", "CHG-2")]


def write(tmp: Path, devices=None, waves=None, apps=None, installs=None, settings=None) -> Path:
    for f in tmp.glob("*.csv"):
        f.unlink()
    ds = devices or [device()]
    _csv(tmp / "devices.csv", DEV, [[r[k] for k in DEV] for r in ds])
    _csv(tmp / "waves.csv", ["Wave", "Name", "PlannedStart", "PlannedEnd", "GoNoGo", "ChangeRef"], waves or WAVES)
    if apps:
        _csv(tmp / "apps.csv", ["App", "Version", "Owner", "Critical", "Win11", "TestedOn", "Notes"], apps)
    if installs:
        _csv(tmp / "installs.csv", ["Device", "App"], installs)
    st = {"organisation": "Test", "review": "2026-12-21 09:00", "min_ram_gb": 8}
    st.update(settings or {})
    (tmp / "settings.json").write_text(json.dumps(st), encoding="utf-8")
    return tmp


def codes(rv) -> set:
    return {f.code for f in rv.findings}


def test_parsing():
    assert windows("10.0.26100.7462") == ("11", "24H2") and windows("10.0.19045.1") == ("10", "22H2") and windows("10.0.22631") == ("11", "23H2")
    assert windows("", "Windows 11 Enterprise", "24h2") == ("11", "24H2") and release_key("24H2") > release_key("23H2")
    assert tpm("2.0") == "2.0" and tpm("2.0 (disabled)") == "2.0-off" and tpm("1.2") == "1.2" and tpm("") == "none"
    assert secureboot("Off") == "off" and secureboot("Unsupported") == "unsupported" and secureboot("") == "on"
    assert mgmt("Co-managed") == "co-managed" and mgmt("ConfigMgr") == "mecm" and mgmt("MDM") == "intune" and mgmt("") == "none"
    assert status("Rolled back") == "rolled back" and status("Failed") == "failed" and status("Completed") == "upgraded" and status("") == "not started"
    assert result("Certified by vendor") == "certified" and result("Tested OK") == "ok" and result("Failed") == "failed" and result("") == "untested"
    assert num("25,5 GB") == 25.5 and parse_dt("21/12/2026 09:00").hour == 9


def test_clean_plan_has_no_findings(tmp_path):
    rv = review(load(write(tmp_path, [device(), device(Device="PC2", OSVersion=W11, Wave="W1", UpgradeStatus="Upgraded", ESU="")])))
    assert rv.findings == [] and rv.score == 100.0 and rv.status == "GREEN" and rv.on11 == 1


def test_hardware_to_replace_and_firmware(tmp_path):
    soon = [("W1", "Soon", "2027-01-11", "2027-01-22", "2027-01-04", "CHG-1"), ("W2", "Later", "2027-06-01", "2027-06-12", "", "")]
    rv = review(load(write(tmp_path, [device(Device="OLD", Wave="W1", CPUSupported="No", CPU="Intel Core i5-7300U"),
                                      device(Device="LATER", Wave="W2", TPM="1.2"), device(Device="FIX", Wave="W2", BootMode="Legacy", SecureBoot="Off"),
                                      device(Device="TPMOFF", Wave="W1", TPM="2.0 (disabled)")], waves=soon)))
    rep = {f.subject: f.severity for f in rv.findings if f.code == "HW-REPLACE"}
    assert rep == {"W1 Soon": "RED", "W2 Later": "AMBER"}
    assert {r["device"] for r in rv.replacements} == {"OLD", "LATER"} and next(r for r in rv.replacements if r["device"] == "OLD")["order_by"] == "2026-12-21"
    fw = [f for f in rv.findings if f.code == "HW-FIRMWARE"]
    assert {f.subject for f in fw} == {"W1 Soon", "W2 Later"} and "legacy BIOS boot" in next(f.text for f in fw if f.subject == "W2 Later")


def test_disk_and_no_wave(tmp_path):
    rv = review(load(write(tmp_path, [device(FreeDiskGB=12), device(Device="SPARE", Wave="", Role="spare")])))
    assert {"DISK-LOW", "NO-WAVE"} <= codes(rv) and "SPARE (spare)" in next(f.text for f in rv.findings if f.code == "NO-WAVE")


def test_applications(tmp_path):
    waves = [("W1", "Soon", "2027-01-11", "2027-01-22", "2027-01-04", "CHG-1"), ("W2", "Later", "2027-06-01", "2027-06-12", "2027-05-25", "CHG-2")]
    apps = [("Labels", "7", "Logistics", "No", "Failed", "2026-12-14", "blank labels"), ("Critical", "1", "Ops", "Yes", "Not tested", "", ""),
            ("Later", "1", "", "Yes", "", "", ""), ("VPN", "6", "Net", "Yes", "Tested with issues", "2026-11-26", "reinstall"),
            ("Office", "", "IT", "Yes", "Certified by vendor", "", "")]
    rv = review(load(write(tmp_path, [device(Wave="W1"), device(Device="PC2", Wave="W2")], waves=waves, apps=apps,
                           installs=[("PC1", "Labels"), ("PC1", "Critical"), ("PC2", "Later"), ("PC1", "VPN"), ("PC1", "Office"), ("PC2", "Office")])))
    sev = {(f.code, f.subject): f.severity for f in rv.findings}
    assert sev[("APP-BLOCKER", "Labels")] == "RED" and sev[("APP-UNTESTED", "Critical")] == "RED" and sev[("APP-UNTESTED", "Later")] == "AMBER"
    assert sev[("APP-ISSUES", "VPN")] == "AMBER" and ("APP-NO-OWNER", "Applications") in sev and not any(s == "Office" for _, s in sev)
    assert next(a for a in rv.apps if a["app"] == "Labels")["waves"] == "W1"


def test_wave_progress_failures_and_rollbacks(tmp_path):
    ds = [device(Device=f"OK{i}", OSVersion=W11, Wave="W1", UpgradeStatus="Upgraded", ESU="") for i in range(6)]
    ds += [device(Device="F1", Wave="W1", UpgradeStatus="Failed", ErrorCode="0xC1900101", LastAttempt="2026-12-01 10:00"),
           device(Device="F2", Wave="W1", UpgradeStatus="Failed", ErrorCode="0x80070070", LastAttempt="2026-12-20 10:00"),
           device(Device="RB", Wave="W1", UpgradeStatus="Rolled back", ErrorCode="VPN"), device(Device="NS", Wave="W1", UpgradeStatus="")]
    rv = review(load(write(tmp_path, ds)))
    sev = {f.code: f for f in rv.findings}
    assert sev["WAVE-BEHIND"].severity == "RED" and "6 of 10" in sev["WAVE-BEHIND"].text
    assert sev["WAVE-FAILURES"].severity == "RED" and "0xc1900101 (a driver)" in sev["WAVE-FAILURES"].text
    assert "F1" in sev["UPG-FAILED"].text and "F2" not in sev["UPG-FAILED"].text and "RB" in sev["UPG-ROLLBACK"].text
    w = next(r for r in rv.waves if r["wave"] == "W1")
    assert (w["upgraded"], w["failed"], w["rolled_back"], w["not_started"], w["done_pct"], w["planned_pct"]) == (6, 2, 1, 1, 60.0, 100.0)


def test_wave_in_progress_is_amber_and_go_no_go(tmp_path):
    waves = [("W1", "Running", "2026-12-14", "2026-12-28", "2026-12-07", "CHG-1"), ("W2", "Next", "2027-01-04", "2027-01-15", "", "")]
    ds = [device(Device=f"N{i}", Wave="W1") for i in range(4)] + [device(Device="X", Wave="W2")]
    rv = review(load(write(tmp_path, ds, waves=waves)))
    sev = {f.code: f for f in rv.findings}
    assert sev["WAVE-BEHIND"].severity == "AMBER" and "50 % planned by today" in sev["WAVE-BEHIND"].text
    assert "no go/no-go date and no change" in sev["WAVE-GONOGO"].text


def test_support_esu_and_releases(tmp_path):
    ds = [device(Device="NOESU", ESU="No"), device(Device="R23", OSVersion="10.0.22631.1", ESU="", UpgradeStatus="Upgraded", Wave="W1"),
          device(Device="R25", OSVersion="10.0.26200.1", ESU="", UpgradeStatus="Upgraded", Wave="W1")]
    rv = review(load(write(tmp_path, ds)))
    sev = {f.code: f for f in rv.findings}
    assert sev["W10-NO-ESU"].severity == "RED" and "NOESU" in sev["W10-NO-ESU"].text
    assert sev["OS-OUT-OF-SERVICE"].subject == "Windows 11 23H2" and "R25" not in sev["OS-OUT-OF-SERVICE"].text
    rv = review(load(write(tmp_path, [device(Device="R23", OSVersion="10.0.22631.1", ESU="", UpgradeStatus="Upgraded", Wave="W1")],
                           settings={"review": "2026-06-01 09:00"})))
    assert codes(rv) == {"OS-BEHIND"}


def test_stale_and_unmanaged(tmp_path):
    rv = review(load(write(tmp_path, [device(LastSeen="2026-11-01 10:00"), device(Device="KIOSK", Management="None", Role="kiosk")])))
    assert {"STALE", "UNMANAGED"} <= codes(rv) and "KIOSK (HQ, kiosk)" in next(f.text for f in rv.findings if f.code == "UNMANAGED")


def test_score_status_and_decisions(tmp_path):
    rv = review(load(write(tmp_path, [device(), device(Device="PC2", FreeDiskGB=5)], settings={"score_red": 40})))
    assert rv.score == 50.0 and rv.status == "AMBER" and [x["decision"] for x in rv.decisions] == ["Fix firmware and disk before each wave"]


def test_other_column_names(tmp_path):
    (tmp_path / "devices.csv").write_text("DeviceName;UserPrincipalName;Location;OS;Release;TPM version;Secure Boot;Processor supported;Memory;"
                                          "Free disk;Managed by;Last check-in;Ring;Extended Security Updates;State\n"
                                          "PC9;b@example.com;HQ;Windows 10 Enterprise;22H2;2.0;On;Yes;16;80 GB;Co-managed;21/12/2026 08:00;W2;Yes;Pending\n",
                                          encoding="utf-8")
    (tmp_path / "waves.csv").write_text("Ring,Description,Start,End,Go/no-go,Change\nW2,Next,2027-03-01,2027-03-12,2027-02-22,CHG-2\n", encoding="utf-8")
    d = load(tmp_path)
    x = d.devices[0]
    assert (x.name, x.ver, x.rel, x.mgmt, x.disk, x.wave, x.esu, x.status) == ("PC9", "10", "22H2", "co-managed", 80.0, "W2", True, "scheduled")
    assert review(d).findings == []


def test_demo_end_to_end(tmp_path):
    simulate.write(tmp_path / "data")
    sm = run(tmp_path / "data", tmp_path / "out")
    assert (sm["status"], sm["score"], sm["clean"], sm["items"], sm["on11"], sm["wave_done"], sm["planned"]) == ("RED", 66.4, 170, 256, 143, 129, 143)
    assert (sm["replace"], sm["blocked"], sm["unsupported"], sm["red"], sm["amber"], sm["decisions"]) == (23, 9, 24, 9, 14, 6)
    for f in ("report.html", "waves-pack.md", "devices.csv", "waves.csv", "apps.csv", "replacements.csv", "findings.csv", "actions.csv"):
        assert (tmp_path / "out" / f).stat().st_size > 200
    assert main(["review", str(tmp_path / "data"), "--out", str(tmp_path / "o2")]) == 0
    assert main(["review", str(tmp_path / "missing")]) == 2


def test_demo_is_deterministic(tmp_path):
    simulate.write(tmp_path / "a")
    simulate.write(tmp_path / "b")
    for f in ("devices.csv", "waves.csv", "apps.csv", "installs.csv", "settings.json"):
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()
