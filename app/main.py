import os, re, unicodedata
from pathlib import Path

from dotenv import load_dotenv
# Resolve project root (~/labhub) and load .env explicitly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=PROJECT_ROOT / ".env")

from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
# You can import Jinja2Templates from FastAPI directly (recommended by docs)
from fastapi.templating import Jinja2Templates  # was: starlette.templating
from app.auth import password_gate, set_cookie
from app.models import SessionLocal, init_db, Project

def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii","ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return value[:60]

app = FastAPI()
app.middleware("http")(password_gate)
templates = Jinja2Templates(directory="app/templates")
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.on_event("startup")
def startup():
    init_db()

@app.get("/login", response_class=HTMLResponse)
def login_get(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "msg": ""})

@app.post("/login", response_class=HTMLResponse)
def login_post(request: Request, password: str = Form(...)):
    if password == os.environ.get("APP_SHARED_PASSWORD", ""):
        resp = RedirectResponse(url="/", status_code=303)
        set_cookie(resp)
        return resp
    return templates.TemplateResponse("login.html", {"request": request, "msg": "Wrong password."})

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    db = SessionLocal()
    projects = db.query(Project).order_by(Project.created_at.desc()).all()
    db.close()
    return templates.TemplateResponse("index.html", {"request": request, "projects": projects})

@app.get("/project/new", response_class=HTMLResponse)
def project_new_get(request: Request):
    return templates.TemplateResponse("project_new.html", {"request": request})

@app.post("/project/new")
def project_new_post(name: str = Form(...)):
    db = SessionLocal()
    slug = slugify(name)
    base = slug; i = 2
    while db.query(Project).filter_by(slug=slug).first():
        slug = f"{base}-{i}"; i += 1
    p = Project(name=name, slug=slug)
    db.add(p); db.commit(); db.close()
    return RedirectResponse(url=f"/project/{slug}", status_code=303)

@app.get("/project/{slug}", response_class=HTMLResponse)
def project_dashboard(slug: str, request: Request):
    db = SessionLocal()
    p = db.query(Project).filter_by(slug=slug).first()
    db.close()
    if not p:
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse("project_dashboard.html", {"request": request, "p": p})

from fastapi.responses import RedirectResponse  # keep if not already present

@app.get("/logout")
def logout():
    resp = RedirectResponse(url="/login", status_code=303)
    resp.delete_cookie("lab_auth")  # clears the shared-auth cookie
    return resp

# --- minimal upload page route (optional if you already have one) ---
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

try:
    app
except NameError:
    app = FastAPI()

templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

from app.routes import presign, ingest, dashboard
app.include_router(presign.router)
app.include_router(ingest.router)
app.include_router(dashboard.router)

@app.get("/upload", response_class=HTMLResponse)
def upload_page(request: Request):
    return templates.TemplateResponse("upload.html", {"request": request})
