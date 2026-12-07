# value-acceptance-check

Catch a casefile that cannot use a Fannie Mae value acceptance offer before the loan is closed without an appraisal.

[![Checks](https://github.com/bde-labs/value-acceptance-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/value-acceptance-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

**An engineering checker on made-up data, not underwriting or loan advice.**

This is an engineering checker on **made-up** mortgage casefile rows. It tests the stated exclusions and exercise steps for Fannie Mae value acceptance (an offer to skip the appraisal) and does not predict whether Fannie Mae will make an offer. It is not underwriting, legal or loan advice. The rules are restated from Selling Guide B4-1.4-10 (06/03/2026) and B4-1.4-11 (12/10/2025); no Guide text is copied. Fannie Mae only; Freddie Mac rules are not included. Python 3 standard library only, no network, no files written.

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/value-acceptance-check value-acceptance-check CASEFILES_CSV

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/value-acceptance-check
value-acceptance-check CASEFILES_CSV

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/value-acceptance-check.git && cd value-acceptance-check
python3 -B -m value_acceptance_check samples/clean.csv
bash check
```

Output of `python3 -B -m value_acceptance_check samples/ineligible.csv` (exit code 1):

```text
samples/ineligible.csv CF-200 units-2-4 error: 3 units; value acceptance needs a 1-unit property
samples/ineligible.csv CF-200 coop error: co-op property
samples/ineligible.csv CF-201 homestyle error: HomeStyle loan
samples/ineligible.csv CF-201 leasehold error: leasehold estate
samples/ineligible.csv CF-201 gift-of-equity error: gift of equity
samples/ineligible.csv CF-202 du-ineligible error: DU recommendation is Ineligible
samples/ineligible.csv CF-202 manual-underwriting error: manually underwritten
rows: 3, findings: 7
```

## Use

    python3 -B -m value_acceptance_check [--month-rule calendar|days120] CASEFILES_CSV
    bash check

The CSV header must be exactly `casefile_id,offer_type,offer_date,note_date,units,property_type,occupancy,loan_feature,purchase_price,estimated_value,du_recommendation,underwriting,gift_of_equity,appraisal_obtained,subject_rental_income_used,sfc_delivered,property_data_date` (see `samples/`). Closed values: `offer_type` VA or VA+PD; `units` 1 to 4; `property_type` sfr, condo, pud, coop or manufactured; `occupancy` principal, second_home or investment; `loan_feature` a semicolon list (or empty) of proposed_construction, construction_to_perm, homestyle, leasehold, tx_50a6, resale_restricted and affordable_ltv; `du_recommendation` approve_eligible, refer_eligible or ineligible; `underwriting` du or manual; the three flags yes or no. Money is a decimal with at most 2 decimals (`purchase_price` may be empty for a refinance); dates are `YYYY-MM-DD`; `sfc_delivered` and `property_data_date` may be empty. A bad value, a repeated `casefile_id` or a `note_date` before `offer_date` exits 2.

Output is one line per finding, `<file> <casefile_id> <reason-code> error: <text>`, then `rows: N, findings: F`. Exit 0 with no finding, 1 with at least one, 2 for bad input or usage.

## Checks

- Ineligible features: units-2-4, coop, manufactured, proposed-construction, construction-to-perm, homestyle, leasehold, tx-50a6, resale-restricted, affordable-ltv, gift-of-equity, du-ineligible (the DU recommendation is Ineligible) and manual-underwriting. Every one that applies is reported.
- value-limit: the larger of `purchase_price` and `estimated_value` is 1,000,000.00 or more; 999,999.99 passes and exactly 1,000,000.00 fails.
- Exercise blockers: appraisal-obtained blocks both products. rental-income-used blocks VA for any occupancy and blocks VA+PD only for an investment property.
- offer-age: the note date may be at most four months after the offer date. `calendar` (the default) adds four calendar months and clamps to the month end (2026-10-31 gives 2027-02-28); `days120` adds 120 days. The finding names the rule used.
- Delivery and property data: sfc-code needs 801 for VA and 774 for VA+PD. A VA+PD row needs `property_data_date` on or before the note date (property-data-missing, property-data-after-note) and not more than 12 calendar months before it (property-data-stale). A `property_data_date` on a VA row is not checked.

## Open facts and the choices made here

The Guide does not say how four months are counted, so both rules are offered and the default is `calendar`. The same 12-month count is used for property data. Which purchase and cash-out cases DU treats as eligible is not in the Guide and is not checked. DU may offer value acceptance on new construction with an "as is" prior appraisal; that is not a finding here, and `proposed_construction` is listed only because the Guide lists proposed construction as ineligible. A missing `purchase_price` counts as 0. The Guide was read once on Nov 27, 2026 and can change. Out of scope: Freddie Mac ACE, Collateral Underwriter scores, LTV caps and pricing, appraisal quality, hybrid appraisals and any call to Fannie Mae systems.

## Contributing

Bug reports, false positives and new sample files are welcome. Open an issue at
https://github.com/bde-labs/value-acceptance-check/issues or start a thread at
https://github.com/bde-labs/value-acceptance-check/discussions. Run `bash check` before you send a pull request.
