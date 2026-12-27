import importlib
import json
import os
import sys

import pytest

pytest.importorskip("fastapi")
try:  # starlette.testclient gebruikt httpx2 (httpx is verouderd maar werkt nog)
    import httpx2  # noqa: F401
except ImportError:
    pytest.importorskip("httpx")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00"
       b"\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00"
       b"\x00\x00\x00IEND\xaeB`\x82")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("OPTIONS_FILE", str(tmp_path / "missing.json"))
    sys.modules.pop("app.main", None)
    from fastapi.testclient import TestClient
    main = importlib.import_module("app.main")  # vers importeren: leest de omgeving opnieuw
    return TestClient(main.app)


def test_full_flow(client):
    r = client.post("/api/projects", json={"name": "Huis", "heat_source": "warmtepomp"})
    assert r.status_code == 200
    p = r.json()["project"]
    assert p["settings"]["target_dt"] == 5.0
    pid = p["id"]

    r = client.post(f"/api/projects/{pid}/floorplans", files={"file": ("bg.png", PNG, "image/png")},
                    data={"name": "Begane grond", "width": "1", "height": "1"})
    assert r.status_code == 200
    fid = r.json()["project"]["floorplans"][0]["id"]
    assert client.get(f"/api/projects/{pid}/floorplans/{fid}/image").content == PNG

    r = client.post(f"/api/projects/{pid}/emitters", json={"floorplan_id": fid, "x": 0.3, "y": 0.4})
    eid = r.json()["created_id"]
    client.put(f"/api/projects/{pid}/emitters/{eid}", json={"preset": 4, "power_w": 1200})
    r = client.post(f"/api/projects/{pid}/measurements",
                    json={"items": [{"emitter_id": eid, "t_in": 40, "t_out": 37}]})
    a = r.json()["analysis"]["emitters"][0]
    assert a["dt"] == 3.0 and a["status"] == "dicht"  # ΔT < doel: te veel debiet
    em = r.json()["project"]["emitters"][0]
    assert em["measurements"][0]["preset"] == 4  # stand bij de meting vastgelegd

    csv = client.get(f"/api/projects/{pid}/export.csv")
    assert csv.status_code == 200 and "Radiator 1" in csv.text

    r = client.put(f"/api/projects/{pid}", json={"settings": {"target_dt": 7}})
    assert r.json()["project"]["settings"]["target_dt"] == 7

    assert client.delete(f"/api/projects/{pid}/floorplans/{fid}").json()["project"]["emitters"] == []
    assert client.delete(f"/api/projects/{pid}").status_code == 200
    assert client.get(f"/api/projects/{pid}").status_code == 404


def test_rejects_non_images(client):
    pid = client.post("/api/projects", json={"name": "x"}).json()["project"]["id"]
    for payload in (b"<svg onload=alert(1)>", b"%PDF-1.4", b"hello"):
        r = client.post(f"/api/projects/{pid}/floorplans", files={"file": ("a.svg", payload)})
        assert r.status_code == 415


def test_bad_ids(client):
    assert client.get("/api/projects/..%2f..%2fetc").status_code == 404
    assert client.get("/api/projects/ZZZ").status_code == 404


def test_security_headers_and_no_docs(client):
    r = client.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_static_caching_and_module_type(client):
    from app import __version__
    html = client.get("/").text
    assert f'static/app.js?v={__version__}' in html and f'static/style.css?v={__version__}' in html
    r = client.get(f"/static/app.js?v={__version__}")
    assert "immutable" in r.headers["cache-control"]
    assert "immutable" not in client.get("/static/app.js").headers.get("cache-control", "")
    assert "immutable" not in client.get("/static/app.js?v=0.0.0").headers.get("cache-control", "")
    for path in ("pdfjs/pdf.min.mjs", "pdfjs/pdf.worker.min.mjs", "pdfjs/wasm/openjpeg_nowasm_fallback.js"):
        r = client.get("/static/" + path)
        assert r.status_code == 200 and "javascript" in r.headers["content-type"], path


def test_telemetry_disabled(client):
    import app.main as m
    assert not m.app._native_telemetry.enabled()
    assert m.app._telemetry["auto_configure"] is False


