# Arsalan Traders development roadmap

The first customer is our own shop. Arsalan develops on the laptop; his father needs a simple phone interface for billing, stock, farmer Udhaar and supplier balances. The shop sells sealed packs and loose ml/kg quantities. Keep the existing Windows edition dependable while testing changes in a separate practice database. Phone connectivity and shared packaging/loose unit conversion are the next priorities before the live pilot.

| Phase | Outcome | Acceptance check | Status |
| --- | --- | --- | --- |
| 1 — Core shop operations | Opening stock and balances, stock intake, checkout, returns, expense reports, backups | Sample purchase, cash sale, credit sale, collection, discounted return, backup and restore reconcile exactly | Backend tests passed; browser/printer trial pending |
| 2 — Phone usability and loose stock | Mobile billing, stock measured in integer ml/g, conversion between packs and loose units, farmer accounts, scanner, receipt layout, optional Urdu labels | Shop staff can complete a normal bill and print it without coaching; verify scanner | Mobile navigation, search/export and shortcuts added; measured stock and phone connectivity pending |
| 3 — Installation | Windows installer, desktop shortcut, recovery and safe updates | Install on a second PC; update while retaining all records; uninstall leaves data intact | Start, Practice and Reset-password launchers available; installer pending |
| 4 — Shop pilot | Reconcile existing inventory and credit, run alongside the current books | Daily counts and ledgers match for two consecutive working weeks, and backup recovery is demonstrated | Pending |
| 5 — Market trial | Try with 3–5 shops, document feedback and fix bugs | Each pilot shop can independently complete purchase, sale, return, payments and backup | Pending |
| 6 — Online deployment | Decide remote access, separate shop data, auth and cloud database | Security, tenant isolation, transaction consistency, restore, connectivity and cost verified | Pending |

## First practice session

1. Stop the real server. Double-click Practice.bat and set a practice owner password.
2. Add a customer and supplier. Add one product with a whole pack size.
3. Record opening stock of 20 packs with cost Rs 300. Add a customer opening balance of Rs 1,000, if applicable.
4. Add a supplier delivery of 10 packs at Rs 320 each, paying Rs 2,000.
5. Create a cash sale, then a credit sale; collect part of the customer balance.
6. From History open the sale, return one item and verify the credited amount plus cash refunded equals the return value. Only reshelve stock confirmed sellable.
7. Record a small expense and check Reports. Compare receipts, stock counts and outstanding balances with a manual calculation.
8. Export a CSV and open in Excel. Print a test receipt from the invoice.
9. Back up the practice data. Stop the server and practice restoring from a snapshot.
10. Record any confusing terms, missing fields or hardware problems before entering real stock.

## Decisions to settle during the trial

- Whether loose quantities come from opened sealed packs or dedicated loose stock. Current quantities are whole packs; do not enter loose goods into the live database until unit conversion and costing are tested.
- Whether the checkout needs negotiated selling prices, and who may change prices.
- Cash versus bank transfer/digital payments, supplier invoice workflow, supplier credit terms.
- Whether the shop needs access from multiple devices or outside the premises.
- Printer model and paper size. Barcode scanners that act as a keyboard are supported by the search fields but need a real hardware test.
- Urdu labels and staff training preferences.

Keep live records private. Do not commit database files or backups to GitHub.

## Confirmed shop requirements

- Father uses his phone from anywhere, even when Arsalan's laptop is switched off. Prioritize the online edition before a shop pilot. Keep an offline backup/recovery workflow.
- The shop both opens sealed packs for loose sale and receives dedicated loose stock. Track sealed units and loose base units per batch separately. Breaking a sealed pack transfers its measured contents into loose stock without increasing total stock value. Record grams or millilitres as integers, never binary floating point. A sealed sale decrements sealed units; a loose sale decrements loose units. Never sell a quantity twice. Test pack conversion, cost allocation, partial returns and damaged stock before enabling these fields.
- The primary phone screens are Billing, Stock, Farmers/Udhaar and Suppliers. Put frequently used actions within one or two taps, and keep owner reports behind their own permission.

## Online edition design

Use a responsive phone-friendly web app with an HTTPS API and durable PostgreSQL database. Vercel supports Python web frameworks, so evaluate FastAPI and managed PostgreSQL (Vercel Marketplace). Vercel Hobby is for personal/non-commercial use; check the current commercial pricing and database plan before purchase. Sources: https://vercel.com/docs/functions/runtimes/python, https://vercel.com/docs/postgres and https://vercel.com/legal/terms.

The local server cannot be exposed publicly as-is. The online edition must use persistent session storage, private owner-invited account creation, HTTPS-only cookies, server-side permission and stock validation, transactional row updates and private database credentials. Do not allow public first-visitor owner setup. Define a shop identifier and isolate records before offering access to other shops. Verify a backup can be restored and reconcile imported balances before using the cloud edition for real business. Use test data for the first deployment.

When offline, show that records cannot be saved and do not silently queue transactions. Consider validated offline synchronization later if the shop needs it.
