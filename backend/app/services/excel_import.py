from __future__ import annotations
import io, re
from openpyxl import load_workbook
from sqlalchemy.orm import Session
from .. import models

DEFAULT_BEND_RATIO = 0.70
DEFAULT_ROLL_RATIO = 0.30
ROLL_KW = re.compile(r"\b(ROLL|ROLLED|ROLLING|CYL|CYLINDER|RADIUS)\b", re.I)
BEND_KW = re.compile(r"\b(BEND|BENT|PRESS|BRAKE|FOLD)\b", re.I)

def _to_float(x) -> float:
    try:
        if x is None: return 0.0
        if isinstance(x, (int, float)): return float(x)
        s = str(x).strip()
        if s == "": return 0.0
        return float(s)
    except Exception:
        return 0.0

def _find_header_row(ws) -> int:
    for r in range(1, 25):
        for c in range(1, 80):
            v = ws.cell(r,c).value
            if isinstance(v,str) and v.strip().upper() == "PART NO.":
                return r
    raise ValueError("Header row not found (expected 'PART NO.')")

def import_bom_from_excel(db: Session, product_id: int, filename: str, content_bytes: bytes, created_by: int):
    wb = load_workbook(io.BytesIO(content_bytes), data_only=True)
    ws = wb.active
    header_row = _find_header_row(ws)

    headers = {}
    for c in range(1, 80):
        v = ws.cell(header_row, c).value
        if isinstance(v, str) and v.strip():
            headers[v.strip().upper()] = c

    def col(name: str):
        return headers.get(name.upper())

    c_partno = col("PART NO.")
    c_desc = col("DESCRIPTION")
    c_mat = col("ECE MATERIAL")
    c_alt = col("ALTERNATE MATERIAL")
    c_thk = col("THK")
    c_qtyset = col("QTY/SET")
    c_wt = col("UNIT WT in kgs".upper()) or col("UNIT WT IN KGS")
    c_cut = col("OXY CUT Time (Min)".upper()) or col("OXY CUT TIME (MIN)")
    c_bev = col("BEVELLING Time (Min)".upper()) or col("BEVELLING TIME (MIN)")
    c_rb = col("ROLL / BENDING Time (Min)".upper()) or col("ROLL / BENDING TIME (MIN)")
    c_drill = col("DRILL Time (Min)".upper()) or col("DRILL TIME (MIN)")
    c_mach = col("MACHINING Time (Min)".upper()) or col("MACHINING TIME (MIN)")
    c_tack = col("Tack welding Time (Min)".upper()) or col("TACK WELDING TIME (MIN)")
    c_full = col("Full Welding Time (Min)".upper()) or col("FULL WELDING TIME (MIN)")
    c_shot = col("Shot Balsting Time (Min)".upper()) or col("SHOT BALSTING TIME (MIN)") or col("SHOT BLASTING TIME (MIN)")
    c_paint = col("Paintitng Time (Min)".upper()) or col("PAINTITNG TIME (MIN)") or col("PAINTING TIME (MIN)")
    c_rem = col("REMARKS")

    if not (c_partno and c_desc and c_qtyset):
        raise ValueError("Missing required columns (PART NO., DESCRIPTION, QTY/SET)")

    bom = models.ProductBOM(product_id=product_id, bom_version="v1", source_filename=filename, created_by=created_by)
    db.add(bom); db.commit(); db.refresh(bom)

    # Product-level ops row
    op_row = header_row + 1
    if not (ws.cell(op_row, c_partno).value or "").strip():
        tack_v = _to_float(ws.cell(op_row, c_tack).value) if c_tack else 0
        full_v = _to_float(ws.cell(op_row, c_full).value) if c_full else 0
        shot_v = _to_float(ws.cell(op_row, c_shot).value) if c_shot else 0
        paint_v = _to_float(ws.cell(op_row, c_paint).value) if c_paint else 0
        if tack_v>0: db.add(models.ProductLevelOperation(bom_id=bom.id, process_code="FITUP", time_per_product_min=tack_v))
        if full_v>0: db.add(models.ProductLevelOperation(bom_id=bom.id, process_code="WELD", time_per_product_min=full_v))
        if shot_v>0: db.add(models.ProductLevelOperation(bom_id=bom.id, process_code="SHOT", time_per_product_min=shot_v))
        if paint_v>0: db.add(models.ProductLevelOperation(bom_id=bom.id, process_code="PAINT", time_per_product_min=paint_v))
        db.commit()

    start_row = header_row + 2
    imported = 0
    for r in range(start_row, ws.max_row+1):
        partno = ws.cell(r, c_partno).value
        if partno is None or str(partno).strip()=="":
            continue
        partno = str(partno).strip()
        desc = str(ws.cell(r, c_desc).value or "").strip()
        qtyset = _to_float(ws.cell(r, c_qtyset).value)
        if qtyset <= 0:
            continue
        mat = str(ws.cell(r, c_mat).value or "").strip() if c_mat else ""
        alt = str(ws.cell(r, c_alt).value or "").strip() if c_alt else ""
        thk = _to_float(ws.cell(r, c_thk).value) if c_thk else 0
        wt = _to_float(ws.cell(r, c_wt).value) if c_wt else 0
        rem = str(ws.cell(r, c_rem).value or "").strip() if c_rem else ""

        part = db.query(models.Part).filter(models.Part.part_no==partno).first()
        if not part:
            part = models.Part(part_no=partno, part_name=desc, material_primary=mat, material_alt=alt, thickness_mm=thk, unit_weight_kg=wt)
            db.add(part); db.commit(); db.refresh(part)

        cut = _to_float(ws.cell(r, c_cut).value) if c_cut else 0
        bev = _to_float(ws.cell(r, c_bev).value) if c_bev else 0
        rb = _to_float(ws.cell(r, c_rb).value) if c_rb else 0
        drill = _to_float(ws.cell(r, c_drill).value) if c_drill else 0
        mach = _to_float(ws.cell(r, c_mach).value) if c_mach else 0
        tack = _to_float(ws.cell(r, c_tack).value) if c_tack else 0
        fullw = _to_float(ws.cell(r, c_full).value) if c_full else 0
        shot = _to_float(ws.cell(r, c_shot).value) if c_shot else 0
        paint = _to_float(ws.cell(r, c_paint).value) if c_paint else 0

        bend_min = roll_min = 0.0
        if rb > 0:
            text = f"{desc} {rem}"
            if ROLL_KW.search(text) and not BEND_KW.search(text):
                roll_min = rb
            elif BEND_KW.search(text) and not ROLL_KW.search(text):
                bend_min = rb
            else:
                bend_min = rb * DEFAULT_BEND_RATIO
                roll_min = rb * DEFAULT_ROLL_RATIO

        db.add(models.BOMLine(
            bom_id=bom.id, part_id=part.id, qty_per_set=qtyset, remarks=rem,
            time_cut_min=cut, time_bevel_min=bev, time_bend_min=bend_min, time_roll_min=roll_min,
            time_drill_min=drill, time_mach_min=mach,
            time_fitup_min=tack, time_weld_min=fullw, time_shot_min=shot, time_paint_min=paint
        ))
        imported += 1
        if imported % 100 == 0:
            db.commit()
    db.commit()
    return {"bom_id": bom.id, "imported_lines": imported}
