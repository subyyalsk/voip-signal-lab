"""Call-leg statistics, signaling timelines and RTP header analysis."""
import csv
import io
import math
import re
from collections import Counter, defaultdict
from statistics import mean, median
from pathlib import Path
import json

FIXTURES = Path(__file__).parent / "examples"
COLUMNS = {
    "cdr": ("call_id", "trunk", "duration", "billsec", "disposition"),
    "sip": ("call_id", "ms", "source", "target", "message"),
    "rtp": ("stream", "seq", "timestamp", "arrival_ms", "clock_hz"),
}
LABELS = json.loads((Path(__file__).parent / "reference.json").read_text())


def finite(text, low=0, high=1e12):
    n = float(text)
    if not math.isfinite(n) or n < low or n > high:
        raise ValueError("Numeric field outside accepted range")
    return n


def integer(text, high):
    if not re.fullmatch(r"\d{1,12}", text):
        raise ValueError("Expected an unsigned integer")
    value = int(text)
    if value > high:
        raise ValueError("Integer out of range")
    return value


def percentile(values, p=.95):
    return sorted(values)[max(0, math.ceil(len(values)*p)-1)] if values else None


def rows(kind, data):
    if kind not in COLUMNS:
        raise ValueError("Choose cdr, sip or rtp")
    columns = COLUMNS[kind]
    reader = csv.reader(io.StringIO(data.lstrip("\ufeff")), strict=True)
    heads = tuple(x.lower().strip() for x in next(reader, []))
    if heads != columns:
        raise ValueError("Required CSV header: " + ",".join(columns))
    out = []
    for n, cells in enumerate(reader, 2):
        if not cells:
            continue
        if len(cells) != len(heads) or any(not item.strip() or len(item) > 100 for item in cells):
            raise ValueError(f"Invalid fields in row {n}")
        if len(out) >= 50000:
            raise ValueError("Maximum 50,000 rows per analysis")
        out.append(dict(zip(heads, (item.strip() for item in cells))))
    if not out:
        raise ValueError("Add at least one data row")
    return out


def cdr(records):
    groups = defaultdict(list)
    seen = set()
    reasons = Counter()
    for r in records:
        if r["call_id"] in seen:
            raise ValueError("Use a unique call-leg ID for every CDR")
        seen.add(r["call_id"])
        duration = integer(r["duration"], 604800)
        billed = integer(r["billsec"], duration)
        disp = r["disposition"].upper()
        if disp not in {"ANSWERED", "NO ANSWER", "BUSY", "FAILED", "CONGESTION", "CANCEL", "UNKNOWN"}:
            raise ValueError("Unknown disposition. Map vendor labels first.")
        if disp != "ANSWERED" and billed:
            raise ValueError("Non-answered leg has billable time")
        groups[r["trunk"]].append((disp, duration, billed))
        reasons[disp] += 1
    def aggregate(key, legs):
        answered = [r for r in legs if r[0] == "ANSWERED"]
        return {"trunk": key, "legs": len(legs), "answered": len(answered),
                "answer_pct": round(100*len(answered)/len(legs), 2),
                "acd_s": round(mean(r[2] for r in answered), 2) if answered else None,
                "wait_p95_s": percentile([r[1]-r[2] for r in answered])}
    total = aggregate("all", [r for group in groups.values() for r in group])
    return {"summary": total, "groups": [aggregate(k,v) for k,v in sorted(groups.items())],
            "dispositions": dict(reasons)}