def test_heating_cached_between_measurements(client, monkeypatch):
    import app.main as m
    calls = []
    real = m.stooklijn.analyze
    monkeypatch.setattr(m.stooklijn, "analyze", lambda p: calls.append(1) or real(p))
    pid = client.post("/api/projects", json={"name": "c"}).json()["project"]["id"]
    eid = client.post(f"/api/projects/{pid}/emitters", json={"power_w": 1500, "room": "Kamer"}).json()["created_id"]
    n = len(calls)
    client.post(f"/api/projects/{pid}/measurements", json={"items": [{"emitter_id": eid, "t_in": 60, "t_out": 45}]})
    client.put(f"/api/projects/{pid}/emitters/{eid}", json={"x": 0.5, "y": 0.5})
    client.get(f"/api/projects/{pid}")
    assert len(calls) == n  # metingen en positie veranderen de stooklijn niet
    client.put(f"/api/projects/{pid}/emitters/{eid}", json={"power_w": 2000})
    assert len(calls) == n + 1
    client.put(f"/api/projects/{pid}", json={"settings": {"outdoor_design_temp": -8}})
    client.put(f"/api/projects/{pid}/rooms", json={"rooms": [{"name": "Kamer", "temp": 20, "loss_w": 900}]})
    assert len(calls) == n + 3
    cached = client.post(f"/api/projects/{pid}/measurements",
                         json={"items": [{"emitter_id": eid, "t_in": 55, "t_out": 40}]}).json()["heating"]
    assert len(calls) == n + 3
    assert cached == json.loads(json.dumps(real(m.store.get(pid))))


