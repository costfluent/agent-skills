#!/usr/bin/env python3
"""fetch_ai_usage.py against a local fake of each provider's admin API.

The fake serves plain http on 127.0.0.1, so each test points the script's base URLs, allowed hosts
and allowed schemes at it, and replaces its sleep; the refusals are also tested with those constants
as shipped. The fake key is a plain word, so a secret scanner has nothing to find.
"""
from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import json
import threading
import time
import unittest
import urllib.parse
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "ai-model-spend-audit" / "scripts" / "fetch_ai_usage.py"
KEY = "plainwordadminkey"


def load() -> Any:
    spec = importlib.util.spec_from_file_location("fetch_ai_usage", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


Reply = tuple[int, dict[str, str], object]


class Fake:
    """An HTTP server answering each request with `answer(path, query)` and recording it."""

    def __init__(self, answer: Callable[[str, dict[str, list[str]]], Reply], delay: float = 0.0) -> None:
        self.answer = answer
        self.requests: list[tuple[str, str, dict[str, list[str]], dict[str, str]]] = []
        # Each request's body, in the order of `requests`; an answer reads the last one.
        self.bodies: list[bytes] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def handle_any(self) -> None:
                parts = urllib.parse.urlsplit(self.path)
                query = urllib.parse.parse_qs(parts.query)
                fake.requests.append((self.command, parts.path, query, {k.lower(): v for k, v in self.headers.items()}))
                fake.bodies.append(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                status, headers, body = fake.answer(parts.path, query)
                time.sleep(delay)
                data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = do_DELETE = handle_any

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        # A delayed answer may find its client gone; that is the point of the delay, not an error.
        self.server.handle_error = lambda request, address: None
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def __enter__(self) -> Fake:
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()


def page(buckets: list[dict], has_more: bool = False, next_page: str | None = None) -> dict:
    return {"data": buckets, "has_more": has_more, "next_page": next_page}


def anthropic_usage(day: str, results: list[dict]) -> dict:
    return {"starting_at": f"{day}T00:00:00Z", "ending_at": f"{day}T23:59:59Z", "results": results}


USAGE_RESULT = {
    "model": "claude-sonnet-4-5",
    "workspace_id": "wrkspc_alpha",
    "api_key_id": "apikey_one",
    "uncached_input_tokens": 1000,
    "cache_creation": {"ephemeral_5m_input_tokens": 200, "ephemeral_1h_input_tokens": 0},
    "cache_read_input_tokens": 3000,
    "output_tokens": 400,
    "server_tool_use": {"web_search_requests": 2},
}
COST_RESULT = {"amount": "123.45", "currency": "USD", "model": "claude-sonnet-4-5", "token_type": "output_tokens", "cost_type": "tokens", "workspace_id": "wrkspc_alpha"}


class FetchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.module = load()
        self.sleeps: list[float] = []
        self.module.sleep = self.sleeps.append

    @contextlib.contextmanager
    def serving(self, answer: Callable[[str, dict[str, list[str]]], Reply]) -> Iterator[Fake]:
        with Fake(answer) as fake:
            self.module.BASE_URLS = {"anthropic": fake.url, "openai": fake.url}
            self.module.ALLOWED_HOSTS = ("127.0.0.1",)
            self.module.ALLOWED_SCHEMES = ("http",)
            yield fake

    def run_main(self, *argv: str, env: dict[str, str] | None = None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        environment = {"ANTHROPIC_ADMIN_KEY": KEY, "OPENAI_ADMIN_KEY": KEY} if env is None else env
        with mock.patch.dict("os.environ", environment, clear=True), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.module.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def anthropic(self, *extra: str, env: dict[str, str] | None = None) -> tuple[int, str, str]:
        return self.run_main("--provider", "anthropic", "--start", "2026-11-01", "--end", "2026-11-04", *extra, env=env)

    def rows(self, out: str) -> list[dict[str, str]]:
        return list(csv.DictReader(io.StringIO(out)))

    def assert_no_key(self, *texts: str) -> None:
        for text in texts:
            self.assertNotIn(KEY, text)

    def test_pages_are_followed_to_the_last_and_normalized(self) -> None:
        def answer(path: str, query: dict[str, list[str]]) -> Reply:
            if path.endswith("usage_report/messages"):
                cursor = query.get("page", [None])[0]
                following = {None: "p2", "p2": "p3", "p3": None}[cursor]
                day = {None: "2026-11-01", "p2": "2026-11-02", "p3": "2026-11-03"}[cursor]
                return 200, {}, page([anthropic_usage(day, [USAGE_RESULT])], following is not None, following)
            return 200, {}, page([anthropic_usage("2026-11-01", [COST_RESULT, {"amount": "50", "currency": "USD", "cost_type": "web_search", "workspace_id": None}])])

        with self.serving(answer) as fake:
            code, out, err = self.anthropic()
        self.assertEqual(code, 0, err)
        usage = [r for r in self.rows(out) if r["source"] == "usage"]
        self.assertEqual(sorted({r["day"] for r in usage}), ["2026-11-01", "2026-11-02", "2026-11-03"])
        self.assertEqual(len(usage), 3 * 5, "five non-zero token types a day; a zero count is no row")
        self.assertEqual([q.get("page") for _, p, q, _ in fake.requests if p.endswith("messages")], [None, ["p2"], ["p3"]])
        first = next(r for r in usage if r["token_type"] == "cache_read_input_tokens")
        self.assertEqual((first["model"], first["workspace_or_project"], first["key_id"], first["quantity"], first["cost"]), ("claude-sonnet-4-5", "wrkspc_alpha", "apikey_one", "3000", ""))
        cost = [r for r in self.rows(out) if r["source"] == "cost"]
        self.assertEqual({(r["token_type"], r["cost"], r["currency"]) for r in cost}, {("output_tokens", "1.2345", "USD"), ("web_search", "0.5", "USD")})

    def test_the_header_is_the_normalized_columns(self) -> None:
        with self.serving(lambda path, query: (200, {}, page([anthropic_usage("2026-11-01", [USAGE_RESULT])]))):
            code, out, err = self.anthropic()
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines()[0], "provider,day,source,model,token_type,workspace_or_project,key_id,quantity,cost,currency")

    def test_an_empty_period_prints_the_header_alone(self) -> None:
        with self.serving(lambda path, query: (200, {}, page([anthropic_usage("2026-11-01", [])]))):
            code, out, err = self.anthropic()
        self.assertEqual((code, out.splitlines()), (0, ["provider,day,source,model,token_type,workspace_or_project,key_id,quantity,cost,currency"]), err)

    def test_every_request_is_a_get_carrying_the_key_in_its_header_only(self) -> None:
        with self.serving(lambda path, query: (200, {}, page([anthropic_usage("2026-11-01", [USAGE_RESULT])]))) as fake:
            code, out, err = self.anthropic()
        self.assertEqual(code, 0, err)
        self.assertEqual({method for method, *_ in fake.requests}, {"GET"})
        for _, path, query, headers in fake.requests:
            self.assertEqual((headers.get("x-api-key"), headers.get("anthropic-version")), (KEY, self.module.ANTHROPIC_VERSION))
            self.assertNotIn(KEY, path + json.dumps(query))
        self.assert_no_key(out, err)

    def test_openai_sends_a_bearer_key_and_normalizes_tokens_and_costs(self) -> None:
        usage = {"start_time": 1761955200, "results": [{"model": "gpt-5", "project_id": "proj_a", "api_key_id": "key_a", "input_tokens": 900, "input_cached_tokens": 300, "input_cache_write_tokens": 100, "output_tokens": 50}]}
        costs = {"start_time": 1761955200, "results": [{"amount": {"value": 0.06, "currency": "usd"}, "line_item": "gpt-5, input", "project_id": "proj_a", "quantity": 900}]}

        def answer(path: str, query: dict[str, list[str]]) -> Reply:
            return 200, {}, page([usage if path.endswith("completions") else costs])

        with self.serving(answer) as fake:
            code, out, err = self.run_main("--provider", "openai", "--start", "2025-11-01", "--end", "2025-11-02")
        self.assertEqual(code, 0, err)
        self.assertEqual({headers.get("authorization") for *_, headers in fake.requests}, {f"Bearer {KEY}"})
        self.assertEqual(fake.requests[0][2]["group_by"], ["model", "project_id", "api_key_id"])
        rows = self.rows(out)
        tokens = {r["token_type"]: r["quantity"] for r in rows if r["source"] == "usage"}
        self.assertEqual(tokens, {"input_uncached_tokens": "500", "input_cached_tokens": "300", "input_cache_write_tokens": "100", "output_tokens": "50"})
        cost = next(r for r in rows if r["source"] == "cost")
        self.assertEqual((cost["day"], cost["model"], cost["token_type"], cost["cost"], cost["currency"], cost["quantity"]), ("2025-11-01", "gpt-5", "input", "0.06", "USD", "900"))
        self.assert_no_key(out, err)

    def test_a_refused_key_fails_naming_the_status_and_never_the_key(self) -> None:
        for status in (401, 403):
            with self.subTest(status=status), self.serving(lambda path, query: (status, {}, {"error": {"message": f"bad key {KEY}"}})):
                code, out, err = self.anthropic()
            self.assertEqual(code, 1)
            self.assertIn(f"HTTP {status}", err)
            self.assertIn("ANTHROPIC_ADMIN_KEY", err)
            self.assertEqual(out, "")
            self.assert_no_key(out, err)

    def test_an_unexpected_error_reports_its_type_with_the_key_redacted(self) -> None:
        def broken(*args: object) -> list:
            raise ValueError(f"something held {KEY}")

        with self.serving(lambda path, query: (200, {}, page([]))):
            self.module.FETCHERS = {"anthropic": broken, "openai": broken}
            code, out, err = self.anthropic()
        self.assertEqual(code, 1)
        self.assertIn("ValueError", err)
        self.assertNotIn("Traceback", err)
        self.assert_no_key(out, err)

    def test_a_body_that_is_not_json_fails_without_the_key(self) -> None:
        with self.serving(lambda path, query: (200, {}, f"<html>{KEY}</html>")):
            code, out, err = self.anthropic()
        self.assertEqual(code, 1)
        self.assert_no_key(out, err)

    def test_a_429_is_retried_with_backoff_and_no_real_wait(self) -> None:
        calls = []

        def answer(path: str, query: dict[str, list[str]]) -> Reply:
            calls.append(path)
            if len(calls) == 1:
                return 429, {}, {}
            return 200, {}, page([])

        with self.serving(answer):
            code, out, err = self.anthropic()
        self.assertEqual(code, 0, err)
        self.assertEqual(self.sleeps, [1])

    def test_a_5xx_is_retried_three_times_then_fails_naming_it(self) -> None:
        with self.serving(lambda path, query: (503, {}, {})) as fake:
            code, out, err = self.anthropic()
        self.assertEqual(code, 1)
        self.assertIn("HTTP 503", err)
        self.assertEqual(self.sleeps, [1, 2, 4])
        self.assertEqual(len(fake.requests), 4)

    def test_a_run_stops_at_the_page_cap(self) -> None:
        self.module.MAX_PAGES = 3
        with self.serving(lambda path, query: (200, {}, page([], True, "again"))) as fake:
            code, out, err = self.anthropic()
        self.assertEqual(code, 1)
        self.assertIn("stopped after 3 pages", err)
        self.assertEqual(len(fake.requests), 3)
        self.assertEqual(out, "")

    def test_a_redirect_is_never_followed(self) -> None:
        with Fake(lambda path, query: (200, {}, page([]))) as target:
            moved = {"Location": f"http://localhost:{target.server.server_address[1]}/v1/organizations/usage_report/messages"}
            with self.serving(lambda path, query: (302, moved, {})):
                self.module.ALLOWED_HOSTS = ("127.0.0.1", "localhost")
                code, out, err = self.anthropic()
            self.assertEqual(code, 1)
            self.assertIn("redirect", err)
            self.assertEqual(target.requests, [])
            self.assert_no_key(out, err)

    def test_a_proxy_in_the_environment_is_never_used(self) -> None:
        closed = "http://127.0.0.1:9"
        proxies = {"http_proxy": closed, "https_proxy": closed, "all_proxy": closed, "HTTPS_PROXY": closed}
        # urllib reads the proxies when the opener is built, at load.
        with mock.patch.dict("os.environ", proxies):
            self.module = load()
        self.module.sleep = self.sleeps.append
        with self.serving(lambda path, query: (200, {}, page([]))) as fake:
            code, out, err = self.anthropic(env={"ANTHROPIC_ADMIN_KEY": KEY, **proxies})
        self.assertEqual(code, 0, err)
        self.assertEqual(len(fake.requests), 2)

    def test_a_request_that_does_not_answer_in_time_fails(self) -> None:
        self.assertEqual(self.module.TIMEOUT_SECONDS, 30)
        self.module.TIMEOUT_SECONDS = 0.3
        with Fake(lambda path, query: (200, {}, page([])), delay=2) as fake:
            self.module.BASE_URLS = {"anthropic": fake.url, "openai": fake.url}
            self.module.ALLOWED_HOSTS = ("127.0.0.1",)
            self.module.ALLOWED_SCHEMES = ("http",)
            code, out, err = self.anthropic()
        self.assertEqual(code, 1)
        self.assertIn("did not answer within 0.3 seconds", err)
        self.assert_no_key(out, err)

    def test_the_shipped_constants_refuse_plain_http_and_other_hosts(self) -> None:
        module = load()
        module.check_url("https://api.anthropic.com/v1/organizations/cost_report")
        module.check_url("https://api.openai.com/v1/organization/costs")
        for url in (
            "http://api.anthropic.com/v1/organizations/cost_report",
            "https://example.test/v1/organization/costs",
            "https://api.openai.com.example.test/v1/organization/costs",
            "https://user@api.openai.com/v1/organization/costs",
            "http://127.0.0.1:8080/v1/organization/costs",
        ):
            with self.subTest(url=url), self.assertRaises(module.FetchError):
                module.check_url(url)
        self.assertEqual(module.ALLOWED_HOSTS, ("api.anthropic.com", "api.openai.com"))
        self.assertEqual(set(module.BASE_URLS.values()), {"https://api.anthropic.com", "https://api.openai.com"})

    def test_no_request_leaves_with_the_shipped_constants_off_the_allowlist(self) -> None:
        with Fake(lambda path, query: (200, {}, page([]))) as fake:
            self.module.BASE_URLS = {"anthropic": fake.url, "openai": fake.url}
            code, out, err = self.anthropic()
        self.assertEqual(code, 1)
        self.assertIn("refused a request", err)
        self.assertEqual(fake.requests, [])

    def test_a_missing_key_sends_nothing(self) -> None:
        with self.serving(lambda path, query: (200, {}, page([]))) as fake:
            code, out, err = self.anthropic(env={})
            self.assertEqual(code, 2)
            self.assertIn("ANTHROPIC_ADMIN_KEY", err)
            code, out, err = self.anthropic("--key-env", "MY_KEY", env={"MY_KEY": KEY})
            self.assertEqual(code, 0, err)
        self.assertEqual(len(fake.requests), 2)

    def test_no_argument_moves_the_host(self) -> None:
        for argv in (["--base-url", "https://example.test"], ["--host", "example.test"], ["--key-env", "lower-case"]):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.module.main(["--provider", "openai", "--start", "2026-11-01", "--end", "2026-11-02", *argv])


if __name__ == "__main__":
    unittest.main()
