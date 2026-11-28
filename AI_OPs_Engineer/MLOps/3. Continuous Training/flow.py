"""
Continuous training flow
"""

import shutil
import yaml
from prefect import task, flow
from prefect.events import DeploymentEventTrigger

def load_params():
    with open("params.yaml") as f:
        return yaml.safe_load(f)




# TODO Create a train task using train.py
@task(name="train_model", description="Train the model on the latest data", log_prints=True)
def train_model() -> str:
    import train
    return train.main()



# TODO Create a validation task using validate.py
@task(name="validate_model", description="Validate the trained model")
def validate_model() -> bool:
    import validate
    return validate.main()


def save_model() -> None:
    """Copies the candidate model to the final output path."""
    params = load_params()
    src = params["paths"]["model_candidate"]
    dst = params["paths"]["model_output"]
    shutil.copy2(src, dst)
    print(f"Model saved to {dst}.")


# TODO Define the continous training worklow using the tasks above
@flow(name="continuous_training_flow", description="Continuous training workflow", log_prints=True)
def continuous_training_flow():
    # 1. Train the model
    train_model()
    # 2. Validate the model
    is_better = validate_model()
    # 3. If the new model is better, save it
    if is_better:
        save_model()
    else:
        print("New model is not better than the previous best. Not saving.")


if __name__ == "__main__":
    # TODO Create a deployment using serve() that listens to the
    # "new-data-available" event
    continuous_training_flow.serve(
        name='solution',
        triggers=[
            DeploymentEventTrigger(
                enabled=True,
                match={"prefect.resource.id": "sales-training-data"},
                expect=["new-data-available"]
        )
    ],
)