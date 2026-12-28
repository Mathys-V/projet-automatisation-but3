#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. Tests unitaires Data Access (C# xUnit) ==="
dotnet test data-access/DataAccess.sln --nologo

echo "=== 2. Tests unitaires OCR Process (Python pytest) ==="
PYTHONPATH=ocr-process python3 -m pytest ocr-process/tests -v

echo "=== 3. Tests unitaires Ambassador (Python pytest) ==="
PYTHONPATH=ambassador python3 -m pytest ambassador/tests -v

echo "=== 4. Tests unitaires IHM (Node --test) ==="
node --test ihm/tests/*.test.js

echo "=== Tous les tests unitaires ont réussi ==="
