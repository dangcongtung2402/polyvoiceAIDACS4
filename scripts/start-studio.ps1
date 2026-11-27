param([string]$ConfigurationFile = "")
$ErrorActionPreference = "Stop"
$projectDirectory = Split-Path -Parent $PSScriptRoot
$backendDirectory = Join-Path $projectDirectory "backend"
if (-not $ConfigurationFile) { $ConfigurationFile = Join-Path $backendDirectory ".env.studio" }
if (-not (Test-Path -LiteralPath $ConfigurationFile)) {
    throw "Copy backend/.env.studio.example to backend/.env.studio and configure provider keys first."
}
$env:POLYVOICE_ENV_FILE = (Resolve-Path -LiteralPath $ConfigurationFile).Path
$pythonExecutable = Join-Path $backendDirectory ".venv/Scripts/python.exe"
if (-not (Test-Path -LiteralPath $pythonExecutable)) { throw "Create backend/.venv and install backend/requirements-dev.txt first." }
Push-Location $backendDirectory
try { & $pythonExecutable studio_server.py }
finally { Pop-Location }
