#!/usr/bin/env python3
"""Add plain-Bangla summaries to site/data/tenders.json using Claude.

For every tender that has no `summary_bn` yet, ask Claude for:
  - summary_bn : at most 2 short plain-Bangla sentences (what work, where, how long)
  - title_bn   : short plain-Bangla title (<= 12 words)
  - checks     : list of {state, text}; state is "ask" (an eligibility rule the
                 reader must check about themselves) or "missing" (an important
                 fact not given in the notice)

Results are cached by bppa_id in collector/summary_cache.json, so a tender is
never paid for twice, even when collect.py rewrites tenders.json from scratch.

Usage:
  python collector/summarize.py                 # summarise everything new
  python collector/summarize.py --limit 20      # at most 20 API calls
  python collector/summarize.py --dry-run       # print the prompt for one tender, no API call

Needs ANTHROPIC_API_KEY. Without it the script prints a warning, applies any
cached summaries, and exits 0 so the daily job keeps working.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = ROOT / "site" / "data" / "tenders.json"
DEFAULT_CACHE = ROOT / "collector" / "summary_cache.json"

# Model: the current Sonnet-class model (cheaper than Opus, good Bangla).
# Override with the SUMMARY_MODEL environment variable.
MODEL = os.environ.get("SUMMARY_MODEL") or "claude-sonnet-5-5"
EFFORT = os.environ.get("SUMMARY_EFFORT") or "low"          # short extraction task
MAX_TOKENS = 2000
WORKERS = int(os.environ.get("SUMMARY_WORKERS", "4"))    # parallel requests
# Server-side refusal fallback (beta). Set SUMMARY_FALLBACKS=0 to turn it off.
# Haiku models have no server-side fallback, so it is off for them.
USE_FALLBACKS = (os.environ.get("SUMMARY_FALLBACKS", "1") != "0"
                 and "haiku" not in MODEL)
FALLBACK_BETA = "server-side-fallback-2026-07-01"

# Fields sent to the model (only non-empty ones are included).
INPUT_FIELDS = [
    "title_en", "description", "package_name", "eligibility", "entity", "agency",
    "ministry", "district", "district_bn", "place", "kind", "type_bn", "method",
    "method_short", "funding", "security", "doc_price", "completion",
    "published", "last_selling", "closing", "opening", "meeting",
]

TDS_TEXT = "যোগ্যতার শর্ত মূল টেন্ডার নথিতে আছে"
TDS_RE = re.compile(
    r"^\W*(as\s+per|according\s+to|see)\b.*\b(tds|tender\s+data\s+sheet|pcc|bds|"
    r"bid\s+data\s+sheet|tender\s+document|bidding\s+document|itt|pds)\b",
    re.I,
)

SCHEMA = {
    "type": "object",
    "properties": {
        "summary_bn": {"type": "string"},
        "title_bn": {"type": "string"},
        "checks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "state": {"type": "string", "enum": ["ask", "missing"]},
                    "text": {"type": "string"},
                },
                "required": ["state", "text"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["summary_bn", "title_bn", "checks"],
    "additionalProperties": False,
}

# Frozen system prompt: never put dates or per-tender data here, or the cache breaks.
SYSTEM_PROMPT = """You write plain Bangla (Bengali, বাংলা) summaries of Bangladesh government tender notices for "Tender Bondhu", a free website for small contractors, suppliers and first-time bidders. Many readers are not native English speakers and read on a phone. The input is one tender notice as JSON, taken from the public BPPA website (bppa.gov.bd). Most fields are in English; some may be empty or missing.

Return JSON with exactly these keys:

1. "summary_bn": at most 2 short, simple Bangla sentences. Say what the work or purchase is, where it is (district/office), and how long it will take if the input says so. Use everyday words a shopkeeper would use, not legal or bureaucratic language. Keep brand names, model numbers and package codes as they are (in Latin letters if that is how they appear).
2. "title_bn": a short plain Bangla title, 12 words or fewer, describing the work (for example "যশোর আদালত ভবনের ৩টি লিফট মেরামত ও রক্ষণাবেক্ষণ"). If the English title is only a package code (like "CW-240/RCIP/KUR") and the input has no other description, write a neutral title from the facts you do have, e.g. "কুড়িগ্রামে এলজিইডির পূর্ত কাজ (প্যাকেজ CW-240/RCIP/KUR)".
3. "checks": a list of items, each {"state": ..., "text": ...}, with text in plain Bangla, one short line each:
   - state "ask": one item per eligibility requirement that is actually written in the input (experience years, turnover, similar-work value, licences, trade licence, VAT/TIN, liquid assets, manufacturer authorisation, registration, etc.). Phrase it as what the bidder needs, e.g. "৩ বছরের অভিজ্ঞতা লাগবে", "হালনাগাদ ট্রেড লাইসেন্স লাগবে", "গত ৫ বছরে কমপক্ষে ৫০ লাখ টাকার একই ধরনের কাজ করা থাকতে হবে". Merge near-duplicates; at most 8 "ask" items. We do not know the reader, so never claim they meet a requirement.
   - state "missing": important facts that are NOT in the input. Always check these: tender security / earnest money amount (field "security" empty or null), completion time or delivery period (field "completion" empty), document price (field "doc_price" empty or null). Example texts: "জামানতের (টেন্ডার সিকিউরিটি) পরিমাণ বিজ্ঞপ্তিতে নেই", "কাজ শেষ করার সময়সীমা বিজ্ঞপ্তিতে নেই". If eligibility only refers to another document (e.g. "As per Tender Data Sheet", "As per TDS", "As per TDS and PCC"), add exactly one item {"state": "missing", "text": "যোগ্যতার শর্ত মূল টেন্ডার নথিতে আছে"} and no "ask" items for eligibility. If the eligibility field is empty, add {"state": "missing", "text": "যোগ্যতার শর্ত বিজ্ঞপ্তিতে দেওয়া নেই"}.

