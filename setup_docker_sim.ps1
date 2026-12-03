# setup_docker_sim.ps1 - Windows + Docker Desktop: set up the SIM-ONLY stack in one shot.
#
#   setup_docker_sim.bat              # (double-click) build the image, add the `unicorn-sim` command
#   setup_docker_sim.bat -Smoke       # same, then run the headless smoke test
#
# Then, in a NEW cmd / PowerShell window:
#   unicorn-sim                       # simulator + race stack + RViz pitwall (map ifac_roboracer)
#   unicorn-sim f                     # another map
#   unicorn-sim shell | smoke | build
#
# Needs Docker Desktop (WSL 2 backend, the default) and git. RViz opens through
# Docker Desktop's built-in WSLg display - nothing else to install.
# (Linux / WSL users: use ./setup_docker_sim.sh instead.)
param([switch]$Smoke)
$ErrorActionPreference = 'Stop'
$Repo = $PSScriptRoot
function Say($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }

# --- 0. Docker Desktop -----------------------------------------------------------
$dd = Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin'
if (-not (Get-Command docker -ErrorAction SilentlyContinue) -and (Test-Path (Join-Path $dd 'docker.exe'))) {
    $env:Path = "$dd;$env:Path"   # just installed: PATH of this window not refreshed yet
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Say "installing Docker Desktop (winget; Windows asks for admin permission)"
    winget install -e --id Docker.DockerDesktop --accept-package-agreements --accept-source-agreements
    if (-not (Test-Path (Join-Path $dd 'docker.exe'))) {
        Write-Host "Docker Desktop install failed - install it from https://www.docker.com/products/docker-desktop/ and re-run." -ForegroundColor Red
        exit 1
    }
    $env:Path = "$dd;$env:Path"
    Write-Host "Docker Desktop installed. If it asks you to restart Windows, restart and run setup_docker_sim.bat again." -ForegroundColor Yellow
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Say "starting Docker Desktop (first time: accept the license in its window)"
    $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (Test-Path $exe) { Start-Process $exe }
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep -Seconds 2
        docker info *> $null
        if ($LASTEXITCODE -eq 0) { break }
    }
    docker info *> $null
    if ($LASTEXITCODE -ne 0) { Write-Host "Docker is not running - start Docker Desktop and re-run." -ForegroundColor Red; exit 1 }
}

# --- 0b. WSL clock --------------------------------------------------------------
# A WSL distro running its own time sync steps the shared WSL/Docker clock back by
# seconds every ~30 s, which freezes the sim (ROS timers stall). Turn those off.
Say "WSL time sync check"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Repo '.docker\wsl_time_fix.ps1')

# --- 1. submodules + line endings -------------------------------------------------
Say "git submodules"
git -C $Repo submodule update --init --recursive
if ($LASTEXITCODE -ne 0) { exit 1 }
# Windows git checks the submodules out with CRLF (the main repo is LF via .gitattributes);
# re-check them out with LF so the scripts run in Linux and git shows no changes.
git -C $Repo submodule foreach --quiet --recursive "git config core.autocrlf false && git checkout -q -- ."

# --- 2. image ---------------------------------------------------------------------
Say "building image unicorn-sim:jazzy (first time ~15-20 min, then cached)"
$C = @('-f', (Join-Path $Repo '.docker\docker-compose.yml'), '-f', (Join-Path $Repo '.docker\docker-compose.windows.yml'))
docker compose @C build build
if ($LASTEXITCODE -ne 0) { exit 1 }

# --- 3. `unicorn-sim` command: <repo>\.docker\bin on the user PATH (no admin) --------
$bin = Join-Path $Repo '.docker\bin'
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
$parts = @($userPath -split ';' | Where-Object { $_ -and ($_ -notlike '*\.docker\bin') })
[Environment]::SetEnvironmentVariable('Path', (($parts + $bin) -join ';'), 'User')
Say "registered 'unicorn-sim' (added $bin to the user PATH)"

# --- 4. smoke ---------------------------------------------------------------------
if ($Smoke) {
    Say "headless smoke test"
    docker compose @C run --rm smoke
}

Say "done. Open a NEW cmd / PowerShell window, then:"
Write-Host "    unicorn-sim            # sim + race stack + RViz pitwall (map ifac_roboracer)"
Write-Host "    unicorn-sim f          # another map"
Write-Host "    unicorn-sim shell      # shell inside the image"
Write-Host "    unicorn-sim smoke      # headless end-to-end test"
Write-Host "    unicorn-sim build      # rebuild the image after git pull"
