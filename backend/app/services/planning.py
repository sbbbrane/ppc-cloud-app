from __future__ import annotations
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
from .. import models

HOURS_PER_SHIFT = 8
SHIFTS_PER_DAY = 2
WORKING_DAYS = {0,1,2,3,4,5}  # Mon-Sat

def _parse_date(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d")

def _fmt(d: datetime) -> str:
    return d.strftime("%Y-%m-%d")

def _next_working(d: datetime) -> datetime:
    while d.weekday() not in WORKING_DAYS:
        d += timedelta(days=1)
    return d

def _capacity(db: Session, process_code: str) -> float:
    minutes_per_day = HOURS_PER_SHIFT * 60 * SHIFTS_PER_DAY
    machine_count = db.query(func.sum(models.Machine.machine_count)).filter(models.Machine.process_code==process_code).scalar() or 0
    people_count = db.query(func.sum(models.Manpower.people_count)).filter(models.Manpower.process_code==process_code).scalar() or 0
    if people_count <= 0:
        return 0.0
    if machine_count <= 0:
        return people_count * minutes_per_day
    return min(machine_count * minutes_per_day, people_count * minutes_per_day)

def compute_plan_and_schedule(db: Session, wo_id: int, recompute_only_completion: bool=False):
    wo = db.query(models.WorkOrder).filter(models.WorkOrder.id==wo_id).first()
    if not wo:
        return
    bom = db.query(models.ProductBOM).filter(models.ProductBOM.product_id==wo.product_id).order_by(models.ProductBOM.created_at.desc()).first()
    if not bom:
        return

    processes = db.query(models.Process).order_by(models.Process.sequence_no).all()
    if not recompute_only_completion:
        db.query(models.WOProcessLoad).filter(models.WOProcessLoad.wo_id==wo_id).delete()
        db.query(models.WOSchedule).filter(models.WOSchedule.wo_id==wo_id).delete()
        db.commit()

        lines = db.query(models.BOMLine).filter(models.BOMLine.bom_id==bom.id).all()
        prod_ops = db.query(models.ProductLevelOperation).filter(models.ProductLevelOperation.bom_id==bom.id).all()
        total = {p.code: 0.0 for p in processes}

        for ln in lines:
            q = ln.qty_per_set * wo.qty
            total["CUT"] += q * ln.time_cut_min
            total["BEV"] += q * ln.time_bevel_min
            total["BEND"] += q * ln.time_bend_min
            total["ROLL"] += q * ln.time_roll_min
            total["DRILL"] += q * ln.time_drill_min
            total["MACH"] += q * ln.time_mach_min
            total["FITUP"] += q * ln.time_fitup_min
            total["WELD"] += q * ln.time_weld_min
            total["DRESS"] += q * ln.time_dress_min
            total["SHOT"] += q * ln.time_shot_min
            total["PAINT"] += q * ln.time_paint_min

        for op in prod_ops:
            total[op.process_code] += wo.qty * op.time_per_product_min

        for p in processes:
            db.add(models.WOProcessLoad(
                wo_id=wo_id, process_code=p.code, process_name=p.name, sequence_no=p.sequence_no,
                total_minutes_planned=round(total.get(p.code,0.0),2), minutes_completed=0.0
            ))
        db.commit()

        current = _next_working(_parse_date(wo.start_date))
        for p in processes:
            load = total.get(p.code, 0.0)
            cap = _capacity(db, p.code)
            p_start = current
            if load <= 0 or cap <= 0:
                p_end = current
            else:
                rem = load
                d = current
                while rem > 0:
                    d = _next_working(d)
                    used = min(rem, cap)
                    rem -= used
                    if rem > 0:
                        d += timedelta(days=1)
                p_end = _next_working(d)
            db.add(models.WOSchedule(wo_id=wo_id, process_code=p.code, planned_start_date=_fmt(p_start), planned_end_date=_fmt(p_end)))
            current = p_end + timedelta(days=1)
        db.commit()

    # completion update by qty (simple MVP)
    loads = db.query(models.WOProcessLoad).filter(models.WOProcessLoad.wo_id==wo_id).all()
    aq = db.query(models.DailyProduction.process_code, func.sum(models.DailyProduction.actual_qty)).filter(models.DailyProduction.wo_id==wo_id).group_by(models.DailyProduction.process_code).all()
    aq_map = {code:int(v or 0) for code,v in aq}
    for l in loads:
        done_qty = aq_map.get(l.process_code, 0)
        pct = min(1.0, done_qty / max(wo.qty,1))
        l.minutes_completed = round(l.total_minutes_planned * pct, 2)
    db.commit()

def export_daily_report_csv(db: Session, date: str) -> bytes:
    import io, csv
    rows = db.query(models.DailyProduction).filter(models.DailyProduction.date==date).all()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Date","Shift","Process","PO No","Contract No","Product","Planned Qty","Actual Qty","Balance Qty","Scrap Qty","Rework Qty","Downtime (Min)","Downtime Reason","Remarks","SupervisorId"])
    for r in rows:
        wo = r.wo
        bal = max(0, wo.qty - r.actual_qty)
        w.writerow([r.date,r.shift,r.process_code,wo.wo_no,wo.contract_no,wo.product.product_name,r.planned_qty,r.actual_qty,bal,r.scrap_qty,r.rework_qty,r.downtime_min,r.downtime_reason,r.remarks,r.updated_by])
    return out.getvalue().encode("utf-8")
