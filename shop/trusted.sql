-- Private practice only. Existing sessions remain untrusted.
ALTER TABLE public.sessions
 ADD COLUMN IF NOT EXISTS pin_proof TEXT,
 ADD COLUMN IF NOT EXISTS trust_until BIGINT NOT NULL DEFAULT 0,
 ADD COLUMN IF NOT EXISTS pin_failures INTEGER NOT NULL DEFAULT 0,
 ADD COLUMN IF NOT EXISTS idle_seconds INTEGER NOT NULL DEFAULT 1800;
GRANT UPDATE(pin_failures) ON public.sessions TO practice_web;
