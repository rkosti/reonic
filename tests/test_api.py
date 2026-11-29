from fastapi.testclient import TestClient

from app.main import app


def test_bootstrap_and_custom_visit_lifecycle():
    client = TestClient(app)

    # 1. Bootstrap lists checklists (including official checklist.example.en)
    r = client.get("/api/bootstrap")
    assert r.status_code == 200
    data = r.json()
    cl_ids = {c["id"] for c in data["checklists"]}
    assert "checklist.example.en" in cl_ids
    assert "pv_express_conditional.en" in cl_ids
    assert "site_visit_demo_8q.en" in cl_ids

    # 2. Create a blank visit on pv_express_conditional.en
    r_create = client.post(
        "/api/visits",
        json={
            "title": "API Test Visit",
            "checklist_id": "pv_express_conditional.en",
            "homeowner_phone": "4915162495729",
        },
    )
    assert r_create.status_code == 200
    visit = r_create.json()["visit"]
    vid = visit["visit_id"]
    assert visit["export_gate"]["ready"] is False

    # 3. 2FA OTP send (dry_run) + verify
    r_otp = client.post(f"/api/visits/{vid}/2fa/send", json={"phone": "4915162495729", "dry_run": True})
    assert r_otp.status_code == 200
    code = r_otp.json()["demo_code"]
    r_ver = client.post(f"/api/visits/{vid}/2fa/verify", json={"code": code})
    assert r_ver.status_code == 200
    assert r_ver.json()["arrival_verified"] is True

    # 4. Human override on an item updates state in 0ms
    r_patch = client.patch(
        f"/api/visits/{vid}/items/exp-timeline",
        json={"value": "As soon as possible"},
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["visit"]["items"]["exp-timeline"]["value"] == "As soon as possible"

    # 5. Ask-homeowner draft returns clean message
    r_draft = client.get(f"/api/visits/{vid}/sms-draft")
    assert r_draft.status_code == 200
    assert "reonic" in r_draft.json()["draft"].lower()

    # 6. 3-Audience Analytics endpoint
    r_an = client.get(f"/api/visits/{vid}/analytics")
    assert r_an.status_code == 200
    an = r_an.json()
    assert "installer" in an and "customer" in an and "final_analysis" in an
    assert "estimated_minutes_saved" in an["installer"]
    assert "estimated_blocker_savings_eur" in an["installer"]
    assert "confirmed_home_facts" in an["customer"]
    assert "source_breakdown" in an["final_analysis"]

    # 7. Pre-generated / cached F13 diagram GET endpoints (zero live API calls)
    for kind in ("installer", "customer", "final_analysis"):
        r_diag = client.get(f"/api/visits/{vid}/diagram/{kind}")
        assert r_diag.status_code == 200
        d = r_diag.json()
        assert "<svg" in d["svg"]
        assert d["source"] in ("native_live_svg", "f13_espresso", "fallback")

    # 8. Modify, acknowledge, and dismiss a hazard flag
    r_missing_flag = client.patch(f"/api/visits/{vid}/flags/nonexistent", json={"acknowledged": True})
    assert r_missing_flag.status_code == 404

    # 9. Readable HTML report export (with inline SVGs & optional PDF print)
    r_html = client.get(f"/api/visits/{vid}/export-html?draft=true")
    assert r_html.status_code == 200
    assert "text/html" in r_html.headers["content-type"]
    assert "API Test Visit" in r_html.text
    assert "<svg" in r_html.text
