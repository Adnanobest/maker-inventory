from sqlalchemy import CheckConstraint, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class StorageLocation(Base):
    __tablename__ = "storage_locations"
    __table_args__ = (
        UniqueConstraint(
            "cabinet",
            "drawer",
            "compartment",
            name="uq_cabinet_drawer_compartment",
            postgresql_nulls_not_distinct=True
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    cabinet: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    drawer: Mapped[str] = mapped_column(String(50), nullable=False)
    compartment: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # One-to-Many: One bin location can hold multiple components
    components: Mapped[list["Component"]] = relationship(
        "Component",
        back_populates="location"
    )


class Component(Base):
    __tablename__ = "components"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_component_quantity_non_negative"),
        CheckConstraint("min_threshold >= 0", name="ck_component_threshold_non_negative"),
        CheckConstraint("unit_price >= 0.0", name="ck_component_price_non_negative")
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    package_type: Mapped[str] = mapped_column(String(50), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    min_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.05)

    location_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("storage_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Relationships
    location: Mapped["StorageLocation | None"] = relationship(
        "StorageLocation",
        back_populates="components"
    )
    bom_usages: Mapped[list["ProjectItem"]] = relationship(
        "ProjectItem",
        back_populates="component",
        passive_deletes=True
    )


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # One-to-Many to the ProjectItem association table; deletes BOM rows if project is deleted
    items: Mapped[list["ProjectItem"]] = relationship(
        "ProjectItem",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True
    )


class ProjectItem(Base):
    __tablename__ = "project_items"
    __table_args__ = (
        CheckConstraint("quantity_required > 0", name="ck_bom_quantity_positive")
    ),

    # Composite Primary Key (project_id + component_id)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        primary_key=True
    )
    component_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("components.id", ondelete="RESTRICT"),
        primary_key=True
    )
    quantity_required: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="items")
    component: Mapped["Component"] = relationship("Component", back_populates="bom_usages")