## Description
<!-- Résumé clair des changements apportés dans cette PR (ex: Jalon J2 - API Data Access C# + Swagger) -->

## Service(s) impacté(s)
- [ ] `ihm`
- [ ] `ambassador`
- [ ] `ocr-process`
- [ ] `data-access`
- [ ] `db`
- [ ] `docker-compose` / Infra / Docs

## Checklist avant merge (Phase 2)
- [ ] Conforme au contrat d'interface A4 (`docs/schemas_phase2.md`)
- [ ] Aucun secret ni mot de passe codé en dur (utilisation de `.env` / variables d'env)
- [ ] Aucun fichier généré ou binaire committé (`venv/`, `bin/`, `obj/`, `node_modules/`, `.env`)
- [ ] Tests unitaires ajoutés / mis à jour et passants
- [ ] Image Docker build sans erreur et légère (`.dockerignore` à jour)
- [ ] Relu / auto-validé
