import os
import pandas as pd
import yaml

def load_params():
    with open("params.yaml", "r") as f:
        params = yaml.safe_load(f)
        return params

def preprocess(raw_path, processed_path):
    df = pd.read_csv(raw_path, parse_dates=["time"])

    before = len(df)
    df = df.dropna()   
    dropped = before - len(df)
    if dropped > 0:
        print(f"Dropped {dropped} rows with missing values.")

    # Add additional features, 
    df['hour'] = df['time'].dt.hour
    df['month'] = df['time'].dt.month
    df['day_of_week'] = df['time'].dt.dayofweek

    os.makedirs(os.path.dirname(processed_path), exist_ok=True)
    df.to_csv(processed_path, index=False)  
    print(f"Saved preprocessed data to {processed_path} with {len(df)} records.")


if __name__ == "__main__":
    params = load_params()
    raw_path = params['paths']['raw']
    processed_path = params['paths']['processed']
    preprocess(raw_path, processed_path)