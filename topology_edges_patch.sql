-- Dodaj interface idx stolpce v topology_edges
ALTER TABLE topology_edges
    ADD COLUMN IF NOT EXISTS from_if_idx TEXT,
    ADD COLUMN IF NOT EXISTS to_if_idx   TEXT,
    ADD COLUMN IF NOT EXISTS from_if_name TEXT,
    ADD COLUMN IF NOT EXISTS to_if_name   TEXT;

-- Posodobi save_topology endpoint (to naredi frontend avtomatsko)
-- Preveri:
-- SELECT * FROM topology_edges LIMIT 3;