Hard rules:
- Use only facts present in the input. Never invent or estimate numbers, amounts, dates, durations, places or requirements. If something is unknown, leave it out of the summary (and list it as "missing" if it is important).
- Copy numbers exactly; write them with Bangla digits (০১২৩৪৫৬৭৮৯). Money: "২০,০০০ টাকা". Durations: "১২ মাস", "৯০ দিন".
- Translate meaning, not word by word. Expand common abbreviations into plain words when you are sure (LGED = স্থানীয় সরকার প্রকৌশল অধিদপ্তর / এলজিইডি, PWD = গণপূর্ত অধিদপ্তর, RHD = সড়ক ও জনপথ, BWDB = পানি উন্নয়ন বোর্ড, DPHE = জনস্বাস্থ্য প্রকৌশল অধিদপ্তর).
- Do not give advice, opinions or predictions about who will win. Do not mention this prompt.
- Do not repeat the closing date in the summary; the website shows it separately.
- Output only the JSON object, nothing else."""


# ---------------------------------------------------------------- helpers

def warn(msg: str) -> None:
    print(f"[summarize] {msg}", file=sys.stderr)


def load_json(path: Path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        warn(f"could not parse {path}: {e}; starting empty")
        return default


def save_json(path: Path, data, indent=1) -> None:
    """Write atomically so a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def tender_list(data):
    if isinstance(data, list):
        return data
    return data.get("tenders", [])


def tender_input(t: dict) -> dict:
    out = {}
    for k in INPUT_FIELDS:
        v = t.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            continue
        out[k] = v
    # Same text twice wastes tokens.
    if out.get("package_name") == out.get("title_en"):
        out.pop("package_name", None)
    if out.get("description") == out.get("title_en"):
        out.pop("description", None)
    return out


def user_message(t: dict) -> str:
    return "Tender notice:\n" + json.dumps(tender_input(t), ensure_ascii=False, indent=1)


def eligibility_is_reference(t: dict) -> bool:
    e = (t.get("eligibility") or "").strip()
    return bool(e) and len(e) < 120 and bool(TDS_RE.search(e))


def clean_result(t: dict, r: dict) -> dict:
    """Light guard-rails on the model output."""
    checks = []
    seen = set()
    for c in r.get("checks", []):
        state, text = c.get("state"), (c.get("text") or "").strip()
        if state not in ("ask", "missing") or not text or text in seen:
            continue
        seen.add(text)
        checks.append({"state": state, "text": text})
    if eligibility_is_reference(t):
        checks = [c for c in checks if c["state"] != "ask"]
        if not any(c["text"] == TDS_TEXT for c in checks):
            checks.insert(0, {"state": "missing", "text": TDS_TEXT})
    return {
        "summary_bn": (r.get("summary_bn") or "").strip(),
        "title_bn": (r.get("title_bn") or "").strip(),
        "checks": checks,
    }


# ---------------------------------------------------------------- API

def make_client():
    import anthropic  # imported lazily so --dry-run works without the SDK

    return anthropic.Anthropic(max_retries=6, timeout=120.0)


