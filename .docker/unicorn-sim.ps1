# unicorn-sim (Windows + Docker Desktop) - registered by setup_docker_sim.ps1.
#   unicorn-sim [map]   simulator + race stack + RViz pitwall (default map ifac_roboracer)
#   unicorn-sim shell   interactive shell in the image (`unicorn` env entered)
#   unicorn-sim smoke   headless end-to-end smoke test
#   unicorn-sim build   rebuild the image (after git pull)
param([string]$Cmd = '')
$C = @('-f', (Join-Path $PSScriptRoot 'docker-compose.yml'), '-f', (Join-Path $PSScriptRoot 'docker-compose.windows.yml'))
switch ($Cmd) {
    'build'  { docker compose @C build build }
    'smoke'  { docker compose @C run --rm smoke }
    'shell'  { docker compose @C run --rm shell }
    { $_ -in '-h', '--help' } { Get-Content $PSCommandPath -TotalCount 5 }
    default {
        $env:MAP = $(if ($Cmd) { $Cmd } else { 'ifac_roboracer' })
        docker compose @C run --rm sim
    }
}
