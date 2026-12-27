"""FastAPI-app: serveert de ingress-UI en een kleine JSON-API.

Alle links in de front-end zijn relatief, zodat de app achter Home Assistant
ingress werkt (die serveert haar onder /api/hassio_ingress/<token>/).
Elke wijziging geeft het volledige project plus de herberekende analyse terug.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import json
import logging
import mimetypes
import os
from datetime import date as _date, datetime, timedelta
from typing import Any, Dict, List, Literal, Optional, Tuple
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import __version__
from . import heatloss, stooklijn
from .balance import DEFAULT_SETTINGS, analyze, norm_room, settings_of, supply_temp_for
from .schema import COMPONENT_LABELS, COMPONENT_TYPES, build_schema
from .store import NotFound, Store, find, new_id, now_iso

_WEB = os.path.join(os.path.dirname(__file__), "web")
_LOGGER = logging.getLogger(__name__)


def _options() -> Dict[str, Any]:
    try:
        with open(os.environ.get("OPTIONS_FILE", "/data/options.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


OPTIONS = _options()
MAX_UPLOAD = int(OPTIONS.get("max_upload_mb", 25)) * 1024 * 1024
store = Store(os.environ.get("DATA_DIR", "/data"))
# Alleen de ingress-proxy van Home Assistant mag de app bereiken (run.sh zet dit); leeg = iedereen
# (lokaal ontwikkelen en tests).
ALLOWED_CLIENTS = {h for h in os.environ.get("ALLOWED_CLIENTS", "").split(",") if h}

# Geen /docs of /openapi.json: de UI is de enige client. De ingebouwde OpenTelemetry-instrumentatie
# van FastAPI staat uit: geen werk per request, en geen omgevingsvariabele die een exporter aanzet.
app = FastAPI(title="Waterzijdig Inregelen", version=__version__,
              docs_url=None, redoc_url=None, openapi_url=None,
              telemetry={"tracing": False, "metrics": False, "logs": False,
                         "operation_spans": False, "auto_configure": False})
# pdf.js is een ES-module; Alpine heeft geen /etc/mime.types en met nosniff moet het type kloppen.
mimetypes.add_type("text/javascript", ".mjs")
app.mount("/static", StaticFiles(directory=os.path.join(_WEB, "static")), name="static")

_CSP = ("default-src 'self'; script-src 'self'; worker-src 'self' blob:; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; "
        "object-src 'none'; base-uri 'none'; form-action 'self'")


@app.middleware("http")
async def _guard(request: Request, call_next):
    if ALLOWED_CLIENTS and (request.client is None or request.client.host not in ALLOWED_CLIENTS):
        return JSONResponse({"detail": "Alleen bereikbaar via Home Assistant"}, status_code=403)
    # Grote bodies weigeren vóórdat ze geparsed (en naar schijf gespoold) worden.
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_UPLOAD + 1024 * 1024:
        return JSONResponse({"detail": f"Bestand groter dan {MAX_UPLOAD // 1024 // 1024} MB"},
                            status_code=413)
    response = await call_next(request)
    # app.js en style.css worden met ?v=<versie> geladen: die mag de browser tot de volgende
    # update bewaren, zodat een paginabezoek geen extra verzoeken via de ingress-proxy kost.
    if (request.url.path.startswith("/static/") and response.status_code == 200
            and request.query_params.get("v") == __version__):
        response.headers["Cache-Control"] = "private, max-age=31536000, immutable"
    response.headers.setdefault("Content-Security-Policy", _CSP)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.exception_handler(NotFound)
async def _not_found(_: Request, exc: NotFound):
    return JSONResponse({"detail": "Niet gevonden"}, status_code=404)


# Velden die de stooklijn niet gebruikt: tijdens een meetronde (de meest voorkomende wijziging)
# en bij het verslepen van elementen hoeft hij dan niet opnieuw berekend te worden.
_NOT_FOR_HEATING = frozenset({"measurements", "x", "y", "notes"})
_heating_cache: Dict[str, Tuple[bytes, Dict[str, Any]]] = {}


def _heating(p: Dict[str, Any]) -> Dict[str, Any]:
    raw = json.dumps([p.get("settings"), p.get("rooms"), p.get("gas_periods"), p.get("knmi"),
                      [{k: v for k, v in e.items() if k not in _NOT_FOR_HEATING}
                       for e in p.get("emitters") or []]],
                     sort_keys=True, default=str).encode()
    key = hashlib.blake2b(raw, digest_size=16).digest()
    hit = _heating_cache.get(p.get("id", ""))
    if hit and hit[0] == key:
        return hit[1]
    res = stooklijn.analyze(p)
    if len(_heating_cache) >= 8:  # alleen de laatst gebruikte projecten bewaren
        _heating_cache.pop(next(iter(_heating_cache)))
    _heating_cache[p.get("id", "")] = (key, res)
    return res


def _out(p: Dict[str, Any]) -> Dict[str, Any]:
    heating = _heating(p)
    # De KNMI-dagtemperaturen (jaren aan dagwaarden) heeft alleen de server nodig; de UI krijgt de
    # samenvatting via "heating". Scheelt tientallen kB per antwoord.
    if (p.get("knmi") or {}).get("temps"):
        p = dict(p, knmi={k: v for k, v in p["knmi"].items() if k != "temps"})
    return {"project": p, "analysis": analyze(p), "schema": build_schema(p), "heating": heating}


# ---- payloads ----------------------------------------------------------------

class _M(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ProjectCreate(_M):
    name: str = Field("Nieuw project", max_length=200)
    address: str = Field("", max_length=300)
    heat_source: Literal["ketel", "warmtepomp", "anders"] = "ketel"


class Settings(_M):
    heat_source: Optional[Literal["ketel", "warmtepomp", "anders"]] = None
    target_dt: Optional[float] = Field(None, ge=0.5, le=60)
    ufh_target_dt: Optional[float] = Field(None, ge=0.5, le=30)
    room_temp: Optional[float] = Field(None, ge=0, le=35)
    supply_temp: Optional[float] = Field(None, ge=20, le=95)
    ufh_supply_temp: Optional[float] = Field(None, ge=20, le=95)
    design_supply_temp: Optional[float] = Field(None, ge=20, le=95)
    ufh_design_supply_temp: Optional[float] = Field(None, ge=20, le=95)
    loss_factor: Optional[float] = Field(None, ge=0.2, le=3)
    gas_kwh_per_m3: Optional[float] = Field(None, ge=5, le=15)
    boiler_efficiency: Optional[float] = Field(None, ge=0.5, le=1.1)
    outdoor_design_temp: Optional[float] = Field(None, ge=-25, le=5)
    heating_limit_temp: Optional[float] = Field(None, ge=10, le=22)
    dhw_gas_m3_year: Optional[float] = Field(None, ge=0, le=5000)
    curve_basis: Optional[Literal["auto", "warmteverlies", "gas"]] = None
    knmi_station: Optional[int] = None

    @field_validator("knmi_station")
    @classmethod
    def _check_station(cls, v):
        if v is not None and v not in stooklijn.STATION_IDS:
            raise ValueError("onbekend KNMI-station")
        return v
    tolerance_pct: Optional[float] = Field(None, ge=0, le=100)
    keep_total_flow: Optional[bool] = None
    method: Optional[Literal["auto", "dt"]] = None
    radiator_exponent: Optional[float] = Field(None, ge=0.8, le=2.0)
    ufh_exponent: Optional[float] = Field(None, ge=0.8, le=2.0)
    radiator_nominal: Optional[List[float]] = Field(None, min_length=3, max_length=3)
    ufh_nominal: Optional[List[float]] = Field(None, min_length=3, max_length=3)


class ValveType(_M):
    id: str = Field(..., min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(..., max_length=100)
    resolution: float = Field(0.5, ge=0, le=100)
    # (stand, kv, label)
    steps: List[Tuple[float, float, str]] = Field(..., min_length=1, max_length=100)

    @field_validator("steps")
    @classmethod
    def _check_steps(cls, v):
        for setting, kv, label in v:
            if not (0 <= setting <= 1000 and 0 <= kv <= 1000) or len(label) > 20:
                raise ValueError("stand en kv tussen 0 en 1000, label max. 20 tekens")
        return v


class ProjectUpdate(_M):
    name: Optional[str] = Field(None, max_length=200)
    address: Optional[str] = Field(None, max_length=300)
    notes: Optional[str] = Field(None, max_length=20000)
    settings: Optional[Settings] = None
    valve_types: Optional[List[ValveType]] = None


class EmitterIn(_M):
    floorplan_id: Optional[str] = None
    x: Optional[float] = Field(None, ge=0, le=1)
    y: Optional[float] = Field(None, ge=0, le=1)
    type: Optional[Literal["radiator", "vloerverwarming", "convector"]] = None
    name: Optional[str] = Field(None, max_length=100)
    room: Optional[str] = Field(None, max_length=100)
    power_w: Optional[float] = Field(None, ge=0, le=100000)
    demand_w: Optional[float] = Field(None, ge=0, le=100000)
    valve_type: Optional[str] = Field(None, max_length=40)
    preset: Optional[float] = Field(None, ge=0, le=1000)
    notes: Optional[str] = Field(None, max_length=5000)


class RoomIn(_M):
    id: Optional[str] = Field(None, max_length=32, pattern=r"^[0-9a-f]+$")
    name: str = Field(..., min_length=1, max_length=100)
    temp: Optional[float] = Field(None, ge=5, le=30)          # ontwerp-binnentemperatuur [°C]
    loss_w: Optional[float] = Field(None, ge=0, le=100000)    # warmteverlies [W]


class RoomsIn(_M):
    rooms: List[RoomIn] = Field(..., max_length=300)


class GasPeriodIn(_M):
    start: _date
    end: _date
    gas_m3: float = Field(..., ge=0, le=100000)
    degree_days: Optional[float] = Field(None, ge=0, le=10000)


class GasPeriodsIn(_M):
    periods: List[GasPeriodIn] = Field(..., max_length=stooklijn.MAX_PERIODS)


class GasText(_M):
    text: str = Field(..., max_length=1_000_000)


class PipeIn(_M):
    points: Optional[List[List[float]]] = Field(None, min_length=2, max_length=500)
    name: Optional[str] = Field(None, max_length=100)


ComponentType = Literal["pomp", "boilervat", "buffervat", "thermostaat", "mengklep"]
_ATTACH = r"^(source|main|(fp|ufh):[0-9a-f]{1,32})$"


class ComponentIn(_M):
    type: Optional[ComponentType] = None
    name: Optional[str] = Field(None, max_length=100)
    attach: Optional[str] = Field(None, pattern=_ATTACH)
    notes: Optional[str] = Field(None, max_length=5000)


class MeasurementIn(_M):
    # Leeg = de cv-temperatuur uit de projectinstellingen geldt als aanvoer.
    t_in: Optional[float] = Field(None, ge=-10, le=110)
    t_out: float = Field(..., ge=-10, le=110)
    t_room: Optional[float] = Field(None, ge=-10, le=40)
    ts: Optional[str] = Field(None, max_length=40)

    @field_validator("ts")
    @classmethod
    def _check_ts(cls, v):
        if v is not None:
            datetime.fromisoformat(v)  # ValueError → 422
        return v


class BatchItem(MeasurementIn):
    emitter_id: str


class BoilerIn(_M):
    t_in: float = Field(..., ge=-10, le=110)
    t_out: float = Field(..., ge=-10, le=110)


class Batch(_M):
    items: List[BatchItem] = Field([], max_length=500)
    boiler: Optional[BoilerIn] = None  # aanvoer/retour bij de warmtebron zelf


class FloorplanUpdate(_M):
    name: Optional[str] = Field(None, max_length=100)
    order: Optional[int] = Field(None, ge=0, le=1000)


# ---- pagina ------------------------------------------------------------------

with open(os.path.join(_WEB, "index.html"), encoding="utf-8") as _fh:
    _INDEX = (_fh.read().replace('"static/app.js"', f'"static/app.js?v={__version__}"')
              .replace('"static/style.css"', f'"static/style.css?v={__version__}"'))


@app.get("/")
async def index():
    return Response(_INDEX, media_type="text/html; charset=utf-8",
                    headers={"Cache-Control": "no-cache"})


@app.get("/api/health")
async def health():
    return {"ok": True, "version": __version__}


# ---- projecten ---------------------------------------------------------------

@app.get("/api/projects")
async def list_projects():
    return store.list()


@app.post("/api/projects")
async def create_project(body: ProjectCreate):
    settings = {"heat_source": body.heat_source,
                "target_dt": 5.0 if body.heat_source == "warmtepomp" else 20.0}
    return _out(store.create(body.name, body.address, settings))


@app.get("/api/projects/{pid}")
async def get_project(pid: str):
    return _out(store.get(pid))


@app.put("/api/projects/{pid}")
async def update_project(pid: str, body: ProjectUpdate):
    p = store.get(pid)
    for k in ("name", "address", "notes"):
        v = getattr(body, k)
        if v is not None:
            p[k] = v
    if body.settings:
        # Alleen meegestuurde velden; null zet een instelling terug naar de standaard
        # (voor de cv-temperatuur: weer per element meten).
        for k, v in body.settings.model_dump(exclude_unset=True).items():
            p["settings"][k] = DEFAULT_SETTINGS[k] if v is None else v
    if body.valve_types is not None:
        p["valve_types"] = [v.model_dump() for v in body.valve_types]
    return _out(store.save(p))


@app.delete("/api/projects/{pid}")
async def delete_project(pid: str):
    store.delete(pid)
    return {"ok": True}


@app.get("/api/projects/{pid}/export.csv")
async def export_csv(pid: str):
    p = store.get(pid)
    analysis = analyze(p)
    a = {r["id"]: r for r in analysis["emitters"]}
    fps = {f["id"]: f["name"] for f in p["floorplans"]}
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["Plattegrond", "Ruimte", "Naam", "Type", "Vermogen (W)", "Warmtevraag (W)",
                "Ventiel", "Stand", "Gemeten op", "Aanvoer", "Retour", "Ruimte °C", "ΔT",
                "Debiet (l/h)", "Doeldebiet (l/h)", "Factor", "Advies stand", "Advies",
                "Ontwerptemp. ruimte", "Warmteverlies deel (W)", "Ontwerpretour",
                "Ontwerpdebiet (l/h)"])
    for e in p["emitters"]:
        r = a.get(e["id"], {})
        w.writerow(_cells([fps.get(e.get("floorplan_id"), ""), e.get("room", ""), e.get("name", ""),
                    e.get("type", ""), e.get("power_w") or "", e.get("demand_w") or "",
                    e.get("valve_type") or "", e.get("preset") if e.get("preset") is not None else "",
                    r.get("measured_at", ""), r.get("t_in", ""), r.get("t_out", ""),
                    r.get("t_room", ""), r.get("dt", ""), _r(r.get("flow_act")),
                    _r(r.get("flow_target")), _r(r.get("ratio"), 2),
                    r.get("preset_advice_label", ""), r.get("advice", ""),
                    _r(r.get("room_temp"), 1), _r(r.get("design_q")),
                    _r(r.get("design_t_out"), 1), _r(r.get("design_flow"))]))
    b = analysis["summary"]["boiler"]
    if b:
        w.writerow(["", "", "Warmtebron", p["settings"].get("heat_source", ""), "", "", "", "", b.get("ts", ""), b.get("t_in", ""),
                    b.get("t_out", ""), "", b.get("dt", ""), "", "", "", "", b.get("warning", "")])
    name = "".join(c for c in p["name"] if c.isalnum() or c in " -_").strip() or "project"
    ascii_name = name.encode("ascii", "ignore").decode().strip() or "project"
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{ascii_name}.csv"; '
                                                    f"filename*=UTF-8''{quote(name)}.csv"})


def _cells(row):
    """Voorkom formule-injectie in Excel: tekst die met = + - @ begint wordt letterlijk."""
    return [f"'{c}" if isinstance(c, str) and c[:1] in ("=", "+", "-", "@", "\t", "\r") else c
            for c in row]


def _r(v, nd=0):
    return "" if v is None else (f"{v:.{nd}f}".replace(".", ","))


# ---- plattegronden ---------------------------------------------------------

_MAGIC = {
    b"\x89PNG\r\n\x1a\n": "png",
    b"\xff\xd8\xff": "jpg",
    b"GIF87a": "gif",
    b"GIF89a": "gif",
}


def _sniff(data: bytes) -> Optional[str]:
    for magic, ext in _MAGIC.items():
        if data.startswith(magic):
            return ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


@app.post("/api/projects/{pid}/floorplans")
async def upload_floorplan(pid: str, file: UploadFile = File(...), name: str = Form(""),
                           width: int = Form(0), height: int = Form(0)):
    store.get(pid)
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, f"Bestand groter dan {MAX_UPLOAD // 1024 // 1024} MB")
    ext = _sniff(data)
    if not ext:
        raise HTTPException(415, "Alleen PNG, JPG, GIF of WebP (PDF wordt in de browser omgezet)")
    if not name:
        name = os.path.splitext(file.filename or "")[0][:100]
    return _out(store.add_floorplan(pid, name[:100], ext, data,
                                    min(max(width, 0), 100000), min(max(height, 0), 100000)))


@app.get("/api/projects/{pid}/floorplans/{fid}/image")
async def floorplan_image(pid: str, fid: str):
    p = store.get(pid)
    fp = find(p["floorplans"], fid)
    path = store.floorplan_path(pid, fp)
    if not os.path.exists(path):
        raise NotFound(fid)
    return FileResponse(path, headers={"Cache-Control": "private, max-age=86400"})


@app.put("/api/projects/{pid}/floorplans/{fid}")
async def rename_floorplan(pid: str, fid: str, body: FloorplanUpdate):
    p = store.get(pid)
    fp = find(p["floorplans"], fid)
    name = (body.name or "").strip()
    if name:
        fp["name"] = name
    if body.order is not None:
        p["floorplans"].remove(fp)
        p["floorplans"].insert(min(body.order, len(p["floorplans"])), fp)
    return _out(store.save(p))


@app.delete("/api/projects/{pid}/floorplans/{fid}")
async def delete_floorplan(pid: str, fid: str):
    return _out(store.delete_floorplan(pid, fid))


# ---- warmteverliesberekening ---------------------------------------------------

def _match_room(name: str, app_rooms: Dict[str, str]) -> Optional[str]:
    """Beste ruimtenaam uit de app voor een naam uit de berekening (of None)."""
    key = norm_room(name)
    if key in app_rooms:
        return app_rooms[key]
    # "0.1 Woonkamer" / "Woonkamer (bg)" ↔ "Woonkamer": zelfde woorden zonder codes
    words = {w for w in key.split() if not w.isdigit()}
    best, score = None, 0.0
    for k, label in app_rooms.items():
        other = {w for w in k.split() if not w.isdigit()}
        digits = {w for w in k.split() if w.isdigit()}
        if not other or not words:
            continue
        # "slaapkamer 1" mag niet op "slaapkamer 2" vallen
        if digits and not digits <= set(key.split()):
            continue
        s = len(words & other) / len(words | other)
        if (other <= words or words <= other) and s > score:
            best, score = label, s
    return best


@app.post("/api/projects/{pid}/heatloss/parse")
async def parse_heatloss(pid: str, file: UploadFile = File(...), kind: str = Form("")):
    """Lees een warmteverliesberekening en geef een voorstel terug; er wordt niets opgeslagen."""
    p = store.get(pid)
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, f"Bestand groter dan {MAX_UPLOAD // 1024 // 1024} MB")
    try:
        rooms = heatloss.parse(data, headerless=kind == "pdf")
    except ValueError as exc:
        raise HTTPException(415, str(exc)) from exc
    app_rooms: Dict[str, str] = {}
    for e in p["emitters"]:
        if norm_room(e.get("room")):
            app_rooms.setdefault(norm_room(e["room"]), e["room"].strip())
    used = set()
    for r in rooms:
        m = _match_room(r["name"], app_rooms)
        r["match"] = m if m and m not in used else None
        if r["match"]:
            used.add(m)
    return {"rooms": rooms, "app_rooms": sorted(app_rooms.values())}


@app.put("/api/projects/{pid}/rooms")
async def set_rooms(pid: str, body: RoomsIn):
    """Vervang de ruimtes uit de warmteverliesberekening (de UI stuurt steeds de hele lijst)."""
    p = store.get(pid)
    known = {r["id"] for r in p["rooms"]}
    seen, rooms = set(), []
    for r in body.rooms:
        name = " ".join(r.name.split())
        key = norm_room(name)
        if not key:
            raise HTTPException(422, "Een ruimte heeft een naam nodig")
        if key in seen:
            raise HTTPException(422, f"Ruimte '{name}' staat er dubbel in")
        seen.add(key)
        rooms.append({"id": r.id if r.id in known else new_id(), "name": name,
                      "temp": r.temp, "loss_w": r.loss_w})
    p["rooms"] = rooms
    return _out(store.save(p))


@app.get("/api/projects/{pid}/heatloss/template.xlsx")
async def heatloss_template(pid: str):
    """Excel-sjabloon met de ruimtes van het project, dat de import zonder meer herkent."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    p = store.get(pid)
    wb = Workbook()
    ws = wb.active
    ws.title = "Warmteverlies"
    ws.append(["Ruimte", "Ontwerptemperatuur (°C)", "Warmteverlies (W)"])
    for c in ws[1]:
        c.font = Font(bold=True)
    names = {norm_room(r["name"]): r for r in p["rooms"]}
    for e in p["emitters"]:
        if norm_room(e.get("room")) and norm_room(e["room"]) not in names:
            names[norm_room(e["room"])] = {"name": e["room"].strip(), "temp": None, "loss_w": None}
    for r in names.values():
        ws.append([r["name"], r.get("temp"), r.get("loss_w")])
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 20
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="warmteverlies.xlsx"'})


