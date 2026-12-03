# wsl_time_fix.ps1 - stop WSL distros from stepping the shared WSL clock.
#
# All WSL distros AND Docker Desktop share one VM clock, which WSL itself keeps in
# sync with Windows. A distro that also runs its own time sync (systemd-timesyncd,
# chrony, ntp) fights it: the clock is stepped back by seconds every ~30 s, and every
# ROS timer (rclpy uses the system clock) stalls for that long -> the sim freezes
# and control is lost for seconds. This disables those services in every WSL distro
# (Docker Desktop's own distros are skipped). Safe: WSL keeps the clock in sync.
#
# Run automatically by the Windows Dev Container (initializeCommand) and by
# setup_docker_sim.ps1. Never fails the caller (always exit 0).
#   powershell -ExecutionPolicy Bypass -File .docker\wsl_time_fix.ps1 [-CheckOnly]
param([switch]$CheckOnly)
$ErrorActionPreference = 'Continue'

try {
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) { exit 0 }
    $env:WSL_UTF8 = '1'                       # plain UTF-8 output (older WSL: UTF-16)
    $raw = (& wsl.exe -l -q 2>$null) -join "`n"
    if ($LASTEXITCODE -ne 0) { exit 0 }       # no distros installed
    $distros = ($raw -replace "`0", '') -split "`r?`n" |
        ForEach-Object { $_.Trim() } |
        Where-Object { $_ -match '^[\w.\-]+$' -and $_ -notmatch '^docker-desktop' }

    $svcs = 'systemd-timesyncd chrony chronyd ntp ntpsec'
    # no double quotes inside: Windows PowerShell 5.1 mangles them in native arguments
    $action = if ($CheckOnly) { 'echo would-disable:$s' } else { 'systemctl disable --now $s >/dev/null 2>&1 && echo disabled:$s' }
    $script = 'command -v systemctl >/dev/null 2>&1 || exit 0; ' +
              "for s in $svcs; do " +
              'if systemctl is-active --quiet $s 2>/dev/null || systemctl is-enabled --quiet $s 2>/dev/null; then ' + $action + '; fi; ' +
              'done'

    foreach ($d in $distros) {
        # -e: exec sh directly (with `--` the distro's login shell re-parses the line)
        $out = (& wsl.exe -d $d -u root -e sh -c $script 2>$null) -join '; '
        if ($out) { Write-Host "[wsl-time] $d : $out" }
        else      { Write-Host "[wsl-time] $d : ok (no own time sync)" }
    }
} catch {
    Write-Host "[wsl-time] skipped: $($_.Exception.Message)"
}
exit 0
