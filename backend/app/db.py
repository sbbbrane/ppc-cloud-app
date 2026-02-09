import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./ppc.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    from . import models
    Base.metadata.create_all(bind=engine)
    from sqlalchemy.orm import Session
    with Session(engine) as db:
        # roles
        if db.query(models.Role).count() == 0:
            for r in ["Admin","Planner","Supervisor","Store","QC","Management"]:
                db.add(models.Role(name=r))
            db.commit()
        # admin user
        if db.query(models.User).count() == 0:
            admin_role = db.query(models.Role).filter(models.Role.name=="Admin").first()
            from .auth import hash_password
            db.add(models.User(username="admin", name="Admin", password_hash=hash_password("admin123"), role_id=admin_role.id, is_active=True))
            db.commit()
        # processes
        if db.query(models.Process).count() == 0:
            proc = [
                ("CUT","Cutting",1),
                ("BEV","Beveling",2),
                ("BEND","Bending (Pressbrake)",3),
                ("ROLL","Rolling",4),
                ("DRILL","Drilling",5),
                ("MACH","Machining (HMC/VMC)",6),
                ("FITUP","Fit-up / Tack",7),
                ("WELD","Welding",8),
                ("DRESS","Dressing / Grinding",9),
                ("SHOT","Shot Blasting",10),
                ("PAINT","Painting",11),
            ]
            for code,name,seq in proc:
                db.add(models.Process(code=code, name=name, sequence_no=seq))
            db.commit()
        # shifts
        if db.query(models.Shift).count() == 0:
            db.add(models.Shift(name="Shift-1", start_time="08:00", end_time="16:00", hours=8))
            db.add(models.Shift(name="Shift-2", start_time="16:00", end_time="00:00", hours=8))
            db.commit()
        # machines
        if db.query(models.Machine).count() == 0:
            defaults = [
                ("Oxy Cutting", "CUT", 1),
                ("Laser Cutting", "CUT", 1),
                ("Plasma Cutting", "CUT", 1),
                ("Pressbrake", "BEND", 1),
                ("Rolling Machine", "ROLL", 1),
                ("Drill", "DRILL", 2),
                ("HMC/VMC", "MACH", 1),
                ("Welding Machine", "WELD", 8),
                ("Shot Blasting", "SHOT", 1),
                ("Paint Booth", "PAINT", 1),
            ]
            for name, code, cnt in defaults:
                db.add(models.Machine(name=name, process_code=code, machine_count=cnt))
            db.commit()
        # manpower
        if db.query(models.Manpower).count() == 0:
            defaults = [
                ("Beveling Team", "BEV", 2),
                ("Pressbrake Operator", "BEND", 1),
                ("Rolling Operator", "ROLL", 1),
                ("Drill Operators", "DRILL", 2),
                ("Machining Operator", "MACH", 1),
                ("Fitters", "FITUP", 5),
                ("Welders", "WELD", 6),
                ("Dressing Team", "DRESS", 4),
                ("Shot Blasting Operator", "SHOT", 1),
                ("Painter", "PAINT", 1),
            ]
            for name, code, cnt in defaults:
                db.add(models.Manpower(name=name, process_code=code, people_count=cnt))
            db.commit()