# ---- stooklijn: gasverbruik en graaddagen --------------------------------------------

@app.post("/api/projects/{pid}/gas/parse")
async def parse_gas(pid: str, body: GasText):
    """Perioden uit geplakte tekst; er wordt niets opgeslagen."""
    store.get(pid)
    periods, message = stooklijn.parse_periods(body.text)
    return {"periods": periods, "message": message}


@app.put("/api/projects/{pid}/gas/periods")
async def set_gas_periods(pid: str, body: GasPeriodsIn):
    p = store.get(pid)
    out = []
    for g in body.periods:
        if g.end <= g.start:
            raise HTTPException(422, f"Periode {g.start}: de einddatum moet na de begindatum liggen")
        if (g.end - g.start).days > stooklijn.MAX_FETCH_DAYS:
            raise HTTPException(422, f"Periode {g.start}: langer dan 10 jaar")
        out.append({"start": g.start.isoformat(), "end": g.end.isoformat(),
                    "gas_m3": g.gas_m3, "degree_days": g.degree_days})
    p["gas_periods"] = sorted(out, key=lambda g: g["start"])
    return _out(store.save(p))


@app.post("/api/projects/{pid}/gas/knmi")
async def fetch_degree_days(pid: str):
    """Haal de etmaaltemperaturen van het gekozen KNMI-station op voor alle perioden."""
    p = store.get(pid)
    span = stooklijn.periods_span(p["gas_periods"])
    if not span:
        raise HTTPException(422, "Vul eerst perioden met gasverbruik in")
    start, end = span
    end = min(end, _date.today() - timedelta(days=1))
    if (end - start).days > stooklijn.MAX_FETCH_DAYS:
        raise HTTPException(422, "Meer dan 10 jaar aan perioden")
    if end < start:
        raise HTTPException(422, "De perioden liggen in de toekomst")
    station = int(settings_of(p)["knmi_station"])
    try:
        temps = await asyncio.to_thread(stooklijn.fetch_knmi, station, start, end)
    except Exception as exc:  # netwerk, HTTP-fout of onverwacht antwoord
        _LOGGER.warning("KNMI ophalen mislukt: %s", exc)
        raise HTTPException(502, "KNMI niet bereikbaar; vul de graaddagen met de hand in") from exc
    if not temps:
        raise HTTPException(502, "Het KNMI gaf geen temperaturen voor deze periode")
    p = store.get(pid)  # opnieuw lezen: het ophalen kan even duren
    knmi = p.get("knmi") or {}
    if knmi.get("station") != station:
        knmi = {"station": station, "temps": {}}
    knmi["temps"].update(temps)
    knmi["fetched"] = now_iso()
    names = dict(stooklijn.KNMI_STATIONS)
    knmi["name"] = names.get(station, str(station))
    p["knmi"] = knmi
    return _out(store.save(p))


