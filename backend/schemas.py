from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator
from services import generate_supplier_links

#Locations
class LocationBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    cabinet: str = Field(
        min_length=1, max_length=50,
        description="Primary storage cabinet identifier",
        examples=["Cabinet A"]
    )
    drawer: str = Field(
        min_length=1, max_length=50,
        description="Specific drawer label inside the cabinet",
        examples=["D1"]
    )
    compartment: str | None = Field(
        default=None,
        max_length=50,
        description="Optional subdivision slot inside the drawer",
        examples=["C-03"]
    )

class LocationCreate(LocationBase):
    pass

class LocationResponse(LocationBase):
    id: int = Field(description="Unique ID for the storage location")
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)


#Components
class ComponentBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(
        min_length=1, max_length=120,
        description="Component title and specification",
        examples=["10kΩ Resistor 1/4W 5%"]
    )
    category: str = Field(
        min_length=1, max_length=50,
        description="Hardware classification (e.g., Resistor, Capacitor, IC)",
        examples=["Resistor"]
    )
    package_type: str = Field(
        min_length=1, max_length=50,
        description="Physical mounting footprint (e.g., Through-Hole, SMD 0805)",
        examples=["Through-Hole"]
    )
    quantity: int = Field(
        default=0,
        ge=0,
        description="Current stock count of the component",
        examples=[150]
    )
    min_threshold: int = Field(
        default=10,
        ge=0,
        description="Safety stock threshold that triggers low-stock alerts",
        examples=[20]
    )
    unit_price: float = Field(
        default=0.05,
        ge=0.0,
        description="Estimated cost per unit in USD",
        examples=[0.05]
    )
    location_id: int | None = Field(
        default=None,
        description="Foreign key ID pointing to the assigned storage location",
        examples=[1]
    )

class ComponentCreate(ComponentBase):
    pass

class ComponentUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(
        default=None,
        min_length=1, max_length=120,
        description="Updated component title"
    )
    category: str | None = Field(
        default=None,
        min_length=1, max_length=50,
        description="Updated hardware classification"
    )
    package_type: str | None = Field(
        default=None,
        min_length=1, max_length=50,
        description="Updated mounting footprint"
    )
    min_threshold: int | None = Field(
        default=None,
        ge=0,
        description="Updated low-stock alert threshold"
    )
    unit_price: float | None = Field(
        default=None,
        ge=0.0,
        description="Updated unit price"
    )
    location_id: int | None = Field(
        default=None,
        description="Updated storage location ID (pass null to unassign)"
    )

    @field_validator(
        "name", "category", "package_type","min_threshold", "unit_price", mode="before"
    )
    @classmethod
    def reject_explicit_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class StockAdjustment(BaseModel):
    adjustment: int = Field(
        description="Signed integer indicating stock change. Positive for addition, negative for subtraction.",
        examples=[5, -3]
    )

class ComponentResponse(ComponentBase):
    id: int = Field(description="Unique ID for the component")
    location: LocationResponse | None = Field(
        default=None,
        description="Nested physical storage location details"
    )

    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)

    @computed_field(description="True if quantity is at or below min_threshold")
    @property
    def is_low_stock(self) -> bool:
        return self.quantity <= self.min_threshold

    @computed_field(description="Auto generated supplier search URLs for restocking")
    @property
    def supplier_links(self) -> dict[str, str]:
        return generate_supplier_links(self.name)


#BOM and Projects
class BOMItemCreate(BaseModel):
    component_id: int = Field(
        description="ID of the required component from the inventory",
        examples=[1]
    )
    quantity_required: int = Field(
        gt=0, examples=[4],
        description="Number of units of the component needed for the project"
    )

class BOMItemResponse(BaseModel):
    component_id: int = Field(description="ID of the required component")
    quantity_required: int = Field(description="Units required for the project")
    component: ComponentResponse = Field(description="Full component details and stock state")

    model_config = ConfigDict(from_attributes=True)

    @computed_field(description="Subtotal cost for this BOM line item (unit_price * quantity_required)")
    @property
    def line_cost(self) -> float:
        return round(self.component.unit_price * self.quantity_required, 2)

    @computed_field(description="Deficit count if required quantity exceeds available stock, otherwise 0")
    @property
    def missing_quantity(self) -> int:
        return max(0, self.quantity_required - self.component.quantity)

class ShortageDetail(BaseModel):
    component_id: int = Field(description="ID of the short component")
    component_name: str = Field(description="Name of the short component")
    required: int = Field(description="Quantity needed for the build")
    available: int = Field(description="Quantity currently in stock")
    missing: int = Field(description="Net shortage count (required - available)")

class ProjectCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(
        min_length=1, max_length=120,
        description="Hardware project or PCB assembly title",
        examples=["5v USB-C Regulator"]
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Optional notes on board revision or build scope",
        examples=["Rev 1.2 power delivery board"]
    )
    items: list[BOMItemCreate] = Field(
        min_length=1,
        description="List of required components and quantities required for the project"
    )

class ProjectResponse(BaseModel):
    id: int = Field(description="Unique ID for the project")
    name: str = Field(description="Project title")
    description: str | None = Field(default=None, description="Optional project notes")
    items: list[BOMItemResponse] = Field(description="Complete Bill of Materials line items with stock state and cost")
    model_config = ConfigDict(from_attributes=True)

    @computed_field(description="Total estimated cost to assemble one unit of the project")
    @property
    def total_build_cost(self) -> float:
        return round(sum(item.line_cost for item in self.items), 2)

    @computed_field(description="True only if every BOM item has sufficient stock on hand to complete the build")
    @property
    def can_build(self) -> bool:
        return all(item.missing_quantity == 0 for item in self.items)

    @computed_field(description="List of component deficits blocking the build, if any")
    @property
    def shortages(self) -> list[ShortageDetail]:
        result =[]
        for item in self.items:
            if item.missing_quantity > 0:
                result.append( 
                    ShortageDetail(
                        component_id=item.component_id,
                        component_name=item.component.name,
                        required=item.quantity_required,
                        available=item.component.quantity,
                        missing=item.missing_quantity
                    )
                )
        return result

class BuildExecutionResponse(BaseModel):
    project_id: int = Field(description="ID of built project")
    project_name: str = Field(description="Name of the built project")
    status: str = Field(description="Transaction outcome status", examples=["completed"])
    deducted_components: int = Field(description="Number of distinct BOM line items deducted")
    message: str = Field(description="Human readable confirmation summary")


#CV recognition
class ResistorScanResponse(BaseModel):
    bands: list[str] = Field(
        description="Detected EIA color bands ordered from left to right",
        examples=[["brown", "black", "orange", "gold"]]
    )
    value_ohms: float = Field(
        description="Calculated electrical resistance value in Ohms",
        examples=[10000.0]
    )
    tolerance_pct: float = Field(
        default=5.0,
        description="Tolerance rating percentage decoded from the final band",
        examples=[5.0]
    )
    formatted_value: str = Field(
        description="Human readable resistance and tolerance string for UI display",
        examples=["10 kΩ ±5%"]
    )