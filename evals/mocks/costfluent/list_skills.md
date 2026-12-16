{
  "skills": [
    {
      "name": "answer-cost-question",
      "description": "Answer a question about cloud, SaaS or AI spend with Costfluent's read-only tools. Reads cost for a period, compares two periods, breaks spend down by service, account, region or tag, reads usage beside cost, cost per unit, the forecast, budgets, and what the docs say, and reports figures with their currency and what they leave out. Use when someone asks how much was spent, on what, where, compared with when, or how a Costfluent figure is counted.",
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "build-cost-report",
      "description": "Build or change a saved Costfluent cost report from a plain request. Runs the unsaved report with preview_cost_report, shows its figures, the exact report it would save and a console link to it, and saves it with create_cost_report or update_cost_report only after the user says yes; schedules a saved report's delivery to email, Slack or Teams the same way, after showing the message it would send. Use when someone asks for a report, a saved view, a weekly or monthly breakdown they can come back to, a change to an existing report, or a report sent on a schedule.",
      "writes": true,
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "build-dashboard",
      "description": "Build or change a Costfluent dashboard from saved cost reports. Picks the reports that answer the request, builds any report that is missing, shows the dashboard and every widget it would add or change, and saves them with create_dashboard, add_dashboard_widget, update_dashboard or update_dashboard_widget only after the user says yes. Use when someone asks for a dashboard, a team or platform overview, one page with several reports, or a change to a dashboard they have.",
      "writes": true,
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "check-budget",
      "description": "Check Costfluent budgets with read-only tools. Reads each budget's state, current spend, amount budgeted to date and projection, and carries the caveats that matter, such as spend in other currencies not counted and periods counted only from the plan's history. Use when someone asks whether a budget is on track, at risk or over, or what is driving spend against it.",
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "check-tag-coverage",
      "description": "Check how much cloud spend carries tags with Costfluent's read-only tools. Reads tagged against untagged cost for a period, which accounts and services hold the untagged spend, which tag keys the costs carry and which values one takes, how much cost the allocation rules claim, and names where to tag first. Use when someone asks about tag coverage, untagged spend, allocation gaps or which accounts to tag first.",
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "commitments-coverage",
      "description": "Read commitment coverage and utilization from Costfluent with read-only tools. Lists the savings plans, reservations and committed use discounts a workspace holds, how much eligible usage they covered, what they saved, what went unused and what expires soon. Use when someone asks about commitment coverage, unused commitments, expiring reservations or whether to buy more.",
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "costfluent-terraform",
      "description": "Write Terraform for Costfluent: the costfluent/costfluent provider, the cost-access modules that connect AWS, Azure and Google Cloud, workspaces, reports, budgets and imports of existing objects. Then confirm with read-only tools that a connection's cost lands. Use when someone wants Costfluent managed as code or a cloud account connected with Terraform.",
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "investigate-cost-change",
      "description": "Investigate a rise or jump in cloud cost with Costfluent's read-only tools. Finds the detected anomalies, the services, SKUs and resources behind them and the notes your team pinned to those days, and reports what the evidence shows without claiming a root cause. Use when someone asks why cost went up, what changed, or whether a spike is real.",
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "kubernetes-efficiency",
      "description": "Read Kubernetes cost efficiency from Costfluent with read-only tools. Shows each cluster's cost and idle capacity, and each namespace's or workload's CPU and memory used and peak against what it requested, to find over-requested workloads and workloads that need more. Use when someone asks which workloads waste money, how much idle capacity costs, or how to right-size requests.",
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "monthly-cost-review",
      "description": "Run a monthly cost review with Costfluent's read-only tools. Reads the month against the month before by provider and service and what explains the change, the detected anomalies and the notes on those days, the budgets at risk, the open savings and commitment coverage, and writes one review a team can act on. Use when someone asks for the monthly review, a month-end summary, or what changed in cloud spend this month.",
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "recipes",
      "description": "A library of ready cost jobs for Costfluent, each a short card naming its outcome, the tools to call in order, what to confirm before any save and what it leaves behind. Covers savings by owner, expiring commitments, Kubernetes idle cost, AI spend by model, untagged cost, credits, invoice totals, month over month change, a weekly services report, a report sent to a channel every week, Kubernetes cost by namespace, an environment tag, team showback, a spike alert, a budget dashboard, the cost of a pull request or of a recurring job, and more. Use when someone asks for one of these jobs, or for a report, check or dashboard that a card matches.",
      "writes": true,
      "files": [
        "SKILL.md",
        "references/ai-spend-by-model-and-token-type.md",
        "references/ai-token-budget.md",
        "references/billed-total-for-an-invoice.md",
        "references/budget-versus-actual-dashboard.md",
        "references/commitment-coverage-gap.md",
        "references/commitment-expiry.md",
        "references/cost-of-a-pull-request.md",
        "references/cost-per-unit.md",
        "references/credits-used.md",
        "references/environment-costs.md",
        "references/environment-virtual-tag.md",
        "references/explain-a-report-slice.md",
        "references/kubernetes-idle-by-namespace.md",
        "references/kubernetes-namespace-weekly-report.md",
        "references/month-in-one-currency.md",
        "references/month-over-month-change.md",
        "references/new-spend-anomalies.md",
        "references/recurring-event-cost.md",
        "references/savings-by-owner.md",
        "references/seller-and-marketplace-spend.md",
        "references/spike-alert-with-replay.md",
        "references/team-showback-segments.md",
        "references/untagged-cost-by-account.md",
        "references/weekly-report-to-a-channel.md",
        "references/weekly-services-pulse.md"
      ]
    },
    {
      "name": "set-up-allocation",
      "description": "Set up cost allocation in Costfluent from a plain request. Reads the segments, allocation rules, virtual tags and allocation coverage there are, previews each new allocation rule with preview_allocation_rule or virtual tag with preview_virtual_tag, shows what it would move or how cost would group, and saves a segment, rule or virtual tag only after the user says yes. Use when someone asks to allocate or show back cost to teams, products or cost centres, to split shared cost, or to derive a tag such as team or environment from tags and accounts.",
      "writes": true,
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "set-up-cost-alert",
      "description": "Set up or change a Costfluent cost alert from a plain request. Reads recent cost and the alerts there are, replays the unsaved alert with preview_cost_alert over the last settled days to show which days it would have fired and notified and the message a channel would get, and saves it with create_cost_alert or update_cost_alert only after the user says yes. Use when someone asks to be told when spend spikes, crosses an amount, rises against an earlier period, or runs ahead of a budget, or to tune an alert that fires too often.",
      "writes": true,
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "set-up-costfluent",
      "description": "Set up Costfluent with someone from their coding agent: connect the Costfluent MCP server, look at their cost and largest savings, and write Terraform for their first or next cloud connection for them to review and apply. Use when someone wants to start with Costfluent, connect the server, or connect a cloud account.",
      "files": [
        "SKILL.md"
      ]
    },
    {
      "name": "work-savings-queue",
      "description": "Work through a Costfluent workspace's savings queue with read-only tools. Ranks open findings by estimated monthly saving, risk and effort, tracks what is accepted or implemented, and reports measured (verified) savings apart from estimates. Use when someone asks where to save cloud cost, what to fix first, or how much a savings effort has actually saved.",
      "files": [
        "SKILL.md"
      ]
    }
  ]
}
