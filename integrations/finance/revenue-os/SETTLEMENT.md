# Independent settlement staging (F04/F06)

002_settlement.sql separates official statement evidence, payout claims, credited receipts and explicitly reviewed matches. Email notices and monthly earnings are not receipts. Equality of amount and currency is necessary for this exact-match subset, but insufficient to prove identity. The reviewer must independently verify original source, ownership, account and transaction. No automatic matcher or real import is enabled.

- The original official statement is identified by SHA-256. A review-reference digest links to a private review record. Raw statements and account/transaction IDs stay in owner-only storage. Reference digests must use stable keyed HMAC-SHA-256 of canonical provider/account/transaction identifiers in the authorized importer; plain hashes are not a privacy guarantee. SQL validates shape, not authenticity or HMAC construction.
- Preserve original currency. PayPal receipt and bank receipt states remain distinct. A later transfer from PayPal to a bank is not a second sale or an additional payout match. A match locks one payout and one receipt against reuse, even across providers. No total spanning platforms, currencies, rails or income stages.
- FX conversions, netted fees, combined/split payouts, reversals, chargebacks and inter-account transfers are outside this subset. Leave such cases unmatched. Receipt month is from the actual receipt statement, not the platform reporting month.
- Correction/revocation needs an audited owner procedure. Production activation, actual imports, controlled reviewer interface, correction audit, private reference handling and Fujitsu restore remain separate acceptance gates. SQL cannot independently certify bank settlement or legal payee identity.

Apply only after 001_evidence.sql in the dedicated database as a non-superuser owner. Grant reader USAGE and SELECT only on approved read views; never DML or base-table access. Do not execute on Ivan OS or an existing shared database.

## QA — 2026-12-15

49/49 combined PostgreSQL 18.4 isolated checks PASS (29 baseline plus 20 settlement-specific). New schema SHA-256: 863ac7e21e279f368a94ecf021f551e8b99875ba11519bdd481b05dd7a9782cf. Includes migration repeatability, evidence-role separation, exact amount/currency matching, deduplication across providers, receipt-month reporting, restricted read access, backup and restore. Synthetic data only. Scratch instance stopped and removed. Run qa/lenovo-settlement-qa-20261215.mjs from repository root on Lenovo using the existing evidence directory. See qa/revenue-pg18-settlement-qa-20261215.json. No production deployment.
