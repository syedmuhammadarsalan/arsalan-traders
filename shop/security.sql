-- Additive migration for the private learning database only.
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS last_seen BIGINT NOT NULL DEFAULT (extract(epoch from now())::bigint);
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS device TEXT NOT NULL DEFAULT 'Earlier session';
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS device_id TEXT NOT NULL DEFAULT (gen_random_uuid()::text);
ALTER TABLE attempts ADD COLUMN IF NOT EXISTS bucket TEXT;
CREATE INDEX IF NOT EXISTS attempts_time ON attempts(stamp);
CREATE INDEX IF NOT EXISTS attempts_bucket ON attempts(bucket,stamp);
CREATE TABLE IF NOT EXISTS factors(username TEXT PRIMARY KEY REFERENCES users, secret TEXT NOT NULL, last_step BIGINT NOT NULL, rescue TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS enrollment(sid TEXT PRIMARY KEY REFERENCES sessions ON DELETE CASCADE, secret TEXT NOT NULL, until_at BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_log(id BIGSERIAL PRIMARY KEY, recorded TEXT NOT NULL, actor TEXT NOT NULL, event TEXT NOT NULL, detail TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS audit_actor ON audit_log(actor,id);
CREATE INDEX IF NOT EXISTS audit_date ON audit_log(recorded);
CREATE TABLE IF NOT EXISTS submissions(request TEXT PRIMARY KEY, actor TEXT NOT NULL, fingerprint TEXT NOT NULL, receipt BIGINT);
GRANT UPDATE(last_seen) ON sessions TO practice_web;
GRANT SELECT,INSERT,DELETE ON factors,enrollment TO practice_web;
GRANT UPDATE(last_step) ON factors TO practice_web;
GRANT SELECT,INSERT ON audit_log,submissions TO practice_web;
GRANT USAGE ON SEQUENCE audit_log_id_seq TO practice_web;
