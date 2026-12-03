"""Tender Bondhu collector.

Reads the public tender notices on bppa.gov.bd (no login, no captcha),
politely (one request at a time, a pause between requests), and writes
site/data/tenders.json for the website.

Usage:  python3 collector/collect.py --pages 3          # writes site/data/tenders.json
        (runs collector/normalize.py's step at the end; --no-normalize to skip)
"""
import argparse, datetime as dt, html, json, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import normalize  # noqa: E402  (same folder, stdlib only)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BASE = "https://www.bppa.gov.bd"
KINDS = {  # list page -> our work type
    "works": "/advertisement-notices/advertisement-works.html",
    "goods": "/advertisement-notices/advertisement-goods.html",
    "services": "/advertisement-notices/advertisement-services.html",
    "physical": "/advertisement-notices/advertisement-physical-service.html",
}
UA = "TenderBondhu/0.1 (free public-interest tender alerts in Bangla)"
PAUSE = 2.0  # seconds between requests


def get(path):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode("utf-8", "ignore")
    time.sleep(PAUSE)
    return body


def text(s):
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t\r\f\v]+", " ", html.unescape(s)).strip()


def parse_list(page_html):
    rows = []
    for tr in re.findall(r'<tr id="index_\d+">(.*?)</tr>', page_html, re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if len(tds) < 6:
            continue
        link = re.search(r'href="([^"]+details-(\d+)\.html)"', tds[1])
        if not link:
            continue
        title_ref = [l.strip() for l in text(tds[1]).split("\n") if l.strip()]
        rows.append({
            "detail_path": link.group(1),
            "bppa_id": link.group(2),
            "title_en": title_ref[0] if len(title_ref) > 1 else "",
            "ref": title_ref[-1] if title_ref else "",
            "entity": text(tds[2]),
            "place": text(tds[5]),
        })
    return rows


def clean(s):
    s = re.sub(r"<br\s*/?>", "\n", s or "")
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    s = re.sub(r"[ \t\r\f\v\xa0]+", " ", s)
    return "\n".join(l.strip() for l in s.split("\n") if l.strip())


def label_key(s):
    return re.sub(r"\s+", " ", clean(s).replace("\n", " ")).strip(" :").lower()


def kv_pairs(page_html):
    """All '<th>Label</th><th>:</th><td>value</td>' rows, in page order."""
    return [(label_key(a), clean(b)) for a, b in re.findall(
        r"<th[^>]*>([^<]*)</th>\s*<th[^>]*>\s*:\s*</th>\s*<td[^>]*>(.*?)</td>", page_html, re.S)]


def pick(kv, *patterns):
    """First non-empty value whose label equals (or regex-matches) one of the patterns."""
    for p in patterns:
        for k, v in kv:
            if v and (k == p.lower() or (p.startswith("^") and re.search(p, k))):
                return v
    return ""


def tables(page_html):
    """Data tables with a <thead>: list of (headers, rows)."""
    out = []
    for tb in re.findall(r"<thead>(.*?)</tbody>", page_html, re.S):
        head, _, body = tb.partition("</thead>")
        hs = [label_key(h) for h in re.findall(r"<th[^>]*>(.*?)</th>", head, re.S)]
        rows = [[clean(c).replace("\n", " ") for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S)]
        out.append((hs, [r for r in rows if any(r)]))
    return out


MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_date(s):
    """'10/12/2026 12:00 PM', '30/12/2026 12:00 P.M. (Noon)', '28/12/2026 12:00 hours' -> ISO local."""
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2})[:.](\d{2})\s*([AaPp])?\.?\s*[Mm]?)?", s or "")
    if not m:
        m2 = re.search(r"(\d{1,2})-([A-Za-z]{3})[a-z]*-?(\d{4})", s or "")
        if m2 and m2.group(2).lower() in MONTHS:
            return f"{m2.group(3)}-{MONTHS[m2.group(2).lower()]:02d}-{int(m2.group(1)):02d}T00:00"
        return None
    d, mo, y, hh, mm, ap = m.groups()
    h = int(hh or 0)
    ap = (ap or "").upper()
    if ap == "P" and h != 12:
        h += 12
    if ap == "A" and h == 12:
        h = 0
    if not (1 <= int(mo) <= 12 and 1 <= int(d) <= 31 and h < 24):
        return None
    return f"{y}-{int(mo):02d}-{int(d):02d}T{h:02d}:{int(mm or 0):02d}"


def num(s):
    m = re.search(r"[\d,]+(?:\.\d+)?", s or "")
    return float(m.group(0).replace(",", "")) if m else None


def money(s):
    """'20000.00' / 'Tk 20,000' / 'USD 22,000.00' -> (amount, currency); dates and text -> (None, '')."""
    s = (s or "").strip().rstrip("/-").strip()
    m = re.fullmatch(r"(?i)(BDT|TK\.?|Taka|USD|US\$|EUR|€|\$)?\s*([\d,]+(?:\.\d+)?)\s*(BDT|TK\.?|Taka|USD)?", s)
    if not m:
        return None, ""
    v = float(m.group(2).replace(",", ""))
    if v < 100:  # lot numbers / junk, not a security amount
        return None, ""
    cur = (m.group(1) or m.group(3) or "BDT").upper().rstrip(".")
    cur = {"TK": "BDT", "TAKA": "BDT", "US$": "USD", "$": "USD", "€": "EUR"}.get(cur, cur)
    return v, cur


