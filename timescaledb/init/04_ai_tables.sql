-- AI Assistant tables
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

-- Add if_alias to interface_names if it doesn't exist
ALTER TABLE interface_names ADD COLUMN IF NOT EXISTS if_alias VARCHAR(256);

SELECT 'AI tables OK' as status;
