from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from typing import Annotated

from schemas import LocationCreate, LocationResponse
from models import StorageLocation
from database import get_db

router = APIRouter(prefix="/locations", tags=["Storage Locations"])

DatabaseDep = Annotated[Session, Depends(get_db)]


@router.get("/", response_model=list[LocationResponse])
def list_locations(db: DatabaseDep):
    stmt = select(StorageLocation).order_by(
        StorageLocation.cabinet, StorageLocation.drawer, StorageLocation.compartment
    )
    return db.scalars(stmt).all()


@router.get("/{location_id}", response_model=LocationResponse)
def get_location(location_id: int, db: DatabaseDep):
    loc = db.get(StorageLocation, location_id)
    if not loc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Storage location {location_id} not found"
            )
    return loc


@router.post("/", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
def create_location(location_in: LocationCreate, db: DatabaseDep):
    existing_stmt = select(StorageLocation).where(
        StorageLocation.cabinet == location_in.cabinet,
        StorageLocation.drawer == location_in.drawer,
        StorageLocation.compartment == location_in.compartment
    )
    if db.scalar(existing_stmt):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This exact cabinet/drawer/compartment combination already exists"
        )

    db_loc = StorageLocation(**location_in.model_dump())
    db.add(db_loc)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This exact cabinet/drawer/compartment combination already exists"
        ) from exc
    db.refresh(db_loc)
    return db_loc


@router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_location(location_id: int, db: DatabaseDep):
    stmt = (
        select(StorageLocation)
        .options(selectinload(StorageLocation.components))
        .where(StorageLocation.id == location_id)
    )
    loc = db.scalar(stmt)

    if not loc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Storage location {location_id} not found"
        )
    if loc.components:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete a location that still holds inventory components"
        )

    db.delete(loc)
    db.commit()