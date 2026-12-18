-- Baseline. Each slice adds its own migrations: V<n>__<slice>_<what>.sql (n increasing, never edit an applied one).
CREATE TABLE app_info (
    key   VARCHAR(100) PRIMARY KEY,
    value VARCHAR(1000) NOT NULL
);
INSERT INTO app_info (key, value) VALUES ('migrated_from', 'Mendix: {{APP_NAME}}');
