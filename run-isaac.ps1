$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:SIMULATOR_MODE = "isaac"
$env:ISAAC_BRIDGE_URL = "http://127.0.0.1:8766"
python .\backend\main.py