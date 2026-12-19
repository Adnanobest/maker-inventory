from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload
from typing import Annotated

from schemas import ComponentCreate, ComponentResponse, ComponentUpdate, StockAdjustment
from models import Component, ProjectItem, StorageLocation
from database import get_db

router = APIRouter(prefix="/components", tags=["Components Inventory"])

DatabaseDep = Annotated[Session, Depends(get_db)]


def _get_component_with_location(component_id: int, db: Session) -> Component:
    stmt = (
        select(Component)
        .options(joinedload(Component.location))
        .where(Component.id == component_id)
    )
    comp = db.scalar(stmt)
    if not comp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Component with ID {component_id} not found"
        )
    return comp


@router.get("/", response_model=list[ComponentResponse])
def list_components(
    db: DatabaseDep,
    search: Annotated[str | None, Query(description="Filter by part name")] = None,
    category: Annotated[str | None, Query(description="Filter by category")] = None,
    location_id: Annotated[int | None, Query(description="Filter by storage location ID")] = None,
    low_stock_only: Annotated[bool, Query(description="Only items at/below threshold")] = False,
    skip: Annotated[int, Query(ge=0, description="Number of records to skip")] = 0,
    limit: Annotated[int, Query(ge=1, le=200, description="Maximum number of records to return")] = 50
):
    stmt = select(Component).options(joinedload(Component.location)).order_by(Component.name)

    if search:
        stmt = stmt.where(Component.name.ilike(f"%{search.strip()}%"))
    if category:
        stmt = stmt.where(Component.category.ilike(category.strip()))
    if location_id is not None:
        stmt = stmt.where(Component.location_id == location_id)
    if low_stock_only:
        stmt = stmt.where(Component.quantity <= Component.min_threshold)

    stmt = stmt.offset(skip).limit(limit)
    
    return db.scalars(stmt).all()


@router.get("/{component_id}", response_model=ComponentResponse)
def get_component(component_id: int, db: DatabaseDep):
    return _get_component_with_location(component_id, db)


@router.post("/", response_model=ComponentResponse, status_code=status.HTTP_201_CREATED)
def create_component(comp_in: ComponentCreate, db: DatabaseDep):
    if comp_in.location_id is not None and not db.get(StorageLocation, comp_in.location_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target storage location with ID {comp_in.location_id} does not exist"
        )

    new_comp = Component(**comp_in.model_dump())
    db.add(new_comp)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Component could not be saved due to a database constraint violation"
        ) from exc
    return _get_component_with_location(new_comp.id, db)

@router.patch("/{component_id}", response_model=ComponentResponse)
def update_component(component_id: int, comp_in: ComponentUpdate, db: DatabaseDep):
    comp = db.get(Component, component_id)
    if not comp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Component with ID {component_id} not found"
        )
    update_data = comp_in.model_dump(exclude_unset=True)

    if "location_id" in update_data and update_data["location_id"] is not None:
        if not db.get(StorageLocation, update_data["location_id"]):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Target storage location with ID {update_data['location_id']} does not exist"
            )

    for field, value in update_data.items():
        setattr(comp, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Component could not be updated due to a database constraint violation"
        ) from exc
    return _get_component_with_location(comp.id, db)


@router.patch("/{component_id}/adjust-stock", response_model=ComponentResponse)
def adjust_stock(component_id: int, audit: StockAdjustment, db: DatabaseDep):
    result = db.execute(
        update(Component)
        .where(
            Component.id == component_id,
            Component.quantity + audit.adjustment >= 0,
        )
        .values(quantity=Component.quantity + audit.adjustment)
    )
    if result.rowcount != 1:
        db.rollback()
        comp = db.get(Component, component_id)
        if not comp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Component with ID {component_id} not found",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot deduct {abs(audit.adjustment)} units with only {comp.quantity} in stock",
        )

    db.commit()
    return _get_component_with_location(component_id, db)


@router.delete("/{component_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_component(component_id: int, db: DatabaseDep):
    stmt = (
        select(Component)
        .options(selectinload(Component.bom_usages).joinedload(ProjectItem.project))
        .where(Component.id == component_id)
    )
    comp = db.scalar(stmt)
    if not comp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Component with ID {component_id} not found",
        )
    if comp.bom_usages:
        project_names = sorted({usage.project.name for usage in comp.bom_usages})
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Cannot delete component because it is referenced in one or more project BOMs",
                "projects": project_names,
            }
        )

    db.delete(comp)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete component because it is referenced by a project BOM",
        ) from exc