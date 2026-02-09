from sqlalchemy import String, Integer, Boolean, ForeignKey, DateTime, Float, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime
from .db import Base

class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[int] = mapped_column(Integer, ForeignKey("roles.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    role = relationship("Role")

class Process(Base):
    __tablename__ = "processes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    sequence_no: Mapped[int] = mapped_column(Integer)

class Shift(Base):
    __tablename__ = "shifts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    start_time: Mapped[str] = mapped_column(String(10))
    end_time: Mapped[str] = mapped_column(String(10))
    hours: Mapped[int] = mapped_column(Integer, default=8)

class Machine(Base):
    __tablename__ = "machines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    process_code: Mapped[str] = mapped_column(String(20), index=True)
    machine_count: Mapped[int] = mapped_column(Integer, default=1)

class Manpower(Base):
    __tablename__ = "manpower"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    process_code: Mapped[str] = mapped_column(String(20), index=True)
    people_count: Mapped[int] = mapped_column(Integer, default=1)

class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_code: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    product_name: Mapped[str] = mapped_column(String(200))
    revision: Mapped[str] = mapped_column(String(20), default="A")
    category: Mapped[str] = mapped_column(String(50), default="Bucket")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Part(Base):
    __tablename__ = "parts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    part_no: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    part_name: Mapped[str] = mapped_column(String(255))
    material_primary: Mapped[str] = mapped_column(String(255), default="")
    material_alt: Mapped[str] = mapped_column(String(255), default="")
    thickness_mm: Mapped[float] = mapped_column(Float, default=0)
    unit_weight_kg: Mapped[float] = mapped_column(Float, default=0)

class ProductBOM(Base):
    __tablename__ = "product_boms"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"))
    bom_version: Mapped[str] = mapped_column(String(50), default="v1")
    source_filename: Mapped[str] = mapped_column(String(255))
    created_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    product = relationship("Product")

class BOMLine(Base):
    __tablename__ = "bom_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    bom_id: Mapped[int] = mapped_column(Integer, ForeignKey("product_boms.id"))
    part_id: Mapped[int] = mapped_column(Integer, ForeignKey("parts.id"))
    qty_per_set: Mapped[float] = mapped_column(Float, default=1)
    remarks: Mapped[str] = mapped_column(String(255), default="")
    time_cut_min: Mapped[float] = mapped_column(Float, default=0)
    time_bevel_min: Mapped[float] = mapped_column(Float, default=0)
    time_bend_min: Mapped[float] = mapped_column(Float, default=0)
    time_roll_min: Mapped[float] = mapped_column(Float, default=0)
    time_drill_min: Mapped[float] = mapped_column(Float, default=0)
    time_mach_min: Mapped[float] = mapped_column(Float, default=0)
    time_fitup_min: Mapped[float] = mapped_column(Float, default=0)
    time_weld_min: Mapped[float] = mapped_column(Float, default=0)
    time_dress_min: Mapped[float] = mapped_column(Float, default=0)
    time_shot_min: Mapped[float] = mapped_column(Float, default=0)
    time_paint_min: Mapped[float] = mapped_column(Float, default=0)
    bom = relationship("ProductBOM")
    part = relationship("Part")

class ProductLevelOperation(Base):
    __tablename__ = "product_level_operations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    bom_id: Mapped[int] = mapped_column(Integer, ForeignKey("product_boms.id"))
    process_code: Mapped[str] = mapped_column(String(20))
    time_per_product_min: Mapped[float] = mapped_column(Float, default=0)

class WorkOrder(Base):
    __tablename__ = "work_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wo_no: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    contract_no: Mapped[str] = mapped_column(String(50), default="Cont#001")
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"))
    qty: Mapped[int] = mapped_column(Integer, default=1)
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    start_date: Mapped[str] = mapped_column(String(10))
    lead_time_days: Mapped[int] = mapped_column(Integer, default=25)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    created_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    product = relationship("Product")

class WOProcessLoad(Base):
    __tablename__ = "wo_process_loads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wo_id: Mapped[int] = mapped_column(Integer, ForeignKey("work_orders.id"))
    process_code: Mapped[str] = mapped_column(String(20))
    process_name: Mapped[str] = mapped_column(String(100))
    sequence_no: Mapped[int] = mapped_column(Integer)
    total_minutes_planned: Mapped[float] = mapped_column(Float, default=0)
    minutes_completed: Mapped[float] = mapped_column(Float, default=0)

class WOSchedule(Base):
    __tablename__ = "wo_schedule"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wo_id: Mapped[int] = mapped_column(Integer, ForeignKey("work_orders.id"))
    process_code: Mapped[str] = mapped_column(String(20))
    planned_start_date: Mapped[str] = mapped_column(String(10))
    planned_end_date: Mapped[str] = mapped_column(String(10))

class DailyProduction(Base):
    __tablename__ = "daily_production"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[str] = mapped_column(String(10))
    shift: Mapped[str] = mapped_column(String(20))
    process_code: Mapped[str] = mapped_column(String(20))
    wo_id: Mapped[int] = mapped_column(Integer, ForeignKey("work_orders.id"))
    planned_qty: Mapped[int] = mapped_column(Integer, default=0)
    actual_qty: Mapped[int] = mapped_column(Integer, default=0)
    scrap_qty: Mapped[int] = mapped_column(Integer, default=0)
    rework_qty: Mapped[int] = mapped_column(Integer, default=0)
    downtime_min: Mapped[int] = mapped_column(Integer, default=0)
    downtime_reason: Mapped[str] = mapped_column(String(100), default="")
    remarks: Mapped[str] = mapped_column(Text, default="")
    updated_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    wo = relationship("WorkOrder")
