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

## Private learning deployment

The current Vercel project uses PRIVATE_PRACTICE=1, APP_ORIGIN (the exact HTTPS origin) and a production-only sensitive DATABASE_URL for a separate practice database. This overrides ARSALAN_LEARNING. Use fictional entries only. No secrets belong in the repo, browser, screenshots or chat. Only deploy reviewed code because production builds may read production variables.

The two owner accounts start disabled. Sign in to the practice project's Neon SQL Editor as database administrator. Run `SELECT public.issue_code('arsalan');` or `SELECT public.issue_code('father');` separately when the corresponding owner is ready. A new code replaces the previous code for that account. Give it privately to that person. On the site choose **Activate account or reset password** and enter the username, code and a unique password. Each code expires after 15 minutes and works once. The same steps recover a forgotten owner password and revoke existing sessions. Protect admin access to Neon and Vercel with MFA. Neither site owner needs to share passwords. An owner can add or reset cashiers in Settings.

Sessions expire after eight hours. Sign out on shared devices. Six failed sign-in or recovery attempts in one minute pause sign-in for the whole practice app until the oldest expires. Sessions and code hashes stay server-side. This is a single, shared practice ledger.

## Backups and recovery

The practice app updates the current Pakistan day's snapshot in archive.daily after each successful business change. It prunes snapshots older than 30 calendar days on the next write. The archive shares the same database and omits accounts and authentication data. For independent copies use Settings > Download encrypted backup and store the .atbk file on an encrypted drive. Use only a trusted export. From shop/ run
`py -3 recover_records.py practice-YYYY-MM-DD.atbk review.sqlite`
with your real filename. This restores records into a new offline SQLite file for review, with disabled placeholder staff. It refuses to overwrite files. Compare stock, totals, account balances and last invoices before any migration. Do not replace the live database with the offline file.

For a historical snapshot use Neon SQL Editor as database administrator and run
`SELECT day,saved FROM archive.daily ORDER BY day DESC;`
then `SELECT records FROM archive.daily WHERE day=DATE 'YYYY-MM-DD';` using the desired day. Save only the JSON object inside the records cell as a private JSON file and run the same recovery command. Provider-level recovery is separate. Never restore old sessions or activation codes into a live app.

For a new isolated installation create an empty database, apply the PostgreSQL schema returned by cloud_init.schema(), create a dedicated unprivileged practice_web login privately, then apply private.sql once as database administrator. The command-line cloud_init owner creation is for the separate original setup. Never run both owner setup methods together.

## Device copies and account controls

On the private build, add the website to the phone home screen from the browser menu. It still needs the internet. No records or passwords are cached by a service worker. Use Settings > Download encrypted backup and choose a separate passphrase of 16 or more characters. Keep it separately in a password manager. Without the passphrase the encrypted file cannot be restored. Keep an additional copy off the device. Install the dependencies with `py -3 -m pip install -r requirements.txt` for encrypted recovery. The review database created by recover_records.py is unencrypted. Protect it separately.

The optional account controls require security.sql followed by trusted.sql applied to the **practice database only** after permission, a sensitive production PRACTICE_MFA_KEY generated with Fernet.generate_key(), and SECURITY_V2=1 in both the build and runtime. Never publish the key or regenerate it while factors are enrolled. Never revert to an older authentication build once an account enrolls. Recheck the database role's privileges after migrations.

When enabled, Settings lets each user review and end their own device sessions, change password and pair an authenticator. Keep the single-use recovery code separate. Using it instead of an authenticator code with the correct password disables two-step login and signs out other sessions. Re-enroll afterward. Password recovery for an enrolled owner needs the Neon code plus an authenticator or recovery code. The default inactivity limit is 30 minutes since the last server action. Six failures within a minute pause attempts for that account. The overall session limit is eight hours.

Owners see Activity logs, filter by exact account and date, and export displayed rows. Earlier activity is not reconstructed. The app role cannot update or delete log entries. A database administrator retains control. Backup downloads include business records only. Retry the same form when the result is uncertain, or check History before creating another bill. New forms have new IDs.

Run `python scan_secrets.py` from the repository root with the shop/ script path or from shop/ to scan tracked files. The deployment build also scans recognized credential formats. This is a pattern check, not a complete audit. Run the isolated PostgreSQL suite with `python -m pip install pgserver` and `python -m unittest test_safeguards` from shop/ on Linux.


## Quick unlock on a personal browser

Enable two-step login first. Under Settings choose Trust this browser. Enter your password, a fresh authenticator code, a unique six-digit PIN twice and a 5, 15 or 30 minute idle period. Trust lasts at most 30 days from setup. Each unlock rotates the browser cookie and starts a session lasting at most eight hours. Lock clears unsaved work. Sign out removes trust. Five wrong PINs, password changes, two-step recovery or disabling two-step login remove access. Use Signed-in devices on another browser to revoke a lost phone. A new browser needs full sign-in. Clearing cookies removes local access. Keep your device screen lock enabled. PIN unlock needs internet.

## Connection loss and local recovery

A private browser records a random request reference scoped to the signed-in account before sending a business change. On a lost response, return in the same browser and account and press Check save. Server transactions share the shop advisory lock. A confirmed submission returns its receipt if applicable. An absent submission is marked cancelled so a late request with the same reference cannot post. Check History before retrying elsewhere. Clearing storage loses pending references. Billing requires connectivity.

Each owner can choose Settings > Set up automatic backups once per browser profile on each personal device. Choose a separate strong passphrase and save it privately. IndexedDB holds up to seven daily encrypted business snapshots and a non-exportable encryption-only key. Updates run after loading current records, including after saving. No scheduled work runs while the site is closed. Sign-out or remote revocation does not erase stored ciphertext. Anyone using the browser can download encrypted files if the app loads but the database is unreachable. Only the passphrase unlocks them. If hosting also fails, use a previously exported file.

Periodically use Settings > Saved copies to download an .atbk file outside browser storage. Browser cleanup, device loss or storage pressure can erase local copies. For a recovery drill copy the file to a protected computer and run "python recover_records.py backup.atbk review.sqlite" inside shop with requirements installed. Verify totals and stock. The review copy is unencrypted and excludes passwords, sessions, authentication factors and audit logs. This does not restore the hosted database.
