from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload
from models import Component, Project, ProjectItem


class BOMShortageException(Exception):
    def __init__(self, shortages: list[dict]):
        self.shortages = shortages
        super().__init__(f"Insufficient stock for {len(shortages)} BOM component(s).")


def execute_atomic_build(project_id: int, db: Session, build_qty: int = 1) -> dict:
    """
    Executes an all-or-nothing stock deduction for a hardware build.
    Rolls back automatically if any component is insufficient or a DB error occurs.
    """
    if build_qty <= 0:
        raise ValueError("build_qty must be a positive integer")

    stmt = (
        select(Project)
        .options(
            selectinload(Project.items).joinedload(ProjectItem.component),
        )
        .where(Project.id == project_id)
    )
    project = db.scalar(stmt)
    if not project:
        raise ValueError(f"Project {project_id} not found")

    if not project.items:
        raise ValueError("Project contains no BOM line items")

    # Apply deterministic row-level locking on PostgreSQL to prevent race conditions
    is_postgres = db.bind is not None and db.bind.dialect.name == "postgresql"
    if is_postgres:
        component_ids = sorted(item.component_id for item in project.items)
        db.scalars(
            select(Component)
            .where(Component.id.in_(component_ids))
            .order_by(Component.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).all()

    # 1. Pre-flight Shortage Check
    shortages = []
    for item in project.items:
        needed = item.quantity_required * build_qty
        available = item.component.quantity
        if available < needed:
            shortages.append(
                {
                    "component_id": item.component.id,
                    "component_name": item.component.name,
                    "required": needed,
                    "available": available,
                    "missing": needed - available,
                }
            )

    if shortages:
        raise BOMShortageException(shortages)

    # 2. Atomic Stock Deduction
    try:
        for item in project.items:
            item.component.quantity -= item.quantity_required * build_qty
        db.commit()
    except Exception as exc:
        db.rollback()
        raise exc

    return {
        "project_id": project.id,
        "project_name": project.name,
        "status": "completed",
        "deducted_components": len(project.items),
        "message": f"Successfully built {build_qty}x {project.name}. Stock updated atomically.",
    }