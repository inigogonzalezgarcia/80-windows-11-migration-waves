# Data format

Put the files in one folder and run `python -m w11waves review <folder>`. Only `devices.csv` is required. Column names
are forgiving (the alternatives in `w11waves/model.py` are accepted, any order, comma or semicolon, UTF-8 or UTF-16).
Dates: `2026-12-21`, `2026-12-21 09:00` or `21/12/2026 09:00`.

## devices.csv (required)

One row per Windows device.

| Column | Example | Notes |
|---|---|---|
| `Device` | `LW-MAD-L0123` | Name, as in Intune |
| `User` | `ana.garcia@…` | Primary user (empty for shared PCs) |
| `Site`, `Department` | `Madrid HQ`, `Sales` | Used to group findings |
| `Manufacturer`, `Model` | `Lenovo`, `ThinkPad T14 Gen 2` | |
| `OSVersion` | `10.0.26100.7462` | The build gives the release: 19045 = Windows 10 22H2, 22631 = Windows 11 23H2, 26100 = 24H2, 26200 = 25H2. Or use `OS` (`Windows 11`) and `Build` (`24H2`) |
| `TPM` | `2.0`, `2.0 (disabled)`, `1.2`, `none` | From Get-Win11Readiness.ps1 |
| `SecureBoot` | `On`, `Off`, `Unsupported` | `Off` is fixable in the firmware; `Unsupported` means new hardware |
| `BootMode` | `UEFI`, `Legacy` | Legacy boot needs MBR2GPT and a firmware change |
| `CPU`, `CPUSupported` | `Intel Core i5-7300U`, `No` | `CPUSupported` from Microsoft's list of supported processors |
| `RAMGB`, `FreeDiskGB` | `16`, `42` | |
| `Management` | `Intune`, `Co-managed`, `MECM`, `None` | |
| `LastSeen` | `2026-12-21 08:40` | Last check-in |
| `Wave` | `W4` | Empty: in no wave |
| `ESU` | `Yes`/`No` | Windows 10 only: Extended Security Updates licensed and activated |
| `UpgradeStatus` | `Upgraded`, `Scheduled`, `Failed`, `Rolled back`, `Not started` | A device on Windows 11 counts as upgraded unless it says rolled back |
| `UpgradeDate`, `ErrorCode`, `Attempts`, `LastAttempt` | `0xC1900101` | The result of the last attempt |
| `Role` | `meeting room`, `kiosk`, `spare` | Optional, shown in the findings |

## waves.csv

| Column | Example | Notes |
|---|---|---|
| `Wave`, `Name` | `W4`, `Bilbao office` | |
| `PlannedStart`, `PlannedEnd` | `2027-01-11`, `2027-01-22` | Progress is compared with a straight line between the two |
| `GoNoGo`, `ChangeRef` | `2027-01-04`, `CHG-2517` | Needed `gonogo_days` before the start |
| `Owner`, `Pilot`, `Notes` | | Optional |

## apps.csv and installs.csv

`apps.csv`: `App`, `Vendor`, `Version`, `Owner`, `Critical` (Yes/No), `Win11` (`Certified by vendor`, `Tested OK`,
`Tested with issues`, `Failed`, `Not tested`), `TestedOn`, `Notes`.
`installs.csv`: `Device`, `App`, one row per application on each device (names as in `apps.csv`).
Only the applications on devices still to upgrade are checked.

## settings.json

| Setting | Default | Meaning |
|---|---|---|
| `organisation`, `review` | | Name and the date and time of the review |
| `target_release` | `24H2` | The Windows 11 release you deploy |
| `out_of_service` | 21H2, 22H2, 23H2 | End of servicing of each release (the Enterprise and Education dates by default); check Microsoft's lifecycle page for yours |
| `win10_end` | `2025-10-14` | End of support of Windows 10 |
| `min_ram_gb`, `min_free_disk_gb` | 4, 25 | Windows 11's minimum is 4 GB; many organisations set 8 |
| `seen_days` | 30 | Stale after this many days |
| `lead_days` | 42 | Time to buy and prepare a replacement: a device to replace in a wave closer than this is red |
| `app_days` | 30 | A blocking or untested critical application this close to its wave is red |
| `gonogo_days` | 21 | A wave starting within this needs its go/no-go and change |
| `retry_days` | 3 | A failed upgrade not retried for this long |
| `max_fail_rate` | 5 | % failed or rolled back of the devices tried in a wave; red above twice this |
| `score_amber`, `score_red`, `previous_score` | 90, 75 | |
| `owners` | | Who each kind of finding goes to |

## Rules

| Code | Red when | Otherwise |
|---|---|---|
| HW-REPLACE | the wave starts within `lead_days`, or has started | amber (later wave, or no wave) |
| HW-FIRMWARE, DISK-LOW | the wave starts within 7 days | amber |
| NO-WAVE | | amber: a Windows 10 device that could run Windows 11, managed, in no wave |
| APP-BLOCKER | the first wave with it starts within `app_days` | amber |
| APP-UNTESTED | critical, and the first wave within `app_days` | amber |
| APP-ISSUES, APP-NO-OWNER | | amber |
| WAVE-BEHIND | the wave has ended | amber if more than 10 points behind its straight line |
| WAVE-FAILURES | above twice `max_fail_rate` | amber above `max_fail_rate` |
| UPG-FAILED, UPG-ROLLBACK, WAVE-GONOGO | | amber |
| W10-NO-ESU | always, after `win10_end` | |
| OS-OUT-OF-SERVICE | always | OS-BEHIND (amber) below `target_release` but still in service |
| STALE, UNMANAGED | | amber |

The **score** is the share of devices with no finding. The result is red with any red finding or a score below
`score_red`, amber with any amber finding or a score below `score_amber`, and green otherwise.
