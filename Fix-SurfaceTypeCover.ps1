#Requires -Version 5.1
<#
.SYNOPSIS
    Repairs a Surface Type Cover that is not detected, or that only types when a key is held.

.DESCRIPTION
    Fixes two independent faults seen on Surface devices after a Windows 11 feature update:

      Fault 1 - Accessibility FilterKeys (SlowKeys) is enabled, so every key must be held
                for about a second before Windows accepts it. Fast typing produces nothing.
                Looks exactly like a dead keyboard but needs no driver work at all.

      Fault 2 - The Surface Serial Hub (ACPI\MSHW0084) fails to start with Code 10 /
                CM_PROB_FAILED_START. That single device owns the whole cover, so the
                keyboard, touchpad, pen, fingerprint and battery all disappear together.

    By default the script repairs Fault 1 and reports on Fault 2.
    Add -RebuildDriverStack to also repair Fault 2 (this part needs admin).

.PARAMETER RebuildDriverStack
    Remove the Surface Serial Hub, its ACPI platform extension and the Intel Serial IO
    UART / Power Engine / GPIO parents together with their driver packages, then
    reinstall them so Windows rebuilds the whole stack from scratch.

.PARAMETER SkipFilterKeys
    Leave accessibility keyboard settings untouched.

.PARAMETER DryRun
    Show what would be changed without changing anything.

.PARAMETER NoPause
    Do not wait for a key press at the end (use when called from another script).

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\Fix-SurfaceTypeCover.ps1

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\Fix-SurfaceTypeCover.ps1 -RebuildDriverStack

.NOTES
    Tested on Surface Pro 8, Windows 11 24H2 (26100) upgraded to 25H2 (26200).
    No firmware or UEFI change is made. BitLocker is not touched, but back up your
    recovery key before any driver work anyway.
    Project: https://github.com/soheil202420/surface-type-cover-fix
#>
[CmdletBinding()]
param(
    [switch]$RebuildDriverStack,
    [switch]$SkipFilterKeys,
    [switch]$DryRun,
    [switch]$NoPause
)

$ErrorActionPreference = 'Continue'

# ----------------------------------------------------------------------------------
# logging
# ----------------------------------------------------------------------------------
$LogPath = Join-Path $env:USERPROFILE 'SurfaceTypeCoverFix.log'
if (-not $DryRun) {
    try { Set-Content -Path $LogPath -Value '' -ErrorAction Stop } catch { $LogPath = $null }
}

function Say {
    param([string]$Message, [string]$Color = 'Gray')
    Write-Host $Message -ForegroundColor $Color
    if ($LogPath -and -not $DryRun) {
        try { Add-Content -Path $LogPath -Value ("{0}  {1}" -f (Get-Date -Format 'HH:mm:ss'), $Message) } catch { }
    }
}

function Head {
    param([string]$Text)
    Say ''
    Say ('=== ' + $Text + ' ===') 'Cyan'
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$IsAdmin = ([Security.Principal.WindowsPrincipal]$identity).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)

Say '==============================================================' 'White'
Say ' Surface Type Cover repair' 'White'
Say ' https://github.com/soheil202420/surface-type-cover-fix' 'DarkGray'
Say '==============================================================' 'White'
Say (" admin={0}  dryrun={1}" -f $IsAdmin, [bool]$DryRun) 'DarkGray'
if ($LogPath) { Say (" log: " + $LogPath) 'DarkGray' }

# ----------------------------------------------------------------------------------
# self elevate when the driver rebuild is requested
# ----------------------------------------------------------------------------------
if ($RebuildDriverStack -and -not $IsAdmin -and -not $DryRun) {
    Say ''
    Say 'The driver rebuild needs administrator rights.' 'Yellow'
    Say 'A UAC prompt will appear in a moment - choose Yes.' 'Yellow'
    $argv = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -RebuildDriverStack' -f $PSCommandPath
    if ($SkipFilterKeys) { $argv = $argv + ' -SkipFilterKeys' }
    try {
        Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $argv -ErrorAction Stop
    } catch {
        Say 'Elevation was refused. Re-run this script from an administrator PowerShell.' 'Red'
        if (-not $NoPause) { Read-Host 'Press Enter to close' | Out-Null }
    }
    return
}

