import pandas as pd
import requests
import yaml
import os

def load_params():
    with open("params.yaml", "r") as f:
        params = yaml.safe_load(f)
        return params

def fetch_weather(api_params):
    url = "https://archive-api.open-meteo.com/v1/archive"
    response = requests.get(
        url=url,
        params={
            "latitude": api_params["latitude"],
            "longitude": api_params["longitude"],
            "start_date": api_params["start_date"],
            "end_date": api_params["end_date"],
            "hourly": ",".join(api_params["variables"])
        },
        timeout=30
    )
    # Raise HTTPError if the HTTP request returned an unsuccessful status code
    response.raise_for_status()
    return response.json()


def save_raw(data, path):
    df = pd.DataFrame(data["hourly"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False)
    print(f"Saved {len(df)} records to {path}")


if __name__ == "__main__":
    params = load_params()
    print("Fetching weather data...")
    data = fetch_weather(params["api"])
    print("Data = ", data)
    save_raw(data=data, path=params['paths']["raw"])