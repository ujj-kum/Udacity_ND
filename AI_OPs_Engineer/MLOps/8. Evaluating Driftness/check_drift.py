"""
Data drift for textual data with Evidently AI.
"""
import sys
import pandas as pd
from sentence_transformers import SentenceTransformer
from evidently.legacy.pipeline.column_mapping import ColumnMapping
from evidently.legacy.report import Report
from evidently.legacy.metrics import EmbeddingsDriftMetric
from evidently.legacy.metrics.data_drift.embedding_drift_methods import model

REFERENCE_DATA_PATH = "data/reviews_2026_feb_nyc.csv"
CURRENT_DATA_PATH = "data/reviews_2026_feb_albany.csv"

# Define a sample size for the analysis
SAMPLE_SIZE = 5000

# Define the drift threshold for the embedding model-based text
EMBEDDING_THRESHOLD = 0.55

# Load review csv and return a clean sample of comments (Drop NAs)
def load_reviews(path:str, n:int)->list[str]:
    df = pd.read_csv(path)
    df = df.dropna(subset=["comments"])
    return df["comments"].sample(n=n, random_state=42).tolist()

print("Loading reviews...")
ref_comments = load_reviews(REFERENCE_DATA_PATH, SAMPLE_SIZE)
curr_comments = load_reviews(CURRENT_DATA_PATH, SAMPLE_SIZE)

print(f"Reference comments: {len(ref_comments)}")
print(f"Current comments: {len(curr_comments)}")

print("Encoding reviews with paraphrase-multilingual-MiniLM-L12-v2...")
encoder = SentenceTransformer(model_name_or_path="paraphrase-multilingual-MiniLM-L12-v2")

# Encode both review list inro DataFrames and rename columns to "col_0", "col_1", ...
# Evidently reuires the column names to be in this format for embedding-based drift detection
# Each dataframe is a matrix of shape (n_samples, n_features) where n_features is the embedding dimension
# n_samples = 5000, n_features = 384 for this model
ref_embeddings = pd.DataFrame(encoder.encode(ref_comments)).rename(columns=lambda x: f"col_{x}")
curr_embeddings = pd.DataFrame(encoder.encode(curr_comments)).rename(columns=lambda x: f"col_{x}")

print("Running embedding-based drift detection...")

# Here all the columns represent a single feature
column_mapping = ColumnMapping(
    embeddings={"review_embeddings": list(ref_embeddings.columns)}
    )

# Create a report with EmbeddingsDriftMetric and model-based drift method
report = Report(metrics=[EmbeddingsDriftMetric("review_embeddings", drift_method=model(threshold=EMBEDDING_THRESHOLD))])

# Run the report
report.run(reference_data=ref_embeddings, current_data=curr_embeddings, column_mapping=column_mapping)

# Save HTML report to file
report.save_html("embedding_drift_report.html")

# Implement drift gate logic by extracting the drift score from the report and comparing it to the threshold
drift_detected = report.as_dict()["metrics"][0]["result"]["drift_detected"]

if drift_detected:
    print(f"Drift detected! The embedding-based drift score exceeds the threshold of {EMBEDDING_THRESHOLD}.")
    sys.exit(1)
print(f"No drift detected. The embedding-based drift score is below the threshold of {EMBEDDING_THRESHOLD}.")