"""
Evaluates the trained MLP classifier for fairness across gender subgroups.

Run:
    python check_fairness.py
"""

import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd

# MetricFrame computes normalized metrics for each subgroup and overall
from fairlearn.metrics import (
    MetricFrame,
    demographic_parity_difference,
    equalized_odds_difference,
)
from sklearn.metrics import accuracy_score, precision_score, recall_score

# TODO: Define thresholds for demographic parity difference and equalized odds difference
DPD_THRESHOLD = 0.1
EOD_THRESHOLD = 0.1

# TODO: Load the pre-trained model and test data saved by train.py
# check train.py for reference on what files to load and their formats
print("Loading model and test data...")

base_dir = Path(__file__).resolve().parent
model = joblib.load(filename=base_dir / "model.joblib")["model"]
X_test = np.load(base_dir / "X_test.npy", allow_pickle=False)
y_test = np.load(base_dir / "y_test.npy", allow_pickle=False)
sf_test = pd.read_csv(base_dir / "sf_test.csv").squeeze("columns")

y_pred = model.predict(X_test)
overall_acc = accuracy_score(y_test, y_pred)
print(f"Overall accuracy: {overall_acc:.4f}")

# TODO: Build a MetricFrame with accuracy, precision, and recall broken down by
# the sensitive feature (gender) and print per-subgroup results
# https://fairlearn.org/main/api_reference/generated/fairlearn.metrics.MetricFrame.html#fairlearn.metrics.MetricFrame
# By default precision & recall are for binary classification only.
metrics = {
    "accuracy": accuracy_score,
    "precision": lambda y_true, y_pred: precision_score(y_true, y_pred, average='weighted', zero_division=0),
    "recall": lambda y_true, y_pred: recall_score(y_true, y_pred, average='weighted', zero_division=0),
}

mf = MetricFrame(metrics=metrics, y_true=y_test, y_pred=y_pred, sensitive_features=sf_test)
print("Per-subgroup metrics:")
print(mf.by_group)

# TODO: Compute demographic_parity_difference and equalized_odds_difference
# https://fairlearn.org/main/user_guide/assessment/common_fairness_metrics.html
dpd = demographic_parity_difference(y_true=y_test, y_pred=y_pred, sensitive_features=sf_test)
eod = equalized_odds_difference(y_true=y_test, y_pred=y_pred, sensitive_features=sf_test)

print(f"Demographic parity difference: {dpd:.4f}")
print(f"Equalized odds difference: {eod:.4f}")

# TODO: Implement the fairness gate. Exit with code 1 if either metric exceeds its threshold.

if dpd > DPD_THRESHOLD or eod > EOD_THRESHOLD:
    print("Fairness thresholds exceeded.")
    sys.exit(1)
else:
    print("Fairness thresholds satisfied.")
