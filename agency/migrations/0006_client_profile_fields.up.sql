-- Client profile fields for operator UI (Sprint 62).
--
-- Additive columns only — existing APIs default these to empty strings.

ALTER TABLE agy_clients ADD COLUMN industry TEXT NOT NULL DEFAULT '';
ALTER TABLE agy_clients ADD COLUMN timezone TEXT NOT NULL DEFAULT '';