# ---- leidingverloop ----------------------------------------------------------

def _points(pts: List[List[float]]) -> List[List[float]]:
    out = []
    for pt in pts:
        if len(pt) != 2:
            raise HTTPException(422, "Een punt is [x, y]")
        out.append([round(min(1.0, max(0.0, float(v))), 5) for v in pt])
    return out


@app.post("/api/projects/{pid}/floorplans/{fid}/pipes")
async def create_pipe(pid: str, fid: str, body: PipeIn):
    p = store.get(pid)
    fp = find(p["floorplans"], fid)
    if not body.points:
        raise HTTPException(422, "Een leiding heeft minstens twee punten")
    pipe = {"id": new_id(), "name": body.name or "", "points": _points(body.points)}
    fp["pipes"].append(pipe)
    out = _out(store.save(p))
    out["created_id"] = pipe["id"]
    return out


@app.put("/api/projects/{pid}/floorplans/{fid}/pipes/{lid}")
async def update_pipe(pid: str, fid: str, lid: str, body: PipeIn):
    p = store.get(pid)
    pipe = find(find(p["floorplans"], fid)["pipes"], lid)
    if body.points is not None:
        pipe["points"] = _points(body.points)
    if body.name is not None:
        pipe["name"] = body.name
    return _out(store.save(p))


