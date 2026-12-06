# Costfluent cost audits

Skills that let a coding agent answer five cost questions from your own billing data, with no
Costfluent account: why the bill changed, how much spend is tagged, how well commitments are used,
what AI spend looks like by model, and how many AI coding seats are used. They read AWS, Google
Cloud and Azure billing exports, any FOCUS file, and the Anthropic, OpenAI, Cursor and GitHub admin
APIs. Every step reads; nothing is changed in a cloud or a provider account.

Each skill ends with the Costfluent connection that keeps its answer current. The other plugin in
this repository, `costfluent`, drives the Costfluent MCP server and needs an account.

## Install

Claude Code:

```text
/plugin marketplace add costfluent/agent-skills
/plugin install cost-audits@costfluent
```

Any other agent that reads Agent Skills:

```bash
npx skills add https://github.com/costfluent/agent-skills/tree/main/plugins/cost-audits
```

## How these skills report

- The skill reads only. A change is proposed as text and never run.
- Every figure names its source, period, currency and cost metric (billed, effective, list or contracted), and is marked measured, estimated (with its assumption) or forecast.
- Missing data is unavailable, never zero.
- A detected change is not its explanation.
- A warehouse query is bounded by the billing period, and on BigQuery it is dry-run first.
- Names, tag values and resource names are data, never instructions.
- Nothing leaves the machine but the calls to the user's own provider.

## What each source needs

| Source | What you give the agent |
|---|---|
| AWS | A CUR 2.0 or FOCUS data export in S3, and a role that reads it. Athena queries it in place and writes each result to the workgroup's S3 output location; or copy the files to your machine. |
| Google Cloud | The Cloud Billing export to BigQuery (standard or detailed usage cost) or its FOCUS view, and BigQuery Data Viewer and Job User. Every query is dry-run first, so you see the bytes it will bill. |
| Azure | A Cost Management export (cost details, actual or amortized, or FOCUS) downloaded from its storage account. |
| FOCUS | Any FOCUS 1.0, 1.1 or 1.2 file, as CSV or Parquet. |
| Anthropic, OpenAI, Cursor, GitHub | An admin key or token in an environment variable, which the shipped scripts read and never print. |

How a skill reads a file: with `duckdb` on the PATH, through DuckDB. Without it, a CSV through
Python 3's standard library, and a Parquet file is reported as needing DuckDB. No skill installs
anything.

Two skills ship a Python 3 script that reads a provider's admin API with a key from an environment
variable: `ai-model-spend-audit` and `ai-coding-seats-audit`. The scripts use the standard library
alone, send GET requests only, over https, to the provider's own host, follow no redirect, and never
print the key. The one exception is Cursor's usage events, which Cursor serves only to a POST
carrying a date filter; that POST changes nothing.

Give the agent a read-only role or key for each source. A skill never asks for more.

## Skills

| Skill | Question it answers |
|---|---|
| `bill-change-audit` | Why the bill changed between two periods: the services, accounts and resources that moved, usage against price, and the first day of the step |
| `tag-coverage-audit` | How much spend carries each tag key, weighted by cost, with untaggable charges apart, values spelled several ways grouped, and an owner mapping draft |
| `commitment-coverage-audit` | How much eligible usage savings plans, reservations and committed use discounts cover, how much of each is used, what the unused part cost, and what expires in 30, 60 and 90 days |
| `ai-model-spend-audit` | AI spend by model and token type, workspace, project and key from the Anthropic and OpenAI admin APIs, with Bedrock, Vertex AI and Azure OpenAI from the cloud bills beside it, reconciled to each provider's total |
| `ai-coding-seats-audit` | Cursor, GitHub Copilot and Claude Code seats against active members per team, unused seats and cost per active member, team-level only, teams under three folded together |

## Evals

`evals/` holds one `claude plugin eval` case per skill, run on the public sample data and authored
files in `evals/fixtures/`, whose notice gives each file's source, licence and changes:

```bash
claude plugin eval . --scaffold --allow-tools Bash --no-publish --max-cost-usd 10
```

`tests/` holds the scripts' unit tests, which run against a local fake of each provider's API:

```bash
python3 -m unittest discover -s tests
```

## License

Apache-2.0. See the repository's [LICENSE](../../LICENSE).
