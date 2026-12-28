$ErrorActionPreference = "Stop"

Write-Host "=== 1. Tests unitaires Data Access (C# xUnit) ===" -ForegroundColor Cyan
dotnet test data-access/DataAccess.sln --nologo
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== 2. Tests unitaires OCR Process (Python pytest) ===" -ForegroundColor Cyan
$env:PYTHONPATH = "ocr-process"
python -m pytest ocr-process/tests -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (Test-Path "ambassador/tests/test_*.py") {
    Write-Host "=== 3. Tests unitaires Ambassador (Python pytest) ===" -ForegroundColor Cyan
    $env:PYTHONPATH = "ambassador"
    python -m pytest ambassador/tests -v
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

if (Test-Path "ihm/tests/*.test.js") {
    Write-Host "=== 4. Tests unitaires IHM (Node --test) ===" -ForegroundColor Cyan
    node --test ihm/tests/*.test.js
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "=== Tous les tests disponibles ont réussi ===" -ForegroundColor Green
