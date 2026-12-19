# Online trial for one shop

This build needs a hosted HTTPS endpoint and a dedicated PostgreSQL database. It does not import or sync the Windows database. Use fictional records only until deployment, recovery, security and phone checks pass. Do not open a port on the laptop.

## Prepare privately

1. Create an empty PostgreSQL test database with TLS and an isolated test role. Never share credentials in chat or Git. Use the provider's direct database URL for setup.
2. From shop/ on a trusted machine install dependencies with `py -3 -m pip install -r requirements.txt`. Use a private environment variable named TEST_DATABASE_URL to run `py -3 -m unittest -v`. The PostgreSQL tests create temporary schemas and roll back. They need permission to create schemas. Check for skipped tests.
3. Set DATABASE_URL privately for setup. Run `py -3 cloud_init.py` once. Password typing is hidden. Store the password in a password manager. There is no public registration or cloud password recovery screen. The Windows reset script affects only local files.
4. Use a separate runtime database role with schema usage, table read/write and sequence usage but no schema creation rights. Test its permissions on the trial database.

## Host a test build

Import the GitHub repository into a separate Vercel project with root directory `shop` and framework Other. Review plan terms and costs before enabling hosting. The build copies browser assets to public/ and uses api/shop.py for requests. Set DATABASE_URL to the runtime connection string as a server-side secret. Set APP_ORIGIN to the exact HTTPS address used by both devices without a trailing slash. Redeploy after changing settings. Keep preview environments isolated. Never enter database credentials into the shop login.

Follow the [trial checklist](ROADMAP.md) using mobile data. Sign out after use. A connection is required for each operation. If a response is lost, verify History and balances before resubmitting. Changes appear when reopening a tab in the app. This trial loads all records on refresh and serializes requests per shop. Measure response times as records grow. Login throttling is shared across this single shop.

Before live use, verify provider backups and a restore to a separate database, clear restored sessions, arrange account recovery, review access controls and reconcile all opening records. Windows snapshots do not cover online records.

## Personal learning on Vercel Hobby

For a non-commercial exercise, import this repository with root directory `shop`, framework Other and the environment variable `ARSALAN_LEARNING=1` at build time and runtime. Do not supply DATABASE_URL, the shop's activation code or real records. Keep the production shop separate. Verify the Practice banner and sample stock before testing.

Each request sends the current tab's practice history to the Python function. It replays up to 50 actions in a new in-memory SQLite database, then discards that database. Dates are recalculated on replay. Reset practice clears the tab history. New independent sessions do not share inventory, sign-ins or financial records. This edition cannot run the actual business.
