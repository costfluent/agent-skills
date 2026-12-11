{
  "workspace": {
    "id": "wsp_XG-lR2vXB7Ma_bvUomUv2w",
    "name": "Production",
    "currency": "USD",
    "timeZone": "Europe/Berlin",
    "providerCount": 3,
    "createdAt": "2026-02-03T09:14:22Z"
  },
  "token": {
    "type": "workspace",
    "agent_writes_allowed": false,
    "tools": [
      "get_workspace_context",
      "search_saved_objects",
      "list_workspaces",
      "query_costs",
      "list_cost_reports",
      "get_cost_report_data",
      "list_budgets",
      "list_anomalies",
      "list_savings_items",
      "search_docs",
      "get_doc_page",
      "list_skills",
      "get_skill"
    ]
  },
  "measures": [
    "cost",
    "usage",
    "count"
  ],
  "amounts": [
    "effective",
    "billed",
    "list",
    "contracted"
  ],
  "group_by_slots": [
    "Provider",
    "ProviderName",
    "SubAccount",
    "ServiceName",
    "Region",
    "ResourceName",
    "ChargeCategory",
    "Tag",
    "VirtualTag",
    "Segment",
    "Cluster",
    "Namespace",
    "BillingAccount",
    "ServiceCategory"
  ],
  "connections": {
    "items": [
      {
        "id": "prv_3pQ8mZk1Tq2u9wLxV0aBcD",
        "name": "AWS production",
        "key": "aws",
        "status": "active",
        "last_sync_at": "2026-11-30T05:12:09Z",
        "last_sync_status": "succeeded"
      },
      {
        "id": "prv_Hk2lW9sXp4mQe7RtY1uIoP",
        "name": "Google Cloud billing",
        "key": "gcp",
        "status": "active",
        "last_sync_at": "2026-11-30T04:58:41Z",
        "last_sync_status": "succeeded"
      },
      {
        "id": "prv_Zx8cV3bN6mL1kJ4hG7fDsA",
        "name": "OpenAI",
        "key": "openai",
        "status": "active",
        "last_sync_at": "2026-11-30T03:02:17Z",
        "last_sync_status": "succeeded"
      }
    ]
  },
  "cost_reports": {
    "items": [
      {
        "id": "crp_sxVx3sov_ecffc_x5Do7_w",
        "name": "AWS by service"
      },
      {
        "id": "crp_lM9oaFQf6zEyesElA3l2Bg",
        "name": "Kubernetes by namespace"
      },
      {
        "id": "crp_n9XSTv-KDksqE4TBPRSO1Q",
        "name": "Cloud spend by provider"
      }
    ]
  },
  "dashboards": {
    "items": [
      {
        "id": "dsh_Qw3eR5tY7uI9oP1aS2dF4g",
        "name": "Monthly close"
      }
    ]
  },
  "segments": {
    "items": [
      {
        "id": "seg_Lk9jH7gF5dS3aP1oI2uY4t",
        "name": "Search / search / web / CC-410"
      }
    ]
  },
  "budgets": {
    "items": [
      {
        "id": "bud_NV-CyzxcdxxLw11DAfdoiQ",
        "name": "Cloud platform monthly",
        "status": "active"
      }
    ]
  },
  "cost_alerts": {
    "items": [
      {
        "id": "cal_Mn4bV6cX8zL0kJ2hG4fD6s",
        "name": "EC2 daily spend",
        "status": "triggered"
      }
    ]
  },
  "business_metrics": {
    "items": [
      {
        "id": "bmt_Pq2wE4rT6yU8iO0pA1sD3f",
        "name": "Active customers",
        "unit": "customer"
      }
    ]
  },
  "tag_policy": {
    "rules": [
      {
        "accountIds": [],
        "requiredKeys": [
          "team",
          "environment"
        ]
      }
    ]
  },
  "call_next": [
    {
      "tool": "query_costs",
      "why": "the workspace's cost by any of group_by_slots over a named range"
    }
  ]
}
