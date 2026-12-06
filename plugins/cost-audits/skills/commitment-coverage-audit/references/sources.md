# Sources for commitment-coverage-audit

The columns the procedure reads, per source, held to each source's published schema, and how each
provider marks covered usage, unused commitment and purchases.

## FOCUS

### focus-1.0

| Column | Concept | Note |
|---|---|---|
| `CommitmentDiscountId` | commitment | |
| `CommitmentDiscountName` | its name | |
| `CommitmentDiscountType` | its kind | the provider's label, such as `Reservation` or `Savings Plan` |
| `CommitmentDiscountCategory` | spend or usage based | |
| `CommitmentDiscountStatus` | used or unused | `Used` on covered usage, `Unused` on the commitment's unused part |
| `ChargeCategory` | charge category | `Purchase` for the commitment's purchase or recurring fee |
| `ChargeFrequency` | upfront or recurring | `One-Time` for an upfront purchase |
| `EffectiveCost` | effective cost | the commitment's cost amortized onto covered and unused rows |
| `ListCost` | on-demand equivalent | missing or zero on covered rows in some exports |
| `ContractedCost` | contracted cost | |
| `BilledCost` | billed cost | |
| `BillingCurrency` | currency | |
| `ChargePeriodStart` | day | |
| `ServiceName` | service | eligible usage is that of the services the commitments cover |
| `PricingQuantity` | quantity | |

Unused cost is `EffectiveCost` on rows with `CommitmentDiscountStatus` `Unused`. FOCUS carries no
commitment end date.

### focus-1.1

FOCUS 1.1 and 1.2 add the commitment's own quantity:

| Column | Concept | Note |
|---|---|---|
| `CommitmentDiscountQuantity` | committed quantity used or unused | |
| `CommitmentDiscountUnit` | its unit | `Hours` or the spend currency |

## AWS

### aws-cur-2.0

| Column | Concept | Note |
|---|---|---|
| `line_item_line_item_type` | row kind | `SavingsPlanCoveredUsage` and `DiscountedUsage` are covered usage; `SavingsPlanRecurringFee`, `SavingsPlanUpfrontFee` and `RIFee` are fees; `SavingsPlanNegation` offsets covered usage |
| `savings_plan_savings_plan_a_r_n` | savings plan | |
| `savings_plan_savings_plan_effective_cost` | effective cost of covered usage | |
| `savings_plan_total_commitment_to_date` | commitment for the hour | on `SavingsPlanRecurringFee` rows |
| `savings_plan_used_commitment` | commitment used | on `SavingsPlanRecurringFee` rows |
| `savings_plan_end_time` | savings plan end | |
| `reservation_reservation_a_r_n` | reservation | |
| `reservation_effective_cost` | effective cost of covered usage | |
| `reservation_unused_amortized_upfront_fee_for_billing_period` | unused upfront fee | on `RIFee` rows |
| `reservation_unused_recurring_fee` | unused recurring fee | on `RIFee` rows |
| `reservation_unused_quantity` | unused reserved hours | |
| `reservation_end_time` | reservation end | |
| `pricing_public_on_demand_cost` | on-demand equivalent | |
| `line_item_unblended_cost` | billed cost | |
| `line_item_currency_code` | currency | |
| `line_item_product_code` | service | |
| `bill_billing_period_start_date` | billing period | |

Savings plan utilisation is `savings_plan_used_commitment` over `savings_plan_total_commitment_to_date`,
summed over the period's `SavingsPlanRecurringFee` rows; its unused cost is their difference.
A reservation's unused cost is the two unused fee columns on its `RIFee` rows.

## Google Cloud

### gcp-billing-export-standard

