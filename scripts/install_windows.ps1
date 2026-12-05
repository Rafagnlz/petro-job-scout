<#
  Petro Job Scout - instalador para Windows.
  Uso (PowerShell, dentro de la carpeta del proyecto):   .\scripts\install_windows.ps1 [-Schedule]
  -Schedule  deja programada la busqueda diaria (7:30 AM) con el Programador de tareas.
  No pide ni guarda claves: tu clave de API la pegas tu en el archivo .env.
#>
param([switch]$Schedule)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
  Write-Host "Instalando uv (gestor de Python oficial de Astral)..."
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  $env:Path = "$HOME\.local\bin;$env:Path"
}
Write-Host "Instalando dependencias (puede tardar unos minutos)..."
uv sync
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Creado .env: ahora pega tu ANTHROPIC_API_KEY ahi." ; Start-Process notepad .env }
$focus = "data\candidate\focus.json"
if (-not (Test-Path $focus)) { New-Item -ItemType Directory -Force (Split-Path $focus) | Out-Null; Copy-Item data\candidate\focus.example.json $focus; Write-Host "Creado $focus (edita los cargos que buscas)." }

if ($Schedule) {
  $uv = (Get-Command uv).Source
  $cmd = "cmd /c cd /d `"$PWD`" && `"$uv`" run python -m job_scout.tracker.daily"
  schtasks /Create /F /SC DAILY /ST 07:30 /TN "Petro Job Scout - busqueda diaria" /TR $cmd | Out-Null
  Write-Host "Busqueda diaria programada a las 7:30 AM (el computador debe estar encendido)."
}
Write-Host "`nListo. Siguientes pasos:`n  1) uv run python -m job_scout.app   (sube tu CV una vez)`n  2) uv run python -m job_scout.tracker.daily   (primera busqueda)`n  3) uv run python -m job_scout.tracker.dashboard   (tu panel)"
