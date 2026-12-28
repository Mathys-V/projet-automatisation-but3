# Tests E2E & Vérification des API (`http://localhost:8080`)

## Exécution automatique (sans dépendance externe)

Une fois la stack lancée (`docker compose up --build -d`) :

```bash
python tests/e2e_test.py
```

---

## Commandes `curl` manuelles (Jalon J7)

### 1. Vérifier l'IHM et la santé de l'API
```bash
curl -i http://localhost:8080/
curl -s http://localhost:8080/api/health
```

### 2. Lister les produits
```bash
curl -s http://localhost:8080/api/products
```

### 3. Créer un produit (`POST /api/products`)
```bash
curl -i -X POST http://localhost:8080/api/products \
  -H "Content-Type: application/json" \
  -d '{"code":"3017620422003","type_code":"EAN13","nom":"Pâte à tartiner 400g","description":"Pot verre","prix":3.49,"stock":25}'
```

### 4. Scanner un code manuellement (`POST /api/scan/code`) — Observer `cache_hit`
```bash
curl -i -X POST http://localhost:8080/api/scan/code \
  -H "Content-Type: application/json" \
  -d '{"code":"3017620422003","type":"EAN13"}'
```

### 5. Scanner une image QR / EAN13 (`POST /api/scan/image`)
```bash
curl -i -X POST http://localhost:8080/api/scan/image \
  -F "file=@ocr-process/tests/assets/qr-code.png;type=image/png"
```

### 6. Mettre à jour un produit (invalide le cache)
```bash
curl -i -X PUT http://localhost:8080/api/products/3017620422003 \
  -H "Content-Type: application/json" \
  -d '{"nom":"Pâte à tartiner 400g","description":"Nouveau tarif","prix":3.79,"stock":20}'
```

### 7. Cas d'erreurs attendus (`400`, `404`)
```bash
# Checksum EAN13 invalide -> 400
curl -i -X POST http://localhost:8080/api/scan/code \
  -H "Content-Type: application/json" \
  -d '{"code":"3017620422009","type":"EAN13"}'

# Produit inconnu -> 404
curl -i -X POST http://localhost:8080/api/scan/code \
  -H "Content-Type: application/json" \
  -d '{"code":"QR-INCONNU-9999","type":"QR"}'
```

### 8. Consulter l'historique des scans
```bash
curl -s "http://localhost:8080/api/scans/history?limit=20"
```