def parse_detail(page_html):
    page_html = re.sub(r"<!--.*?-->", "", page_html, flags=re.S)  # page keeps old rows in comments
    kv = kv_pairs(page_html)
    inv = re.search(r"Invitation for\s*<b>(.*?)</b>", page_html, re.S)
    invitation = clean(inv.group(1)) if inv else ""
    sub_method = pick(kv, "Procurement Sub-Method")
    method = pick(kv, "Procurement Method")
    if not method and "expression" in invitation.lower():
        method = "EOI" + (f" - {sub_method}" if sub_method else "")
    elif not method and "proposal" in invitation.lower():
        method = "RFP" + (f" - {sub_method}" if sub_method else "")
    elif not method:
        method = sub_method
    out = {
        "invitation": invitation,  # Tender / Pre-qualification / Request for Expressions of Interest ...
        "ministry": pick(kv, "Ministry/Division"),
        "agency": pick(kv, "Agency"),
        "district": pick(kv, "Procuring Entity District"),
        "method": method,
        "sub_method": sub_method,
        "selection_of": pick(kv, "Expression of Interest for Selection of", "^selection of$"),
        "funding": pick(kv, "Budget and Source of Funds"),
        "dev_partner": pick(kv, "Development Partner", "Development Partners"),
        "package_name": pick(kv, "Tender Package Name", "Title Of Service", "^package name", "^title of"),
        "published": parse_date(pick(kv, "^publication date$", "^tender publication date",
                                     "^pre-qualification publication date", "^eoi publication date",
                                     "^publication date", "^date$")),
        "last_selling": parse_date(pick(kv, "^.*last selling date")),
        "closing": parse_date(pick(kv, "^tender closing date", "^pre-qualification closing date",
                                   "^eoi closing date", "^proposal closing date", "^closing date")),
        "opening": parse_date(pick(kv, "^.*opening date")),
        "doc_price": num(pick(kv, "^.*document price")),
        "eligibility": pick(kv, "^eligibility of", "Experience, Resources and Delivery Capacity Required"),
        "description": pick(kv, "^brief description of goods or works", "^brief description of assignment",
                            "^brief description"),
        "contact": pick(kv, "^contact details"),
        "foreign_association": pick(kv, "^association with foreign firms"),
    }
    meeting = pick(kv, "^place/date/time of")
    if meeting and re.search(r"Date:\s*\d", meeting):
        out["meeting"] = meeting.replace("\n", " ")
    # lot table (works/goods/physical) or EOI detail table (services)
    out["security"], out["security_currency"], out["completion"], out["lots"] = None, "", "", 0
    for hs, rows in tables(page_html):
        if not rows or not any(h.startswith("completion") or h == "security amount" for h in hs):
            continue
        out["lots"] = len(rows)
        col = lambda name: next((i for i, h in enumerate(hs) if h.startswith(name)), None)
        si, ci, st = col("security amount"), col("completion"), col("start date")
        for r in rows:  # first lot that has a usable value
            if si is not None and si < len(r) and out["security"] is None:
                out["security"], out["security_currency"] = money(r[si])
            if ci is not None and ci < len(r) and not out["completion"] and r[ci] not in ("-", ""):
                out["completion"] = r[ci]
            if st is not None and st < len(r) and r[st] and not out.get("start"):
                out["start"] = r[st]
        break
    return out


def pick_title(t):
    """Readable English title: package name, list title or description, skipping bare codes/IDs."""
    words = lambda x: len(re.findall(r"[A-Za-z]{3,}", x or ""))
    desc = [l for l in (t.get("description") or "").split("\n") if l.strip() and l != t.get("package_name")]
    cands = [t.get("package_name"), t.get("list_title"), desc[0] if desc else ""]
    cands = [re.sub(r"\s+", " ", c).strip() for c in cands if c and c.strip()]
    cands = [c for c in cands if c != t.get("ref")]
    best = next((c for c in cands if words(c) >= 3), None) or next((c for c in cands if words(c)), None)
    best = best or t.get("ref") or ""
    if len(best) > 220:
        best = best[:220].rsplit(" ", 1)[0] + "…"
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=2, help="list pages per kind (10 tenders each)")
    ap.add_argument("--out", default=os.path.join(ROOT, "site", "data", "tenders.json"))
    ap.add_argument("--no-normalize", action="store_true", help="skip collector/normalize.py step")
    args = ap.parse_args()

    tenders, seen = [], set()
    for kind, path in KINDS.items():
        for p in range(args.pages):
            try:
                rows = parse_list(get(f"{path}?page={p}"))
            except Exception as e:  # keep going if one page fails
                print(f"list {kind} p{p}: {e}", file=sys.stderr)
                continue
            for r in rows:
                if r["bppa_id"] in seen:
                    continue
                seen.add(r["bppa_id"])
                try:
                    d = parse_detail(get(r["detail_path"]))
                except Exception as e:
                    print(f"detail {r['bppa_id']}: {e}", file=sys.stderr)
                    continue
                t = {**r, **d, "kind": kind, "source": BASE + r["detail_path"]}
                t["list_title"] = r["title_en"]
                t["title_en"] = pick_title(t)
                tenders.append(t)
                print(f"ok {kind} {r['bppa_id']} {t['title_en'][:60]}", file=sys.stderr)

    data = {"sample": False, "source": "bppa.gov.bd",
            "updated": dt.datetime.now(dt.timezone(dt.timedelta(hours=6))).strftime("%Y-%m-%dT%H:%M"),
            "tenders": tenders}
    if not args.no_normalize:  # adds district_bn, type, method_short, scope, closing_ts, status
        normalize.normalize_data(data)
        print(normalize.coverage(tenders), file=sys.stderr)
    normalize.write_json(args.out, data)
    print(f"wrote {len(tenders)} tenders to {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
