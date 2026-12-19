# Arsalan Traders roadmap

Arsalan and his father need access to the same shop from a laptop and a phone. Sales and returns use whole packs. Add each pack size as a separate product.

| Priority | Work | How we know it works |
| --- | --- | --- |
| 1 | Online access, in development | Sign in over mobile data with the laptop off. A sale remains visible after signing out and reopening on another device. |
| 2 | Phone usability and optional Urdu labels | Father independently creates a bill, checks stock, collects Udhaar and checks a supplier balance. |
| 3 | Recovery and Windows installation | Restore a private backup in isolation, reconcile it and verify Windows updates preserve records. |
| 4 | Shop pilot | Reconcile stock, cash and both ledgers against the books for two working weeks. |
| 5 | Market trial | Review security, isolate every shop's data and verify recovery before inviting any other business. |

## Trial with fictional records

Use Practice.bat for local practice or a dedicated test database for the [online edition](CLOUD.md). These editions do not sync.

1. Add one farmer, a supplier and a product priced at Rs 500. Enter 20 opening packs costing Rs 300 each and Rs 1,000 outstanding farmer debt.
2. Receive 10 packs at Rs 320 and pay Rs 2,000. Expect 30 packs and Rs 1,200 owed to the supplier.
3. Sell two for cash and three on credit to the farmer. Collect Rs 500 from the farmer. Expect 25 packs and Rs 2,000 Udhaar.
4. Return one sellable pack against the credit sale, with zero cash refund and restocking enabled. Pay the supplier Rs 200. Verify 26 packs, Rs 1,500 farmer debt and Rs 1,000 supplier debt.
5. Compare history and CSV on both devices using the same online account. Check that simultaneous bills cannot sell the last pack twice. Test lost connectivity and check History before retrying.
6. Restore into an isolated database and compare the same balances. Record problems before entering any live data.
