# PowerShell script to activate virtual environment
# Usage: . .\activate_venv.ps1

$venvPath = Join-Path $PSScriptRoot "venv"

if (-not (Test-Path $venvPath)) {
    Write-Host "Error: Virtual environment not found at $venvPath" -ForegroundColor Red
    Write-Host "Create it first with: py -3.11 -m venv venv" -ForegroundColor Yellow
    return
}

$activateScript = Join-Path $venvPath "Scripts\Activate.ps1"

if (Test-Path $activateScript) {
    # Try to activate using the PowerShell script
    try {
        & $activateScript
        Write-Host "Virtual environment activated!" -ForegroundColor Green
        Write-Host "Python version: $(python --version)" -ForegroundColor Cyan
    } catch {
        # If execution policy blocks it, manually set environment
        Write-Host "Note: Using manual activation due to execution policy" -ForegroundColor Yellow
        $env:VIRTUAL_ENV = $venvPath
        $oldPath = $env:PATH
        $env:PATH = "$venvPath\Scripts;$oldPath"
        Write-Host "Virtual environment activated (manual)!" -ForegroundColor Green
        Write-Host "Python version: $(python --version)" -ForegroundColor Cyan
    }
} else {
    # Manual activation
    Write-Host "Activating virtual environment manually..." -ForegroundColor Yellow
    $env:VIRTUAL_ENV = $venvPath
    $oldPath = $env:PATH
    $env:PATH = "$venvPath\Scripts;$oldPath"
    Write-Host "Virtual environment activated!" -ForegroundColor Green
    Write-Host "Python version: $(python --version)" -ForegroundColor Cyan
}

