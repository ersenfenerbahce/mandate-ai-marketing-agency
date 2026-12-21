from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


def test_full_independent_agency_org_and_single_client_lifecycle(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_agency.db")
    client = TestClient(app)

    # 1. Verify full 6-department, 19-role org chart (1 Human CEO + 18 AI agents) and 4-pod capacity
    overview = client.get("/api/overview").json()
    assert overview["agency"]["status"] == "OPERATIONAL"
    assert overview["metrics"]["total_cost_usd"] == 0.0
    assert overview["metrics"]["departments_count"] == 6
    assert overview["metrics"]["ai_agent_roles"] == 18
    assert len(overview["roster"]) == 19
    assert overview["capacity"]["max_pods"] == 4
    role_titles = {r["title"] for r in overview["roster"]}
    assert "SEO & GEO Specialist" in role_titles
    assert "Influencer & Partnerships Manager" in role_titles
    assert "Director of Operations (COO)" in role_titles

    # 2. CEO provides ONLY the 5 core client inputs (starts strictly in DRAFT)
    deal_resp = client.post(
        "/api/deals",
        json={
            "company_name": "Solstice Roasters",
            "company_overview": "Specialty DTC coffee roaster crafting zero-sugar single-origin cold brew concentrates.",
            "product_offering": "15-Serving Craft Cold Brew Subscription Box",
            "client_budget_usd": 5000.0,
            "campaign_timeline": "30 days",
        },
    )
    assert deal_resp.status_code == 200
    deal = deal_resp.json()["deal"]
    deal_id = deal["id"]
    assert deal["status"] == "DRAFT"
    assert deal["company_name"] == "Solstice Roasters"
    assert deal["client_budget_usd"] == 5000.0
    assert deal["campaign_timeline"] == "30 days"
    assert len(deal["deliverables"]) == 0

    # 3. CEO Gate: cannot activate before agents pitch and CEO approves
    assert client.post(f"/api/deals/{deal_id}/activate").status_code == 400

    # 4. CEO summons all 6 departments for this client company
    pitch_resp = client.post(f"/api/deals/{deal_id}/prepare-meeting")
    assert pitch_resp.status_code == 200
    meeting_deal = pitch_resp.json()["deal"]
    assert meeting_deal["status"] == "IN_MEETING"
    assert meeting_deal["pod_slot"] == 1
    assert len(meeting_deal["strategy"]["brand_creative_ideas"]) == 3

    deliverables = meeting_deal["deliverables"]
    kinds = {d["kind"] for d in deliverables}
    assert {
        "ops_timeline",
        "brand_creative",
        "strategy_cro",
        "social_thread",
        "social_post",
        "video_promo",
        "pr_press",
        "influencer_schedule",
        "geo_seo",
        "paid_email",
        "analytics_ops",
    }.issubset(kinds)

    # Verify GEO package contains JSON-LD and llms.txt, and Influencer Schedule contains meetings
    geo_item = next(d for d in deliverables if d["kind"] == "geo_seo")
    assert "JSON-LD" in geo_item["body"]
    assert "llms.txt" in geo_item["body"]
    inf_item = next(d for d in deliverables if d["kind"] == "influencer_schedule")
    assert "Meeting 1" in inf_item["body"]

    # Verify both 9:16 MP4 videos rendered on disk at $0
    videos = [d for d in deliverables if d["kind"] == "video_promo"]
    assert len(videos) == 2
    for v in videos:
        mp4 = Path(v["media_path"])
        assert mp4.exists() and mp4.stat().st_size > 10_000

    # 5. CEO Gate blocks unapproved dispatch
    assert client.post(f"/api/deliverables/{geo_item['id']}/dispatch").status_code == 403

    # 6. CEO requests targeted revision on GEO deliverable (v1 -> v2)
    rev_resp = client.post(
        f"/api/deliverables/{geo_item['id']}/revise",
        json={"feedback": "Emphasize zero added sugar and 15-second iced pour for Gemini and ChatGPT citations"},
    )
    assert rev_resp.status_code == 200
    revised = rev_resp.json()["deliverable"]
    assert revised["version"] == 2
    assert "zero added sugar" in revised["body"]

    # 7. Approve all, activate, dispatch, kill switch, resume, terminate
    assert client.post(f"/api/deals/{deal_id}/approve-all").status_code == 200
    assert client.post(f"/api/deals/{deal_id}/activate").status_code == 200
    x_post = next(d for d in deliverables if d["platform"] == "x")
    disp = client.post(f"/api/deliverables/{x_post['id']}/dispatch")
    assert disp.status_code == 200
    assert disp.json()["deliverable"]["publish_status"] == "READY_DISPATCHED"

    # Global Kill Switch freezes agency and pauses active campaign
    assert client.post("/api/ceo/kill-switch", json={"reason": "CEO stop test"}).status_code == 200
    assert client.get(f"/api/deals/{deal_id}").json()["deal"]["status"] == "PAUSED"
    assert client.post(f"/api/deliverables/{geo_item['id']}/dispatch").status_code == 403

    # Resume and terminate
    assert client.post("/api/ceo/resume", json={"reason": "Resume"}).status_code == 200
    assert client.post(f"/api/deals/{deal_id}/terminate").status_code == 200
    assert client.get(f"/api/deals/{deal_id}").json()["deal"]["status"] == "TERMINATED"


def test_parallel_multi_company_pods_and_capacity_limit(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_parallel.db")
    client = TestClient(app)

    # Seed 3 independent client companies (no newspaper/chess references)
    seed_resp = client.post("/api/deals/seed-parallel-demo")
    assert seed_resp.status_code == 200
    seeded = seed_resp.json()["deals"]
    assert len(seeded) == 3
    names = {d["company_name"] for d in seeded}
    assert names == {"Solstice Roasters", "AeroPulse Wearables", "VeloGrid Solar"}

    # Run all 3 client companies concurrently across Pods 1, 2, 3
    par_resp = client.post(
        "/api/deals/prepare-parallel",
        json={"deal_ids": [d["id"] for d in seeded]},
    )
    assert par_resp.status_code == 200
    par_data = par_resp.json()
    assert len(par_data["deals"]) == 3
    assigned_pods = {d["pod_slot"] for d in par_data["deals"]}
    assert assigned_pods == {1, 2, 3}
    assert par_data["capacity"]["active_pods"] == 3
    assert par_data["capacity"]["available_pods"] == 1

    # Onboard a 4th company -> takes Pod 4; a 5th company -> blocked by COO 4-pod limit
    d4 = client.post(
        "/api/deals",
        json={
            "company_name": "Northstar Audio",
            "company_overview": "Acoustic studio monitor manufacturer for home music producers.",
            "product_offering": "Northstar Studio Mini Monitors",
            "client_budget_usd": 3000.0,
            "campaign_timeline": "21 days",
        },
    ).json()["deal"]
    assert client.post(f"/api/deals/{d4['id']}/prepare-meeting").status_code == 200

    d5 = client.post(
        "/api/deals",
        json={
            "company_name": "PeakTrail Gear",
            "company_overview": "Ultralight carbon trekking poles and alpine backpacks.",
            "product_offering": "PeakTrail 35L Ultralight Pack",
            "client_budget_usd": 2000.0,
            "campaign_timeline": "30 days",
        },
    ).json()["deal"]
    blocked = client.post(f"/api/deals/{d5['id']}/prepare-meeting")
    assert blocked.status_code == 403
    assert "4 parallel client pods" in blocked.json()["detail"]