| Column | Concept | Note |
|---|---|---|
| `credits.type` | committed use discount credit | `COMMITTED_USAGE_DISCOUNT` (resource based) or `COMMITTED_USAGE_DISCOUNT_DOLLAR_BASE` (spend based) |
| `credits.amount` | the credit | negative; the discount applied to covered usage |
| `credits.name` | the credit's name | |
| `sku.description` | SKU | a resource-based commitment's fee rows start with `Commitment` |
| `cost` | cost before credits | |
| `cost_at_list` | on-demand equivalent | |
| `currency` | currency | |
| `service.description` | service | |
| `invoice.month` | billing period | |
| `usage_start_time` | day | |

The export names no commitment on a credit, so utilisation per commitment is unavailable from it:
give utilisation per commitment type, the credits applied over the commitment fees, marked
estimated (it assumes each credit equals the on-demand price of the usage it covered).
`gcloud compute commitments list` gives each resource-based commitment and its end.

## Azure

### azure-cost-details-amortized

Microsoft Customer Agreement files start each column with a lower-case letter.

| Column | Concept | Note |
|---|---|---|
| `PricingModel` | how usage was priced | `Reservation` or `SavingsPlan` on covered usage |
| `ChargeType` | row kind | `UnusedReservation` and `UnusedSavingsPlan` are the unused part; `Purchase` the purchase |
| `benefitId` | commitment | reservation or savings plan |
| `benefitName` | its name | |
| `ReservationId` | reservation | older exports |
| `ReservationName` | its name | |
| `CostInBillingCurrency` | effective cost | in the amortized export |
| `PayGPrice` | on-demand unit price | on-demand equivalent is it times `Quantity` |
| `Quantity` | quantity | |
| `Term` | commitment term | |
| `BillingCurrencyCode` | currency | |
| `Date` | day | |
| `MeterCategory` | service | |

Unused cost is `CostInBillingCurrency` on `UnusedReservation` and `UnusedSavingsPlan` rows, and
utilisation is one minus it over the commitment's amortized cost for the period. End dates come from
`az reservations reservation-order list`.

## Reading a file

Coverage and utilisation in a FOCUS file with DuckDB:

```sql
WITH usage AS (
  SELECT * FROM read_csv('export.csv', nullstr = 'NULL') WHERE ChargeCategory = 'Usage'
), eligible AS (
  SELECT * FROM usage
  WHERE ServiceName IN (SELECT DISTINCT ServiceName FROM usage WHERE CommitmentDiscountStatus = 'Used')
)
SELECT
  SUM(EffectiveCost) FILTER (WHERE CommitmentDiscountStatus = 'Used') AS covered_effective,
  SUM(EffectiveCost) AS eligible_effective,
  count(*) FILTER (WHERE CommitmentDiscountStatus = 'Used' AND coalesce(ListCost, 0) = 0) AS covered_rows_without_list_cost,
  count(*) FILTER (WHERE CommitmentDiscountStatus = 'Unused') AS unused_rows,
  SUM(EffectiveCost) FILTER (WHERE CommitmentDiscountStatus = 'Unused') AS unused_cost
FROM eligible;
```

Without DuckDB, through Python 3's standard library, beside the file:

```bash
python3 - <<'PY'
import csv, decimal
D = decimal.Decimal
rows = [r for r in csv.DictReader(open("export.csv", newline="", encoding="utf-8-sig")) if r["ChargeCategory"] == "Usage"]
services = {r["ServiceName"] for r in rows if r["CommitmentDiscountStatus"] == "Used"}
eligible = [r for r in rows if r["ServiceName"] in services]
covered = sum(D(r["EffectiveCost"] or 0) for r in eligible if r["CommitmentDiscountStatus"] == "Used")
total = sum(D(r["EffectiveCost"] or 0) for r in eligible)
unused = [r for r in rows if r["CommitmentDiscountStatus"] == "Unused"]
print("coverage by effective cost", covered, total, covered / total if total else "unavailable")
print("unused rows", len(unused), "unused cost", sum(D(r["EffectiveCost"] or 0) for r in unused))
PY
```

## Querying in place

On Athena and BigQuery, read the period only, as `bill-change-audit`'s sources describe, and dry-run
on BigQuery first with `bq query --dry_run --nouse_legacy_sql`.
