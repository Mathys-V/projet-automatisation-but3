# R5.A.7 — Application de manipulation QR / EAN13 conteneurisée

Application microservices conteneurisée avec Docker Compose permettant l'acquisition optique (image) ou manuelle de codes **QR** et **EAN13**, leur décodage/normalisation, la consultation de fiches produits avec cache mémoire et l'historisation des scans.

---

## Architecture technique (5 conteneurs, 3 réseaux isolés)

| Service Docker | Rôle | Technologie / Image | Port interne | Port hôte | Réseaux |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **`ihm`** | Interface Web statique + Reverse-Proxy `/api/*` | `nginxinc/nginx-unprivileged:1.27-alpine` + HTML/CSS/JS | `8080` | **`8080:8080`** | `front-net` |
| **`ambassador`** | Orchestration, validation & agrégation JSON | `python:3.12-slim` (FastAPI) | `8000` | *Aucun* | `front-net`, `back-net` |
| **`ocr-process`** | Prétraitement OpenCV + décodage (`pyzbar`/`zxing-cpp`) | `python:3.12-slim` (FastAPI) | `8001` | *Aucun* | `back-net` |
| **`data-access`** | Accès exclusif PostgreSQL + `IMemoryCache` + Swagger | `aspnet:8.0-alpine` (C# .NET 8) | `5000` | *Aucun* | `back-net`, `data-net` |
| **`postgres`** | Stockage persistant (`produit`, `scan_historique`) | `postgres:16-alpine` (volume `pgdata`) | `5432` | *Aucun* | `data-net` |

* **Point d'entrée unique** : `http://localhost:8080`
* **Isolation stricte** : `back-net` et `data-net` sont configurés avec `internal: true`. `ihm` ne peut pas joindre `postgres`.
* **Sécurité BDD** : `data-access` utilise le rôle applicatif dédié `app_qr` (`SELECT, INSERT, UPDATE` + séquences) créé dynamiquement via `db/01-init-user.sh` — jamais le compte root `postgres`.
* Les schémas détaillés et contrats d'API (J0) sont dans [`docs/schemas_phase2.md`](docs/schemas_phase2.md).

---

## Prérequis

* [Docker](https://docs.docker.com/get-docker/) & Docker Compose v2 (`docker compose`)
* *(Pour les tests unitaires hors Docker)* : .NET 8 SDK, Python 3.12 (`pytest`), Node.js 18+

---

## Lancement rapide (Jalon J6 / J8)

1. Créer le fichier `.env` à partir du modèle (sans jamais committer `.env`) :
   ```bash
   cp .env.example .env
   ```
2. Construire et démarrer toute la stack :
   ```bash
   docker compose up --build -d
   ```
3. Accéder à l'application depuis le poste hôte :
   * **IHM Web** : [http://localhost:8080](http://localhost:8080)
   * **Healthcheck API** : [http://localhost:8080/api/health](http://localhost:8080/api/health)
4. *(Optionnel — mode dev pour accéder au Swagger C# en J2)* :
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build -d
   # Swagger accessible sur http://localhost:5000/swagger
   ```
5. Arrêter la stack :
   ```bash
   # Arrêt en conservant les données PostgreSQL (volume pgdata)
   docker compose down

   # Arrêt + suppression du volume (réinitialisation complète)
   docker compose down -v
   ```

---

## Exécution des tests (Jalon J7)

### Tests unitaires (tous les services)
* **Windows (PowerShell)** :
  ```powershell
  .\run_tests.ps1
  ```
* **Linux / macOS** :
  ```bash
  chmod +x run_tests.sh
  ./run_tests.sh
  ```

### Tests d'intégration bout-en-bout (E2E sur `http://localhost:8080`)
Une fois la stack démarrée :
```bash
python tests/e2e_test.py
```
Des commandes `curl` de démonstration sont également fournies dans [`tests/README.md`](tests/README.md).
