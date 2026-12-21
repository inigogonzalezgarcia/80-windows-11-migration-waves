# Windows 11 Migration Waves

The question for the weekly review of a Windows 11 migration: which devices of the next waves cannot go yet, what is
holding the waves already running, and which devices are left with no security updates? It reads every Windows device
with its hardware, wave and upgrade result, the wave plan, the applications with their Windows 11 test and what is
installed where, and puts together:

- **Device readiness:** devices that cannot run Windows 11 and need replacing (CPU, TPM, Secure Boot, memory), with the date to order them by; firmware settings to switch on (TPM off, legacy boot, Secure Boot off); free disk; and devices that could upgrade but are in no wave.
- **Applications:** apps that failed their Windows 11 test on devices still to upgrade, critical apps nobody has tested, apps that work with issues, and apps with no owner to sign them off.
- **Waves and upgrades:** waves behind their plan, failure rates with the error codes behind them, failed upgrades nobody retried, rollbacks, and waves about to start with no go/no-go or change.
- **Support and reach:** Windows 10 devices with no Extended Security Updates, Windows 11 releases out of servicing, devices not seen for a month and devices no tool can push the upgrade to.

Every finding has an owner and a due date, the share of devices with nothing to fix is the **score**, the choices (keep
what stays behind supported, recover the late wave, clear the applications, order the replacements, fix firmware and
disk, find the devices the plan cannot reach) become **decisions**, `replacements.csv` is the order list with the date
each device is needed by, and `waves-pack.md` is the page for the review.

Python 3.10+, standard library only. It runs with fictional demo data out of the box. A read-only exporter reads the
devices, the wave groups and the detected applications from Microsoft Graph, a PowerShell script reads the hardware
readiness on each device, and [docs/intune-export.md](docs/intune-export.md) explains both.

