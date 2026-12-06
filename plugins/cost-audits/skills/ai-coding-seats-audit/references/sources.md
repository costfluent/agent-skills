# Sources for ai-coding-seats-audit

Each endpoint the script reads, read 2026-12-02, and what it counts. Every request is a GET with no
body, but Cursor's usage events, which Cursor serves only to a POST carrying the filter as JSON.

## GitHub Copilot

From https://docs.github.com/en/rest/copilot/copilot-user-management. A classic token needs the
`manage_billing:copilot` or `read:org` scope; the script sends `X-GitHub-Api-Version: 2026-03-10`.

| Endpoint or field | What the script reads |
|---|---|
| `GET /orgs/{org}/copilot/billing/seats` | every seat, 100 a page, by `page` until `total_seats` |
| `assignee.login` | the member, joined to the team map and never printed |
| `last_activity_at` | active when it falls in the window; IDE activity needs telemetry turned on |

## Cursor

From https://cursor.com/docs/account/teams/admin-api. The key is sent as HTTP basic authentication,
the key as the user name.

| Endpoint or field | What the script reads |
|---|---|
| `GET /teams/members` | every member not removed: the seats |
| `email` | the member, joined to the team map and never printed |
| `POST /teams/filtered-usage-events` | one UTC day a request, `startDate` and `endDate` in epoch milliseconds, both inclusive, 1,000 events a `page` while `pagination.hasNextPage`, for each day of the window |
| `usageEvents[].userEmail` | a member with a usage event that day: active; joined to the team map and never printed |

The POST sends only that filter and changes nothing; it is the one request the script sends with a
body. A member who uses Cursor without a request that makes a usage event counts as inactive; a
per-member file exported from Cursor's dashboard (`--members-csv`) uses the dashboard's own last
activity instead.

## Claude Code

From https://platform.claude.com/docs/en/api/admin/usage_report/retrieve_claude_code. The script
sends the admin key as `x-api-key` and `anthropic-version: 2026-10-21`.

| Endpoint or field | What the script reads |
|---|---|
| `GET /v1/organizations/usage_report/claude_code` | one day a request (`starting_at`), 1,000 records a page, for each day of the window |
| `actor.email_address` | a member with a usage record that day: active; joined to the team map and never printed |

The report lists only members with usage, so it gives no seat count: take that from the plan's admin
page, or list every seat in a per-member file.

## Per-member file

| Column | Meaning |
|---|---|
| `provider` | `cursor`, `github` or `anthropic` |
| `member` | the email or login the team map uses |
| `last_active_on` | the last active day, `YYYY-MM-DD`, empty when never active |
