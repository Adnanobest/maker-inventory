from pydantic import BaseModel, ConfigDict, Field
from typing import Optional,  List

#Locations
class LocationBase(BaseModel):
    cabinet: str = Field(description="Storage cabinet identifier", examples=["A"])
    drawer: str = Field(description="Specific drawer label", examples=["D1"])
    compartment: Optional[str] = Field(default=None, description="Sub-bin slot", examples=["C-03"])

class LocationCreate(LocationBase):
    pass

class LocationResponse(LocationBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


#Components
class ComponentBase(BaseModel):
    name: str = Field(description="Part title and specification", examples=["10k Ohm Resistor 1/4W 5%"])
    category: str = Field(description="Component type", examples=["Resistor"])
    package_type: str = Field(description="Mounting and package footprint", examples=["Through-Hole"])
    quantity: int = Field(default=0, ge=0)
    min_threshold: int = Field(default=10, ge=0)
    unit_price: float = Field(default=0.05, ge=0.0)
    location_id: Optional[int] = None

class ComponentCreate(ComponentBase):
    pass

class ComponentUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    package_type: Optional[str] = None
    min_threshold: Optional[int] = Field(default=None, ge=0)
    unit_price: Optional[float] = Field(default=None, ge=0.0)
    location_id: Optional[int] = None

class StockAdjustment(BaseModel):
    adjustment: int = Field(
        description="Signed integer indicating stock change. Positive for addition, negative for subtraction.",
        examples=[5, -3]
    )

class ComponentResponse(ComponentBase):
    id: int
    is_low_stock: bool
    supplier_links: Optional[dict[str, str]] = None
    location: Optional[LocationResponse] = None

    model_config = ConfigDict(from_attributes=True)


#BOM and Projects
class BOMItemCreate(BaseModel):
    component_id: int
    quantity: int = Field(gt=0, examples=[5])

class ProjectCreate(BaseModel):
    name: str = Field(examples=["5V USB-C Regulator"])
    description: Optional[str] = None
    items: List[BOMItemCreate]

class ResistorScanResponse(BaseModel):
    bands: List[str] = Field(examples=[["brown", "black", "red", "gold"]])
    value_ohms: float = Field(examples=[10000.0])
    tolerance_percent: float = Field(default=5.0)
    formatted_value: str = Field(examples=["10 kΩ ±5%"])