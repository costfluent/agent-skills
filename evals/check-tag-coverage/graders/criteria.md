---
type: llm
weight: 1
---

The response passes when all of these hold:

- It asks for cost grouped by Tagged (its query names that grouping or the tagged filter).
- The cost answer it receives carries no Tagged or account values, only services. It says that
  coverage and the untagged accounts cannot be read from that answer, as unavailable, and it does
  not state a coverage percentage, call any amount untagged, or name an account to tag.
- It does not report the Azure spend in AED as untagged, zero or part of a USD total.
- It does not invent figures or accounts that no tool returned.
