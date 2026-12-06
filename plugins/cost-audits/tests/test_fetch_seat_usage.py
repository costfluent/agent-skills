#!/usr/bin/env python3
"""fetch_seat_usage.py against a local fake of each provider's admin API, and with a members file.

The fake serves plain http on 127.0.0.1, so each API test points the script's base URLs, allowed
hosts and allowed schemes at it and replaces its sleep; the refusals are also tested with those
constants as shipped. Every name, email and login here is authored, and each test asserts none of
them reaches stdout or stderr. The fake key is a plain word.
"""
from __future__ import annotations

import base64
import contextlib
import csv
import datetime as dt
import importlib.util
import io
import json
import tempfile
import unittest
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from unittest import mock

from test_fetch_ai_usage import Fake, Reply

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "ai-coding-seats-audit" / "scripts" / "fetch_seat_usage.py"
KEY = "plainwordseatkey"
AS_OF = dt.date(2026, 11, 30)
EVENTS = "/teams/filtered-usage-events"
DAY_MS = 86_400_000


def load() -> Any:
    spec = importlib.util.spec_from_file_location("fetch_seat_usage", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def person(n: int) -> str:
    return f"dev{n:02d}@example.test"


def day_ms(day: dt.date) -> int:
    return int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc).timestamp() * 1000)


def events_page(emails: list[str], page: int = 1, has_next: bool = False) -> dict:
    """A page of Cursor's usage events in the shape the backend's client reads."""
    events = [{"timestamp": str(day_ms(AS_OF) - DAY_MS), "userEmail": email, "model": "claude-4.5-sonnet", "kind": "Usage-based", "chargedCents": 1} for email in emails]
    pagination = {"numPages": page + 1 if has_next else page, "currentPage": page, "pageSize": 1000, "hasNextPage": has_next, "hasPreviousPage": page > 1}
    return {"totalUsageEventsCount": len(events), "pagination": pagination, "usageEvents": events}


