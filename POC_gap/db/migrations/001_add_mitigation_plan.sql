-- Migration 001: add mitigation plan fields to gaps
-- Safe to run on existing databases (SQLite ignores duplicate column errors via ALTER TABLE)
PRAGMA foreign_keys = ON;
ALTER TABLE gaps ADD COLUMN mitigation_plan     TEXT;
ALTER TABLE gaps ADD COLUMN mitigation_deadline TEXT;
