from pydantic import BaseModel
from typing import Optional

class ComponentCreate(BaseModel):
    name: str
    category: str
    package_type: str
    quantity: int
    min_threshold: int
    unit_price: float
    location_id: Optional[int] = None

class ComponentResponse(ComponentCreate):
    id: int