from fastapi import FastAPI, Request, Depends, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import io

from .db import get_db, init_db
from .auth import authenticate_user, create_access_token, get_current_user, require_role
from . import models
from .services.excel_import import import_bom_from_excel
from .services.planning import compute_plan_and_schedule, export_daily_report_csv
from .services.po_number import generate_po_number

app = FastAPI(title="PPC MVP", version="0.1.0")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

@app.on_event("startup")
def startup():
    init_db()

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "user": None})

@app.post("/login")
def login(username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = authenticate_user(db, username, password)
    if not user:
        return RedirectResponse(url="/?err=1", status_code=303)
    token = create_access_token({"sub": str(user.id), "role": user.role.name})
    resp = RedirectResponse(url="/dashboard", status_code=303)
    resp.set_cookie("token", token, httponly=True, samesite="lax")
    return resp

@app.get("/logout")
def logout():
    resp = RedirectResponse(url="/", status_code=303)
    resp.delete_cookie("token")
    return resp

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, user=Depends(get_current_user), db: Session = Depends(get_db)):
    wos = db.query(models.WorkOrder).order_by(models.WorkOrder.created_at.desc()).limit(50).all()
    counts = {
        "draft": db.query(models.WorkOrder).filter(models.WorkOrder.status=="DRAFT").count(),
        "released": db.query(models.WorkOrder).filter(models.WorkOrder.status=="RELEASED").count(),
        "in_progress": db.query(models.WorkOrder).filter(models.WorkOrder.status=="IN_PROGRESS").count(),
        "completed": db.query(models.WorkOrder).filter(models.WorkOrder.status=="COMPLETED").count(),
    }
    return templates.TemplateResponse("dashboard.html", {"request": request, "user": user, "wos": wos, "counts": counts})

@app.get("/masters", response_class=HTMLResponse)
def masters(request: Request, user=Depends(require_role(["Admin","Planner"])), db: Session = Depends(get_db)):
    processes = db.query(models.Process).order_by(models.Process.sequence_no).all()
    machines = db.query(models.Machine).all()
    manpower = db.query(models.Manpower).all()
    return templates.TemplateResponse("masters.html", {"request": request, "user": user, "processes": processes, "machines": machines, "manpower": manpower})

@app.get("/products", response_class=HTMLResponse)
def products(request: Request, user=Depends(require_role(["Admin","Planner"])), db: Session = Depends(get_db)):
    products = db.query(models.Product).order_by(models.Product.created_at.desc()).all()
    return templates.TemplateResponse("products.html", {"request": request, "user": user, "products": products})

@app.post("/products")
def create_product(product_code: str = Form(...), product_name: str = Form(...), revision: str = Form("A"), category: str = Form("Bucket"),
                   user=Depends(require_role(["Admin","Planner"])), db: Session = Depends(get_db)):
    p = models.Product(product_code=product_code.strip(), product_name=product_name.strip(), revision=revision.strip(), category=category.strip())
    db.add(p); db.commit()
    return RedirectResponse(url="/products", status_code=303)

@app.get("/bom/upload", response_class=HTMLResponse)
def bom_upload_page(request: Request, user=Depends(require_role(["Admin","Planner"])), db: Session = Depends(get_db)):
    products = db.query(models.Product).order_by(models.Product.product_name).all()
    return templates.TemplateResponse("bom_upload.html", {"request": request, "user": user, "products": products})

@app.post("/bom/upload")
def bom_upload(product_id: int = Form(...), file: UploadFile = File(...), user=Depends(require_role(["Admin","Planner"])), db: Session = Depends(get_db)):
    content = file.file.read()
    result = import_bom_from_excel(db, product_id, file.filename, content, user.id)
    return RedirectResponse(url=f"/bom/result/{result['bom_id']}", status_code=303)

@app.get("/bom/result/{bom_id}", response_class=HTMLResponse)
def bom_result(bom_id: int, request: Request, user=Depends(require_role(["Admin","Planner"])), db: Session = Depends(get_db)):
    bom = db.query(models.ProductBOM).filter(models.ProductBOM.id==bom_id).first()
    if not bom: raise HTTPException(404, "BOM not found")
    lines = db.query(models.BOMLine).filter(models.BOMLine.bom_id==bom_id).limit(200).all()
    return templates.TemplateResponse("bom_result.html", {"request": request, "user": user, "bom": bom, "lines": lines})

@app.get("/wo/new", response_class=HTMLResponse)
def wo_new(request: Request, user=Depends(require_role(["Admin","Planner"])), db: Session = Depends(get_db)):
    products = db.query(models.Product).order_by(models.Product.product_name).all()
    return templates.TemplateResponse("wo_new.html", {"request": request, "user": user, "products": products})

