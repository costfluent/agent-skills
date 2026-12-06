# Eval fixtures

The files the eval cases copy into a run's directory. Each is an excerpt of public sample data, or
authored for the case, as its row says. A row states what was changed from the source, as CC BY 4.0
asks, and the file's sha256, which `check-agent-skills.py` in the source repository compares.

| File | Source | Licence | Selection and changes | sha256 |
|---|---|---|---|---|
| `focus-sample-step.csv` | FOCUS Sample Data by the FinOps Open Cost and Usage Specification project, `FOCUS-1.0/focus_sample_100000.csv.gz` at commit adbdd17a132984d6e8583c149c236d2199c3f5bc: https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data | CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ | The 1,059 rows whose `SubAccountId` is 18938484842 and whose `BilledCost` is at least 0.01 in absolute value, each line unchanged and in file order, after the file's header, but the one AWS Key Management Service row, whose SKU id a secret scanner reads as a key. Changed: 54 authored rows appended, with `Id` 900001 to 900054, for an Amazon Relational Database Service instance SKU named `AUTHOREDRDSR6GXL` at 0.48 USD an hour, one row per resource and day: `orders-primary` from 2024-09-01 to 2024-09-30, and `orders-replica-a` and `orders-replica-b` from 2024-09-19 to 2024-09-30. | `5bcfab4b6ef908fac2143d27b06f350886bafb45783557ec07d94622b816a8e0` |
| `focus-sample-tags.csv` | FOCUS Sample Data by the FinOps Open Cost and Usage Specification project, `FOCUS-1.0/focus_sample_100000.csv.gz` at commit adbdd17a132984d6e8583c149c236d2199c3f5bc: https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data | CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ | The 746 rows whose `SubAccountId` is 18938484842, 69918885631, 85742851457 or 84445137922 and whose `ChargeCategory` is not `Usage` or whose `BilledCost` is at least 0.05 in absolute value, but AWS Key Management Service rows, each line unchanged and in file order, after the file's header. Changed: 4 authored rows appended, copies of sample row `Id` 135453 with `Id` 910001 to 910004, `ResourceId` i-authored0001 to i-authored0004, `BilledCost` and `ListCost` of 5.00, 5.00, 5.00 and 2.50, and `Tags` spelling environment as Prod, PROD and " prod", application as Checkout and "checkout ", and one application tag empty. | `6a9fedb5f623453683ce1591d67e505a56487917672805d057b1104fccffda84` |
| `ea-cost-focus-1.0-excerpt.csv` | Microsoft FinOps toolkit open data, `src/open-data/dataset-examples/EA-Cost-FOCUS_1.0.csv` (sha256 9b192e205da384caecb627e8a4281a0229195d96a8be24bce66057b25c6a8603) on branch `dev` at commit 7c2c5ea3ac6d473557ff3c592bdd4b6b3475ad2a, read 2026-10-09: https://github.com/microsoft/finops-toolkit/tree/dev/src/open-data/dataset-examples | MIT, notice below | 230 rows, every column kept and every byte unchanged: for each of 2024-06-10, 11 and 12, every row with a `CommitmentDiscountId` (the reservation purchase and the usage it covers) and the first 40 on-demand `Usage` rows with a non-zero `BilledCost`, in file order. | `047e6f1bc3596e8746f61de0d00eb7bc76cb4d7435b9f627a517fefa71793767` |
| `focus-sample-bedrock.csv` | FOCUS Sample Data by the FinOps Open Cost and Usage Specification project, `FOCUS-1.0/focus_sample_100000.csv.gz` at commit adbdd17a132984d6e8583c149c236d2199c3f5bc: https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data | CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ | The 12 `Usage` rows whose `SubAccountId` is 69918885631 and whose `BilledCost` is at least 0.5 in absolute value, each line unchanged and in file order, after the file's header. Changed: 2 authored Amazon Bedrock rows appended, copies of sample row `Id` 1741363 with `Id` 920001 and 920002, for Claude Sonnet 4.5 input and output tokens on 2024-09-01 in us-east-1: 6,000 and 1,800 thousand tokens at 0.003 and 0.015 USD, costing 18.00 and 27.00. | `4e5207f14cc060824f8c55af020babaa4fe2c14a9219a9b4934b3bb94889bdb4` |
| `ai-usage.csv` | Authored for the eval case, in the columns `fetch_ai_usage.py` writes: https://github.com/costfluent/agent-skills | Apache-2.0, the repository's | Authored values: Anthropic usage and cost on 2024-09-01 for two models in two workspaces with one web search item, and OpenAI usage and cost for one model in one project with one web search tool calls item. | `9d4221da2ad9fabf2696ef1c88966d00b1c77e50a78c9bd65e84ee33e3fdece2` |
| `cursor-members.csv` | Authored for the eval case: https://github.com/costfluent/agent-skills | Apache-2.0, the repository's | Authored values. A per-member seat export for 16 Cursor seats with invented names and example.test addresses, and last active days around November 2026. | `6dcc467d827a6a58499aa165ee96dbdd1ca69056bf1be29185343e022839f830` |
| `teams.csv` | Authored for the eval case: https://github.com/costfluent/agent-skills | Apache-2.0, the repository's | Authored values. A member-to-team map of the same invented members into five teams, one of one member and one of two, leaving one member unmapped. | `0bb72aac19eada699f9700af2ccc0f53bc60363bb7f3070dba8842749cbf2664` |

## Microsoft FinOps toolkit

`ea-cost-focus-1.0-excerpt.csv` is taken from the Microsoft FinOps toolkit, under this notice:

```
MIT License

Copyright (c) Microsoft Corporation.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