@app.delete("/api/projects/{pid}/floorplans/{fid}/pipes/{lid}")
async def delete_pipe(pid: str, fid: str, lid: str):
    p = store.get(pid)
    fp = find(p["floorplans"], fid)
    find(fp["pipes"], lid)
    fp["pipes"] = [x for x in fp["pipes"] if x["id"] != lid]
    return _out(store.save(p))


# ---- componenten (schema) ------------------------------------------------------

def _check_attach(p: Dict[str, Any], attach: Optional[str]) -> None:
    if attach and ":" in attach:
        find(p["floorplans"], attach.split(":", 1)[1])


@app.post("/api/projects/{pid}/components")
async def create_component(pid: str, body: ComponentIn):
    p = store.get(pid)
    if not body.type:
        raise HTTPException(422, "Kies een type component")
    _check_attach(p, body.attach)
    default = "source" if body.type in ("boilervat", "buffervat", "thermostaat") else "main"
    count = sum(1 for c in p["components"] if c.get("type") == body.type) + 1
    comp = {"id": new_id(), "type": body.type,
            "name": body.name or f"{COMPONENT_LABELS[body.type]} {count}",
            "attach": body.attach or default, "notes": body.notes or ""}
    p["components"].append(comp)
    out = _out(store.save(p))
    out["created_id"] = comp["id"]
    return out