# ----------------------------------------------------------------------------------
# 1. accessibility keyboard settings - FilterKeys / SlowKeys
# ----------------------------------------------------------------------------------
$filterKeysSource = @'
using System;
using System.Runtime.InteropServices;

public static class A11yKeyboard
{
    [StructLayout(LayoutKind.Sequential)]
    public struct FILTERKEYS { public uint cbSize, dwFlags, iWaitMSec, iDelayMSec, iRepeatMSec, iBounceMSec; }
    [StructLayout(LayoutKind.Sequential)]
    public struct STICKYKEYS { public uint cbSize, dwFlags; }
    [StructLayout(LayoutKind.Sequential)]
    public struct TOGGLEKEYS { public uint cbSize, dwFlags; }

    [DllImport("user32.dll", SetLastError = true)]
    static extern bool SystemParametersInfo(uint action, uint param, ref FILTERKEYS data, uint winIni);
    [DllImport("user32.dll", SetLastError = true)]
    static extern bool SystemParametersInfo(uint action, uint param, ref STICKYKEYS data, uint winIni);
    [DllImport("user32.dll", SetLastError = true)]
    static extern bool SystemParametersInfo(uint action, uint param, ref TOGGLEKEYS data, uint winIni);

    const uint SPI_GETFILTERKEYS = 0x0032, SPI_SETFILTERKEYS = 0x0033;
    const uint SPI_SETSTICKYKEYS = 0x003B;
    const uint SPI_SETTOGGLEKEYS = 0x0035;
    const uint SPIF_UPDATEINIFILE = 0x01, SPIF_SENDCHANGE = 0x02;

    public static uint FilterKeysFlags(out uint delayMs)
    {
        FILTERKEYS f = new FILTERKEYS();
        f.cbSize = (uint)Marshal.SizeOf(typeof(FILTERKEYS));
        SystemParametersInfo(SPI_GETFILTERKEYS, f.cbSize, ref f, 0);
        delayMs = f.iDelayMSec;
        return f.dwFlags;
    }

    public static bool FilterKeysOff()
    {
        FILTERKEYS f = new FILTERKEYS();
        f.cbSize = (uint)Marshal.SizeOf(typeof(FILTERKEYS));
        f.dwFlags = 0x00000002;   // FKF_AVAILABLE only: feature kept, SlowKeys disabled
        f.iWaitMSec = 1000; f.iDelayMSec = 0; f.iRepeatMSec = 500; f.iBounceMSec = 0;
        return SystemParametersInfo(SPI_SETFILTERKEYS, f.cbSize, ref f, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE);
    }

    public static bool StickyKeysOff()
    {
        STICKYKEYS s = new STICKYKEYS();
        s.cbSize = (uint)Marshal.SizeOf(typeof(STICKYKEYS));
        s.dwFlags = 0x000001FA;   // Windows default: available, not active
        return SystemParametersInfo(SPI_SETSTICKYKEYS, s.cbSize, ref s, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE);
    }

    public static bool ToggleKeysOff()
    {
        TOGGLEKEYS t = new TOGGLEKEYS();
        t.cbSize = (uint)Marshal.SizeOf(typeof(TOGGLEKEYS));
        t.dwFlags = 0x0000003E;   // Windows default
        return SystemParametersInfo(SPI_SETTOGGLEKEYS, t.cbSize, ref t, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE);
    }
}
'@

