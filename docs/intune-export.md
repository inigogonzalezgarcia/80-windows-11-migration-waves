# Exporting from Intune

`scripts/export_intune.py` reads Microsoft Graph with GET requests only:

| Data | Endpoint | Permission |
|---|---|---|
| Windows devices | `/deviceManagement/managedDevices` | DeviceManagementManagedDevices.Read.All |
| Waves | `/groups` and their device members | GroupMember.Read.All |
| Applications | `/deviceManagement/detectedApps` and their devices | DeviceManagementManagedDevices.Read.All |

The token is read from `GRAPH_TOKEN` and never written to disk. Use an app registration with only these read
permissions, or a token from `Get-MgContext` / the Azure CLI for a one-off run.

## Hardware readiness

Intune does not give TPM, Secure Boot and the CPU check in this endpoint. Run `scripts/Get-Win11Readiness.ps1` on each
device (an Intune remediation with only a detection script, a Configuration Manager script, or by hand) and collect the
lines into `readiness.csv`, then pass it with `--readiness`. For the CPU, give the script a text file with the supported
processors from Microsoft's published lists. The Windows 11 readiness report of Intune (Reports, Windows updates) or
Microsoft's own hardware readiness script give the same answer, and can fill the same columns.

## What you add by hand

- `Site`, `Department` and `Role` if your device names do not carry them.
- `ESU`: which Windows 10 devices have Extended Security Updates activated.
- The upgrade results: `UpgradeStatus`, `ErrorCode`, `Attempts` and `LastAttempt` from the Windows Update for Business
  reports (feature update status and alerts) or, in Configuration Manager, the deployment status of the upgrade task
  sequence.

The exporter has not been run against every tenant: compare a few rows with the Intune admin centre before relying on it.