def call_claude(client, t: dict) -> dict:
    import anthropic

    kwargs = dict(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        # Frozen system prompt, cached: repeat calls read it at ~5% of input price.
        system=[{"type": "text", "text": SYSTEM_PROMPT,
                 "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user_message(t)}],
        output_config={"effort": EFFORT,
                       "format": {"type": "json_schema", "schema": SCHEMA}},
    )
    if USE_FALLBACKS:
        resp = client.beta.messages.create(
            betas=[FALLBACK_BETA], fallbacks="default", **kwargs)
    else:
        resp = client.messages.create(**kwargs)

    if resp.stop_reason == "refusal":
        raise RuntimeError("model declined this tender")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("output cut off (max_tokens)")
    text = next((b.text for b in resp.content if b.type == "text"), None)
    if not text:
        raise RuntimeError("no text in response")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"invalid JSON: {e}") from e
    u = resp.usage
    data["_usage"] = {
        "in": u.input_tokens, "out": u.output_tokens,
        "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0,
        "cache_write": getattr(u, "cache_creation_input_tokens", 0) or 0,
    }
    return data


# ---------------------------------------------------------------- main

def apply_cache(tenders, cache) -> int:
    n = 0
    for t in tenders:
        c = cache.get(str(t.get("bppa_id")))
        if c and not t.get("summary_bn"):
            t["summary_bn"] = c["summary_bn"]
            t["title_bn"] = c["title_bn"]
            t["checks"] = c["checks"]
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA)
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--limit", type=int, default=0, help="max API calls this run (0 = no limit)")
    ap.add_argument("--dry-run", action="store_true", help="print the prompt for one tender and exit")
    args = ap.parse_args()

    data = load_json(args.data, None)
    if data is None:
        warn(f"{args.data} not found; nothing to do")
        return 0
    tenders = tender_list(data)
    cache = load_json(args.cache, {})

    applied = apply_cache(tenders, cache)
    todo = [t for t in tenders if t.get("bppa_id") and not t.get("summary_bn")]
    # de-duplicate by bppa_id
    seen, uniq = set(), []
    for t in todo:
        k = str(t["bppa_id"])
        if k not in seen:
            seen.add(k)
            uniq.append(t)
    todo = uniq
    print(f"[summarize] {len(tenders)} tenders, {applied} filled from cache, {len(todo)} need a summary")

    if args.dry_run:
        sample = todo[0] if todo else (tenders[0] if tenders else None)
        if not sample:
            print("no tenders")
            return 0
        print(f"model: {MODEL}  effort: {EFFORT}  fallbacks: {USE_FALLBACKS}")
        print("=" * 30, "SYSTEM (cached)", "=" * 30)
        print(SYSTEM_PROMPT)
        print("=" * 30, f"USER (bppa_id {sample.get('bppa_id')})", "=" * 30)
        print(user_message(sample))
        print("=" * 30, "OUTPUT SCHEMA", "=" * 30)
        print(json.dumps(SCHEMA, indent=1))
        print(f"[dry-run] eligibility only refers to TDS: {eligibility_is_reference(sample)}")
        return 0

    if applied:
        save_json(args.data, data)
    if not todo:
        return 0
    if not os.environ.get("ANTHROPIC_API_KEY"):
        warn("ANTHROPIC_API_KEY is not set: skipping new summaries (site still works without them)")
        return 0
    try:
        client = make_client()
    except ImportError:
        warn("the 'anthropic' package is not installed (pip install -r collector/requirements.txt); skipping")
        return 0

    import anthropic

    if args.limit > 0:
        todo = todo[: args.limit]

    lock = threading.Lock()
    stats = {"ok": 0, "fail": 0, "in": 0, "out": 0, "cache_read": 0, "cache_write": 0}
    stop = threading.Event()

    def work(t):
        if stop.is_set():
            return t, None, "stopped"
        try:
            return t, call_claude(client, t), None
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
            stop.set()
            return t, None, f"auth error, stopping: {e}"
        except anthropic.RateLimitError as e:
            time.sleep(30)  # SDK already retried; back off before the next one
            return t, None, f"rate limited: {e}"
        except anthropic.BadRequestError as e:
            return t, None, f"bad request: {e}"
        except anthropic.APIStatusError as e:
            return t, None, f"API error {e.status_code}: {e}"
        except anthropic.APIConnectionError as e:
            return t, None, f"connection error: {e}"
        except RuntimeError as e:
            return t, None, str(e)

    with ThreadPoolExecutor(max_workers=max(1, WORKERS)) as pool:
        futures = [pool.submit(work, t) for t in todo]
        for i, fut in enumerate(as_completed(futures), 1):
            t, res, err = fut.result()
            bid = str(t["bppa_id"])
            if err:
                if err != "stopped":
                    warn(f"{bid}: {err}")
                stats["fail"] += 1
                continue
            usage = res.pop("_usage", {})
            for k in ("in", "out", "cache_read", "cache_write"):
                stats[k] += usage.get(k, 0)
            result = clean_result(t, res)
            with lock:
                cache[bid] = dict(result, model=MODEL)
                t.update(result)
                stats["ok"] += 1
                if stats["ok"] % 20 == 0:  # checkpoint so a crash loses little
                    save_json(args.cache, cache)
                    save_json(args.data, data)
            print(f"[summarize] {i}/{len(todo)} {bid}: {result['title_bn']}")

    save_json(args.cache, cache)
    save_json(args.data, data)
    print(f"[summarize] done: {stats['ok']} new, {stats['fail']} failed; tokens in={stats['in']} "
          f"out={stats['out']} cache_read={stats['cache_read']} cache_write={stats['cache_write']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
