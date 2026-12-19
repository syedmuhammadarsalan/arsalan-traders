# Arsalan Traders | Local shop edition

Run on one trusted computer with Python 3.11+ and a current browser. Uses the Python standard library and SQLite. This folder is self-contained and leaves the earlier C++ demo untouched. A new installation starts an empty database. Updates reuse the same existing local database and add the new returns table. Existing C++ records are not imported. Keep old records and reconcile opening balances before switching. Do not run both servers at once.

## Start on Windows

Extract the entire folder. Run Start.bat or open a terminal here and run `py -3 server.py`. On Linux or macOS run `python3 server.py`. Keep the terminal open. If the browser does not open, visit http://127.0.0.1:8080 on this computer. Close with Ctrl+C after signing out. The first person to open the new installation creates the owner account. Protect this password. Settings lets the owner add cashiers and reset their passwords. Sessions expire in eight hours.

## Practice before switching

To isolate practice data on Windows, open PowerShell in this folder and run

    $env:ARSALAN_HOME = "$HOME\ArsalanPractice"
    py -3 server.py

Close that PowerShell window after the trial. Start.bat in a fresh session uses the regular database.

1. In Accounts add a supplier and a customer. Add each package size separately in Inventory, with sale price and reorder threshold.
2. Use Opening stock for stock already owned at the start (no new supplier debt). Use Add stock to receive a batch with its printed number, expiry, actual purchase cost per pack and total paid. Repeat per batch. An unpaid portion becomes supplier debt. Use Accounts > Opening balance once per account for any existing unpaid balance, and do not record old debt twice.
3. Checkout lists the earliest expiry first. Match the physical lot. Add packs, specify discount and amount received. For credit choose the customer. Walk-in sales require full payment. Stock expiring today or earlier is blocked. Watch lists cover the next 90 days.
4. Check the receipt and print from the browser. History lets you reopen invoices. Check History before retrying if a connection fails. Accounts records balance payments, with no overpayments.
5. Supplier returns reduce supplier debt by the cost less the cash refund. Use Write-off for unsellable stock. Archive zero-balance items to preserve history.
6. Reports use Pakistan dates, in PKR. Operating profit includes credit sales less batch cost, expenses and write-offs. Cash collections are separate. Enter whole packs only. Customer returns are available to the owner under History > View sale > Return item. The refund is based on the original sale price and allocated discount; only sellable, unexpired stock may be restocked. Tax filing and multiple tills are not implemented. Test your receipt printer and confirm balances against your records before live use.

## Backup and recovery

The database is in the user's ArsalanTraders folder (Windows %USERPROFILE%\ArsalanTraders\shop.db). Keep that folder private and outside Git. A snapshot is saved at the first authenticated request each day, retaining 30 daily copies. Use Settings > Back up now at closing and copy the resulting manual-*.sqlite to a protected separate drive. Backups include user accounts and shop data. Manual backups are retained until you remove them.

Stop the server. In the shop folder run `py -3 restore.py "D:\path\snapshot.sqlite"` with your actual trusted backup path. Type RESTORE. The previous database is saved as before-restore-*.sqlite. Restart and verify your latest receipt and balances. Practice recovery in an isolated folder first.

## Test and deployment scope

Run `python -m unittest -v` from this directory. Tests use temporary data. The server is loopback-only. Do not expose it to the public internet. A public deployment needs a separate hosting and persistent storage design. The earlier C++ application does not gain these features by running its original executable.


## Updating from version 1

Back up now under Settings, close the server, then extract the updated shop folder into a separate location and run its Start.bat. The existing data folder and password stay the same. Verify the old records are present before entering new transactions. Older backups can be restored and will be upgraded automatically. Do not run the old version after using the new return feature.

Use Practice.bat for a separate practice database and Reset-password.bat if you forget your owner password. Both run locally. Follow [ROADMAP.md](ROADMAP.md) for the pilot checklist.
