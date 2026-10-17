from fastapi import FastAPI, UploadFile, File
from schemas import ComponentCreate, ComponentResponse

app = FastAPI()

temp_db = []

@app.post("/components", response_model=ComponentResponse)
def create_component(item: ComponentCreate):
    new_item = item.model_dump()
    new_item['id'] = len(temp_db) + 1
    temp_db.append(new_item)
    return new_item

@app.get("/components")
def list_components():
    return temp_db

@app.post("/scan-resistor")
def scan_resistor(image: UploadFile = File(...)):
    # Placeholder for image processing logic part
    # returns a hardcoded response for demonstration purposes
    return {
        "bands": ["brown", "black", "red", "gold"],
        "resistance_ohms": 1000,
        "tolerance": 5,
        "formatted": "1 kΩ ±5%"
    }