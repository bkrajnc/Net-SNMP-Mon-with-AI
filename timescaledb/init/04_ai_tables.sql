-- AI Assistant tabele
CREATE TABLE IF NOT EXISTS ai_device_analysis (
    device_id   INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
    analysis    JSONB NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ai_device_svg (
    device_id   INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
    svg_data    TEXT NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- Dodaj if_alias v interface_names če ne obstaja
ALTER TABLE interface_names ADD COLUMN IF NOT EXISTS if_alias VARCHAR(256);

SELECT 'AI tabele OK' as status;