def sip(records):
    calls = defaultdict(list)
    methods = {"INVITE", "ACK", "BYE", "CANCEL", "PRACK", "UPDATE", "OPTIONS", "INFO"}
    for r in records:
        msg = r["message"].upper()
        if msg not in methods and not re.fullmatch(r"[1-6]\d\d(?: [A-Z0-9 /_-]{1,60})?", msg):
            raise ValueError("Use a SIP method or numeric status and an optional short reason")
        calls[r["call_id"]].append(dict(ms=finite(r["ms"]), source=r["source"], target=r["target"], message=msg))
    result = []
    for key, items in calls.items():
        timeline = sorted(items, key=lambda x:x["ms"])
        invite = next((x["ms"] for x in timeline if x["message"] == "INVITE"), None)
        final = next((x for x in timeline if invite is not None and x["ms"] >= invite and x["message"][0] in "23456"), None)
        code = int(final["message"][:3]) if final else None
        result.append({"call_id": key, "final": code,
                       "setup_ms": round(final["ms"]-invite, 3) if final else None,
                       "outcome": "incomplete" if not final else "2xx" if code<300 else "non-2xx",
                       "timeline": timeline})
    times = [r["setup_ms"] for r in result if r["setup_ms"] is not None]
    return {"summary":{"dialogs":len(result),"answered":sum(r["outcome"]=="2xx" for r in result),
                       "incomplete":sum(not r["final"] for r in result),"p95_ms":percentile(times)}, "dialogs":result}


def diagnosis(loss, jitter):
    """3-nearest-neighbor advisory based on explicit, illustrative examples."""
    nearest = sorted(LABELS, key=lambda p: ((p[0]-loss)/3)**2 + ((p[1]-jitter)/30)**2)[:3]
    votes = Counter(p[2] for p in nearest)
    label, n = votes.most_common(1)[0]
    return {"label": label if n > 1 else "inconclusive", "votes": n}


def stream_analysis(name, packets):
    ordered = sorted(packets, key=lambda x:x[0])
    seen = set()
    hi = None
    duplicates = reordered = 0
    last = None
    jitter = 0.0
    history = []
    hz = ordered[0][3]
    for arrived, seq, stamp, clock in ordered:
        if clock != hz:
            raise ValueError("Separate clock changes into different streams")
        # Extend each incoming sequence to the nearest 16-bit cycle.
        ext = seq if hi is None else hi + ((seq - hi + 32768) % 65536 - 32768)
        if hi is not None and abs(ext-hi) > 3000:
            raise ValueError("Large sequence jump. Split restarts into separate stream IDs.")
        if ext in seen:
            duplicates += 1
            continue
        if hi is not None and ext < hi:
            reordered += 1
        hi = max(hi,ext) if hi is not None else ext
        seen.add(ext)
        if last:
            delta_ticks = (stamp-last[1]+2**31)%2**32-2**31
            delta = (arrived-last[0]) - delta_ticks*1000/hz
            jitter += (abs(delta)-jitter)/16
            history.append(jitter)
        last = (arrived, stamp)
    expected = hi - min(seen) + 1
    missing = expected-len(seen)
    loss = 100*missing/expected
    peak = max(history, default=0)
    advice = diagnosis(loss, peak) if len(seen)>=20 else {"label":"short sample","votes":0}
    return {"stream": name, "received":len(seen), "expected":expected, "missing":missing,
            "loss_pct":round(loss,3), "duplicate":duplicates,"reordered":reordered,
            "jitter_ms":round(jitter,3), "peak_ms":round(peak,3), "clock_hz":hz, "advisory":advice}


def rtp(records):
    streams = defaultdict(list)
    for r in records:
        clock = integer(r["clock_hz"], 192000)
        if clock < 1000:
            raise ValueError("Set the negotiated RTP clock in Hz")
        streams[r["stream"]].append((finite(r["arrival_ms"], high=1e14),
                integer(r["seq"], 65535), integer(r["timestamp"], 2**32-1), clock))
    results = [stream_analysis(k,v) for k,v in streams.items()]
    expected = sum(r["expected"] for r in results)
    return {"summary": {"streams":len(results),"unique":sum(r["received"] for r in results),
                        "loss_pct": round(100*sum(r["missing"] for r in results)/expected, 3),
                        "peak_ms": max(r["peak_ms"] for r in results)}, "streams": results}


def analyze(kind, data):
    cleaned = rows(kind,data)
    return {"kind":kind, "rows":len(cleaned), **{"cdr":cdr,"rtp":rtp,"sip":sip}[kind](cleaned)}