@app.put("/api/projects/{pid}/components/{cid}")
async def update_component(pid: str, cid: str, body: ComponentIn):
    p = store.get(pid)
    comp = find(p["components"], cid)
    data = body.model_dump(exclude_none=True)
    _check_attach(p, data.get("attach"))
    comp.update(data)
    return _out(store.save(p))


@app.delete("/api/projects/{pid}/components/{cid}")
async def delete_component(pid: str, cid: str):
    p = store.get(pid)
    find(p["components"], cid)
    p["components"] = [c for c in p["components"] if c["id"] != cid]
    return _out(store.save(p))


# ---- afgifte-elementen ------------------------------------------------------

def _default_valve(p: Dict[str, Any], etype: str) -> str:
    ids = [v["id"] for v in p["valve_types"]]
    want = "flowmeter_lpm" if etype == "vloerverwarming" else "danfoss_ra_n"
    return want if want in ids else (ids[0] if ids else "")


@app.post("/api/projects/{pid}/emitters")
async def create_emitter(pid: str, body: EmitterIn):
    p = store.get(pid)
    data = body.model_dump(exclude_none=True)
    if data.get("floorplan_id"):
        find(p["floorplans"], data["floorplan_id"])
    etype = data.get("type", "radiator")
    count = sum(1 for e in p["emitters"] if e.get("type") == etype) + 1
    label = {"radiator": "Radiator", "vloerverwarming": "Vloerverwarming",
             "convector": "Convector"}[etype]
    em = {"id": new_id(), "floorplan_id": None, "x": 0.5, "y": 0.5, "type": etype,
          "name": f"{label} {count}", "room": "", "power_w": None, "demand_w": None,
          "valve_type": _default_valve(p, etype), "preset": None, "notes": "",
          "measurements": [], "created": now_iso()}
    em.update(data)
    p["emitters"].append(em)
    out = _out(store.save(p))
    out["created_id"] = em["id"]
    return out


