CREATE TABLE IF NOT EXISTS ambulances (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code VARCHAR(32) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL CHECK (status IN ('available', 'on_mission', 'maintenance')),
    zone VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO ambulances (code, status, zone) VALUES
    ('AMB-101', 'available', 'North District'),
    ('AMB-102', 'on_mission', 'Central District'),
    ('AMB-103', 'maintenance', 'East District'),
    ('AMB-104', 'available', 'West District'),
    ('AMB-105', 'available', 'South District')
ON CONFLICT (code) DO NOTHING;
