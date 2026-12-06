{
  "dialect": "bigquery",
  "sql": "-- Replace focus_costs with your warehouse table over this workspace's Costfluent bucket export (focus-1.4).\n-- BigQuery syntax. Window 2026-11-01 to 2026-11-30 by UTC charge day; amounts per billing currency.\nSELECT\n  DATE(`ChargePeriodStart`) AS period,\n  `ServiceName` AS service_name_1,\n  `BillingCurrency` AS billing_currency,\n  SUM(`EffectiveCost`) AS cost\nFROM focus_costs\nWHERE DATE(`ChargePeriodStart`) BETWEEN DATE '2026-11-01' AND DATE '2026-11-30'\n  AND `ServiceProviderName` <> 'Kubernetes'\nGROUP BY DATE(`ChargePeriodStart`), `ServiceName`, `BillingCurrency`\nORDER BY period, cost DESC\n",
  "unsupported": []
}