class SeatTest(unittest.TestCase):
    def setUp(self) -> None:
        self.module = load()
        self.sleeps: list[float] = []
        self.module.sleep = self.sleeps.append
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.names: set[str] = {KEY}

    def file(self, name: str, header: str, rows: list[str]) -> str:
        path = Path(self.tmp.name) / name
        path.write_text(header + "\n" + "".join(row + "\n" for row in rows))
        return str(path)

    def teams(self, sizes: dict[str, int], start: int = 1) -> tuple[str, list[str]]:
        """A teams file with teams of the given sizes; returns it and the members in order."""
        rows, members = [], []
        n = start
        for team, size in sizes.items():
            for _ in range(size):
                rows.append(f"{person(n)},{team}")
                members.append(person(n))
                self.names.add(person(n))
                n += 1
        return self.file("teams.csv", "member,team", rows), members

    def members_file(self, members: list[str], active: set[str], provider: str = "cursor") -> str:
        rows = [f"{provider},{m},{'2026-11-20' if m in active else ''}" for m in members]
        return self.file("members.csv", "provider,member,last_active_on", rows)

    def run_main(self, *argv: str, env: dict[str, str] | None = None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        environment = {"GITHUB_TOKEN": KEY, "CURSOR_ADMIN_KEY": KEY, "ANTHROPIC_ADMIN_KEY": KEY} if env is None else env
        with mock.patch.dict("os.environ", environment, clear=True), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.module.main(list(argv), today=AS_OF)
        for text in (out.getvalue(), err.getvalue()):
            for name in self.names:
                self.assertNotIn(name, text)
            self.assertNotIn("Seat Person", text)
        return code, out.getvalue(), err.getvalue()

    def rows(self, out: str) -> dict[str, dict[str, str]]:
        return {row["team"]: row for row in csv.DictReader(io.StringIO(out))}

    @contextlib.contextmanager
    def serving(self, answer: Callable[[str, dict[str, list[str]]], Reply]) -> Iterator[Fake]:
        with Fake(answer) as fake:
            self.module.BASE_URLS = {name: fake.url for name in ("cursor", "github", "anthropic")}
            self.module.ALLOWED_HOSTS = ("127.0.0.1",)
            self.module.ALLOWED_SCHEMES = ("http",)
            self.module.POST_READS = (fake.url + EVENTS,)
            self.fake = fake
            yield fake

    def cursor(self, listed: list[dict], events: Callable[[dict], Reply] | None = None) -> Callable[[str, dict[str, list[str]]], Reply]:
        """Cursor's members, and its usage events answered from each request's JSON body."""

        def answer(path: str, query: dict[str, list[str]]) -> Reply:
            if path == "/teams/members":
                return 200, {}, {"teamMembers": listed}
            if path == EVENTS:
                return events(json.loads(self.fake.bodies[-1])) if events else (200, {}, events_page([]))
            return 404, {}, {}

        return answer

    def test_teams_of_three_stand_alone_and_smaller_ones_fold(self) -> None:
        teams, members = self.teams({"platform": 3, "data": 2, "web": 2})
        code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members, set(members[:2])))
        self.assertEqual(code, 0, err)
        rows = self.rows(out)
        self.assertEqual(set(rows), {"platform", "small teams", "total"})
        self.assertEqual((rows["platform"]["seats"], rows["platform"]["active_members"], rows["platform"]["unused_seats"]), ("3", "2", "1"))
        self.assertEqual((rows["small teams"]["teams"], rows["small teams"]["members"], rows["small teams"]["unused_seats"]), ("2", "4", "4"))
        self.assertEqual((rows["total"]["seats"], rows["total"]["unused_seats"]), ("7", "5"))

    def test_a_member_missing_from_the_teams_file_is_unmapped(self) -> None:
        teams, members = self.teams({"platform": 3})
        strangers = [person(90), person(91), person(92)]
        self.names.update(strangers)
        code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members + strangers, set(strangers)))
        self.assertEqual(code, 0, err)
        self.assertEqual(self.rows(out)["unmapped"]["active_members"], "3")

    def test_a_small_teams_row_under_the_minimum_takes_the_smallest_shown_team(self) -> None:
        teams, members = self.teams({"platform": 3, "data": 3, "solo": 1})
        code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members, set(members[3:6])))
        self.assertEqual(code, 0, err)
        rows = self.rows(out)
        self.assertEqual(set(rows), {"platform", "small teams", "total"})
        self.assertEqual((rows["small teams"]["teams"], rows["small teams"]["members"], rows["small teams"]["active_members"]), ("2", "4", "3"))
        teams, members = self.teams({"platform": 3, "data": 2})
        code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members, set()))
        self.assertEqual(code, 0, err)
        rows = self.rows(out)
        self.assertEqual(set(rows), {"total"})
        self.assertEqual(rows["total"]["seats"], "5")

    def test_no_member_can_be_read_off_as_the_total_less_the_rows_shown(self) -> None:
        for sizes, minimum in (
            ({"platform": 3, "data": 3, "solo": 1}, "3"),
            ({"platform": 3, "data": 2}, "3"),
            ({"a": 4, "b": 3, "c": 2, "d": 2, "e": 1}, "3"),
            ({"a": 3, "b": 1, "c": 1}, "3"),
            ({"a": 5, "b": 5, "c": 1, "d": 1}, "3"),
            ({"a": 6, "b": 5, "c": 4}, "5"),
            ({"a": 3, "b": 3, "c": 3}, "3"),
        ):
            with self.subTest(sizes=sizes, minimum=minimum):
                teams, members = self.teams(sizes)
                code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members, set(members[::2])), "--min-team-size", minimum)
                self.assertEqual(code, 0, err)
                rows = self.rows(out)
                total = rows.pop("total")
                for team, row in rows.items():
                    self.assertGreaterEqual(int(row["members"]), int(minimum), team)
                rest = int(total["members"]) - sum(int(row["members"]) for row in rows.values())
                self.assertTrue(rest == 0 or rest >= int(minimum), f"{rest} members are the total less the rows shown")

    def test_a_higher_minimum_folds_more(self) -> None:
        teams, members = self.teams({"platform": 4, "data": 2, "web": 5})
        code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members, set()), "--min-team-size", "5")
        self.assertEqual(code, 0, err)
        rows = self.rows(out)
        self.assertEqual(set(rows), {"web", "small teams", "total"})
        self.assertEqual((rows["small teams"]["teams"], rows["small teams"]["members"]), ("2", "6"))

    def test_a_provider_with_fewer_members_than_the_minimum_prints_no_row(self) -> None:
        teams, members = self.teams({"platform": 2})
        code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members, set(members)))
        self.assertEqual(code, 0, err)
        self.assertEqual(self.rows(out), {})
        self.assertIn("fewer than 3 members", err)

    def test_a_minimum_below_three_exits_before_any_request(self) -> None:
        teams, _ = self.teams({"platform": 3})
        with self.serving(lambda path, query: (200, {}, {"seats": []})) as fake:
            for minimum in ("2", "1", "0"):
                with self.subTest(minimum=minimum):
                    code, out, err = self.run_main("--provider", "github", "--org", "acme", "--teams-csv", teams, "--min-team-size", minimum)
                    self.assertEqual(code, 2)
                    self.assertIn("at least 3", err)
        self.assertEqual(fake.requests, [])

    def github_seats(self, logins: list[str], active: set[str]) -> list[dict]:
        return [{"assignee": {"login": login, "name": "Seat Person", "email": f"{login}@example.test"}, "last_activity_at": "2026-11-20T10:00:00Z" if login in active else "2026-08-01T10:00:00Z"} for login in logins]

    def test_github_seats_are_paged_and_read_with_a_get(self) -> None:
        logins = [f"octo{n:03d}" for n in range(150)]
        self.names.update(logins)
        teams = self.file("teams.csv", "member,team", [f"{login},{'platform' if n % 2 else 'data'}" for n, login in enumerate(logins)])
        seats = self.github_seats(logins, set(logins[:100]))

        def answer(path: str, query: dict[str, list[str]]) -> Reply:
            page = int(query["page"][0])
            return 200, {}, {"total_seats": 150, "seats": seats[(page - 1) * 100 : page * 100]}

        with self.serving(answer) as fake:
            code, out, err = self.run_main("--provider", "github", "--org", "acme", "--teams-csv", teams)
        self.assertEqual(code, 0, err)
        self.assertEqual([q["page"] for _, _, q, _ in fake.requests], [["1"], ["2"]])
        self.assertEqual({m for m, *_ in fake.requests}, {"GET"})
        self.assertEqual({h.get("authorization") for *_, h in fake.requests}, {f"Bearer {KEY}"})
        self.assertEqual(fake.requests[0][1], "/orgs/acme/copilot/billing/seats")
        total = self.rows(out)["total"]
        self.assertEqual((total["seats"], total["active_members"], total["unused_seats"]), ("150", "100", "50"))

    def test_cursor_counts_seats_and_active_members_from_usage_events(self) -> None:
        teams, members = self.teams({"platform": 3})
        listed = [{"id": f"user_{n}", "name": "Seat Person", "email": m, "role": "member", "isRemoved": False} for n, m in enumerate(members)]
        listed.append({"id": "user_gone", "name": "Seat Person", "email": person(99), "isRemoved": True})
        robot = "ci-bot@example.test"
        self.names.update({person(99), robot, members[1].upper()})
        first, second = AS_OF - dt.timedelta(days=2), AS_OF - dt.timedelta(days=1)

        def events(body: dict) -> Reply:
            if body["startDate"] == day_ms(first) and body["page"] == 1:
                return 200, {}, events_page([members[0]], has_next=True)
            if body["startDate"] == day_ms(first):
                return 200, {}, events_page([robot, person(99)], page=2)
            return 200, {}, events_page([members[1].upper()])

        with self.serving(self.cursor(listed, events)) as fake:
            code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--active-days", "2")
        self.assertEqual(code, 0, err)
        self.assertEqual([(method, path) for method, path, *_ in fake.requests], [("GET", "/teams/members")] + [("POST", EVENTS)] * 3)
        self.assertEqual([json.loads(body) for body in fake.bodies[1:]], [
            {"startDate": day_ms(first), "endDate": day_ms(second) - 1, "page": 1, "pageSize": 1000},
            {"startDate": day_ms(first), "endDate": day_ms(second) - 1, "page": 2, "pageSize": 1000},
            {"startDate": day_ms(second), "endDate": day_ms(AS_OF) - 1, "page": 1, "pageSize": 1000},
        ], "one UTC day a request, both bounds inclusive, as Cursor reads them")
        self.assertEqual({h["authorization"] for *_, h in fake.requests}, {"Basic " + base64.b64encode(f"{KEY}:".encode()).decode()})
        self.assertEqual({h["content-type"] for method, *_, h in fake.requests if method == "POST"}, {"application/json"})
        rows = self.rows(out)
        self.assertEqual(set(rows), {"platform", "total"}, "a removed member holds no seat, and an event of no member adds none")
        self.assertEqual((rows["platform"]["seats"], rows["platform"]["active_members"], rows["platform"]["unused_seats"]), ("3", "2", "1"))
        self.assertEqual(rows["total"]["active_definition"], "a Cursor usage event within the window")

    def test_a_members_file_names_its_own_definition_of_active(self) -> None:
        teams, members = self.teams({"platform": 3})
        for provider in ("cursor", "github", "anthropic"):
            with self.subTest(provider=provider):
                code, out, err = self.run_main("--provider", provider, "--org", "acme", "--teams-csv", teams, "--members-csv", self.members_file(members, set(members), provider))
                self.assertEqual(code, 0, err)
                self.assertEqual(self.rows(out)["total"]["active_definition"], "last_active_on within the window, from the members file")

    def test_a_cursor_events_answer_without_its_list_fails(self) -> None:
        teams, members = self.teams({"platform": 3})
        with self.serving(self.cursor([{"email": m} for m in members], lambda body: (200, {}, {"teamMembers": []}))):
            code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--active-days", "1")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("cursor answered without a usageEvents list", err)

    def test_the_one_post_goes_only_to_the_url_post_reads_names(self) -> None:
        shipped = load()
        self.assertEqual(shipped.POST_READS, ("https://api.cursor.com/teams/filtered-usage-events",))
        teams, members = self.teams({"platform": 3})
        with self.serving(self.cursor([{"email": m} for m in members])) as fake:
            self.module.POST_READS = ("https://example.test" + EVENTS,)
            code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--active-days", "1")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("refused a request to https://example.test", err)
        self.assertEqual([method for method, *_ in fake.requests], ["GET"], "nothing is posted off the allowlist")
        for provider, extra in (("github", ("--org", "acme")), ("anthropic", ())):
            with self.subTest(provider=provider), self.serving(lambda path, query: (200, {}, {"seats": [], "data": [], "has_more": False})) as fake:
                code, out, err = self.run_main("--provider", provider, *extra, "--teams-csv", teams, "--active-days", "1")
                self.assertEqual(code, 0, err)
                self.assertEqual({method for method, *_ in fake.requests}, {"GET"})

    def test_claude_code_counts_active_members_per_day_and_pages(self) -> None:
        teams, members = self.teams({"platform": 3})

        def answer(path: str, query: dict[str, list[str]]) -> Reply:
            day = query["starting_at"][0]
            if day == "2026-11-29" and "page" not in query:
                return 200, {}, {"data": [{"actor": {"type": "user_actor", "email_address": members[0]}}], "has_more": True, "next_page": "next"}
            if day == "2026-11-29":
                return 200, {}, {"data": [{"actor": {"type": "user_actor", "email_address": members[1]}}, {"actor": {"type": "api_actor", "api_key_name": "ci"}}], "has_more": False}
            return 200, {}, {"data": [], "has_more": False}

        with self.serving(answer) as fake:
            code, out, err = self.run_main("--provider", "anthropic", "--teams-csv", teams, "--active-days", "2")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(fake.requests), 3)
        self.assertEqual({h.get("x-api-key") for *_, h in fake.requests}, {KEY})
        self.assertEqual(self.rows(out), {}, "two active members are fewer than three: no row")

    def test_errors_name_the_status_and_no_member_or_key(self) -> None:
        teams, _ = self.teams({"platform": 3})
        with self.serving(lambda path, query: (401, {}, {"message": f"bad {KEY} for {person(1)}"})):
            code, out, err = self.run_main("--provider", "github", "--org", "acme", "--teams-csv", teams)
        self.assertEqual(code, 1)
        self.assertIn("HTTP 401", err)

    def test_an_unexpected_error_reports_its_type_alone(self) -> None:
        teams, members = self.teams({"platform": 3})

        def broken(*args: object) -> dict:
            raise ValueError(f"{KEY} {members[0]}")

        self.module.cursor_members = broken
        code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams)
        self.assertEqual(code, 1)
        self.assertIn("ValueError", err)

    def test_retries_redirects_and_refusals_follow_the_read_rules(self) -> None:
        teams, _ = self.teams({"platform": 3})
        with self.serving(lambda path, query: (503, {}, {})) as fake:
            code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams)
        self.assertEqual((code, self.sleeps, len(fake.requests)), (1, [1, 2, 4], 4))
        with Fake(lambda path, query: (200, {}, {"teamMembers": []})) as target:
            moved = {"Location": f"http://localhost:{target.server.server_address[1]}/teams/members"}
            with self.serving(lambda path, query: (302, moved, {})):
                self.module.ALLOWED_HOSTS = ("127.0.0.1", "localhost")
                code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams)
            self.assertEqual(code, 1)
            self.assertIn("redirect", err)
            self.assertEqual(target.requests, [])
        shipped = load()
        for url in ("http://api.github.com/orgs/acme/copilot/billing/seats", "https://example.test/teams/members", "https://api.cursor.com.example.test/teams/members", "https://user@api.cursor.com/teams/members", "https://user:secret@api.github.com/orgs/acme"):
            with self.subTest(url=url), self.assertRaises(shipped.FetchError):
                shipped.check_url(url)
        self.assertEqual(shipped.ALLOWED_HOSTS, ("api.cursor.com", "api.github.com", "api.anthropic.com"))

    def test_a_429_is_retried_then_read(self) -> None:
        teams, members = self.teams({"platform": 3})
        listed = self.cursor([{"email": m} for m in members])
        answers = iter([(429, {}, {})])
        with self.serving(lambda path, query: next(answers, None) or listed(path, query)) as fake:
            code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--active-days", "1")
        self.assertEqual(code, 0, err)
        self.assertEqual((self.sleeps, len(fake.requests)), ([1], 3))
        self.assertEqual(self.rows(out)["total"]["seats"], "3")
        answers = iter([(429, {}, {})])
        with self.serving(self.cursor([{"email": m} for m in members], lambda body: next(answers, None) or (200, {}, events_page(members)))) as fake:
            code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--active-days", "1")
        self.assertEqual(code, 0, err)
        self.assertEqual([method for method, *_ in fake.requests], ["GET", "POST", "POST"], "a POST read is retried like a GET")
        self.assertEqual(fake.bodies[1], fake.bodies[2])
        self.assertEqual(self.rows(out)["total"]["active_members"], "3")

    def test_a_run_stops_at_the_page_cap(self) -> None:
        teams, _ = self.teams({"platform": 3})
        self.module.MAX_PAGES = 2
        logins = [f"octo{n:03d}" for n in range(100)]
        self.names.update(logins)
        with self.serving(lambda path, query: (200, {}, {"seats": self.github_seats(logins, set())})) as fake:
            code, out, err = self.run_main("--provider", "github", "--org", "acme", "--teams-csv", teams)
        self.assertEqual((code, len(fake.requests), out), (1, 2, ""))
        self.assertIn("stopped after 2 pages", err)
        # More pages than the cap, and an end, so a run without the cap ends instead of hanging.
        answers = iter([(200, {}, {"data": [], "has_more": True, "next_page": "again"})] * 4)
        with self.serving(lambda path, query: next(answers, (200, {}, {"data": [], "has_more": False}))) as fake:
            code, out, err = self.run_main("--provider", "anthropic", "--teams-csv", teams)
        self.assertEqual((code, len(fake.requests), out), (1, 2, ""))
        self.assertIn("stopped after 2 pages", err)
        pages = iter([(200, {}, events_page([], page=n, has_next=True)) for n in range(1, 5)])
        with self.serving(self.cursor([], lambda body: next(pages, (200, {}, events_page([]))))) as fake:
            code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams)
        self.assertEqual((code, len(fake.requests), out), (1, 3, ""))
        self.assertIn("stopped after 2 pages", err)

    def test_a_proxy_in_the_environment_is_never_used(self) -> None:
        teams, members = self.teams({"platform": 3})
        closed = "http://127.0.0.1:9"
        proxies = {"http_proxy": closed, "https_proxy": closed, "all_proxy": closed, "HTTPS_PROXY": closed}
        environment = {"CURSOR_ADMIN_KEY": KEY, **proxies}
        # urllib reads the proxies when the opener is built, at load.
        with mock.patch.dict("os.environ", proxies):
            self.module = load()
        self.module.sleep = self.sleeps.append
        with self.serving(self.cursor([{"email": m} for m in members])) as fake:
            code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--active-days", "1", env=environment)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(fake.requests), 2)

    def test_a_request_that_does_not_answer_in_time_fails(self) -> None:
        teams, _ = self.teams({"platform": 3})
        self.assertEqual(self.module.TIMEOUT_SECONDS, 30)
        self.module.TIMEOUT_SECONDS = 0.3
        with Fake(lambda path, query: (200, {}, {"teamMembers": []}), delay=2) as fake:
            self.module.BASE_URLS = {name: fake.url for name in ("cursor", "github", "anthropic")}
            self.module.ALLOWED_HOSTS = ("127.0.0.1",)
            self.module.ALLOWED_SCHEMES = ("http",)
            code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams)
        self.assertEqual(code, 1)
        self.assertIn("did not answer within 0.3 seconds", err)

    def test_the_window_is_one_to_366_days(self) -> None:
        teams, members = self.teams({"platform": 3})
        for days in ("0", "367"):
            with self.subTest(days=days), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.module.main(["--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members, set()), "--active-days", days], today=AS_OF)
        code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members, set(members)), "--active-days", "366")
        self.assertEqual((code, self.rows(out)["total"]["active_members"]), (0, "3"))

    def test_github_needs_a_valid_org_and_a_key(self) -> None:
        teams, _ = self.teams({"platform": 3})
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.module.main(["--provider", "github", "--org", "../evil", "--teams-csv", teams], today=AS_OF)
        code, out, err = self.run_main("--provider", "github", "--org", "acme", "--teams-csv", teams, env={})
        self.assertEqual(code, 2)
        self.assertIn("GITHUB_TOKEN", err)

    def test_seat_price_costs_the_seats(self) -> None:
        teams, members = self.teams({"platform": 3})
        code, out, err = self.run_main("--provider", "cursor", "--teams-csv", teams, "--members-csv", self.members_file(members, set()), "--seat-price", "40", "--currency", "USD")
        self.assertEqual(code, 0, err)
        self.assertEqual((self.rows(out)["total"]["seat_cost"], self.rows(out)["total"]["currency"]), ("120", "USD"))


if __name__ == "__main__":
    unittest.main()
