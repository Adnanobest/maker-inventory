import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from typing import Annotated

from schemas import BuildExecutionResponse, ProjectCreate, ProjectResponse                   
from models import Component, Project, ProjectItem
from database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects", tags=["BOM & Builds", "Projects"])

DatabaseDep = Annotated[Session, Depends(get_db)]

def _get_project_with_bom(project_id: int, db: Session) -> Project:
    stmt = (
        select(Project)
        .options(
            selectinload(Project.items)
            .joinedload(ProjectItem.component)
            .joinedload(Component.location)
        )
        .where(Project.id == project_id)
    )
    project = db.scalar(stmt)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with ID {project_id} not found"
        )
    return project


@router.get("/", response_model=list[ProjectResponse])
def list_projects(db: DatabaseDep):
    stmt = (
        select(Project)
        .options(
            selectinload(Project.items)
            .joinedload(ProjectItem.component)
            .joinedload(Component.location)
        )
        .order_by(Project.id.desc())
    )
    return db.scalars(stmt).all()


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: int, db: DatabaseDep):
    return _get_project_with_bom(project_id, db)


@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(project_in: ProjectCreate, db: DatabaseDep):
    #merge duplicate components so composite PK (project_id, component_id) never collides
    merged_quantities: dict[int, int] = {}
    for item in project_in.items:
        merged_quantities[item.component_id] = (
            merged_quantities.get(item.component_id, 0) + item.quantity_required 
        )

    #verify that all referenced components exist in the inventory before writing
    for comp_id in merged_quantities:
        if not db.get(Component, comp_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Component with ID {comp_id} in BOM does not exist in inventory"
            )

    new_project = Project(name=project_in.name, description=project_in.description)
    db.add(new_project)
    try:
        db.flush()
        for comp_id, qty in merged_quantities.items():
            db.add(
                ProjectItem(
                    project_id=new_project.id,
                    component_id=comp_id,
                    quantity_required=qty
                )
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="One or more BOM components changed or no longer exist; please retry"
        ) from exc

    return _get_project_with_bom(new_project.id, db)


@router.post("/{project_id}/build", response_model=BuildExecutionResponse)
def execute_project_build(project_id: int, db: DatabaseDep):
    project = _get_project_with_bom(project_id, db)

    if not project.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project has no BOM items to build"
        )

    #Lock referenced component rows in ascending ID order to prevent races & deadlocks
    comp_ids = sorted(item.component_id for item in project.items)
    locked_components = {
        comp.id: comp
        for comp in db.scalars(
            select(Component)
            .where(Component.id.in_(comp_ids))
            .order_by(Component.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).all()
    }

    #check for shortages
    shortages = []
    for item in project.items:
        comp = locked_components[item.component_id]
        if comp.quantity < item.quantity_required:
            shortages.append(
                {
                    "component_id": comp.id,
                    "component_name": comp.name,
                    "required": item.quantity_required,
                    "available": comp.quantity,
                    "missing": item.quantity_required - comp.quantity
                }
            )

    if shortages:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": f"Cannot build project {project.name} due to insufficient inventory stock",
                "shortages": shortages
            }
        )

    #Atomic stock deduction
    try:
        for item in project.items:
            locked_components[item.component_id].quantity -= item.quantity_required
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("Atomic stock deduction failed for project_id=%s", project_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "message": "Atomic stock deduction failed; all stock deductions rolled back",
                "error": str(exc)
            }
        ) from exc

    return BuildExecutionResponse(
        project_id=project.id,
        project_name=project.name,
        status="completed",
        deducted_components=len(project.items),
        message=f"Successfully built project {project.name} and deducted all BOM quantities from inventory stock"
    )

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DatabaseDep):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with ID {project_id} not found"
        )

    db.delete(project)
    db.commit()