import pandas as pd
import requests

OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


#Hourly precipitation (mm) and temperature (°C) for one location, timestamps in Unix seconds (UTC)
def download_hourly_weather(latitude, longitude, start_date, end_date):
    response = requests.get(OPEN_METEO_ARCHIVE_URL, timeout=60, params={
        "latitude": latitude, "longitude": longitude,
        "start_date": start_date, "end_date": end_date,
        "hourly": "precipitation,temperature_2m",
        "timezone": "GMT", "timeformat": "unixtime",
    })
    response.raise_for_status()
    hourly = response.json()["hourly"]
    # Open-Meteo precipitation at time T is the total for the hour ending at T,
    # so the hour it describes starts at T - 3600 s.
    return pd.DataFrame({"hour_start": [timestamp - 3600 for timestamp in hourly["time"]],
                         "precipitation_mm": hourly["precipitation"],
                         "temperature_c": hourly["temperature_2m"]})