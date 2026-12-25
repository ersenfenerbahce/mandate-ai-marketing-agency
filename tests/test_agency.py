from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.web_recon import inspect_website


def test_web_recon_agent_understands_webpage_age_and_blocks_ssrf(tmp_path: Path) -> None:
    sample_html = """
    <!doctype html>
    <html>
      <head>
        <title>Fairfork — Low-Fee Private Food Ordering</title>
        <meta name="description" content="Order food directly from local restaurants with low delivery fees and privacy-first checkout." />
        <meta property="og:site_name" content="Fairfork" />
      </head>
      <body>
        <h1>Fairfork: Direct Restaurant Ordering Without Hidden Fees</h1>
        <p>Fairfork connects local restaurants and diners with transparent low delivery fees and zero personal data selling.</p>
        <a href="https://x.com/fairforkapp">X</a>
      </body>
    </html>
    """
    recon = asyncio.run(
        inspect_website(
            "https://fairfork.example",
            test_html=sample_html,
            test_domain_age={
                "registered_on": "2026-10-01",
                "age_days": 85,
                "age_label": "~3 months (registered 2026-10-01)",
                "is_new_domain": True,
            },
            test_has_llms_txt=False,
        )
    )
    assert recon["company_name"] == "Fairfork"
    assert "low delivery fees" in recon["company_overview"].lower()
    assert "Direct Restaurant Ordering" in recon["product_offering"]
    assert recon["domain_age"]["is_new_domain"] is True
    assert recon["recommended_mode"] == "launch_promo"
    assert any("JSON-LD" in g for g in recon["gaps"])
    assert any("llms.txt" in g for g in recon["gaps"])
    assert "LIVE WEBSITE INTELLIGENCE" in recon["report_text"]

    # SSRF guard must block localhost / private IPs via API
    app = create_app(db_path=tmp_path / "ssrf_test.db")
    client = TestClient(app)
    blocked = client.post("/api/recon/scan", json={"url": "http://127.0.0.1:8787"})
    assert blocked.status_code == 403


