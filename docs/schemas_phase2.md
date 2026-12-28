# Phase 2 — Dossier d'Architecture Technique & Contrats d'Interface (A1 à A8)

> **Choix techniques retenus :**
> - **IHM Web (`ihm`)** : HTML / CSS / JS Vanilla servi par `nginx:1.27-alpine` qui assure aussi le reverse-proxy `/api/` vers l'Ambassadeur sur le port **8080** unique (via `/etc/nginx/templates/default.conf.template` pour substituer `AMBASSADOR_URL`).
> - **Cache (`D1`)** : `IMemoryCache` intégré au microservice `data-access` (C# ASP.NET Core 8), cohérent avec le DFD N1 de la Phase 1.
> - **Livrable `R5A7_NOM_dfd.pdf` (Partie 5)** : inclure **`docs/dfd_technique.drawio`** (A1) + **`docs/architecture_docker.drawio`** (A2 — à privilégier sur le Mermaid qui ne peut pas afficher un conteneur à cheval sur 2 réseaux) + le **Tableau des conteneurs (A3)** pour couvrir toutes les métadonnées exigées (responsabilité, image de base, port interne, dépendances, variables d'environnement).

---

## A1. DFD N1 orienté technique Docker

*(Fichier Draw.io : `docs/dfd_technique.drawio`)*

```text
flowchart TD
    USER["👤 [Utilisateur]<br/>Navigateur Web (Poste hôte)"]

    P1(("1.0 Acquérir & Restituer<br/><b>Conteneur : ihm</b><br/>Nginx + HTML/JS | :80 -> :8080"))
    P2(("2.0 Orchestrer les flux<br/><b>Conteneur : ambassador</b><br/>Python FastAPI | :8000"))
    P3(("3.0 Décoder & Normaliser<br/><b>Conteneur : ocr-process</b><br/>Python FastAPI + OpenCV/pyzbar/zxing | :8001"))
    P4(("4.0 Persister & Cache<br/><b>Conteneur : data-access</b><br/>C# ASP.NET Core 8 + Swagger | :5000"))

    D1[("D1 || Cache mémoire IMemoryCache ||<br/>Clé : product:{code} | TTL : 5 min")]
    D2[("D2 || Base PostgreSQL 16 ||<br/><b>Conteneur : postgres</b><br/>:5432 | Volume pgdata")]

    USER --> |"Image brute / Code saisi<br/>HTTP :8080"| P1
    P1 --> |"Fiche produit & alertes<br/>HTML / JSON :8080"| USER

    P1 --> |"POST /api/scan/image | /code<br/>Proxy http://ambassador:8000"| P2
    P2 --> |"Réponse JSON unifiée<br/>(200, 400, 404, 422, 502)"| P1

    P2 --> |"Image brute / Code saisi<br/>POST ocr-process:8001/decode | /validate"| P3
    P3 --> |"Valeur décodée & normalisée<br/>JSON {type, normalized_value, valid}"| P2

    P2 --> |"Demande fiche + log scan<br/>GET/POST http://data-access:5000"| P4
    P4 --> |"Fiche produit enrichie<br/>JSON {code, nom, prix, stock...}"| P2

    P4 <--> |"Lecture / Écriture clé-valeur<br/>(HIT / MISS / Invalidation)"| D1
    P4 <--> |"Requêtes SQL préparées (Npgsql)<br/>TCP :5432 (user app_qr)"| D2
```

---

## A2. Schéma d'architecture Docker & Isolation réseau

*(Fichier Draw.io de référence pour le PDF : `docs/architecture_docker.drawio`, qui montre `ambassador` à cheval sur `front-net`/`back-net` et `data-access` à cheval sur `back-net`/`data-net`)*

---

## A3. Tableau descriptif des conteneurs (Exigé Partie 5)

| Service Docker | Rôle / Responsabilité | Image de base | Port interne | Port hôte | Réseaux | Dépendances (`depends_on`) | Variables d'env. | Healthcheck |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| **`ihm`** | Sert l'interface Web statique (`/`) et proxifie `/api/*` vers `ambassador` | `nginx:1.27-alpine` | `80` | **`8080:80`** | `front-net` | `ambassador` (healthy) | `AMBASSADOR_URL` | `wget -qO- http://localhost:80/ \|\| exit 1` |
| **`ambassador`** | Point d'orchestration : validation requêtes, appels `ocr-process` puis `data-access`, formatage JSON et gestion d'erreurs | `python:3.12-slim` | `8000` | *Aucun* | `front-net`, `back-net` | `ocr-process`, `data-access` (healthy) | `OCR_URL`, `DATA_ACCESS_URL`, `REQUEST_TIMEOUT`, `LOG_LEVEL` | `python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"` |
| **`ocr-process`** | Prétraitement OpenCV (Grayscale, CLAHE, Otsu), décodage dual-engine (`pyzbar` + `zxing-cpp`), normalisation & checksum EAN13 | `python:3.12-slim` (+ `libzbar0`) | `8001` | *Aucun* | `back-net` | *Aucune* | `LOG_LEVEL` | `python -c "import urllib.request; urllib.request.urlopen('http://localhost:8001/health')"` |
| **`data-access`** | API REST C# + Swagger, accès **exclusif** à PostgreSQL, gestion du cache mémoire `IMemoryCache` et historique des scans | `mcr.microsoft.com/dotnet/aspnet:8.0-alpine` (build `sdk:8.0`) | `5000` | *Aucun* *(sauf mode dev J2)* | `back-net`, `data-net` | `postgres` (healthy) | **`ASPNETCORE_URLS=http://+:5000`**, `POSTGRES_DB`, `APP_DB_USER`, `APP_DB_PASSWORD`, `ConnectionStrings__DefaultConnection`, `CACHE_TTL_SECONDS` | `wget -qO- http://localhost:5000/health \|\| exit 1` |
| **`postgres`** | Stockage persistant des produits et de l'historique des scans | `postgres:16-alpine` | `5432` | *Aucun* | `data-net` | *Aucune* (volume `pgdata`) | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `APP_DB_USER`, `APP_DB_PASSWORD` | `pg_isready -U $POSTGRES_USER -d $POSTGRES_DB` |

> [!NOTE]
> **Port .NET 8 :** Depuis .NET 8, l'image officielle `aspnet:8.0` écoute par défaut sur `8080`. On force explicitement `ASPNETCORE_URLS=http://+:5000` pour aligner le port interne avec les appels d'`ambassador` et le healthcheck.
>
> **Accès Swagger (Jalon J2 vs J6) :** Dans `docker-compose.yml` (J6), `data-access` n'expose aucun port sur l'hôte (règle du port `8080` unique). Pour tester et évaluer le Swagger en J2 de manière autonome, un override `docker-compose.dev.yml` (ou un lancement `docker run -p 5000:5000` / `dotnet run`) expose temporairement `http://localhost:5000/swagger`.

---

## A4. Contrat d'interface (Jalon J0)

Toutes les routes publiques passent par `http://localhost:8080/api/...` (Nginx réécrit `/api/...` vers `http://ambassador:8000/...`).

### 1. Endpoints exposés par `ambassador` (Port `8000`)

| Méthode & Route | Description | Entrée | Sortie succès (`200`) | Erreurs possibles |
| :--- | :--- | :--- | :--- | :--- |
| `GET /health` | État de santé de l'orchestrateur | — | `{"status":"ok"}` | `503` si indisponible |
| `POST /scan/image` | Upload d'image QR/EAN13 → OCR → Fiche produit + log scan | `multipart/form-data` (`file`: PNG/JPG/WEBP, max 5 Mo) | `{"status":"ok","source":"IMAGE","code":"3017620422003","type":"EAN13","filter":"Grayscale","engine":"pyzbar","cache_hit":false,"product":{...}}` | `400` fichier/format/checksum invalide<br>`422` code non détecté<br>`404` produit inconnu en base<br>`502` erreur service interne |
| `POST /scan/code` | Saisie manuelle d'un code → validation → Fiche produit + log scan | `application/json` : `{"code":"3017620422003","type":"EAN13"}` | `{"status":"ok","source":"MANUAL","code":"3017620422003","type":"EAN13","cache_hit":true,"product":{...}}` | `400` code/checksum invalide<br>`404` produit inconnu<br>`502` erreur service interne |
| `GET /products` | Liste des produits (relais `data-access`) | — | `[{"id":1,"code":"...","nom":"...","prix":...,"stock":...}]` | `502` |
| `POST /products` | Création d'un produit (relais `data-access`) | `JSON {code, type_code, nom, description, prix, stock}` | `201 Created` + objet produit | `400` / `409` (doublon) / `502` |
| `PUT /products/{code}` | Mise à jour produit (invalide le cache) | `JSON {nom, description, prix, stock}` | `200 OK` + objet mis à jour | `404` / `502` |
| `GET /scans/history` | Historique des 50 derniers scans | `?limit=50` (optionnel) | `[{"id":1,"code_lu":"...","statut":"FOUND","source":"IMAGE","scanned_at":"..."}]` | `502` |

### 2. Endpoints exposés par `ocr-process` (Port `8001` — interne `back-net`)

| Méthode & Route | Description | Entrée | Sortie succès (`200`) | Erreurs |
| :--- | :--- | :--- | :--- | :--- |
| `GET /health` | État du worker OCR | — | `{"status":"ok"}` | — |
| `POST /decode` | Prétraitement OpenCV + décodage + normalisation/checksum | `multipart/form-data` (`file`) | `{"detected":true,"type":"EAN13","raw_value":"3017620422003","normalized_value":"3017620422003","valid":true,"filter":"Grayscale","engine":"pyzbar"}` | `400` image corrompue ou checksum EAN13 invalide<br>`422` aucun code détecté |
| `POST /validate` | Normalisation et contrôle checksum d'un code saisi | `JSON {"code":"3017620422003","type":"EAN13"}` | `{"valid":true,"type":"EAN13","normalized_value":"3017620422003"}` | `400` syntaxe ou checksum invalide |

### 3. Endpoints exposés par `data-access` (Port `5000` — interne `back-net` + Swagger `/swagger`)

| Méthode & Route | Description | Entrée | Sortie succès | Erreurs |
| :--- | :--- | :--- | :--- | :--- |
| `GET /health` | Vérifie connexion API + PostgreSQL (`SELECT 1`) | — | `200 {"status":"ok","db":"connected"}` | `503` si BDD down |
| `GET /api/products/{code}` | Cherche en `IMemoryCache` puis en PostgreSQL | Paramètre route `code` | `200 {"cache_hit":true,"product":{...}}` | `404` si absent |
| `GET /api/products` | Liste tous les produits | — | `200 [...]` | — |
| `POST /api/products` | Insère un produit + **met en cache** immédiatement (`Set`) | `JSON` produit | `201` produit créé | `400` / `409` |
| `PUT /api/products/{code}` | Met à jour un produit + **invalide** la clé cache (`Remove`) | `JSON` produit | `200` produit mis à jour | `404` |
| `POST /api/scans` | Enregistre une ligne dans `scan_historique` | `JSON {code_lu, type_code, statut, source, produit_id}` | `201` scan enregistré | `400` |
| `GET /api/scans` | Retourne les derniers scans | `?limit=50` | `200 [...]` | — |

---

## A5. Schéma BDD minimal & Sécurité PostgreSQL (Jalon J1)

*(Fichier Draw.io : `docs/schema_bdd.drawio`)*

- **Tables :**
  - `produit` (`id` PK, `code` `VARCHAR(255)` UNIQUE NOT NULL, `type_code`, `nom`, `description`, `prix`, `stock`, `created_at`, `updated_at`)
  - `scan_historique` (`id` PK, `code_lu` `VARCHAR(255)` NOT NULL, `type_code`, `statut` [`FOUND` | `NOT_FOUND` | `INVALID`], `source` [`IMAGE` | `MANUAL`], `produit_id` FK nullable → `produit.id`, `scanned_at`)
  - *(Utilisation de `VARCHAR(255)` pour supporter les QR Codes longs : URLs, JSON, références étendues).*
- **Sécurité :** L'utilisateur applicatif **`app_qr`** (créé dynamiquement par `db/01-init-user.sh` à partir des variables `$APP_DB_USER` et `$APP_DB_PASSWORD`, jamais codées en dur dans un `.sql`, suivi de `db/02-schema.sql` pour les tables et données initiales) ne possède que les droits `SELECT, INSERT, UPDATE` sur ces tables ainsi que `GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_qr` (indispensable pour `SERIAL`). Le super-utilisateur `postgres` n'est **jamais** utilisé par `data-access`.

---

## A6. Stratégie de Cache (`IMemoryCache` dans `data-access`)

| Élément | Règle retenue |
| :--- | :--- |
| **Clé de cache** | `product:{code_normalisé}` (ex: `product:3017620422003`) |
| **Valeur stockée** | Objet `ProductDto` sérialisé en mémoire (jamais de `null` mis en cache sur `404`) |
| **Durée de vie (TTL)** | **5 minutes** (`AbsoluteExpirationRelativeToNow = 300s`, configurable via `CACHE_TTL_SECONDS`) + expiration glissante de 2 min |
| **Politique de mise à jour & invalidation** | • **Expiration automatique** à l'issue du TTL<br>• **Écriture à la création** (`POST /api/products` → `_cache.Set(...)`)<br>• **Invalidation explicite immédiate** (`_cache.Remove($"product:{code}")`) lors d'une modification (`PUT /api/products/{code}`) |
| **Traçabilité** | Chaque réponse de `GET /api/products/{code}` renvoie `"cache_hit": true | false` pour preuve fonctionnelle dans l'IHM et les tests |

---

## A7. Diagramme de séquence technique (Scénario nominal + 404 + erreurs)

*(Fichier Draw.io : `docs/sequence_technique.drawio`)*

```text
sequenceDiagram
    autonumber
    actor U as Utilisateur
    participant IHM as ihm (Nginx :8080)
    participant AMB as ambassador (:8000)
    participant OCR as ocr-process (:8001)
    participant DA as data-access (:5000)
    participant PG as postgres (:5432)

    U ->> IHM: Dépose image QR/EAN13
    IHM ->> AMB: POST /api/scan/image (proxy /scan/image)
    AMB ->> AMB: Valide MIME & taille (< 5 Mo)

    AMB ->> OCR: POST http://ocr-process:8001/decode
    OCR ->> OCR: OpenCV (Gray -> CLAHE -> Otsu) + pyzbar/zxing
    alt Aucun code détecté / Checksum invalide
        OCR -->> AMB: 422 / 400 JSON {error}
        AMB -->> IHM: 422 / 400 JSON
        IHM -->> U: Alerte erreur lecture
    else Décodage & normalisation OK
        OCR -->> AMB: 200 JSON {type, normalized_value}
        AMB ->> DA: GET http://data-access:5000/api/products/{code}
        alt Cache HIT (IMemoryCache)
            DA -->> AMB: 200 JSON {cache_hit: true, product}
        else Cache MISS
            DA ->> PG: SELECT * FROM produit WHERE code = @code (user app_qr)
            alt Produit trouvé
                PG -->> DA: Ligne produit
                DA ->> DA: Stocke en IMemoryCache (TTL 300s)
                DA -->> AMB: 200 JSON {cache_hit: false, product}
            else Produit absent
                PG -->> DA: null (non mis en cache)
                DA -->> AMB: 404 Not Found
            end
        end
        AMB ->> DA: POST http://data-access:5000/api/scans (FOUND | NOT_FOUND)
        DA ->> PG: INSERT INTO scan_historique (user app_qr)
        AMB -->> IHM: 200 JSON consolidé / 404 JSON {error}
        IHM -->> U: Affiche fiche produit (+ badge Cache HIT/MISS) ou Alerte 404
    end
```

---

## A8. Tableau des variables d'environnement (`.env.example`)

| Variable | Utilisée par | Valeur exemple (sans secret réel) | Rôle |
| :--- | :--- | :--- | :--- |
| `AMBASSADOR_URL` | `ihm` | `http://ambassador:8000` | Cible du proxy Nginx (`/etc/nginx/templates/default.conf.template`) |
| `POSTGRES_DB` | `postgres`, `data-access` | `qr_ean13_db` | Nom de la base PostgreSQL |
| `POSTGRES_USER` | `postgres` | `pgadmin` | Super-utilisateur d'initialisation uniquement |
| `POSTGRES_PASSWORD` | `postgres` | `CHANGE_ME_ROOT_PWD` | Mot de passe admin BDD |
| `APP_DB_USER` | `postgres`, `data-access` | `app_qr` | Utilisateur applicatif restreint pour Data Access |
| `APP_DB_PASSWORD` | `postgres`, `data-access` | `CHANGE_ME_APP_PWD` | Mot de passe de `app_qr` |
| `ASPNETCORE_URLS` | `data-access` | `http://+:5000` | Force l'écoute Kestrel sur `5000` (évite le défaut `8080` de .NET 8) |
| `CACHE_TTL_SECONDS` | `data-access` | `300` | Durée de vie du cache en secondes |
| `OCR_URL` | `ambassador` | `http://ocr-process:8001` | URL interne Docker du worker OCR |
| `DATA_ACCESS_URL` | `ambassador` | `http://data-access:5000` | URL interne Docker du service Data Access |
| `REQUEST_TIMEOUT` | `ambassador` | `5.0` | Timeout HTTP inter-services (secondes) |
| `LOG_LEVEL` | `ambassador`, `ocr-process` | `INFO` | Niveau de verbosité des logs |
