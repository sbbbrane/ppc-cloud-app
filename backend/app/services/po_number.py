import re
from sqlalchemy.orm import Session
from .. import models

def generate_po_number(db: Session, contract_no: str, date_str: str) -> str:
    last = db.query(models.WorkOrder).order_by(models.WorkOrder.id.desc()).first()
    next_serial = 1
    if last and last.wo_no:
        m = re.match(r"PO-(\d{8})-", last.wo_no)
        if m:
            next_serial = int(m.group(1)) + 1
    yyyy, mm, dd = date_str.split("-")
    return f"PO-{next_serial:08d}-{contract_no}-{dd}-{mm}-{yyyy}"
