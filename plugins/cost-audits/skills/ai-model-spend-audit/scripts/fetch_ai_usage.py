#!/usr/bin/env python3
"""Read an organization's AI API usage and cost from Anthropic's or OpenAI's admin API and print
them as one normalized CSV on stdout.

    ./scripts/fetch_ai_usage.py --provider anthropic --start 2026-11-01 --end 2026-12-01
    ./scripts/fetch_ai_usage.py --provider openai --start 2026-11-01 --end 2026-12-01

The admin key is read from the environment variable `--key-env` names: ANTHROPIC_ADMIN_KEY or
OPENAI_ADMIN_KEY by default. It is sent only to the provider's own API host, in a header, and is
never printed or written.

Every request is a GET over https to a host in ALLOWED_HOSTS, checked before each request, the first
and every page after it. A redirect is refused, never followed: urllib would send every header, the
key among them, on to the redirect's target. No proxy from the environment is used, and no flag,
argument or environment variable changes a host or the scheme. Only the standard library is used.

Each request times out after 30 seconds; a 429 or a 5xx is retried three times with backoff; a run
stops after 1,000 pages. On an error it exits 1 naming the HTTP status, and the rows already read
are not printed, so a partial CSV is never mistaken for a whole one. A period with no usage prints the
header alone.

Columns: provider, day (UTC), source (`usage` for token counts, `cost` for the provider's cost
report), model, token_type, workspace_or_project, key_id, quantity, cost and currency. A usage row
carries a quantity and no cost; a cost row carries a cost, and a quantity where the provider gives
one. Anthropic reports cost in cents, converted here to dollars.
"""
from __future__ import annotations

import argparse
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
from collections.abc import Iterator

ALLOWED_HOSTS = ("api.anthropic.com", "api.openai.com")
ALLOWED_SCHEMES = ("https",)
BASE_URLS = {"anthropic": "https://api.anthropic.com", "openai": "https://api.openai.com"}
KEY_ENV = {"anthropic": "ANTHROPIC_ADMIN_KEY", "openai": "OPENAI_ADMIN_KEY"}
ANTHROPIC_VERSION = "2026-10-21"
USER_AGENT = "cost-audits/ai-model-spend-audit"
TIMEOUT_SECONDS = 30
RETRIES = 3
MAX_PAGES = 1000
PAGE_BUCKETS = 31
COLUMNS: tuple[str, ...] = ("provider", "day", "source", "model", "token_type", "workspace_or_project", "key_id", "quantity", "cost", "currency")
ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")
CENTS = decimal.Decimal(100)

ANTHROPIC_USAGE = "/v1/organizations/usage_report/messages"
ANTHROPIC_COST = "/v1/organizations/cost_report"
OPENAI_USAGE = "/v1/organization/usage/completions"
OPENAI_COST = "/v1/organization/costs"

# The token counts each usage result carries, as (token type, path into the result).
ANTHROPIC_TOKENS = (
    ("uncached_input_tokens", ("uncached_input_tokens",)),
    ("cache_creation.ephemeral_5m_input_tokens", ("cache_creation", "ephemeral_5m_input_tokens")),
    ("cache_creation.ephemeral_1h_input_tokens", ("cache_creation", "ephemeral_1h_input_tokens")),
    ("cache_read_input_tokens", ("cache_read_input_tokens",)),
    ("output_tokens", ("output_tokens",)),
    ("web_search_requests", ("server_tool_use", "web_search_requests")),
)
OPENAI_TOKENS = ("input_uncached_tokens", "input_cached_tokens", "input_cache_write_tokens", "output_tokens")

# The wait before each retry; a test replaces it so no test waits.
sleep = time.sleep


class FetchError(Exception):
    """A failure the run reports in one line and exits on."""


class RefuseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise FetchError(f"the provider answered with a redirect (HTTP {code}), which is never followed")


# No proxy handler reads the environment, and a redirect raises instead of being followed.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), RefuseRedirect())


