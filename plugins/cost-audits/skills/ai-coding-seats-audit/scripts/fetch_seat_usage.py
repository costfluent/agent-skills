#!/usr/bin/env python3
"""Count AI coding seats against active members per team, from Cursor's, GitHub Copilot's or Claude
Code's admin API, or from a per-member file, and print team-level rows as CSV on stdout.

    ./scripts/fetch_seat_usage.py --provider github --org acme --teams-csv teams.csv
    ./scripts/fetch_seat_usage.py --provider cursor --teams-csv teams.csv
    ./scripts/fetch_seat_usage.py --provider anthropic --teams-csv teams.csv
    ./scripts/fetch_seat_usage.py --provider cursor --members-csv members.csv --teams-csv teams.csv

`--teams-csv` maps each member (an email, or a GitHub login) to a team: columns `member,team`.
`--members-csv` replaces the API with a per-member file: columns `provider,member,last_active_on`,
one row per seat, `last_active_on` empty for a member never active.

No row stands for one person. Members are joined to teams in memory and no name, email or login is
ever printed. A team with fewer than `--min-team-size` members (3, and never less) is folded into one
`small teams` row per provider; when that row would itself hold fewer, the smallest teams shown join
it until it holds the minimum, so no count can be read off as the total less the rows shown, and
when every team has joined, only the provider's `total` row remains; a provider with fewer members
than the minimum prints no row at all. A lower minimum exits 2 before any request.

The key is read from the environment variable `--key-env` names (CURSOR_ADMIN_KEY, GITHUB_TOKEN or
ANTHROPIC_ADMIN_KEY by default), sent only to the provider's API host, and never printed. Every
request is a GET over https to a host in ALLOWED_HOSTS, checked before each one, but one: Cursor's
usage events, which Cursor serves only to a POST carrying the filter as JSON, go to the one URL in
POST_READS. No redirect is followed and no proxy from the environment is used. Each request times
out after 30 seconds, a 429 or 5xx is retried three times with backoff, and a run stops after 1,000
pages.

What each provider's API gives: GitHub Copilot, every seat and its last activity; Cursor, every
member and the usage events of each day of the window; Claude Code, the members active each day
(seats come from the plan's admin page, so they are not counted).
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import decimal
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ALLOWED_HOSTS = ("api.cursor.com", "api.github.com", "api.anthropic.com")
ALLOWED_SCHEMES = ("https",)
BASE_URLS = {"cursor": "https://api.cursor.com", "github": "https://api.github.com", "anthropic": "https://api.anthropic.com"}
# The only URL the script posts to: Cursor serves its usage events only to a POST carrying the
# filter as JSON. Every POST is built on an item of this literal tuple and nothing else.
POST_READS = ("https://api.cursor.com/teams/filtered-usage-events",)
KEY_ENV = {"cursor": "CURSOR_ADMIN_KEY", "github": "GITHUB_TOKEN", "anthropic": "ANTHROPIC_ADMIN_KEY"}
ACTIVE = {
    "cursor": "a Cursor usage event within the window",
    "github": "Copilot last_activity_at within the window (IDE telemetry must be on)",
    "anthropic": "a Claude Code usage record within the window",
}
GITHUB_API_VERSION = "2026-03-10"
ANTHROPIC_VERSION = "2026-10-21"
ACTIVE_FROM_FILE = "last_active_on within the window, from the members file"
USER_AGENT = "cost-audits/ai-coding-seats-audit"
TIMEOUT_SECONDS = 30
RETRIES = 3
MAX_PAGES = 1000
GITHUB_PER_PAGE = 100
CLAUDE_CODE_LIMIT = 1000
CURSOR_PAGE_SIZE = 1000
MIN_TEAM_SIZE = 3
SMALL_TEAMS = "small teams"
UNMAPPED = "unmapped"
TOTAL = "total"
COLUMNS: tuple[str, ...] = ("provider", "team", "teams", "members", "seats", "active_members", "unused_seats", "active_definition", "window_days", "as_of", "seat_cost", "currency")
ORG = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")

# The wait before each retry; a test replaces it so no test waits.
sleep = time.sleep


class FetchError(Exception):
    """A failure the run reports in one line and exits on."""


class RefuseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise FetchError(f"the provider answered with a redirect (HTTP {code}), which is never followed")


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), RefuseRedirect())


def check_url(url: str) -> None:
    """Refuse a URL that is not https to an allowed host, before anything is sent to it."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ALLOWED_SCHEMES or parts.hostname not in ALLOWED_HOSTS or parts.username or parts.password:
        raise FetchError(f"refused a request to {parts.scheme}://{parts.hostname}: only https to {', '.join(ALLOWED_HOSTS)} is allowed")


