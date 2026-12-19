-- Apply once as database administrator after the PostgreSQL schema.
-- Each block delimited by -- next can be sent as one statement.
CREATE TABLE owner_codes(username text PRIMARY KEY REFERENCES users, digest text NOT NULL, expires bigint NOT NULL);
-- next
INSERT INTO users(name,role) VALUES ('arsalan','owner'),('father','owner');
-- next
CREATE FUNCTION issue_code(account text) RETURNS text LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, public AS $$
DECLARE secret text := replace(gen_random_uuid()::text,'-','');
BEGIN
 IF NOT EXISTS (SELECT 1 FROM public.users WHERE name=account AND role='owner') THEN
  RAISE EXCEPTION 'Select an owner';
 END IF;
 INSERT INTO public.owner_codes VALUES(account,encode(sha256(convert_to(secret,'UTF8')),'hex'),floor(extract(epoch FROM now()))::bigint+900)
 ON CONFLICT(username) DO UPDATE SET digest=excluded.digest, expires=excluded.expires;
 RETURN secret;
END $$;
-- next
REVOKE ALL ON FUNCTION issue_code(text) FROM PUBLIC;
-- next
CREATE SCHEMA archive;
-- next
CREATE TABLE archive.daily(day date PRIMARY KEY, saved timestamptz NOT NULL, records jsonb NOT NULL);
-- next
CREATE FUNCTION public.snapshot_records() RETURNS void LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog AS $$
DECLARE d date := (now() AT TIME ZONE 'Asia/Karachi')::date;
BEGIN
 INSERT INTO archive.daily VALUES(d,now(),jsonb_build_object(
 'products',(SELECT jsonb_agg(p) FROM public.products p),
 'parties',(SELECT jsonb_agg(p) FROM public.parties p),
 'batches',(SELECT jsonb_agg(b) FROM public.batches b),
 'docs',(SELECT jsonb_agg(x) FROM public.docs x),
 'lines',(SELECT jsonb_agg(l) FROM public.lines l),
 'moves',(SELECT jsonb_agg(m) FROM public.moves m),
 'sale_returns',(SELECT jsonb_agg(r) FROM public.sale_returns r)))
 ON CONFLICT(day) DO UPDATE SET saved=excluded.saved,records=excluded.records;
 DELETE FROM archive.daily WHERE day < d-29;
END $$;
-- next
REVOKE ALL ON FUNCTION public.snapshot_records() FROM PUBLIC;
-- next
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
-- next
GRANT USAGE ON SCHEMA public TO practice_web;
-- next
GRANT SELECT,INSERT ON products,parties,batches,docs,lines,moves,sale_returns,users TO practice_web;
-- next
GRANT SELECT,INSERT,DELETE ON sessions,attempts TO practice_web;
-- next
GRANT SELECT,DELETE ON owner_codes TO practice_web;
-- next
GRANT UPDATE(salt,digest) ON users TO practice_web;
-- next
GRANT UPDATE(qty) ON batches TO practice_web;
-- next
GRANT UPDATE(name,brand,category,pack,barcode,price,low,archived) ON products TO practice_web;
-- next
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO practice_web;
-- next
GRANT EXECUTE ON FUNCTION public.snapshot_records() TO practice_web;
