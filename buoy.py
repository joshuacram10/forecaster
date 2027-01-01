"""Fetch the Hanalei wave buoy (NDBC 51208) and save the last 48 hours to buoy.json.
Runs hourly from .github/workflows/buoy.yml. Uses only the Python standard library."""
import json, sys, urllib.request
from datetime import datetime, timedelta, timezone

STATION = "51208"
URL = f"https://www.ndbc.noaa.gov/data/realtime2/{STATION}.txt"

def num(row, key, scale=1.0, digits=1):
    v = row.get(key, "MM")
    try: return round(float(v) * scale, digits)
    except ValueError: return None          # NDBC writes MM for missing

def parse(text, now):
    lines = text.splitlines()
    cols = lines[0].lstrip("#").split()
    out = []
    for line in lines[1:]:
        if line.startswith("#") or not line.strip(): continue
        row = dict(zip(cols, line.split()))
        t = datetime(int(row["YY"]), int(row["MM"]), int(row["DD"]), int(row["hh"]), int(row["mm"]), tzinfo=timezone.utc)
        if now - t > timedelta(hours=48): continue
        h = num(row, "WVHT", 3.28084)
        if h is None: continue
        out.append({"t": t.strftime("%Y-%m-%dT%H:%MZ"), "h": h, "T": num(row, "DPD"), "d": num(row, "MWD", 1, 0)})
    return sorted(out, key=lambda r: r["t"])

if __name__ == "__main__":
    req = urllib.request.Request(URL, headers={"User-Agent": "personal-forecaster"})
    text = urllib.request.urlopen(req, timeout=40).read().decode()
    obs = parse(text, datetime.now(timezone.utc))
    if not obs: sys.exit("No recent wave readings; keeping the old file")
    json.dump({"station": STATION, "obs": obs}, open("buoy.json", "w"), separators=(",", ":"))
    print(len(obs), "readings, newest", obs[-1])
