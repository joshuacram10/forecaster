# Forecaster

A personal weather and surf forecaster for Lehi, Utah and Hanalei, Kauai.

- `index.html`: the whole app. Places and models are listed at the top of the script.
- `buoy.py`: fetches the Hanalei wave buoy (NDBC 51208) and writes `buoy.json`.
- `.github/workflows/buoy.yml`: runs `buoy.py` every hour.

Forecast data: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0, free for non-commercial use). Observations and alerts: National Weather Service and National Data Buoy Center.

Not an official forecast. For dangerous weather or surf, follow the official warnings.
