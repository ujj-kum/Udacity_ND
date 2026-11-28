"""
Compares the latest trained model against the best model seen so far.
Returns True if the new model is better and should be saved, False otherwise.
"""

import mlflow
import yaml
from mlflow.tracking import MlflowClient


def load_params():
    with open("params.yaml") as f:
        return yaml.safe_load(f)


def get_runs(client, experiment_name):
    # TODO fetch all runs for the experiment,
    # ordered by start_time (most recent first).
    # Raise a RuntimeError if no runs are found.
    # Return the list of runs
    experiment_ids = [client.get_experiment_by_name(experiment_name).experiment_id]
    runs = client.search_runs(experiment_ids=experiment_ids)
    runs.sort(key=lambda x: x.info.start_time, reverse=True)
    if not runs:
        raise RuntimeError("No runs found for experiment: {}".format(experiment_name))
    return runs


def main():
    params = load_params()
    mf = params["mlflow"]

    mlflow.set_tracking_uri(mf["tracking_uri"])
    client = MlflowClient()

    runs = get_runs(client, mf["experiment_name"])

    # TODO Get the val_accuracy of the most recent run (runs[0]).
    new_val_accuracy = runs[0].data.metrics.get("val_accuracy")

    # TODO Find the best val_accuracy across all previous runs.
    best_val_accuracy = max(
        (run.data.metrics.get("val_accuracy") for run in runs[1:]), default=0
    )

    # TODO Return True if the new model strictly improves on the best
    #      previous accuracy, False otherwise
    return new_val_accuracy > best_val_accuracy


if __name__ == "__main__":
    main()
