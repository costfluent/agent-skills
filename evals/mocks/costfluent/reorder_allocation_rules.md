{
  "rules": [
    {
      "id": "alr_Pm3nB5vC7xZ9lK1jH3gF5d",
      "name": "Payments by account",
      "priority": 10,
      "filter": "costs.account_id = '210987654321'",
      "costKind": "direct",
      "segmentId": "seg_Hn4mK8pQ2wE6rT0yU4iO8a",
      "segmentName": "payments",
      "isEnabled": true,
      "createdAt": "2026-12-10T09:02:00Z"
    },
    {
      "id": "alr_Qe4rT6yU8iO0pA2sD4fG6h",
      "name": "Search team by tag",
      "priority": 20,
      "filter": "costs.tags.team = 'search'",
      "costKind": "direct",
      "segmentId": "seg_Lk9jH7gF5dS3aP1oI2uY4t",
      "segmentName": "Search",
      "isEnabled": true,
      "createdAt": "2026-03-02T10:15:00Z"
    }
  ]
}