def fetch_json(url: str, headers: dict[str, str], provider: str, key_env: str) -> object:
    return read_json(urllib.request.Request(url, headers=headers, method="GET"), provider, key_env)


def post_cursor_usage_events(body: dict[str, int], headers: dict[str, str], key_env: str) -> object:
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(POST_READS[0], data=data, headers={**headers, "content-type": "application/json"}, method="POST")
    return read_json(request, "cursor", key_env)


def read_json(request: urllib.request.Request, provider: str, key_env: str) -> object:
    for attempt in range(RETRIES + 1):
        check_url(request.full_url)
        try:
            with OPENER.open(request, timeout=TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            status = error.code
            error.close()
            if (status == 429 or status >= 500) and attempt < RETRIES:
                sleep(2**attempt)
                continue
            if status in (401, 403):
                raise FetchError(f"{provider} refused the key in {key_env} (HTTP {status})") from None
            raise FetchError(f"{provider} answered HTTP {status}") from None
        except urllib.error.URLError as error:
            raise FetchError(f"could not reach {provider} ({type(error.reason).__name__})") from None
        except TimeoutError:
            raise FetchError(f"{provider} did not answer within {TIMEOUT_SECONDS} seconds") from None
    raise AssertionError("unreachable")


def url(provider: str, path: str, params: list[tuple[str, str]]) -> str:
    return f"{BASE_URLS[provider]}{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")


def github_members(org: str, key: str, key_env: str, since: dt.date, as_of: dt.date) -> dict[str, tuple[bool, bool | None]]:
    headers = {"authorization": f"Bearer {key}", "accept": "application/vnd.github+json", "x-github-api-version": GITHUB_API_VERSION, "user-agent": USER_AGENT}
    members: dict[str, tuple[bool, bool | None]] = {}
    path = f"/orgs/{urllib.parse.quote(org, safe='')}/copilot/billing/seats"
    for page in range(1, MAX_PAGES + 2):
        if page > MAX_PAGES:
            raise FetchError(f"stopped after {MAX_PAGES} pages of Copilot seats")
        body = fetch_json(url("github", path, [("per_page", str(GITHUB_PER_PAGE)), ("page", str(page))]), headers, "github", key_env)
        seats = body.get("seats") if isinstance(body, dict) else None
        if not isinstance(seats, list):
            raise FetchError("github answered without a seats list")
        for seat in seats:
            assignee = seat.get("assignee") if isinstance(seat, dict) else None
            login = assignee.get("login") if isinstance(assignee, dict) else None
            member = str(login).lower() if login else f"unassigned seat {len(members) + 1}"
            members[member] = (True, active_between(seat.get("last_activity_at") if isinstance(seat, dict) else None, since, as_of))
        total = body.get("total_seats") if isinstance(body, dict) else None
        if len(seats) < GITHUB_PER_PAGE or (isinstance(total, int) and page * GITHUB_PER_PAGE >= total):
            return members
    raise AssertionError("unreachable")


def cursor_members(key: str, key_env: str, since: dt.date, as_of: dt.date) -> dict[str, tuple[bool, bool | None]]:
    token = base64.b64encode(f"{key}:".encode()).decode()
    headers = {"authorization": f"Basic {token}", "accept": "application/json", "user-agent": USER_AGENT}
    body = fetch_json(url("cursor", "/teams/members", []), headers, "cursor", key_env)
    listed = body.get("teamMembers") if isinstance(body, dict) else None
    if not isinstance(listed, list):
        raise FetchError("cursor answered without a teamMembers list")
    seated = [str(m.get("email") or m.get("id")).lower() for m in listed if isinstance(m, dict) and not m.get("isRemoved")]
    active = cursor_active(headers, key_env, since, as_of)
    return {member: (True, member in active) for member in seated}


def cursor_active(headers: dict[str, str], key_env: str, since: dt.date, as_of: dt.date) -> set[str]:
    """The emails with a usage event in the window, read one UTC day at a time."""
    active: set[str] = set()
    pages = 0
    day = since
    while day < as_of:
        start = int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc).timestamp() * 1000)
        # Cursor reads both bounds inclusively, so the day ends a millisecond before the next one.
        end = start + 86_400_000 - 1
        page = 1
        while True:
            pages += 1
            if pages > MAX_PAGES:
                raise FetchError(f"stopped after {MAX_PAGES} pages of Cursor usage events")
            body = post_cursor_usage_events({"startDate": start, "endDate": end, "page": page, "pageSize": CURSOR_PAGE_SIZE}, headers, key_env)
            events = body.get("usageEvents") if isinstance(body, dict) else None
            if not isinstance(events, list):
                raise FetchError("cursor answered without a usageEvents list")
            for event in events:
                email = event.get("userEmail") if isinstance(event, dict) else None
                if isinstance(email, str) and email:
                    active.add(email.lower())
            pagination = body.get("pagination")
            if not (events and isinstance(pagination, dict) and pagination.get("hasNextPage") is True):
                break
            page += 1
        day += dt.timedelta(days=1)
    return active


