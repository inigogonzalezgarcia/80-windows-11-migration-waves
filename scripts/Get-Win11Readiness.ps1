<#
.SYNOPSIS
  Reads the Windows 11 hardware readiness of this device and writes one CSV line: TPM, Secure Boot, boot mode, CPU,
  RAM and free disk. Read-only: it changes nothing.

.DESCRIPTION
  Run it as an Intune remediation (detection script only), a Configuration Manager script or by hand. Collect the lines
  into readiness.csv and pass it to scripts/export_intune.py with --readiness.
  Whether the CPU is supported comes from -SupportedCpuList: a text file with one processor model per line, taken from
  Microsoft's published lists of supported processors. Without it, CPUSupported stays empty and only the other checks run.

.EXAMPLE
  .\Get-Win11Readiness.ps1 -SupportedCpuList .\supported-cpus.txt -Out \\server\share$\readiness\
#>
[CmdletBinding()]
param(
    [string]$SupportedCpuList,
    [string]$Out
)

$tpm = try { Get-Tpm -ErrorAction Stop } catch { $null }
$tpmVer = (Get-CimInstance -Namespace root\cimv2\Security\MicrosoftTpm -ClassName Win32_Tpm -ErrorAction SilentlyContinue).SpecVersion
$tpmText = if (-not $tpm -or -not $tpm.TpmPresent) { 'none' }
           elseif ($tpmVer -and $tpmVer.Split(',')[0].Trim() -lt '2.0') { '1.2' }
           elseif (-not $tpm.TpmReady) { '2.0 (disabled)' } else { '2.0' }
$boot = if ($env:firmware_type -eq 'UEFI') { 'UEFI' } else { 'Legacy' }
$sb = if ($boot -eq 'Legacy') { 'Off' } else { try { if (Confirm-SecureBootUEFI -ErrorAction Stop) { 'On' } else { 'Off' } } catch { 'Unsupported' } }
$cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name -replace '\(R\)|\(TM\)|CPU|@.*$', '' -replace '\s+', ' '
$cpu = $cpu.Trim()
$cpuOk = ''
if ($SupportedCpuList -and (Test-Path $SupportedCpuList)) {
    $list = Get-Content $SupportedCpuList | Where-Object { $_.Trim() }
    $cpuOk = if ($list | Where-Object { $cpu -like "*$($_.Trim())*" }) { 'Yes' } else { 'No' }
}
$ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
$free = [math]::Round((Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$env:SystemDrive'").FreeSpace / 1GB)

$row = [pscustomobject]@{
    Device = $env:COMPUTERNAME; TPM = $tpmText; SecureBoot = $sb; BootMode = $boot; CPU = $cpu; CPUSupported = $cpuOk; RAMGB = $ram; FreeDiskGB = $free
}
if ($Out) {
    $row | Export-Csv -Path (Join-Path $Out "$($env:COMPUTERNAME).csv") -NoTypeInformation -Encoding UTF8
} else {
    $row | ConvertTo-Csv -NoTypeInformation | Select-Object -Skip 1
}
exit 0
