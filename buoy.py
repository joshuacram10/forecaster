"""Hourly data job for the forecaster. Writes buoy.json with:
  - the last 48 hours from the first working buoy in BUOYS (Hanalei first, then backups)
  - official daily highs and lows from each airport in AIRPORTS, for the scorecard
Run by .github/workflows/buoy.yml. Uses only the Python standard library."""
import json, os, re, sys, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

BUOYS = [  # id, name, latitude, longitude
    ("51208", "Hanalei", 22.285, -159.574),
    ("51201", "Waimea Bay, Oahu", 21.671, -158.118),
    ("51101", "Northwest Hawaii", 24.359, -162.081),
    ("51001", "Northwest Hawaii", 24.453, -162.000),
]
AIRPORTS = {"KPVU": "America/Denver", "PHLI": "Pacific/Honolulu"}
UTC = timezone.utc

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "personal-forecaster (github.com/joshuacram10/forecaster)"})
    return urllib.request.urlopen(req, timeout=40).read().decode()

def num(row, key, scale=1.0, digits=1):
    try: return round(float(row.get(key, "MM")) * scale, digits)
    except ValueError: return None          # NDBC writes MM for missing

def parse_buoy(text, now):
    lines = text.splitlines()
    cols = lines[0].lstrip("#").split()
    out = []
    for line in lines[1:]:
        if line.startswith("#") or not line.strip(): continue
        row = dict(zip(cols, line.split()))
        t = datetime(int(row["YY"]), int(row["MM"]), int(row["DD"]), int(row["hh"]), int(row["mm"]), tzinfo=UTC)
        h = num(row, "WVHT", 3.28084)
        if h is None or now - t > timedelta(hours=48): continue
        out.append({"t": t.strftime("%Y-%m-%dT%H:%MZ"), "h": h, "T": num(row, "DPD"), "d": num(row, "MWD", 1, 0)})
    return sorted(out, key=lambda r: r["t"])

def best_buoy(now):
    for sid, name, lat, lon in BUOYS:
        try: obs = parse_buoy(get(f"https://www.ndbc.noaa.gov/data/realtime2/{sid}.txt"), now)
        except Exception as e: print(sid, "unavailable:", e); continue
        if obs and now - datetime.strptime(obs[-1]["t"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC) < timedelta(hours=4):
            print("Using buoy", sid, obs[-1])
            return {"station": sid, "name": name, "lat": lat, "lon": lon, "obs": obs}
        print(sid, "has no fresh wave data")
    return {"station": None, "obs": []}

def temp_c(p):
    """Temperature in C. The tidy field is often blank, so fall back to the raw airport report."""
    v = (p.get("temperature") or {}).get("value")
    if v is not None: return v
    raw = p.get("rawMessage") or ""
    m = re.search(r" T([01])(\d{3})[01]\d{3}", raw)            # tenths of a degree, when sent
    if m: return int(m[2]) / 10 * (-1 if m[1] == "1" else 1)
    m = re.search(r" (M?)(\d\d)/(?:M?\d\d)? A\d{4}", raw)    # whole degrees
    return int(m[2]) * (-1 if m[1] else 1) if m else None

def day_range(features):
    """High and low in F, only if at least 18 different hours reported."""
    t = [(f["properties"]["timestamp"][:13], temp_c(f["properties"])) for f in features]
    t = [x for x in t if x[1] is not None]
    if len({h for h, _ in t}) < 18: return None
    v = [c * 1.8 + 32 for _, c in t]
    return {"hi": round(max(v), 1), "lo": round(min(v), 1)}

def airport_days(stn, tz, old, now):
    zone, out = ZoneInfo(tz), {}
    today = now.astimezone(zone).date()
    for n in range(1, 7):
        d = today - timedelta(days=n); k = d.isoformat()
        if k in old: out[k] = old[k]; continue       # past days do not change
        a = datetime(d.year, d.month, d.day, tzinfo=zone).astimezone(UTC)
        b = a + timedelta(days=1)
        q = urllib.parse.urlencode({"start": a.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": b.strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 500})
        try: r = day_range(json.loads(get(f"https://api.weather.gov/stations/{stn}/observations?{q}"))["features"])
        except Exception as e: print(stn, k, "unavailable:", e); continue
        if r: out[k] = r
    return out

if __name__ == "__main__":
    now = datetime.now(UTC)
    old = json.load(open("buoy.json")) if os.path.exists("buoy.json") else {}
    data = best_buoy(now)
    data["airports"] = {s: airport_days(s, tz, old.get("airports", {}).get(s, {}), now) for s, tz in AIRPORTS.items()}
    print({s: len(d) for s, d in data["airports"].items()}, "airport days")
    if not data["obs"] and not any(data["airports"].values()): sys.exit("Every source failed; keeping the old file")
    json.dump(data, open("buoy.json", "w"), separators=(",", ":"))