def test_full_7_department_agency_and_launch_promo_sprint(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_agency.db")
    client = TestClient(app)

    # 1. Verify full 7-department, 24-role org chart (1 Human CEO + 23 AI agents)
    overview = client.get("/api/overview").json()
    assert overview["agency"]["status"] == "OPERATIONAL"
    assert overview["metrics"]["total_cost_usd"] == 0.0
    assert overview["metrics"]["departments_count"] == 7
    assert overview["metrics"]["ai_agent_roles"] == 23
    assert len(overview["roster"]) == 24
    role_titles = {r["title"] for r in overview["roster"]}
    assert {
        "Web Intelligence & Site Recon Agent",
        "SEO & GEO Specialist",
        "Launch & Hype Director",
        "Community & Guerrilla Promo Scout",
        "Digital PR & Podcast Booker",
        "Affiliate & Promo Code Manager",
    }.issubset(role_titles)

    # 2. Test Launch Promotion Sprint mode with attached Site Recon dossier
    recon_payload = {
        "url": "https://fairfork.example",
        "site_purpose": "E-Commerce / Online Ordering & Direct-to-Consumer",
        "domain_age": {"age_label": "~3 months (registered 2026-10-01)", "is_new_domain": True},
        "geo_seo_score": 55,
        "gaps": ["Missing JSON-LD structured schema", "No /llms.txt file found"],
        "report_text": "LIVE WEBSITE INTELLIGENCE & SITE RECON DOSSIER (Agent SCOUT)\nScanned URL: https://fairfork.example",
    }
    sprint_deal = client.post(
        "/api/deals",
        json={
            "company_name": "Fairfork",
            "company_overview": "Direct restaurant food ordering platform with low delivery fees and privacy-first checkout.",
            "product_offering": "Fairfork Zero-Markup Local Food Delivery App",
            "client_budget_usd": 0.0,
            "campaign_timeline": "14 days",
            "campaign_mode": "launch_promo",
            "website_url": "https://fairfork.example",
            "site_recon": recon_payload,
        },
    ).json()["deal"]
    sprint_id = sprint_deal["id"]
    assert sprint_deal["campaign_mode"] == "launch_promo"

    # Summon Launch Promotion Squad -> produces Site Recon + Dept 7 promo kit + Social + Videos + PR/Influencer + GEO
    sprint_meeting = client.post(f"/api/deals/{sprint_id}/prepare-meeting")
    assert sprint_meeting.status_code == 200
    sprint_delivs = sprint_meeting.json()["deal"]["deliverables"]
    sprint_kinds = {d["kind"] for d in sprint_delivs}
    assert {
        "site_recon",
        "brand_creative",
        "social_thread",
        "video_promo",
        "pr_press",
        "influencer_schedule",
        "launch_hype",
        "community_promo",
        "pr_podcast_affiliate",
        "geo_seo",
    }.issubset(sprint_kinds)
    # Launch Promotion Sprint skips heavy ops/paid/analytics boilerplate
    assert "ops_timeline" not in sprint_kinds
    assert "paid_email" not in sprint_kinds

    # Verify CEO targeted revision works on Promotion & Launch deliverable
    hype_item = next(d for d in sprint_delivs if d["kind"] == "launch_hype")
    rev = client.post(
        f"/api/deliverables/{hype_item['id']}/revise",
        json={"feedback": "Add a zero-fee Friday launch giveaway for local diners"},
    )
    assert rev.status_code == 200
    assert rev.json()["deliverable"]["version"] == 2
    assert "zero-fee Friday" in rev.json()["deliverable"]["body"]

    # 3. Test Full 7-Department Agency mode on a second client concurrently (Pod 2)
    full_deal = client.post(
        "/api/deals",
        json={
            "company_name": "Solstice Roasters",
            "company_overview": "Specialty DTC coffee roaster crafting zero-sugar single-origin cold brew concentrates.",
            "product_offering": "15-Serving Craft Cold Brew Subscription Box",
            "client_budget_usd": 5000.0,
            "campaign_timeline": "30 days",
            "campaign_mode": "full_marketing",
        },
    ).json()["deal"]
    full_id = full_deal["id"]
    assert client.post(f"/api/deals/{full_id}/activate").status_code == 400

    full_meeting = client.post(f"/api/deals/{full_id}/prepare-meeting")
    assert full_meeting.status_code == 200
    full_delivs = full_meeting.json()["deal"]["deliverables"]
    full_kinds = {d["kind"] for d in full_delivs}
    assert {
        "ops_timeline",
        "brand_creative",
        "strategy_cro",
        "social_thread",
        "video_promo",
        "pr_press",
        "influencer_schedule",
        "launch_hype",
        "community_promo",
        "pr_podcast_affiliate",
        "geo_seo",
        "paid_email",
        "analytics_ops",
    }.issubset(full_kinds)

    # Verify real 9:16 MP4 files rendered on disk
    videos = [d for d in full_delivs if d["kind"] == "video_promo"]
    assert len(videos) == 2
    for v in videos:
        mp4 = Path(v["media_path"])
        assert mp4.exists() and mp4.stat().st_size > 10_000

    # Approve, activate, dispatch, kill switch, resume, terminate
    assert client.post(f"/api/deals/{full_id}/approve-all").status_code == 200
    assert client.post(f"/api/deals/{full_id}/activate").status_code == 200
    x_post = next(d for d in full_delivs if d["platform"] == "x")
    assert client.post(f"/api/deliverables/{x_post['id']}/dispatch").status_code == 200

    assert client.post("/api/ceo/kill-switch", json={"reason": "CEO stop test"}).status_code == 200
    assert client.get(f"/api/deals/{full_id}").json()["deal"]["status"] == "PAUSED"
    assert client.post("/api/ceo/resume", json={"reason": "Resume"}).status_code == 200
    assert client.post(f"/api/deals/{full_id}/terminate").status_code == 200


def test_parallel_multi_company_pods_and_capacity_limit(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_parallel.db")
    client = TestClient(app)

    seeded = client.post("/api/deals/seed-parallel-demo").json()["deals"]
    assert len(seeded) == 3

    par_resp = client.post("/api/deals/prepare-parallel", json={"deal_ids": [d["id"] for d in seeded]})
    assert par_resp.status_code == 200
    par_data = par_resp.json()
    assert {d["pod_slot"] for d in par_data["deals"]} == {1, 2, 3}
    assert par_data["capacity"]["active_pods"] == 3
    assert par_data["capacity"]["available_pods"] == 1