def anthropic_members(key: str, key_env: str, since: dt.date, as_of: dt.date) -> dict[str, tuple[bool, bool | None]]:
    headers = {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION, "accept": "application/json", "user-agent": USER_AGENT}
    members: dict[str, tuple[bool, bool | None]] = {}
    pages = 0
    day = since
    while day < as_of:
        cursor = None
        while True:
            pages += 1
            if pages > MAX_PAGES:
                raise FetchError(f"stopped after {MAX_PAGES} pages of the Claude Code report")
            params = [("starting_at", day.isoformat()), ("limit", str(CLAUDE_CODE_LIMIT))] + ([("page", cursor)] if cursor else [])
            body = fetch_json(url("anthropic", "/v1/organizations/usage_report/claude_code", params), headers, "anthropic", key_env)
            records = body.get("data") if isinstance(body, dict) else None
            for record in records if isinstance(records, list) else []:
                actor = record.get("actor") if isinstance(record, dict) else None
                if isinstance(actor, dict) and actor.get("type") == "user_actor" and actor.get("email_address"):
                    members[str(actor["email_address"]).lower()] = (False, True)
            if not (isinstance(body, dict) and body.get("has_more")):
                break
            cursor = body.get("next_page")
            if not isinstance(cursor, str) or not cursor:
                raise FetchError("anthropic said more pages follow but gave no cursor")
        day += dt.timedelta(days=1)
    return members


def active_between(stamp: object, since: dt.date, as_of: dt.date) -> bool:
    if not isinstance(stamp, str) or not stamp:
        return False
    try:
        day = dt.date.fromisoformat(stamp[:10])
    except ValueError:
        return False
    return since <= day < as_of


def file_members(path: str, provider: str, since: dt.date, as_of: dt.date) -> dict[str, tuple[bool, bool | None]]:
    members: dict[str, tuple[bool, bool | None]] = {}
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not {"provider", "member", "last_active_on"} <= set(reader.fieldnames or []):
            raise FetchError("the members file needs the columns provider, member and last_active_on")
        for row in reader:
            if (row.get("provider") or "").strip().lower() == provider and (row.get("member") or "").strip():
                members[row["member"].strip().lower()] = (True, active_between((row.get("last_active_on") or "").strip(), since, as_of))
    return members


def read_teams(path: str) -> dict[str, str]:
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not {"member", "team"} <= set(reader.fieldnames or []):
            raise FetchError("the teams file needs the columns member and team")
        return {row["member"].strip().lower(): (row.get("team") or "").strip() or UNMAPPED for row in reader if (row.get("member") or "").strip()}


def team_rows(provider: str, members: dict[str, tuple[bool, bool | None]], teams: dict[str, str], minimum: int, window: int, as_of: dt.date, seat_price: str, currency: str, definition: str) -> list[dict[str, str]]:
    seats_known = any(seated for seated, _ in members.values())
    activity_known = all(active is not None for _, active in members.values())
    groups: dict[str, list[tuple[bool, bool | None]]] = {}
    for member, state in members.items():
        groups.setdefault(teams.get(member, UNMAPPED), []).append(state)
    if len(members) < minimum:
        return []
    shown = sorted(((len(states), team) for team, states in groups.items() if len(states) >= minimum), reverse=True)
    small = [state for states in groups.values() if len(states) < minimum for state in states]
    folded = sum(1 for states in groups.values() if len(states) < minimum)
    # The total less the rows shown is the small teams' members, so a small teams row under the
    # minimum, left out, would still show one or two people by subtraction: the smallest shown teams
    # join it until it reaches the minimum, and when every team has joined, the total alone remains.
    while small and len(small) < minimum and shown:
        _, team = shown.pop()
        small.extend(groups[team])
        folded += 1
    rows = [summary(provider, team, 1, groups[team], seats_known, activity_known) for _, team in sorted(shown, key=lambda item: item[1])]
    if small and shown:
        rows.append(summary(provider, SMALL_TEAMS, folded, small, seats_known, activity_known))
    rows.append(summary(provider, TOTAL, len(groups), list(members.values()), seats_known, activity_known))
    for row in rows:
        row.update({"active_definition": definition, "window_days": str(window), "as_of": as_of.isoformat()})
        if seat_price and row["seats"]:
            row["seat_cost"] = str(int(row["seats"]) * decimal.Decimal(seat_price))
            row["currency"] = currency
    return rows