def check_url(url: str) -> None:
    """Refuse a URL that is not https to an allowed host, before anything is sent to it."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ALLOWED_SCHEMES or parts.hostname not in ALLOWED_HOSTS or parts.username or parts.password:
        raise FetchError(f"refused a request to {parts.scheme}://{parts.hostname}: only https to {', '.join(ALLOWED_HOSTS)} is allowed")


def fetch_json(url: str, headers: dict[str, str], provider: str, key_env: str) -> dict:
    for attempt in range(RETRIES + 1):
        check_url(url)
        request = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with OPENER.open(request, timeout=TIMEOUT_SECONDS) as response:
                body = json.loads(response.read().decode("utf-8"), parse_float=decimal.Decimal)
        except urllib.error.HTTPError as error:
            status = error.code
            error.close()
            if (status == 429 or status >= 500) and attempt < RETRIES:
                sleep(2**attempt)
                continue
            if status in (401, 403):
                raise FetchError(f"{provider} refused the admin key in {key_env} (HTTP {status})") from None
            raise FetchError(f"{provider} answered HTTP {status}") from None
        except urllib.error.URLError as error:
            raise FetchError(f"could not reach {provider} ({type(error.reason).__name__})") from None
        except TimeoutError:
            raise FetchError(f"{provider} did not answer within {TIMEOUT_SECONDS} seconds") from None
        if not isinstance(body, dict):
            raise FetchError(f"{provider} answered with something other than a JSON object")
        return body
    raise AssertionError("unreachable")


def pages(provider: str, path: str, params: list[tuple[str, str]], headers: dict[str, str], key_env: str) -> Iterator[dict]:
    """Every page of a report, following its cursor; the URL is ours, the cursor only a parameter."""
    cursor = None
    for count in range(MAX_PAGES + 1):
        if count == MAX_PAGES:
            raise FetchError(f"stopped after {MAX_PAGES} pages of {path}; narrow the period")
        query = params + ([("page", cursor)] if cursor else [])
        body = fetch_json(f"{BASE_URLS[provider]}{path}?{urllib.parse.urlencode(query)}", headers, provider, key_env)
        yield body
        if not body.get("has_more"):
            return
        cursor = body.get("next_page")
        if not isinstance(cursor, str) or not cursor:
            raise FetchError(f"{provider} said more pages follow but gave no cursor")


def buckets(body: dict) -> Iterator[tuple[dict, dict]]:
    for bucket in body.get("data") or []:
        if not isinstance(bucket, dict):
            continue
        for result in bucket.get("results") or []:
            if isinstance(result, dict):
                yield bucket, result


def dig(result: dict, path: tuple[str, ...]) -> object:
    value: object = result
    for key in path:
        value = value.get(key) if isinstance(value, dict) else None
    return value


def row(provider: str, day: str, source: str, **values: object) -> dict[str, str]:
    data = {"provider": provider, "day": day, "source": source}
    data.update({key: "" if value is None else str(value) for key, value in values.items()})
    return {column: data.get(column, "") for column in COLUMNS}


def anthropic_rows(start: dt.date, end: dt.date, key: str, key_env: str) -> list[dict[str, str]]:
    headers = {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION, "accept": "application/json", "user-agent": USER_AGENT}
    span = [("starting_at", f"{start.isoformat()}T00:00:00Z"), ("ending_at", f"{end.isoformat()}T00:00:00Z"), ("bucket_width", "1d"), ("limit", str(PAGE_BUCKETS))]
    rows = []
    usage = span + [("group_by[]", "model"), ("group_by[]", "workspace_id"), ("group_by[]", "api_key_id")]
    for body in pages("anthropic", ANTHROPIC_USAGE, usage, headers, key_env):
        for bucket, result in buckets(body):
            for token_type, path in ANTHROPIC_TOKENS:
                quantity = dig(result, path)
                if isinstance(quantity, int) and quantity:
                    rows.append(row("anthropic", str(bucket.get("starting_at", ""))[:10], "usage", model=result.get("model"), token_type=token_type,
                                    workspace_or_project=result.get("workspace_id"), key_id=result.get("api_key_id"), quantity=quantity))
    cost = span + [("group_by[]", "workspace_id"), ("group_by[]", "description")]
    for body in pages("anthropic", ANTHROPIC_COST, cost, headers, key_env):
        for bucket, result in buckets(body):
            amount = decimal.Decimal(str(result.get("amount", "0"))) / CENTS
            rows.append(row("anthropic", str(bucket.get("starting_at", ""))[:10], "cost", model=result.get("model"),
                            token_type=result.get("token_type") or result.get("cost_type"), workspace_or_project=result.get("workspace_id"),
                            cost=format(amount.normalize(), "f"), currency=str(result.get("currency") or "").upper()))
    return rows


def openai_day(bucket: dict) -> str:
    start = bucket.get("start_time")
    return dt.datetime.fromtimestamp(start, dt.timezone.utc).date().isoformat() if isinstance(start, int) else ""


def epoch(day: dt.date) -> str:
    return str(int(dt.datetime.combine(day, dt.time(), dt.timezone.utc).timestamp()))


def openai_rows(start: dt.date, end: dt.date, key: str, key_env: str) -> list[dict[str, str]]:
    headers = {"authorization": f"Bearer {key}", "accept": "application/json", "user-agent": USER_AGENT}
    span = [("start_time", epoch(start)), ("end_time", epoch(end)), ("bucket_width", "1d"), ("limit", str(PAGE_BUCKETS))]
    rows = []
    usage = span + [("group_by", "model"), ("group_by", "project_id"), ("group_by", "api_key_id")]
    for body in pages("openai", OPENAI_USAGE, usage, headers, key_env):
        for bucket, result in buckets(body):
            counts = {name: result.get(name) for name in OPENAI_TOKENS}
            if counts["input_uncached_tokens"] is None and isinstance(result.get("input_tokens"), int):
                counts["input_uncached_tokens"] = result["input_tokens"] - (result.get("input_cached_tokens") or 0) - (result.get("input_cache_write_tokens") or 0)
            for token_type, quantity in counts.items():
                if isinstance(quantity, int) and quantity:
                    rows.append(row("openai", openai_day(bucket), "usage", model=result.get("model"), token_type=token_type,
                                    workspace_or_project=result.get("project_id"), key_id=result.get("api_key_id"), quantity=quantity))
    cost = span + [("group_by", "line_item"), ("group_by", "project_id")]
    for body in pages("openai", OPENAI_COST, cost, headers, key_env):
        for bucket, result in buckets(body):
            raw = result.get("amount")
            amount = raw if isinstance(raw, dict) else {}
            line_item = str(result.get("line_item") or "")
            model, _, token_type = line_item.rpartition(", ")
            rows.append(row("openai", openai_day(bucket), "cost", model=model, token_type=token_type or line_item,
                            workspace_or_project=result.get("project_id"), quantity=result.get("quantity"),
                            cost=format(decimal.Decimal(str(amount.get("value", 0))), "f"), currency=str(amount.get("currency") or "").upper()))
    return rows


FETCHERS = {"anthropic": anthropic_rows, "openai": openai_rows}


def date(text: str) -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date (YYYY-MM-DD)") from None


def env_name(text: str) -> str:
    if not ENV_NAME.match(text):
        raise argparse.ArgumentTypeError(f"{text!r} is not an environment variable name")
    return text


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Read AI API usage and cost from a provider's admin API, read-only, as CSV.")
    parser.add_argument("--provider", required=True, choices=sorted(FETCHERS))
    parser.add_argument("--start", required=True, type=date, help="first day, UTC (YYYY-MM-DD)")
    parser.add_argument("--end", required=True, type=date, help="day after the last, UTC (YYYY-MM-DD)")
    parser.add_argument("--key-env", type=env_name, help="the environment variable holding the admin key (default: ANTHROPIC_ADMIN_KEY or OPENAI_ADMIN_KEY)")
    args = parser.parse_args(argv)
    if args.end <= args.start:
        parser.error("--end must be after --start")
    key_env = args.key_env or KEY_ENV[args.provider]
    key = os.environ.get(key_env, "")
    if not key.strip():
        print(f"fetch_ai_usage: set {key_env} to a {args.provider} admin key; nothing was sent", file=sys.stderr)
        return 2
    try:
        rows = FETCHERS[args.provider](args.start, args.end, key, key_env)
    except FetchError as error:
        print(f"fetch_ai_usage: {redact(str(error), key)}", file=sys.stderr)
        return 1
    except Exception as error:
        # A traceback could carry the key: report the error's type and its redacted message alone.
        print(f"fetch_ai_usage: failed: {type(error).__name__}: {redact(str(error), key)}", file=sys.stderr)
        return 1
    writer = csv.DictWriter(sys.stdout, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted(rows, key=lambda r: tuple(r[c] for c in COLUMNS)))
    return 0


def redact(text: str, key: str) -> str:
    return text.replace(key, "[admin key]") if key else text


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