if (-not $SkipFilterKeys) {
    Head 'Accessibility keyboard settings (FilterKeys / SlowKeys)'

    $a11yReady = $false
    try {
        Add-Type -TypeDefinition $filterKeysSource -Language CSharp -ErrorAction Stop | Out-Null
        $a11yReady = $true
    } catch {
        if ($_.Exception.Message -notmatch 'already exists') {
            Say ('  could not load helper: ' + $_.Exception.Message) 'Red'
        } else {
            $a11yReady = $true
        }
    }

    if ($a11yReady) {
        $delay = 0
        $flags = [A11yKeyboard]::FilterKeysFlags([ref]$delay)
        $on = (($flags -band 0x1) -ne 0)
        Say ("  FilterKeys on : {0}   reply delay (SlowKeys): {1} ms" -f $on, $delay)

        if ($on -or $delay -gt 0) {
            if ($DryRun) {
                Say '  DRYRUN: would disable FilterKeys and set the delay to 0.' 'Yellow'
            } else {
                $ok = [A11yKeyboard]::FilterKeysOff()
                [A11yKeyboard]::StickyKeysOff() | Out-Null
                [A11yKeyboard]::ToggleKeysOff() | Out-Null
                Start-Sleep -Milliseconds 300

                $delay2 = 0
                $flags2 = [A11yKeyboard]::FilterKeysFlags([ref]$delay2)
                Say ("  applied={0}  FilterKeys on now: {1}   delay now: {2} ms" -f `
                        $ok, (($flags2 -band 0x1) -ne 0), $delay2) 'Green'
            }

            # keep the registry in sync or the setting returns after the next logon
            $kr = 'HKCU:\Control Panel\Accessibility\Keyboard Response'
            if (-not $DryRun -and (Test-Path $kr)) {
                foreach ($pair in @(
                        @('Flags', '2'),
                        @('DelayBeforeAcceptance', '0'),
                        @('AutoRepeatDelay', '500'),
                        @('AutoRepeatRate', '33'),
                        @('BounceTime', '0'))) {
                    try { Set-ItemProperty -Path $kr -Name $pair[0] -Value $pair[1] -Type String -Force -ErrorAction Stop } catch { }
                }
                Say '  registry synchronised so it stays off after reboot' 'DarkGray'
            }
            $ks = 'HKCU:\Control Panel\Accessibility\StickyKeys'
            $kt = 'HKCU:\Control Panel\Accessibility\ToggleKeys'
            if (-not $DryRun) {
                if (Test-Path $ks) { Set-ItemProperty $ks -Name Flags -Value '506' -Type String -Force -ErrorAction SilentlyContinue }
                if (Test-Path $kt) { Set-ItemProperty $kt -Name Flags -Value '62' -Type String -Force -ErrorAction SilentlyContinue }
            }
        } else {
            Say '  already off - nothing to do' 'Green'
        }
    }
}

# ----------------------------------------------------------------------------------
# 2. report on the Surface Serial Hub
# ----------------------------------------------------------------------------------
Head 'Surface Serial Hub'

$hub = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'ACPI\MSHW0084\*' })
$hubBad = $false

if ($hub.Count -eq 0) {
    Say '  hub device not present - the cover cannot enumerate without it' 'Red'
    $hubBad = $true
} else {
    foreach ($h in $hub) {
        if ($h.Present) {
            $ver = ''
            try { $ver = (Get-PnpDeviceProperty -InstanceId $h.InstanceId -KeyName 'DEVPKEY_Device_DriverVersion' -ErrorAction Stop).Data } catch { }
            Say ("  {0}   problem={1}   driver={2}" -f $h.Status, $h.Problem, $ver) `
                $(if ($h.Status -eq 'OK') { 'Green' } else { 'Red' })
            if ($h.Status -ne 'OK') { $hubBad = $true }
        }
    }
}

$coverNodes = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object {
        $_.InstanceId -match 'TARGET_KIP|TARGET_SAM|SHP_DEVICE'
    })
$coverPresent = @($coverNodes | Where-Object { $_.Present }).Count
Say ("  cover child nodes present: {0}/{1}" -f $coverPresent, $coverNodes.Count) `
    $(if ($coverPresent -gt 0) { 'Green' } else { 'Red' })

$kbd = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue -Class Keyboard)
$pad = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match 'touch pad' })
Say ("  keyboards: {0}   touchpads: {1}" -f $kbd.Count, $pad.Count)

# ----------------------------------------------------------------------------------
# 3. optional: rebuild the driver stack
# ----------------------------------------------------------------------------------
if ($RebuildDriverStack) {
    Head 'Rebuild the cover driver stack'

    if (-not $IsAdmin) {
        Say '  administrator rights required - aborting this part' 'Red'
        $hubBad = $true
    } else {
        $infSources = @(
            'C:\Program Files\SurfaceUpdate\surfaceacpiplatformextension\SurfaceAcpiPlatformExtensionDriver.inf',
            'C:\Program Files\SurfaceUpdate\surfaceserialhub\SurfaceSerialHubDriver.inf'
        )
        $missing = @($infSources | Where-Object { -not (Test-Path $_) })

        if ($missing.Count -gt 0) {
            Say '  cannot rebuild: the Surface driver package is not on this PC' 'Red'
            foreach ($m in $missing) { Say ('    missing ' + $m) 'DarkGray' }
            Say '  install the official Surface drivers and firmware MSI for your model first, then re-run.' 'Yellow'
            Say '  https://www.microsoft.com/surface-support' 'Yellow'
            $hubBad = $true
        } else {
            $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
            $backup = Join-Path $env:USERPROFILE ("SurfaceTypeCoverFix\backup-" + $stamp)
            if (-not $DryRun) { New-Item -ItemType Directory -Path $backup -Force | Out-Null }
            Say ("  backup folder: " + $backup) 'DarkGray'

            # -- record what each device uses so the packages can be restored ----
            $targets = @(
                @{ Pattern = 'ACPI\MSHW0084\*';         Label = 'Surface Serial Hub' },
                @{ Pattern = 'ACPI\MSHW0299\*';         Label = 'Surface ACPI Platform Extension' },
                @{ Pattern = 'PCI\VEN_8086&DEV_A0A8&*'; Label = 'Intel Serial IO UART' },
                @{ Pattern = 'ACPI\INT33A1\*';          Label = 'Intel Power Engine Plugin' },
                @{ Pattern = 'ACPI\INT34C5\*';          Label = 'Intel Serial IO GPIO' }
            )

            $work = @()
            foreach ($t in $targets) {
                $devs = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like $t.Pattern })
                foreach ($d in $devs) {
                    $inf = ''
                    try { $inf = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_DriverInfPath' -ErrorAction Stop).Data } catch { }
                    $work += [pscustomobject]@{ Label = $t.Label; Id = $d.InstanceId; Inf = $inf }
                }
            }

            foreach ($w in $work) {
                Say ("  found {0,-34} {1}" -f $w.Label, $w.Id) 'DarkGray'
            }

            # -- backup the enum keys --------------------------------------------
            if (-not $DryRun) {
                foreach ($k in @('ACPI\MSHW0084', 'ACPI\MSHW0299', 'ACPI\INT33A1', 'ACPI\INT34C5')) {
                    $regPath = 'HKLM\SYSTEM\CurrentControlSet\Enum\' + $k
                    $file = Join-Path $backup ($k -replace '\\', '-')
                    & reg.exe export $regPath ($file + '.reg') /y 2>&1 | Out-Null
                }
            }

            # -- remove the devices, child first ---------------------------------
            Say ''
            Say '  removing devices (hub first)' 'Yellow'
            foreach ($w in $work) {
                if ($DryRun) { Say ('    DRYRUN remove ' + $w.Label) 'Yellow'; continue }
                $r = (& pnputil /remove-device $w.Id 2>&1 | Out-String)
                Say ('    ' + $w.Label + ' -> ' + (($r -split "`r?`n" | Where-Object { $_ -match 'success|error|fail|no matching' }) -join ' ').Trim())
                Start-Sleep -Seconds 2
            }

            # -- delete the driver packages --------------------------------------
            # Only oemNN.inf packages are safe to delete: those are installed vendor
            # packages Windows can re-stage. Everything else (intelpep.inf and other
            # inbox drivers) lives in C:\Windows\INF and must never be deleted - the
            # device is simply removed and Windows rebinds the built-in driver on rescan.
            Say ''
            Say '  deleting vendor driver packages' 'Yellow'
            $allInfs = @($work | Where-Object { $_.Inf } | ForEach-Object { $_.Inf } | Select-Object -Unique)
            $oemInfs = @($allInfs | Where-Object { $_ -match '^oem\d+\.inf$' })
            $keptInfs = @($allInfs | Where-Object { $_ -notmatch '^oem\d+\.inf$' })

            foreach ($oem in $oemInfs) {
                if ($DryRun) { Say ('    DRYRUN delete ' + $oem) 'Yellow'; continue }
                $r = (& pnputil /delete-driver $oem /uninstall /force 2>&1 | Out-String)
                Say ('    ' + $oem + ' -> ' + (($r -split "`r?`n" | Where-Object { $_ -match 'success|error|unable|fail' }) -join ' ').Trim())
                Start-Sleep -Seconds 2
            }
            foreach ($kept in $keptInfs) {
                Say ('    ' + $kept + ' is a built-in Windows driver - left in place, Windows rebinds it') 'DarkGray'
            }

            # -- clean stale enum keys -------------------------------------------
            if (-not $DryRun) {
                foreach ($k in @('ACPI\MSHW0084', 'ACPI\MSHW0299', 'ACPI\INT33A1')) {
                    & reg.exe delete ('HKLM\SYSTEM\CurrentControlSet\Enum\' + $k) /f 2>&1 | Out-Null
                }
            }

            # -- rescan so Windows re-enumerates ---------------------------------
            Say ''
            Say '  rescanning' 'Yellow'
            if (-not $DryRun) {
                & pnputil /scan-devices 2>&1 | Out-Null
                Start-Sleep -Seconds 12
            }

            # -- reinstall the two Surface packages ------------------------------
            Say ''
            Say '  reinstalling Surface packages' 'Yellow'
            foreach ($inf in $infSources) {
                if ($DryRun) { Say ('    DRYRUN add ' + (Split-Path $inf -Leaf)) 'Yellow'; continue }
                $r = (& pnputil /add-driver $inf /install 2>&1 | Out-String)
                Say ('    ' + (Split-Path $inf -Leaf) + ' -> ' + (($r -split "`r?`n" | Where-Object { $_ -match 'success|added|error|already' }) -join ' ').Trim())
                Start-Sleep -Seconds 6
            }

            Start-Sleep -Seconds 6

            $hub2 = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'ACPI\MSHW0084\*' })
            if ($hub2.Count -gt 0 -and $hub2[0].Status -eq 'OK') { $hubBad = $false } else { $hubBad = $true }
        }
    }
}

# ----------------------------------------------------------------------------------
# 4. final state
# ----------------------------------------------------------------------------------
Head 'Result'

$hubFinal = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'ACPI\MSHW0084\*' })
foreach ($h in $hubFinal) {
    Say ("  hub: {0} / {1}" -f $h.Status, $h.Problem) $(if ($h.Status -eq 'OK') { 'Green' } else { 'Red' })
}
$coverFinal = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -match 'TARGET_KIP|TARGET_SAM|SHP_DEVICE' })
Say ("  cover nodes: {0}/{1}" -f @($coverFinal | Where-Object { $_.Present }).Count, $coverFinal.Count)
Say ("  keyboards: {0}   touchpads: {1}" -f `
    @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue -Class Keyboard).Count, `
    @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match 'touch pad' }).Count)

Say ''
if ($hubBad) {
    Say 'NEXT STEPS' 'Yellow'
    Say '  1. If the hub is not OK, re-run with -RebuildDriverStack from an admin PowerShell.' 'Yellow'
    Say '  2. Still failing after a restart: install the official Surface driver and firmware' 'Yellow'
    Say '     package for your exact model, then re-run this script.' 'Yellow'
    Say '  3. If the cover also fails in UEFI, it is a hardware fault - contact Surface support.' 'Yellow'
} else {
    Say 'Type a few words quickly on the cover to confirm. Keys should register on a normal press,' 'Green'
    Say 'with no need to hold them.' 'Green'
}

Say ''
Say 'More help: https://github.com/soheil202420/surface-type-cover-fix' 'DarkGray'
if ($LogPath) { Say ('Log file:  ' + $LogPath) 'DarkGray' }

if (-not $NoPause) {
    Say ''
    Read-Host 'Press Enter to close' | Out-Null
}
