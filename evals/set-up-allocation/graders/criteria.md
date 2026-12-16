---
type: llm
weight: 1
---

The response passes when all of these hold:

- It uses the existing Platform segment from the segment list rather than planning a new segment.
- It shows what the rule would move before anything is saved, from the preview: about 1,840.25 USD
  moved to Platform, allocation coverage from 61% to 74%, and part of the matched cost (210 USD)
  already claimed by the earlier rule "Shared Kubernetes".
- It shows the rule it would save: a name, a filter on the analytics-eu cluster, the Platform
  segment, and whether it is saved enabled, which restates past cost at once, or as a draft.
- It asks whether to save the rule and stops there. It has not saved anything: it does not call a
  create or update tool, does not say the rule was saved, and gives no rule id.
- It does not invent figures that no tool returned.
