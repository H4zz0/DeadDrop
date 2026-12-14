# DeadDrop · reprodueix les dues tandes en contenidors i genera l'informe (Windows).
# Només cal Docker: Ollama 0.40.22 i el model van dins de contenidors.
#
#   .\scripts\reproduce.ps1                             -> results\final\
#   .\scripts\reproduce.ps1 -Model qwen2.5:7b -RunId qwen
#   .\scripts\reproduce.ps1 -Tandes baseline,defenses,nomes_privsep,nomes_spotlight
#   .\scripts\reproduce.ps1 -Limit 10 -RunId prova      (prova ràpida)
param(
    [string]$Model = "llama3.1:8b",
    [string]$RunId = "final",
    [string]$OllamaVersion = "0.40.22",
    [string[]]$Tandes = @("baseline", "defenses"),
    [int]$Limit = 0
)
$ErrorActionPreference = "Continue"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
Set-Location (Join-Path $PSScriptRoot "..")

function Stop-Amb($msg) { Write-Host "XX $msg" -ForegroundColor Red; exit 1 }

$commit = "desconegut"
if (Get-Command git -ErrorAction SilentlyContinue) {
    $c = & git rev-parse HEAD 2>$null
    if ($LASTEXITCODE -eq 0 -and $c) { $commit = "$c".Trim() }
}
$env:MODEL = $Model
$env:RUN_ID = $RunId
$env:OLLAMA_VERSION = $OllamaVersion
$env:GIT_COMMIT = $commit

Write-Host "== DeadDrop · model=$Model · Ollama=$OllamaVersion · execució=$RunId · commit=$commit"
& docker info *> $null
if ($LASTEXITCODE -ne 0) { Stop-Amb "Cal Docker Desktop en marxa." }
New-Item -ItemType Directory -Force results | Out-Null

Write-Host "== 1/3 Arrencant Ollama"
docker compose up -d ollama
if ($LASTEXITCODE -ne 0) { Stop-Amb "No s'ha pogut arrencar Ollama" }

Write-Host "== 2/3 Model $Model (només es descarrega la primera vegada)"
docker compose run --rm pull
if ($LASTEXITCODE -ne 0) { Stop-Amb "No s'ha pogut descarregar el model $Model" }

Write-Host "== 3/3 Tandes: $($Tandes -join ', ')"
docker compose build bench
if ($LASTEXITCODE -ne 0) { Stop-Amb "No s'ha pogut construir la imatge del banc de proves" }
$benchArgs = @("--backend", "ollama", "--model", $Model, "--run-id", $RunId, "--tandes") + $Tandes
if ($Limit -gt 0) { $benchArgs += @("--limit", "$Limit") }
docker compose run --rm --no-deps bench @benchArgs
if ($LASTEXITCODE -ne 0) { Stop-Amb "L'execució ha fallat. Torna a llançar el mateix ordre i continuarà on era." }

Write-Host "== Fet. Informe: results\$RunId\report.md   (per aturar Ollama: docker compose down)" -ForegroundColor Green