@app.post("/wo/new")
def wo_create(product_id: int = Form(...), qty: int = Form(...), contract_no: str = Form("Cont#001"), priority: str = Form("Normal"),
              start_date: str = Form(...), lead_time_days: int = Form(25),
              user=Depends(require_role(["Admin","Planner"])), db: Session = Depends(get_db)):
    po_no = generate_po_number(db, contract_no.strip(), start_date)
    wo = models.WorkOrder(wo_no=po_no, contract_no=contract_no.strip(), product_id=product_id, qty=int(qty),
                          priority=priority, start_date=start_date, lead_time_days=int(lead_time_days),
                          status="DRAFT", created_by=user.id)
    db.add(wo); db.commit(); db.refresh(wo)
    compute_plan_and_schedule(db, wo.id)
    return RedirectResponse(url=f"/wo/{wo.id}", status_code=303)

@app.get("/wo/{wo_id}", response_class=HTMLResponse)
def wo_detail(wo_id: int, request: Request, user=Depends(get_current_user), db: Session = Depends(get_db)):
    wo = db.query(models.WorkOrder).filter(models.WorkOrder.id==wo_id).first()
    if not wo: raise HTTPException(404, "WO not found")
    loads = db.query(models.WOProcessLoad).filter(models.WOProcessLoad.wo_id==wo_id).order_by(models.WOProcessLoad.sequence_no).all()
    schedule_rows = db.query(models.WOSchedule).filter(models.WOSchedule.wo_id==wo_id).all()
    schedule = {s.process_code: s for s in schedule_rows}
    updates = db.query(models.DailyProduction).filter(models.DailyProduction.wo_id==wo_id).order_by(models.DailyProduction.date.desc()).limit(50).all()
    return templates.TemplateResponse("wo_detail.html", {"request": request, "user": user, "wo": wo, "product": wo.product, "loads": loads, "schedule": schedule, "updates": updates})

@app.post("/wo/{wo_id}/release")
def wo_release(wo_id: int, user=Depends(require_role(["Admin","Planner"])), db: Session = Depends(get_db)):
    wo = db.query(models.WorkOrder).filter(models.WorkOrder.id==wo_id).first()
    if not wo: raise HTTPException(404, "WO not found")
    wo.status = "RELEASED"
    db.commit()
    return RedirectResponse(url=f"/wo/{wo_id}", status_code=303)

@app.get("/update", response_class=HTMLResponse)
def update_page(request: Request, user=Depends(require_role(["Supervisor","Admin","Planner"])), db: Session = Depends(get_db)):
    processes = db.query(models.Process).order_by(models.Process.sequence_no).all()
    wos = db.query(models.WorkOrder).filter(models.WorkOrder.status.in_(["RELEASED","IN_PROGRESS"])).order_by(models.WorkOrder.created_at.desc()).limit(200).all()
    return templates.TemplateResponse("daily_update.html", {"request": request, "user": user, "processes": processes, "wos": wos})

@app.post("/update")
def update_submit(date: str = Form(...), shift: str = Form("Shift-1"), process_code: str = Form(...), wo_id: int = Form(...),
                  planned_qty: int = Form(0), actual_qty: int = Form(...), scrap_qty: int = Form(0), rework_qty: int = Form(0),
                  downtime_min: int = Form(0), downtime_reason: str = Form(""), remarks: str = Form(""),
                  user=Depends(require_role(["Supervisor","Admin","Planner"])), db: Session = Depends(get_db)):
    db.add(models.DailyProduction(date=date, shift=shift, process_code=process_code, wo_id=wo_id,
                                 planned_qty=int(planned_qty), actual_qty=int(actual_qty),
                                 scrap_qty=int(scrap_qty), rework_qty=int(rework_qty),
                                 downtime_min=int(downtime_min), downtime_reason=downtime_reason,
                                 remarks=remarks, updated_by=user.id))
    wo = db.query(models.WorkOrder).filter(models.WorkOrder.id==wo_id).first()
    if wo and wo.status=="RELEASED": wo.status="IN_PROGRESS"
    db.commit()
    compute_plan_and_schedule(db, wo_id, recompute_only_completion=True)
    return RedirectResponse(url=f"/wo/{wo_id}", status_code=303)

@app.get("/reports/daily.csv")
def daily_csv(date: str, user=Depends(require_role(["Management","Planner","Admin"])), db: Session = Depends(get_db)):
    data = export_daily_report_csv(db, date)
    return StreamingResponse(io.BytesIO(data), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=daily_production_{date}.csv"})