def test_only_allowed_clients(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ALLOWED_CLIENTS", "172.30.32.2")
    sys.modules.pop("app.main", None)
    from fastapi.testclient import TestClient
    main = importlib.import_module("app.main")  # vers importeren: leest de omgeving opnieuw
    assert TestClient(main.app).get("/api/projects").status_code == 403
    ingress = TestClient(main.app, client=("172.30.32.2", 50000))
    assert ingress.get("/api/projects").status_code == 200
    # een vervalste X-Forwarded-For helpt niet
    assert TestClient(main.app).get("/api/projects",
                                    headers={"X-Forwarded-For": "172.30.32.2"}).status_code == 403
    sys.modules.pop("app.main", None)


def test_rejects_oversized_body(client):
    pid = client.post("/api/projects", json={"name": "x"}).json()["project"]["id"]
    r = client.post(f"/api/projects/{pid}/floorplans", content=b"x",
                    headers={"Content-Length": str(200 * 1024 * 1024),
                             "Content-Type": "multipart/form-data; boundary=x"})
    assert r.status_code == 413


def test_csv_formula_injection(client):
    pid = client.post("/api/projects", json={"name": "Huis ő"}).json()["project"]["id"]
    eid = client.post(f"/api/projects/{pid}/emitters", json={"name": "=HYPERLINK(1)"}).json()["created_id"]
    client.put(f"/api/projects/{pid}/emitters/{eid}", json={"room": "@SUM(A1)"})
    r = client.get(f"/api/projects/{pid}/export.csv")
    assert "'=HYPERLINK(1)" in r.text and "'@SUM(A1)" in r.text
    assert "filename*=UTF-8''Huis%20%C5%91.csv" in r.headers["content-disposition"]


def test_input_validation(client):
    pid = client.post("/api/projects", json={"name": "x"}).json()["project"]["id"]
    bad_valves = [
        [{"id": "a b", "name": "x", "steps": [[1, 1, ""]]}],               # id met spatie
        [{"id": "v", "name": "x", "steps": [["<b>", 1, ""]]}],            # stand geen getal
        [{"id": "v", "name": "x", "steps": [[1, 1, "x" * 50]]}],          # label te lang
    ]
    for vt in bad_valves:
        assert client.put(f"/api/projects/{pid}", json={"valve_types": vt}).status_code == 422
    ok = [{"id": "eigen_1", "name": "Eigen", "resolution": 1, "steps": [[1, 0.1, ""], [2, 0.3, "N"]]}]
    assert client.put(f"/api/projects/{pid}", json={"valve_types": ok}).status_code == 200

    eid = client.post(f"/api/projects/{pid}/emitters", json={}).json()["created_id"]
    r = client.post(f"/api/projects/{pid}/emitters/{eid}/measurements",
                    json={"t_in": 50, "t_out": 40, "ts": "<script>"})
    assert r.status_code == 422


def test_measurement_with_cv_temperature(client):
    pid = client.post("/api/projects", json={"name": "x"}).json()["project"]["id"]
    eid = client.post(f"/api/projects/{pid}/emitters", json={}).json()["created_id"]
    url = f"/api/projects/{pid}/emitters/{eid}/measurements"
    assert client.post(url, json={"t_out": 55}).status_code == 422  # geen cv-temperatuur
    r = client.put(f"/api/projects/{pid}", json={"settings": {"supply_temp": 70}})
    assert r.json()["project"]["settings"]["supply_temp"] == 70
    r = client.post(url, json={"t_out": 50})
    assert r.status_code == 200
    a = r.json()["analysis"]["emitters"][0]
    assert a["t_in"] == 70 and a["dt"] == 20 and a["t_in_source"] == "cv"
    # leegmaken: weer per element meten; andere instellingen blijven staan
    r = client.put(f"/api/projects/{pid}", json={"settings": {"supply_temp": None, "target_dt": None}})
    s = r.json()["project"]["settings"]
    assert s["supply_temp"] is None and s["target_dt"] == 20.0
    assert r.json()["analysis"]["emitters"][0]["status"] == "ongeldig"


def test_pipes_and_components(client):
    pid = client.post("/api/projects", json={"name": "Huis"}).json()["project"]["id"]
    r = client.post(f"/api/projects/{pid}/floorplans", files={"file": ("bg.png", PNG, "image/png")},
                    data={"name": "BG", "width": "1", "height": "1"})
    fid = r.json()["project"]["floorplans"][0]["id"]
    r = client.post(f"/api/projects/{pid}/floorplans/{fid}/pipes",
                    json={"points": [[0.1, 0.5], [0.9, 0.5]]})
    lid = r.json()["created_id"]
    assert r.json()["project"]["floorplans"][0]["pipes"][0]["id"] == lid
    client.post(f"/api/projects/{pid}/emitters", json={"floorplan_id": fid, "x": 0.5, "y": 0.52})
    r = client.post(f"/api/projects/{pid}/emitters",
                    json={"floorplan_id": fid, "x": 0.2, "y": 0.52})
    floor = r.json()["schema"]["floors"][0]
    assert floor["id"] == fid and len(floor["children"]) == 2

    r = client.post(f"/api/projects/{pid}/components", json={"type": "pomp", "attach": f"fp:{fid}"})
    cid = r.json()["created_id"]
    comp = r.json()["project"]["components"][0]
    assert comp["name"] == "Secundaire pomp 1" and comp["attach"] == f"fp:{fid}"
    assert client.post(f"/api/projects/{pid}/components",
                       json={"type": "pomp", "attach": "fp:abc123"}).status_code == 404
    assert client.post(f"/api/projects/{pid}/components",
                       json={"type": "pomp", "attach": "../x"}).status_code == 422
    r = client.post(f"/api/projects/{pid}/components", json={"type": "boilervat"})
    assert r.json()["project"]["components"][1]["attach"] == "source"

    client.delete(f"/api/projects/{pid}/floorplans/{fid}/pipes/{lid}")
    r = client.delete(f"/api/projects/{pid}/floorplans/{fid}")
    assert r.json()["project"]["components"][0]["attach"] == "main"
    assert client.delete(f"/api/projects/{pid}/components/{cid}").json()["project"]["components"][0]["type"] == "boilervat"


def test_boiler_measurement_in_round(client):
    pid = client.post("/api/projects", json={"name": "Huis"}).json()["project"]["id"]
    assert client.post(f"/api/projects/{pid}/measurements", json={"items": []}).status_code == 422
    r = client.post(f"/api/projects/{pid}/measurements",
                    json={"items": [], "boiler": {"t_in": 70.8, "t_out": 49.8}})
    assert r.status_code == 200
    boiler = r.json()["analysis"]["summary"]["boiler"]
    assert boiler["dt"] == 21.0 and boiler["warning"]
    assert "Warmtebron" in client.get(f"/api/projects/{pid}/export.csv").text


def test_heatloss_import_and_rooms(client):
    pid = client.post("/api/projects", json={"name": "Huis"}).json()["project"]["id"]
    eid = client.post(f"/api/projects/{pid}/emitters",
                      json={"room": "Woonkamer", "power_w": 3000}).json()["created_id"]
    client.post(f"/api/projects/{pid}/emitters", json={"room": "Slaapkamer 2", "power_w": 600})
    csv = ("Ruimte;Temperatuur;Warmteverlies (W)\n0.1 Woonkamer (bg);22;1200\n"
           "Slaapkamer 1;20;400\nSlaapkamer 2;20;450\n")
    r = client.post(f"/api/projects/{pid}/heatloss/parse", files={"file": ("wv.csv", csv)})
    assert r.status_code == 200
    found = r.json()["rooms"]
    assert [x["match"] for x in found] == ["Woonkamer", None, "Slaapkamer 2"]
    assert r.json()["app_rooms"] == ["Slaapkamer 2", "Woonkamer"]
    assert client.get(f"/api/projects/{pid}").json()["project"]["rooms"] == []  # niets opgeslagen
    assert client.post(f"/api/projects/{pid}/heatloss/parse",
                       files={"file": ("wv.pdf", b"%PDF-1.4")}).status_code == 415

    body = {"rooms": [{"name": "Woonkamer", "temp": 22, "loss_w": 1200},
                      {"name": "Slaapkamer 2", "temp": 20, "loss_w": 450}]}
    r = client.put(f"/api/projects/{pid}/rooms", json=body)
    assert r.status_code == 200
    rooms = r.json()["project"]["rooms"]
    assert [x["name"] for x in rooms] == ["Woonkamer", "Slaapkamer 2"]
    assert r.json()["analysis"]["rooms"]["need_supply"]
    r = client.put(f"/api/projects/{pid}", json={"settings": {"design_supply_temp": 55}})
    a = {x["id"]: x for x in r.json()["analysis"]["emitters"]}[eid]
    assert a["room_temp"] == 22 and a["design_q"] == 1200 and 22 < a["design_t_out"] < 55
    assert "Ontwerpretour" in client.get(f"/api/projects/{pid}/export.csv").text

    # id's blijven behouden, dubbele namen en ongeldige waarden worden geweigerd
    body["rooms"][0]["id"] = rooms[0]["id"]
    assert client.put(f"/api/projects/{pid}/rooms",
                      json=body).json()["project"]["rooms"][0]["id"] == rooms[0]["id"]
    dup = {"rooms": [{"name": "Hal"}, {"name": " hal "}]}
    assert client.put(f"/api/projects/{pid}/rooms", json=dup).status_code == 422
    bad = {"rooms": [{"name": "Hal", "temp": 80}]}
    assert client.put(f"/api/projects/{pid}/rooms", json=bad).status_code == 422
    assert client.put(f"/api/projects/{pid}/rooms", json={"rooms": []}).json()["project"]["rooms"] == []


def test_heatloss_template_roundtrip(client):
    pytest.importorskip("openpyxl")
    from app import heatloss
    pid = client.post("/api/projects", json={"name": "Huis"}).json()["project"]["id"]
    client.post(f"/api/projects/{pid}/emitters", json={"room": "Woonkamer"})
    client.put(f"/api/projects/{pid}/rooms", json={"rooms": [{"name": "Badkamer", "temp": 24,
                                                               "loss_w": 500}]})
    r = client.get(f"/api/projects/{pid}/heatloss/template.xlsx")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    rooms = heatloss.parse(r.content)
    assert rooms == [{"name": "Badkamer", "temp": 24, "loss_w": 500}]  # lege rij telt niet mee
    import io
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert [c.value for c in wb.active["A"]] == ["Ruimte", "Badkamer", "Woonkamer"]


def test_gas_periods_and_knmi(client, monkeypatch):
    from app import stooklijn
    pid = client.post("/api/projects", json={"name": "Huis"}).json()["project"]["id"]
    r = client.post(f"/api/projects/{pid}/gas/parse",
                    json={"text": "1-1-2024\t1000\n1-2-2024\t1260\n1-3-2024\t1480\n"})
    periods = r.json()["periods"]
    assert len(periods) == 2 and client.get(f"/api/projects/{pid}").json()["project"]["gas_periods"] == []
    assert client.post(f"/api/projects/{pid}/gas/knmi").status_code == 422  # nog geen perioden
    r = client.put(f"/api/projects/{pid}/gas/periods", json={"periods": periods})
    assert r.status_code == 200 and len(r.json()["project"]["gas_periods"]) == 2
    bad = [{"start": "2024-02-01", "end": "2024-01-01", "gas_m3": 5}]
    assert client.put(f"/api/projects/{pid}/gas/periods", json={"periods": bad}).status_code == 422

    calls = []

    def fake(station, start, end):
        calls.append((station, start, end))
        out, d = {}, start
        while d <= end:
            out[d.isoformat()] = 3.0
            d = d.fromordinal(d.toordinal() + 1)
        return out
    monkeypatch.setattr(stooklijn, "fetch_knmi", fake)
    assert client.put(f"/api/projects/{pid}", json={"settings": {"knmi_station": 1}}).status_code == 422
    client.put(f"/api/projects/{pid}", json={"settings": {"knmi_station": 370,
                                                          "dhw_gas_m3_year": 0}})
    r = client.post(f"/api/projects/{pid}/gas/knmi")
    assert r.status_code == 200
    assert calls[0][0] == 370 and str(calls[0][1]) == "2024-01-01" and str(calls[0][2]) == "2024-02-29"
    gas = r.json()["heating"]["gas"]
    assert gas["periods"][0]["dd"] == 31 * 15 and gas["ok"]
    assert r.json()["heating"]["knmi"]["name"] == "Eindhoven"
    assert "temps" not in r.json()["heating"]["knmi"]
    # dagwaarden blijven op de server (de graaddagen blijven kloppen), maar gaan niet mee naar de UI
    r = client.get(f"/api/projects/{pid}")
    assert "temps" not in r.json()["project"]["knmi"]
    assert r.json()["project"]["knmi"]["station"] == 370
    assert r.json()["heating"]["gas"]["periods"][0]["dd"] == 31 * 15

    def boom(*_):
        raise OSError("geen netwerk")
    monkeypatch.setattr(stooklijn, "fetch_knmi", boom)
    assert client.post(f"/api/projects/{pid}/gas/knmi").status_code == 502
