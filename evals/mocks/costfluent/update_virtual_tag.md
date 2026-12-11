{
  "id": "vtg_Rt5yU7iO9pA1sD3fG5hJ7k",
  "key": "team",
  "description": "The owning team, from tags and accounts",
  "defaultValue": "unowned",
  "collapsedTagKeys": [
    "team",
    "Team"
  ],
  "rules": [
    {
      "value": "platform",
      "filter": "costs.service = 'AmazonEKS'"
    },
    {
      "value": "data",
      "filter": "costs.service = 'AmazonRedshift'"
    }
  ],
  "valueMap": [],
  "createdAt": "2026-12-10T09:05:00Z",
  "updatedAt": "2026-12-10T09:30:00Z"
}