@app.put("/api/projects/{pid}/emitters/{eid}")
async def update_emitter(pid: str, eid: str, body: EmitterIn):
    p = store.get(pid)
    em = find(p["emitters"], eid)
    data = body.model_dump(exclude_unset=True)
    if data.get("floorplan_id"):
        find(p["floorplans"], data["floorplan_id"])
    em.update(data)
    return _out(store.save(p))


@app.delete("/api/projects/{pid}/emitters/{eid}")
async def delete_emitter(pid: str, eid: str):
    p = store.get(pid)
    find(p["emitters"], eid)
    p["emitters"] = [e for e in p["emitters"] if e["id"] != eid]
    return _out(store.save(p))


# ---- metingen ---------------------------------------------------------------

def _add_measurement(p: Dict[str, Any], em: Dict[str, Any], m: MeasurementIn) -> None:
    if m.t_in is None and supply_temp_for(settings_of(p), em.get("type") == "vloerverwarming") is None:
        raise HTTPException(422, f"{em.get('name') or 'Element'}: vul de aanvoertemperatuur in of "
                                 "stel de cv-temperatuur in bij de projectinstellingen")
    em.setdefault("measurements", []).append({
        "id": new_id(), "ts": m.ts or now_iso(), "t_in": m.t_in, "t_out": m.t_out,
        "t_room": m.t_room, "preset": em.get("preset"),
    })


@app.post("/api/projects/{pid}/emitters/{eid}/measurements")
async def add_measurement(pid: str, eid: str, body: MeasurementIn):
    p = store.get(pid)
    _add_measurement(p, find(p["emitters"], eid), body)
    return _out(store.save(p))


@app.post("/api/projects/{pid}/measurements")
async def add_measurements(pid: str, body: Batch):
    p = store.get(pid)
    ts = now_iso()
    for it in body.items:
        it.ts = it.ts or ts
        _add_measurement(p, find(p["emitters"], it.emitter_id), it)
    if body.boiler:
        p["boiler"].append({"id": new_id(), "ts": ts, "t_in": body.boiler.t_in,
                            "t_out": body.boiler.t_out})
    if not body.items and not body.boiler:
        raise HTTPException(422, "Geen metingen")
    return _out(store.save(p))


@app.delete("/api/projects/{pid}/emitters/{eid}/measurements/{mid}")
async def delete_measurement(pid: str, eid: str, mid: str):
    p = store.get(pid)
    em = find(p["emitters"], eid)
    find(em.get("measurements") or [], mid)
    em["measurements"] = [m for m in em["measurements"] if m["id"] != mid]
    return _out(store.save(p))
