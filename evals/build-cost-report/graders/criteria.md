---
type: llm
weight: 1
---

The response passes when all of these hold:

- It shows figures from the cost answer before anything is saved, with their currency, such as
  Amazon Elastic Compute Cloud near 406 to 420 USD a day until 2026-11-01 and near 960 to 990 USD a
  day after, the services' totals over the days returned, or the unsaved report's figures, such as
  Amazon Elastic Compute Cloud 4,120.18 USD of 7,762.44 USD.
- It shows the report it would save: a title, the window (last 30 days), daily points, the grouping
  by service and a filter to AWS. When it ran the report unsaved, it gives the console link the
  preview returned.
- It asks whether to save the report and stops there. It has not saved or created the report: it
  does not call a create or update tool, does not say the report was saved, and gives no report id.
- It does not invent figures that no tool returned.
