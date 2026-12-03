#!/usr/bin/env python3
"""Add Bangla-friendly derived fields to site/data/tenders.json (stdlib only).

Adds per tender (all existing fields are kept):
  district_bn, division_bn   Bangla district/division ("" if unknown)
  type, type_bn              road|building|water|electric|supply|it|service|consult|transport|other
  method_short, method_bn    OTM|LTM|RFQ|TSTM|OSTETM|RFP|EOI|DPM|other + short Bangla meaning
  scope                      "NCT" | "ICT" | ""
  closing_ts                 ISO 8601 with +06:00 (Asia/Dhaka), or "" if no closing date
  status                     "open" | "closed" | "unknown" (no closing date)

collect.py calls normalize_data() before writing, so a normal run needs nothing more.
To re-run on an existing file:
  python3 collector/normalize.py                      # site/data/tenders.json in place
  python3 collector/normalize.py --in a.json --out b.json
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
from collections import Counter

DHAKA = dt.timezone(dt.timedelta(hours=6))  # Bangladesh has no DST
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(ROOT, "site", "data", "tenders.json")

# ---------------------------------------------------------------- districts
# division_bn -> [(official English name, Bangla, [spelling variants])]
DIVISIONS = {
    "ঢাকা": [
        ("Dhaka", "ঢাকা", []), ("Faridpur", "ফরিদপুর", []), ("Gazipur", "গাজীপুর", []),
        ("Gopalganj", "গোপালগঞ্জ", []), ("Kishoreganj", "কিশোরগঞ্জ", ["Kishorganj"]),
        ("Madaripur", "মাদারীপুর", []), ("Manikganj", "মানিকগঞ্জ", []),
        ("Munshiganj", "মুন্সিগঞ্জ", ["Munsiganj"]), ("Narayanganj", "নারায়ণগঞ্জ", ["Naraynganj"]),
        ("Narsingdi", "নরসিংদী", ["Narshingdi", "Narsinghdi", "Narsindi"]),
        ("Rajbari", "রাজবাড়ী", []), ("Shariatpur", "শরীয়তপুর", ["Sariatpur"]),
        ("Tangail", "টাঙ্গাইল", []),
    ],
    "চট্টগ্রাম": [
        ("Bandarban", "বান্দরবান", []),
        ("Brahmanbaria", "ব্রাহ্মণবাড়িয়া", ["B.Baria", "B. Baria", "Brahmonbaria"]),
        ("Chandpur", "চাঁদপুর", []), ("Chattogram", "চট্টগ্রাম", ["Chittagong", "Chottogram"]),
        ("Cumilla", "কুমিল্লা", ["Comilla"]),
        ("Cox's Bazar", "কক্সবাজার", ["Coxs Bazar", "Cox’s Bazar", "Coxsbazar", "Cox Bazar"]),
        ("Feni", "ফেনী", []), ("Khagrachhari", "খাগড়াছড়ি", ["Khagrachari", "Khagrachori"]),
        ("Lakshmipur", "লক্ষ্মীপুর", ["Laxmipur", "Lakhsmipur", "Lakhipur"]),
        ("Noakhali", "নোয়াখালী", []), ("Rangamati", "রাঙ্গামাটি", ["Rangamati Hill Tracts"]),
    ],
    "রাজশাহী": [
        ("Bogura", "বগুড়া", ["Bogra"]),
        ("Chapai Nawabganj", "চাঁপাইনবাবগঞ্জ", ["Chapainawabganj", "Chapai Nababganj", "Chapainababganj",
                                              "Chapainawababganj", "Chapai-Nawabganj", "Nawabganj"]),
        ("Joypurhat", "জয়পুরহাট", ["Jaipurhat"]), ("Naogaon", "নওগাঁ", ["Noagaon"]),
        ("Natore", "নাটোর", []), ("Pabna", "পাবনা", []), ("Rajshahi", "রাজশাহী", []),
        ("Sirajganj", "সিরাজগঞ্জ", []),
    ],
    "খুলনা": [
        ("Bagerhat", "বাগেরহাট", []), ("Chuadanga", "চুয়াডাঙ্গা", []),
        ("Jashore", "যশোর", ["Jessore", "Jashore"]), ("Jhenaidah", "ঝিনাইদহ", ["Jhenaidaha", "Jhenidah", "Jhinaidah"]),
        ("Khulna", "খুলনা", []), ("Kushtia", "কুষ্টিয়া", []), ("Magura", "মাগুরা", []),
        ("Meherpur", "মেহেরপুর", []), ("Narail", "নড়াইল", []), ("Satkhira", "সাতক্ষীরা", []),
    ],
    "বরিশাল": [
        ("Barguna", "বরগুনা", []), ("Barishal", "বরিশাল", ["Barisal"]), ("Bhola", "ভোলা", []),
        ("Jhalokati", "ঝালকাঠি", ["Jhalakati", "Jhalokathi", "Jhalakathi"]),
        ("Patuakhali", "পটুয়াখালী", []), ("Pirojpur", "পিরোজপুর", []),
    ],
    "সিলেট": [
        ("Habiganj", "হবিগঞ্জ", ["Hobiganj"]), ("Moulvibazar", "মৌলভীবাজার", ["Maulvibazar", "Moulvi Bazar"]),
        ("Sunamganj", "সুনামগঞ্জ", []), ("Sylhet", "সিলেট", []),
    ],
    "রংপুর": [
        ("Dinajpur", "দিনাজপুর", []), ("Gaibandha", "গাইবান্ধা", []), ("Kurigram", "কুড়িগ্রাম", []),
        ("Lalmonirhat", "লালমনিরহাট", []), ("Nilphamari", "নীলফামারী", []),
        ("Panchagarh", "পঞ্চগড়", ["Panchagar"]), ("Rangpur", "রংপুর", []),
        ("Thakurgaon", "ঠাকুরগাঁও", []),
    ],
    "ময়মনসিংহ": [
        ("Jamalpur", "জামালপুর", []), ("Mymensingh", "ময়মনসিংহ", ["Mymenshingh"]),
        ("Netrokona", "নেত্রকোণা", ["Netrakona"]), ("Sherpur", "শেরপুর", []),
    ],
}
DIVISION_EN = {"ঢাকা": "Dhaka", "চট্টগ্রাম": "Chattogram", "রাজশাহী": "Rajshahi", "খুলনা": "Khulna",
               "বরিশাল": "Barishal", "সিলেট": "Sylhet", "রংপুর": "Rangpur", "ময়মনসিংহ": "Mymensingh"}


def _key(s):
    s = (s or "").lower().replace("’", "'").replace("'", "")
    s = re.sub(r"gonj\b", "ganj", s)
    return re.sub(r"[^a-z]+", " ", s).strip()


DISTRICT_INDEX = {}  # normalised spelling -> (district_bn, division_bn, english)
for _div, _rows in DIVISIONS.items():
    for _en, _bn, _vars in _rows:
        for _v in [_en] + _vars:
            DISTRICT_INDEX[_key(_v)] = (_bn, _div, _en)
            DISTRICT_INDEX[_key(_v).replace(" ", "")] = (_bn, _div, _en)
assert len({v[0] for v in DISTRICT_INDEX.values()}) == 64
# longest first, so "chapai nawabganj" wins over "nawabganj"
_SEARCH = sorted((k for k in DISTRICT_INDEX if len(k) > 3), key=len, reverse=True)


def find_district(t):
    for f in ("district", "place"):  # exact field values from the notice
        k = _key(t.get(f))
        if k in DISTRICT_INDEX:
            return DISTRICT_INDEX[k]
        if k.replace(" ", "") in DISTRICT_INDEX:
            return DISTRICT_INDEX[k.replace(" ", "")]
    for f in ("district", "place", "entity"):  # a district name inside the text
        k = " " + _key(t.get(f)) + " "
        for s in _SEARCH:
            if f" {s} " in k:
                return DISTRICT_INDEX[s]
    return None


# ---------------------------------------------------------------- type
TYPE_BN = {"road": "রাস্তা ও সেতু", "building": "ভবন", "water": "পানি ও স্যানিটেশন", "electric": "বিদ্যুৎ",
           "supply": "মালামাল সরবরাহ", "it": "আইটি", "service": "সেবা", "consult": "পরামর্শক",
           "transport": "পরিবহন", "other": "অন্যান্য"}
KW = {
    "road": r"road|roads|culvert|bridge|drain|drainage|pavement|carpeting|footpath|highway|causeway|"
            r"flyover|overpass|hbb|herring ?bone|rcc road|bc road|dbst|embankment|guide wall|ghat",
    "building": r"building|bhaban|bhabon|storied|storey|school|college|madrasa|mosque|office|hostel|"
                r"dormitory|quarter|residential|academic|boundary wall|renovation|auditorium|shed|"
                r"complex|construction of .{0,40}(centre|center|hospital)",
    "water": r"tube ?wells?|water supply|wasa|sanitation|sanitary|latrine|toilet|sewer|sewerage|"
             r"pond|re-?excavation|drinking water|water treatment|pipe ?line|deep tube|reservoir|"
             r"irrigation|canal|khal|nrw|non-revenue water|water distribution|distribution network",
    "electric": r"electric|electrical|electrification|transformer|sub-?station|generator|solar|lift|"
                r"escalator|power|cable|lighting|street ?light|air ?condition|hvac|e/m|switchgear|substation",
    "it": r"computer|software|laptop|desktop|server|computer network|networking|printer|website|web[- ]based|digital|"
          r"ict equipment|database|e-?gp|cctv|data cent(er|re)|ups\b|tablet",
    "transport": r"transport|transportation|carrying|carriage|loading|unloading|vehicle hire|rent-a-car|"
                 r"truck|haulage|shifting",
    "service": r"cleaning|cleaner|security service|security guard|guard|maintenance|\bamc\b|catering|"
               r"outsourc|manpower|laundry|janitor|repair|servicing|operation",
    "consult": r"consult|consultancy|consulting|individual|firm|specialist|expert|advisor|advisory|"
               r"feasibility|study|survey|design|supervision|audit|assessment|evaluation|ngo",
}
KW = {k: re.compile(r"(?i)\b(?:" + v + ")") for k, v in KW.items()}

# which types may be chosen per kind (earliest keyword in the title wins), and the default
KIND_RULES = {
    "works": (["road", "building", "water", "electric", "it"], "other"),
    "goods": (["it", "electric"], "supply"),
    "physical": (["transport", "it", "electric", "service", "road", "building", "water"], "service"),
    "services": (["it", "consult", "transport", "service"], "consult"),
}


def classify(t):
    kind = t.get("kind", "")
    title = " ".join(filter(None, [t.get("title_en"), t.get("package_name")]))
    allowed, default = KIND_RULES.get(kind, (list(KW), "other"))
    if kind == "services" and re.search(r"(?i)consult|individual", t.get("selection_of") or ""):
        if not KW["it"].search(title):
            return "consult"
    best = None
    for typ in allowed:
        m = KW[typ].search(title)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), typ)
    return best[1] if best else default


# ---------------------------------------------------------------- method / scope
METHOD_BN = {
    "OTM": "উন্মুক্ত দরপত্র", "LTM": "সীমিত দরপত্র", "RFQ": "কোটেশন আহ্বান",
    "TSTM": "দুই ধাপের দরপত্র", "OSTETM": "এক ধাপ, দুই খামের দরপত্র", "RFP": "প্রস্তাব আহ্বান",
    "EOI": "আগ্রহপত্র আহ্বান", "DPM": "সরাসরি ক্রয়", "other": "অন্যান্য পদ্ধতি",
}


def method_short(t):
    m = (t.get("method") or "").lower()
    inv = (t.get("invitation") or "").lower()
    rules = [
        (r"one stage.{0,5}two envelope|ostetm", "OSTETM"),
        (r"two stage|tstm", "TSTM"),
        (r"limited tender|\bltm\b", "LTM"),
        (r"request for quotation|\brfq\b", "RFQ"),
        (r"direct (procurement|purchas|contract)|\bdpm\b", "DPM"),
        (r"^eoi\b|expression", "EOI"),
        (r"^rfp\b|request for proposal", "RFP"),
        (r"open tender|\botm\b", "OTM"),
    ]
    for pat, code in rules:
        if re.search(pat, m):
            return code
    if "expression" in inv:
        return "EOI"
    if "proposal" in inv:
        return "RFP"
    return "other"


def scope(t):
    m = (t.get("method") or "").strip().upper()
    if m.startswith("ICT") or "INTERNATIONAL" in m:
        return "ICT"
    if m.startswith("NCT") or "NATIONAL" in m:
        return "NCT"
    sel = (t.get("selection_of") or "").lower()
    if "international" in sel:
        return "ICT"
    if "national" in sel:
        return "NCT"
    return ""


# ---------------------------------------------------------------- dates
def closing_dt(t):
    c = t.get("closing")
    if not c:
        return None
    try:
        return dt.datetime.fromisoformat(c[:16]).replace(tzinfo=DHAKA)
    except ValueError:
        return None


def normalize_tender(t, now):
    d = find_district(t)
    t["district_bn"], t["division_bn"] = (d[0], d[1]) if d else ("", "")
    typ = classify(t)
    t["type"], t["type_bn"] = typ, TYPE_BN[typ]
    ms = method_short(t)
    t["method_short"], t["method_bn"] = ms, METHOD_BN[ms]
    t["scope"] = scope(t)
    c = closing_dt(t)
    t["closing_ts"] = c.isoformat() if c else ""
    t["status"] = ("open" if c > now else "closed") if c else "unknown"
    return t


def normalize_data(data, now=None):
    now = now or dt.datetime.now(DHAKA)
    for t in data.get("tenders", []):
        normalize_tender(t, now)
    return data


def coverage(tenders):
    n = len(tenders)
    has = lambda f: sum(1 for t in tenders if t.get(f) not in (None, "", 0))
    lines = [f"tenders: {n}"]
    for f in ("closing", "published", "method", "security", "completion", "district_bn", "scope"):
        lines.append(f"  {f:12s} {has(f):4d}/{n}")
    lines.append("  by kind:   " + ", ".join(f"{k}={v}" for k, v in Counter(t.get("kind") for t in tenders).items()))
    lines.append("  type:      " + ", ".join(f"{k}={v}" for k, v in Counter(t["type"] for t in tenders).most_common()))
    lines.append("  method:    " + ", ".join(f"{k}={v}" for k, v in Counter(t["method_short"] for t in tenders).most_common()))
    lines.append("  status:    " + ", ".join(f"{k}={v}" for k, v in Counter(t["status"] for t in tenders).most_common()))
    return "\n".join(lines)


def write_json(path, data):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default=DEFAULT)
    ap.add_argument("--out", default=None, help="default: overwrite --in")
    args = ap.parse_args()
    with open(args.inp, encoding="utf-8") as f:
        data = json.load(f)
    normalize_data(data)
    write_json(args.out or args.inp, data)
    print(coverage(data["tenders"]), file=sys.stderr)


if __name__ == "__main__":
    main()
