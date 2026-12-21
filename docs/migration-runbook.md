# Migration runbook: the weekly review

1. **Monday, before the meeting:** export (`scripts/export_intune.py`), add the upgrade results of last week, run the
   review and send `waves-pack.md` with the agenda.
2. **In the meeting (30 minutes):** the red findings first, then the decisions, one owner each. Look at the next two
   waves: replacements ordered, applications signed off, go/no-go booked.
3. **Go/no-go, a week before each wave:** no red finding left in that wave, every critical application tested, the
   replacements delivered or the devices moved out, the change approved, the communication sent.
4. **During a wave:** run it every day; retry failed devices within three days; read the error codes together, because
   one model or one driver usually explains most of them.
5. **After a wave:** catch-up date for what is left, lessons for the next wave, and the score as `previous_score`.

## What to do with each finding

| Code | Usual cause | What to do |
|---|---|---|
| HW-REPLACE | 7th-generation Intel or older, TPM 1.2 | Order now; keep the device on ESU until the new one arrives; move it to a later wave if needed |
| HW-FIRMWARE | Legacy boot, Secure Boot or TPM switched off | The manufacturer's BIOS tool or a remediation script; MBR2GPT for legacy disks |
| DISK-LOW | Old profiles, local files | OneDrive Files On-Demand, Storage Sense, clean-up with the user |
| APP-BLOCKER | Old version, print or VPN driver | Vendor version or workaround; otherwise take the devices out of the wave |
| APP-UNTESTED | Nobody owns the test | Pilot device, key users, a written result |
| WAVE-FAILURES | 0xC1900101 driver, 0x80070070 disk, 0xC1900208 app | Fix the cause in the deployment, not device by device |
| UPG-ROLLBACK | An app or a profile that did not survive | Fix it and upgrade again within the 10-day rollback window |
| W10-NO-ESU | Devices left out of a wave | ESU licence and activation key now |
| OS-OUT-OF-SERVICE | A group left out of the feature update policy | Add it to the policy |
| STALE, UNMANAGED | Leave, spares, kiosks | Find them, enrol or retire them |
