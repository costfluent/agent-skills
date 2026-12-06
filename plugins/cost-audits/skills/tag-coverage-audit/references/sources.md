# Sources for tag-coverage-audit

The columns the procedure reads, per source, held to each source's published schema, and the rule
for the charges that cannot carry a tag.

## FOCUS

### focus-1.0

The same columns exist in FOCUS 1.1 and 1.2.

| Column | Concept | Note |
|---|---|---|
| `Tags` | tags | a JSON object of key and value; FOCUS includes inherited and provider tags |
| `BilledCost` | billed cost | |
| `EffectiveCost` | effective cost | |
| `BillingCurrency` | currency | |
| `BillingPeriodStart` | billing period | |
| `ChargeCategory` | charge category | only `Usage` is taggable |
| `PublisherName` | seller | differs from `InvoiceIssuerName` on a Marketplace charge |
| `InvoiceIssuerName` | who bills it | |
| `SubAccountId` | account, project or subscription | `SubAccountName` beside it |
| `SubAccountName` | its name | |
| `ServiceName` | service | |
| `ResourceId` | resource | |

Cannot carry a tag: every `ChargeCategory` but `Usage` (`Purchase`, `Tax`, `Credit`,
`Adjustment`), and a Marketplace charge, where `PublisherName` differs from `InvoiceIssuerName`.

## AWS

### aws-cur-2.0

| Column | Concept | Note |
|---|---|---|
| `resource_tags` | tags | a map; user tags are keyed `user_<key>` once activated as cost allocation tags |
| `resource_tags.user_environment` | one tag | the form a query reads a key in |
| `line_item_unblended_cost` | billed cost | |
| `line_item_currency_code` | currency | |
| `bill_billing_period_start_date` | billing period | |
| `line_item_line_item_type` | charge category | |
| `bill_billing_entity` | seller | `AWS Marketplace` for a Marketplace charge |
| `line_item_product_code` | service | |
| `line_item_usage_account_id` | account | |
| `line_item_resource_id` | resource | |

Cannot carry a tag: `line_item_line_item_type` of `Tax`, `Fee`, `Credit`, `Refund`, `RIFee`,
`SavingsPlanRecurringFee`, `SavingsPlanUpfrontFee`, `SavingsPlanNegation`, `EdpDiscount`,
`BundledDiscount`; `bill_billing_entity` of `AWS Marketplace`; and AWS Support, whose
`line_item_product_code` starts with `AWSSupport` or is `OCBPremiumSupport`. A tag that was never
activated as a cost allocation tag is absent from the export however well resources carry it: say
so when a key the user names has no rows at all.

## Google Cloud

### gcp-billing-export-standard

| Column | Concept | Note |
|---|---|---|
| `labels` | labels | repeated `key` and `value` |
| `labels.key` | label key | |
| `labels.value` | label value | |
| `project.labels` | project labels | the fallback many teams allocate by |
| `tags` | resource manager tags | `tags.key`, `tags.value`, and `tags.inherited` |
| `system_labels` | labels Google sets | never the user's tagging |
| `cost` | cost before credits | |
| `credits.amount` | credits | kept apart |
| `currency` | currency | |
| `invoice.month` | billing period | |
| `cost_type` | charge category | only `regular` is taggable |
| `seller_name` | seller | a Marketplace charge names its partner |
| `service.description` | service | |
| `project.id` | project | |

Cannot carry a label: `cost_type` other than `regular`, credits (counted apart from cost), the
Support service, and a Marketplace charge, whose `seller_name` is not Google.

## Azure

### azure-cost-details-actual

The amortized export has the same columns. Microsoft Customer Agreement files start each with a
lower-case letter.

| Column | Concept | Note |
|---|---|---|
| `Tags` | tags | key and value pairs; older exports leave out the outer braces, so add them before parsing as JSON |
| `CostInBillingCurrency` | cost | |
| `BillingCurrencyCode` | currency | |
| `BillingPeriodStartDate` | billing period | |
| `ChargeType` | charge category | only `Usage` is taggable |
| `PublisherType` | seller | `Marketplace` for a Marketplace charge |
| `SubscriptionId` | subscription | `SubscriptionName` beside it |
| `SubscriptionName` | its name | |
| `ResourceGroup` | resource group | |
| `MeterCategory` | service | |
| `ResourceId` | resource | |

Cannot carry a tag: `ChargeType` other than `Usage` (`Purchase`, `Refund`, `UnusedReservation`,
`UnusedSavingsPlan`, `RoundingAdjustment`) and `PublisherType` of `Marketplace`. Azure copies
resource group and subscription tags onto usage only when tag inheritance is on: say which the data
shows.

## Reading a file

Coverage of one key in a FOCUS file with DuckDB:

```sql
WITH taggable AS (
  SELECT BilledCost AS cost, trim(json_extract_string(Tags, '$.environment')) AS value
  FROM read_csv('export.csv', nullstr = 'NULL')
  WHERE ChargeCategory = 'Usage' AND PublisherName = InvoiceIssuerName
)
SELECT SUM(cost) AS taggable,
       SUM(CASE WHEN coalesce(value, '') <> '' THEN cost ELSE 0 END) AS tagged
FROM taggable;
```

Value drift for that key:

```sql
SELECT lower(trim(json_extract_string(Tags, '$.environment'))) AS value,
       list(DISTINCT json_extract_string(Tags, '$.environment')) AS spellings,
       SUM(BilledCost) AS cost
FROM read_csv('export.csv', nullstr = 'NULL')
GROUP BY 1
HAVING count(DISTINCT json_extract_string(Tags, '$.environment')) > 1;
```

Without DuckDB, through Python 3's standard library, beside the file:

```bash
python3 - <<'PY'
import csv, json, decimal
key = "environment"
taggable = tagged = decimal.Decimal(0)
with open("export.csv", newline="") as file:
    for row in csv.DictReader(file):
        if row["ChargeCategory"] != "Usage" or row["PublisherName"] != row["InvoiceIssuerName"]:
            continue
        cost = decimal.Decimal(row["BilledCost"])
        tags = json.loads(row["Tags"]) if row["Tags"] not in ("", "NULL") else {}
        taggable += cost
        if str(tags.get(key, "")).strip():
            tagged += cost
print(taggable, tagged, tagged / taggable if taggable else "unavailable")
PY
```

## Querying in place

On Athena and BigQuery, read the period only, as `bill-change-audit`'s sources describe. A
BigQuery label is read with `(SELECT value FROM UNNEST(labels) WHERE key = 'environment')`; dry-run
the query first with `bq query --dry_run --nouse_legacy_sql` and tell the user the bytes.
