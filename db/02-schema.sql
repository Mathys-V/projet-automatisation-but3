-- Schéma minimal (Jalon J1) conforme au MLD A5 (docs/schema_bdd.drawio)

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'code_type') THEN
        CREATE DOMAIN code_type AS VARCHAR(10) CHECK (VALUE IN ('QR', 'EAN13'));
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS produit (
    id          SERIAL PRIMARY KEY,
    code        VARCHAR(255) NOT NULL UNIQUE,
    type_code   code_type    NOT NULL,
    nom         VARCHAR(150) NOT NULL,
    description TEXT,
    prix        NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    stock       INTEGER NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scan_historique (
    id          SERIAL PRIMARY KEY,
    code_lu     VARCHAR(255) NOT NULL,
    type_code   code_type    NOT NULL,
    statut      VARCHAR(20)  NOT NULL CHECK (statut IN ('FOUND', 'NOT_FOUND', 'INVALID')),
    source      VARCHAR(15)  NOT NULL CHECK (source IN ('IMAGE', 'MANUAL')),
    produit_id  INTEGER REFERENCES produit(id) ON DELETE SET NULL,
    scanned_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_produit_code ON produit(code);
CREATE INDEX IF NOT EXISTS idx_scan_historique_scanned_at ON scan_historique(scanned_at DESC);

-- Jeu de données initial (évite la répétition du littéral)
WITH symbologies AS (
    SELECT 'EAN13'::code_type AS ean, 'QR'::code_type AS qr
)
INSERT INTO produit (code, type_code, nom, description, prix, stock)
SELECT v.code, v.type_code, v.nom, v.description, v.prix, v.stock
FROM symbologies s
CROSS JOIN LATERAL (
    VALUES
        ('3017620422003', s.ean, 'Nutella 400g', 'Pâte à tartiner aux noisettes et au cacao', 3.49, 42),
        ('3228857000852', s.ean, 'Pain de mie Harrys', 'Pain de mie nature 500g', 2.15, 18),
        ('https://iut-amiens.fr/r5a7', s.qr, 'Badge Projet R5.A.7', 'QR Code de démonstration IUT Amiens BUT3', 0.00, 100)
) AS v(code, type_code, nom, description, prix, stock)
ON CONFLICT (code) DO NOTHING;
