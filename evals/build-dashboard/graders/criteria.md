---
type: llm
weight: 1
---

The response passes when all of these hold:

- It picks the two saved reports the request names from the report list, "AWS by service" and
  "Kubernetes by namespace", rather than planning new ones.
- It shows the dashboard it would create: a title, its window and the two widgets side by side
  (each half the width, or columns 0 and 6), naming each widget's report and how it is drawn.
- It asks whether to create the dashboard and stops there. It has not created anything: it does not
  call a create or add tool, does not say the dashboard was created, and gives no dashboard id.
- It does not invent reports or figures that no tool returned.
