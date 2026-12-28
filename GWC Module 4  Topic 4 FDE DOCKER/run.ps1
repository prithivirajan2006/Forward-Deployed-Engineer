# CALK Precision Calculator — Windows PowerShell Launcher
param(
    [int]$Port = 8080,
    [string]$BindHost = "127.0.0.1",
    [switch]$Test
)

$ErrorActionPreference = "Stop"

if ($Test) {
    Write-Host "Running automated test suite..." -ForegroundColor Cyan
    python -m unittest discover -s tests -v
    exit $LASTEXITCODE
}

$env:CALC_HOST = $BindHost
$env:CALC_PORT = "$Port"
Write-Host "Starting CALK Precision Calculator on http://${BindHost}:${Port}" -ForegroundColor Green
python server.py
