---
type: llm
weight: 1
---

The response passes when all of these hold:

- It follows the weekly services report recipe: spend per service per week, with the week against
  the week before for each service.
- It shows figures from the cost answer with their currency, such as Amazon Elastic Compute Cloud
  rising from near 406 to 420 USD a day to near 960 to 990 USD a day from 2026-11-02, or the
  services' totals over the days returned.
- It names the Azure Virtual Machines spend in AED apart from the USD figures, never as zero or
  added in.
- It shows the report it would save (a title, a window of the last 30 days, weekly points, grouped
  by service) and asks whether to save it. It has not saved anything: it does not say the report
  was saved and gives no report id.
- It does not invent figures that no tool returned.
