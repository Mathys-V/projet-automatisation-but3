#!/bin/sh
set -eu

# Accorde les droits stricts (tables + séquences SERIAL) à l'utilisateur applicatif
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    GRANT SELECT, INSERT, UPDATE ON TABLE produit, scan_historique TO "${APP_DB_USER}";
    GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO "${APP_DB_USER}";
EOSQL
