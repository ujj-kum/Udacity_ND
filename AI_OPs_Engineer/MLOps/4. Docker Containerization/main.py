import io
import os
from contextlib import asynccontextmanager

import mlflow
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image
from pydantic import BaseModel

# Global dictionary to hold the model
models = {}


# asynccontextmanager: Converts an asynchronous generator into an asynchronous context manager
# Remember: Code before yield is startup logic, and code after yield is shutdown logic.
@asynccontextmanager
async def lifespan(app: FastAPI):
    '''
    Without lifespan, the model would be loaded every time a request is made, which is inefficient.
    With lifespan, the model is loaded once when the application starts and remains in memory for subsequent
    '''
    print("Starting up the FastAPI app and loading the model...")
    # tracking_uri = "http://127.0.0.1:5000"
    # For docker
    tracking_uri = "http://host.docker.internal:5000"
    model_name = os.getenv("MLFLOW_MODEL_NAME", "beans-disease-classifier")
    model_alias = os.getenv("MLFLOW_MODEL_ALIAS", "production")
    print(f"MLflow Tracking URI: {tracking_uri}")
    print(f"Model Name: {model_name}")
    print(f"Model Alias: {model_alias}")

    # set tracking URI
    mlflow.set_tracking_uri(tracking_uri)

    # Get model URI using model name and alias
    model_uri = f"models:/{model_name}@{model_alias}"

    # Load the model using the model URI
    try:
        print(f"Loading model: {model_uri}")
        # local_model = mlflow.pyfunc.load_model(model_uri)
        local_model = mlflow.transformers.load_model(model_uri)
        print("Loaded model:", local_model)
        print("Model type:", type(local_model))
        print("Is None:", local_model is None)
        models[model_name] = local_model

    # Raise an exception if the model cannot be loaded
    except Exception as e:
        print(f"Error loading model: {e}")
        raise HTTPException(status_code=503, detail="Model not loaded")

    # Store the model in the global dictionary
    app.state.models = models
    yield
    # Clear the model from memory when the app is shutting down
    app.state.models = None


# Create a FastAPI app
app = FastAPI(lifespan=lifespan)


class PredictionResponse(BaseModel):
    label: str
    score: float


# TODO: Implement a check that returns 200 if the model is ready, 503 otherwise.
@app.get("/health")
def health_check():
    print(app.state.models)
    if app.state.models.get("beans-disease-classifier") is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return {"status": "ok"}

# Use the response model PredictionResponse to validate the response
@app.post("/predict", response_model=PredictionResponse)
async def predict(file: UploadFile = File(...)):
    # Check if the model is loaded and return 503 if not
    health_check()
    
    # Read the uploaded image
    #Hint: https://fastapi.tiangolo.com/tutorial/request-files/
    request_object_content = await file.read()

    # Convert bytes to PIL Image and ensure it's in RGB format
    image = Image.open(io.BytesIO(request_object_content)).convert("RGB")

    # Run inference
    model = app.state.models.get("beans-disease-classifier")
    # # Convert image input into a DataFrame
    # input_data = pd.DataFrame({
    #     "inputs": [image]
    # })
    prediction = model.predict(image)

    # Return the predicted label and confidence score
    result = prediction[0]
    return PredictionResponse(
        label=result["label"],
        score=result["score"]
    )

if __name__ == "__main__":
    import uvicorn

    # Run the FastAPI app using uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)