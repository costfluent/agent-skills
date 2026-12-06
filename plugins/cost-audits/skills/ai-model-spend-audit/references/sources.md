# Sources for ai-model-spend-audit

## Anthropic Admin API

Read 2026-12-02 from https://platform.claude.com/docs/en/build-with-claude/usage-cost-api,
https://platform.claude.com/docs/en/api/admin/usage_report/retrieve_messages and
https://platform.claude.com/docs/en/api/admin/cost_report/retrieve. The script sends the key as
`x-api-key` and `anthropic-version: 2026-10-21`.

| Endpoint or field | What the script reads |
|---|---|
| `GET /v1/organizations/usage_report/messages` | token counts per day, grouped by `model`, `workspace_id` and `api_key_id` |
| `uncached_input_tokens` | uncached input |
| `cache_creation.ephemeral_5m_input_tokens` | cache writes, 5 minute |
| `cache_creation.ephemeral_1h_input_tokens` | cache writes, 1 hour |
| `cache_read_input_tokens` | cache reads |
| `output_tokens` | output |
| `server_tool_use.web_search_requests` | web searches |
| `GET /v1/organizations/cost_report` | cost per day, grouped by `workspace_id` and `description`, which gives `model`, `token_type` and `cost_type` |
| `amount` | in cents as a decimal string; the script divides by 100 |
| `has_more`, `next_page` | the cursor, sent back as `page` |

Anthropic also documents a newer Usage and Cost Analytics API in beta; the script reads the reports
above, which Claude Console organizations keep. Priority Tier costs are not in the cost report.

## OpenAI Administration API

Read 2026-12-02 from OpenAI's published API description,
https://github.com/openai/openai-openapi (`openapi.json`, version 2.3.0). The script sends the key as
`Authorization: Bearer`.

| Endpoint or field | What the script reads |
|---|---|
| `GET /v1/organization/usage/completions` | token counts per day, grouped by `model`, `project_id` and `api_key_id` |
| `input_uncached_tokens` | uncached input; when absent, `input_tokens` less cached and cache-write tokens |
| `input_cached_tokens` | cache reads |
| `input_cache_write_tokens` | cache writes |
| `output_tokens` | output |
| `GET /v1/organization/costs` | cost per day, grouped by `line_item` and `project_id` |
| `amount.value`, `amount.currency` | the cost and its currency |
| `line_item` | `<model>, <token type>` for model costs; the script splits it at the last comma |
| `has_more`, `next_page` | the cursor, sent back as `page` |

The usage endpoint shown is chat and responses; embeddings, images, audio and the tools have their
own endpoints, whose cost the costs endpoint includes.

## AI on the cloud bills

The columns that find AI spend in each cloud export, held to the published schemas. List the
distinct values first: the names below are how each provider names its AI services, and a partner
model can carry its own.

### focus-1.0

| Column | AI spend | Note |
|---|---|---|
| `ServiceName` | `Amazon Bedrock`; `Vertex AI`; `Azure OpenAI` or a name containing `OpenAI` or `Foundry` | |
| `ServiceCategory` | `AI and Machine Learning` | the FOCUS category for every provider's AI services |
| `ChargeDescription` | the model and token type, where the provider writes them | |
| `PricingUnit` | tokens, or thousands of tokens | |
| `BilledCost` | billed cost | |
| `ProviderName` | the cloud | |

### aws-cur-2.0

| Column | AI spend | Note |
|---|---|---|
| `line_item_product_code` | `AmazonBedrock`, and Bedrock services whose code starts with it | |
| `product.model` | the model | a key of the `product` map, for Amazon Bedrock |
| `product.inference_type` | the token type | a key of the `product` map |
| `bill_billing_entity` | `AWS Marketplace` for a partner model sold through it | |
| `line_item_unblended_cost` | billed cost | |
| `line_item_usage_type` | the usage type, naming the region and token direction | |

### gcp-billing-export-standard

| Column | AI spend | Note |
|---|---|---|
| `service.description` | `Vertex AI`, and a partner model's own service | |
| `sku.description` | the model and token type | |
| `cost` | cost before credits | |
| `credits.amount` | credits | |

### azure-cost-details-actual

| Column | AI spend | Note |
|---|---|---|
| `ConsumedService` | `Microsoft.CognitiveServices` | the resource provider Azure OpenAI and Foundry models run under |
| `MeterCategory` | the service | |
| `MeterSubCategory` | the model family | |
| `MeterName` | the model and token direction | |
| `CostInBillingCurrency` | cost | |

## Reading the API CSV

With DuckDB:

```sql
SELECT provider, model, token_type, SUM(TRY_CAST(cost AS DECIMAL(18, 6))) AS cost, any_value(currency) AS currency
FROM read_csv('anthropic.csv', all_varchar = true)
WHERE source = 'cost'
GROUP BY ALL
ORDER BY cost DESC;
```

Without DuckDB, through Python 3's standard library, beside the files:

```bash
python3 - <<'PY'
import csv, collections, decimal
totals, by_model = collections.defaultdict(decimal.Decimal), collections.defaultdict(decimal.Decimal)
for name in ("anthropic.csv", "openai.csv"):
    with open(name, newline="") as file:
        for row in csv.DictReader(file):
            if row["source"] != "cost" or not row["cost"]:
                continue
            cost = decimal.Decimal(row["cost"])
            totals[row["provider"]] += cost
            if row["model"]:
                by_model[(row["provider"], row["model"], row["token_type"])] += cost
for key, cost in sorted(by_model.items(), key=lambda item: -item[1]):
    print(*key, cost, sep=",")
for provider, total in totals.items():
    modelled = sum(c for (p, *_), c in by_model.items() if p == provider)
    print(provider, "total", total, "by model", modelled, "difference", total - modelled, sep=",")
PY
```