It sits next to [41-windows-update-ring-tracker](https://github.com/inigogonzalezgarcia/41-windows-update-ring-tracker),
for the monthly updates once the devices are on Windows 11,
[18-mecm-intune-comanagement-tracker](https://github.com/inigogonzalezgarcia/18-mecm-intune-comanagement-tracker), for
moving the workloads from Configuration Manager to Intune, and
[38-it-asset-lifecycle-planner](https://github.com/inigogonzalezgarcia/38-it-asset-lifecycle-planner), for the
replacements and their budget.

![Report generated from the demo data](docs/report.webp)

## Why

A Windows 11 migration is planned in waves, and the plan looks fine until the week before each one. The weekly review
usually finds the same things:

- the warehouse shared PCs are on 7th-generation processors, the wave starts in five weeks and nobody has ordered the replacements;
- the label printing software of one office prints blank labels on Windows 11, and that office goes first after Christmas;
- the last wave ended on Friday with 71 % done: the same driver error on one laptop model, and a VPN profile that sent three users back to Windows 10;
- the old laptops taken out of an early wave stayed on Windows 10, and nobody bought Extended Security Updates for them;
- the pilot devices were left on the release they were piloted with, and it went out of servicing in November.

The review reads all of it together, and turns it into a short list of decisions. The limits are in
`settings.json`; the rules are in `w11waves/checks.py`.

## What it checks

| Area | Code | Finding | Severity |
|---|---|---|---|
| Device readiness | HW-REPLACE | Cannot run Windows 11: CPU, TPM 2.0, Secure Boot or memory | RED if its wave starts within the replacement lead time |
| Device readiness | HW-FIRMWARE | TPM off, legacy boot or Secure Boot off | RED in the week before the wave |
| Device readiness | DISK-LOW | Less free disk than the upgrade needs | RED in the week before the wave |
| Device readiness | NO-WAVE | Could run Windows 11 but is in no wave | AMBER |
| Applications | APP-BLOCKER | Failed its Windows 11 test, on devices still to upgrade | RED if its first wave is within 30 days |
| Applications | APP-UNTESTED | Not tested on Windows 11 | RED if critical and within 30 days |
| Applications | APP-ISSUES | Works with issues | AMBER |
| Applications | APP-NO-OWNER | Nobody to test and sign it off | AMBER |
| Waves and upgrades | WAVE-BEHIND | Behind its plan | RED once the wave has ended |
| Waves and upgrades | WAVE-FAILURES | Failed or rolled back above the limit, with the error codes | RED above twice the limit |
| Waves and upgrades | UPG-FAILED | Failed upgrades not retried for 3 days | AMBER |
| Waves and upgrades | UPG-ROLLBACK | Rolled back to Windows 10 | AMBER |
| Waves and upgrades | WAVE-GONOGO | Starts within 3 weeks with no go/no-go date or change | AMBER |
| Support and reach | W10-NO-ESU | Windows 10 with no Extended Security Updates | RED |
| Support and reach | OS-OUT-OF-SERVICE | A Windows 11 release past its end of servicing | RED |
| Support and reach | OS-BEHIND | Below the release the organisation deploys | AMBER |
| Support and reach | STALE | Not seen for 30 days | AMBER |
| Support and reach | UNMANAGED | Managed by neither Intune nor Configuration Manager | AMBER |

The limits are this tool's example of an organisation's own, not a standard; the end-of-servicing dates in the settings
are the Enterprise and Education ones, and worth checking against Microsoft's lifecycle pages for your editions.
[docs/data-format.md](docs/data-format.md) has every rule, column, setting and how the score is calculated.

## Outputs

| File | What |
|---|---|
| `report.html` | Score with its trend, progress, tiles, decisions, the waves, every finding by area, the applications and the devices to replace |
| `waves-pack.md` | One page for the review: result, progress, decisions, red and amber findings, waves, applications to clear, headlines |
| `devices.csv` | Every device with its hardware, firmware, disk, management, last check-in, wave, ESU, upgrade result and findings |
| `waves.csv` | Each wave with its dates, go/no-go, change, devices upgraded, failed, rolled back and not started, done against planned, replacements and apps to clear |
| `apps.csv` | Each application with its owner, test result, the devices still to upgrade that have it and their waves |
| `replacements.csv` | The devices to replace, why, their wave and the date to order them by |
| `findings.csv`, `actions.csv` | Every finding with severity, owner and due date; the same as actions with a reference and a done column |

## Try it

```bash
git clone https://github.com/inigogonzalezgarcia/80-windows-11-migration-waves.git
cd 80-windows-11-migration-waves
python -m w11waves demo
```

Open `output/report.html` and `output/waves-pack.md`.

### The demo data

The demo is a made-up distributor, Litware, with its head office in Madrid, offices in Barcelona and Bilbao and a
warehouse in Zaragoza, reviewing its Windows 11 migration on Monday 21 December 2026 at 09:00: 256 devices, seven waves
(a pilot in June, three waves done or just ended, three to come after the Christmas freeze) and eight applications.

Everything is fictional: the company, the people, the devices, the applications and the figures. The problems are placed
on purpose:

- **Barcelona,** the wave that ended on Friday: 34 of 48 devices upgraded; four laptops of one model failed with the same driver error and nobody has retried them for over a week, two ran out of disk, three users went back to Windows 10 because the VPN profile did not survive, and two of the five not started have not been seen since November.
- **Bilbao,** first after Christmas: the label printing software failed its test on 14 December and is on nine devices, the transport client is critical and untested, and the wave has no go/no-go date and no change.
- **Zaragoza:** the 14 shared warehouse PCs cannot run Windows 11, the wave starts in five weeks and the warehouse system on them has no owner and no test.
- **Madrid:** seven old laptops taken out of the Finance wave are still on Windows 10 with no Extended Security Updates, like the two reception kiosks and the boardroom PC no tool manages; the ten pilot devices are on 23H2, out of servicing since November; and the Engineering wave in February has seven devices with a firmware setting to change and three short of disk.

The result: **RED**; 170 of 256 devices (66.4 %) with nothing to fix, 5.9 points up on the last review; 143 devices on
Windows 11, 129 of the 143 due by today; 23 devices to replace, 9 red and 14 amber findings and 6 decisions.

## Use it with your own data

1. Collect the hardware readiness with `scripts/Get-Win11Readiness.ps1` (an Intune remediation with a detection script
   only, or a Configuration Manager script) into `readiness.csv`. Then export (read-only):
   ```bash
   export GRAPH_TOKEN=...
   python scripts/export_intune.py --out data/ --readiness readiness.csv --apps data/apps.csv \
       --wave "W4=Win11 Wave 4 - Bilbao" --wave "W5=Win11 Wave 5 - Zaragoza"
   ```
2. Write `data/waves.csv` and `data/apps.csv`, add the site, ESU and the upgrade results to `data/devices.csv` (from the
   Windows Update for Business reports or Configuration Manager), and write `data/settings.json` with your limits.
   Then build the outputs:
   ```bash
   python -m w11waves review data/
   ```

The exporter only reads, but it has not been run against every tenant: compare a few rows with the Intune admin centre
before relying on it. [docs/migration-runbook.md](docs/migration-runbook.md) has the weekly cycle, the go/no-go and what
to do with each finding.

The exports describe your devices and your people: names, users, models. Keep them inside your organisation:

- real files at the top level (`devices*.csv`, `apps*.csv`, `installs*.csv`, `waves*.csv`, `settings.json`, `data/`) and the `output/` folder are excluded from Git by `.gitignore`;
- only the fictional files in `sample_data/` are committed;
- the Graph token is read from the environment and never written to disk.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions runs them on Python 3.10 and 3.12 on every push, checks that the committed sample data is what the simulator writes, and keeps the demo report and a screenshot as build artifacts.

13 tests: Windows build, TPM, Secure Boot, management, status, test result, number and date parsing; a clean plan with no findings; devices to replace and firmware fixes; disk and devices in no wave; applications; wave progress, failures and rollbacks; a wave in progress and the go/no-go; Extended Security Updates and releases out of servicing; stale and unmanaged devices; the score, the result and the decisions; other column names; the demo end to end; and a deterministic demo.

## Next steps

- Run it every Monday during the migration, and keep the score as `previous_score`.
- Order the replacements from `replacements.csv` with the dates in it, and plan them with [38-it-asset-lifecycle-planner](https://github.com/inigogonzalezgarcia/38-it-asset-lifecycle-planner).
- Hold the go/no-go of each wave on this page a week before it starts.
- Once a site is done, follow its monthly updates with [41-windows-update-ring-tracker](https://github.com/inigogonzalezgarcia/41-windows-update-ring-tracker).

## Background

Built from my work on Windows migrations and endpoint management:

- I led the migration of the Madrid offices to Windows 11;
- Microsoft Intune and Configuration Manager (MECM), with application packaging in SCCM;
- PowerShell automation, BitLocker and hardware lifecycle;
- change advisory boards, release management and go-live reviews.

Written from scratch with fictional data; no employer data, systems or exports are used.

## Customisation and contact

Want this adapted to your environment? For example:

- your own limits, waves, sites and owners;
- the upgrade results straight from the Windows Update for Business reports or Configuration Manager;
- the replacement list sent to your asset or procurement tool;
- the pack in your team's wiki or ticketing tool.

Get in touch:

- Website (contact form): [inigogonzalezgarcia.github.io](https://inigogonzalezgarcia.github.io/about.html#contacto)
- LinkedIn: [linkedin.com/in/igonzalez93](https://www.linkedin.com/in/igonzalez93)

## License

MIT