def summary(provider: str, team: str, teams: int, states: list[tuple[bool, bool | None]], seats_known: bool, activity_known: bool) -> dict[str, str]:
    seats = sum(1 for seated, _ in states if seated)
    active = sum(1 for _, on in states if on)
    row = {column: "" for column in COLUMNS}
    row.update({"provider": provider, "team": team, "teams": str(teams), "members": str(len(states))})
    if seats_known:
        row["seats"] = str(seats)
    if activity_known:
        row["active_members"] = str(active)
    if seats_known and activity_known:
        row["unused_seats"] = str(sum(1 for seated, on in states if seated and not on))
    return row


def main(argv: list[str], today: dt.date | None = None) -> int:
    parser = argparse.ArgumentParser(description="Count AI coding seats against active members per team, read-only, as team-level CSV.")
    parser.add_argument("--provider", required=True, choices=sorted(BASE_URLS))
    parser.add_argument("--teams-csv", required=True, help="member,team")
    parser.add_argument("--members-csv", help="provider,member,last_active_on; replaces the API")
    parser.add_argument("--org", help="the GitHub organization, for --provider github")
    parser.add_argument("--as-of", type=dt.date.fromisoformat, help="the day after the window, UTC (default: today)")
    parser.add_argument("--active-days", type=int, default=30, help="the window in days (default 30)")
    parser.add_argument("--min-team-size", type=int, default=MIN_TEAM_SIZE, help=f"fold smaller teams (at least {MIN_TEAM_SIZE})")
    parser.add_argument("--seat-price", default="", help="price per seat for the window, to cost the seats")
    parser.add_argument("--currency", default="", help="currency of --seat-price")
    parser.add_argument("--key-env", help="the environment variable holding the key")
    args = parser.parse_args(argv)
    if args.min_team_size < MIN_TEAM_SIZE:
        print(f"fetch_seat_usage: --min-team-size is at least {MIN_TEAM_SIZE}, so no row stands for one person; nothing was sent", file=sys.stderr)
        return 2
    if not 1 <= args.active_days <= 366:
        parser.error("--active-days must be 1 to 366")
    if args.key_env and not ENV_NAME.match(args.key_env):
        parser.error("--key-env must be an environment variable name")
    if args.seat_price and not re.fullmatch(r"\d+(\.\d+)?", args.seat_price):
        parser.error("--seat-price must be a number")
    as_of = args.as_of or today or dt.datetime.now(dt.timezone.utc).date()
    since = as_of - dt.timedelta(days=args.active_days)
    key_env = args.key_env or KEY_ENV[args.provider]
    key = ""
    try:
        teams = read_teams(args.teams_csv)
        if args.members_csv:
            members = file_members(args.members_csv, args.provider, since, as_of)
        else:
            if args.provider == "github" and not (args.org and ORG.match(args.org)):
                parser.error("--provider github needs --org, the organization's name")
            key = os.environ.get(key_env, "")
            if not key.strip():
                print(f"fetch_seat_usage: set {key_env} to a {args.provider} admin key, or pass --members-csv; nothing was sent", file=sys.stderr)
                return 2
            if args.provider == "github":
                members = github_members(args.org, key, key_env, since, as_of)
            elif args.provider == "cursor":
                members = cursor_members(key, key_env, since, as_of)
            else:
                members = anthropic_members(key, key_env, since, as_of)
        definition = ACTIVE_FROM_FILE if args.members_csv else ACTIVE[args.provider]
        rows = team_rows(args.provider, members, teams, args.min_team_size, args.active_days, as_of, args.seat_price, args.currency, definition)
    except (FetchError, OSError) as error:
        print(f"fetch_seat_usage: {redact(str(error), key)}", file=sys.stderr)
        return 1
    except Exception as error:
        # A traceback could carry the key or a member's name: report the error's type alone.
        print(f"fetch_seat_usage: failed: {type(error).__name__}", file=sys.stderr)
        return 1
    if not rows:
        print(f"fetch_seat_usage: fewer than {args.min_team_size} members, so no row is printed", file=sys.stderr)
    writer = csv.DictWriter(sys.stdout, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return 0


def redact(text: str, key: str) -> str:
    return text.replace(key, "[key]") if key else text


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
