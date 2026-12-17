from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


def test_full_ceo_gated_deal_lifecycle(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_agency.db")
    client = TestClient(app)

    # 1. Initial agency state is operational at $0.00 cost
    overview = client.get("/api/overview").json()
    assert overview["agency"]["status"] == "OPERATIONAL"
    assert overview["metrics"]["total_cost_usd"] == 0.0

    # 2. Create a signed business deal — starts strictly in DRAFT (agents idle)
    deal_resp = client.post(
        "/api/deals",
        json={
            "title": "AI Chess & News Cross-Launch",
            "partner_name": "Grandmaster AI Press",
            "deal_summary": "Signed a syndication deal uniting AI chess tournaments with our AI-only newspaper.",
            "value_proposition": "Automated 24/7 tournament coverage and viral short-form recaps at $0 cost",
            "target_audience": "AI engineers, chess fans, and tech founders",
            "platforms": ["x", "tiktok", "youtube", "linkedin"],
        },
    )
    assert deal_resp.status_code == 200
    deal = deal_resp.json()["deal"]
    deal_id = deal["id"]
    assert deal["status"] == "DRAFT"
    assert len(deal["deliverables"]) == 0

    # 3. CEO Gate: cannot activate before agents pitch and CEO approves
    early_act = client.post(f"/api/deals/{deal_id}/activate")
    assert early_act.status_code == 400

    # 4. CEO commands agents to prepare the Deal Meeting pitch & render real MP4s
    pitch_resp = client.post(f"/api/deals/{deal_id}/prepare-meeting")
    assert pitch_resp.status_code == 200
    meeting_deal = pitch_resp.json()["deal"]
    assert meeting_deal["status"] == "IN_MEETING"
    assert meeting_deal["strategy"]["core_angle"]

    deliverables = meeting_deal["deliverables"]
    assert len(deliverables) >= 7  # X thread, X single, LinkedIn, TikTok MP4, YouTube MP4, 3 promo ideas

    videos = [d for d in deliverables if d["kind"] == "video_promo"]
    assert len(videos) == 2
    for v in videos:
        assert v["media_path"]
        mp4 = Path(v["media_path"])
        assert mp4.exists()
        assert mp4.stat().st_size > 10_000
        assert v["approval_status"] == "PENDING_CEO"
        assert v["publish_status"] == "LOCKED"

    # 5. CEO Gate: cannot dispatch an unapproved deliverable
    first_x = next(d for d in deliverables if d["platform"] == "x")
    blocked_pub = client.post(f"/api/deliverables/{first_x['id']}/dispatch")
    assert blocked_pub.status_code == 403

    # 6. CEO requests a targeted revision on the X post (v1 -> v2)
    rev_resp = client.post(
        f"/api/deliverables/{first_x['id']}/revise",
        json={"feedback": "Highlight that everything runs at $0 cost under CEO sign-off"},
    )
    assert rev_resp.status_code == 200
    revised = rev_resp.json()["deliverable"]
    assert revised["version"] == 2
    assert revised["approval_status"] == "PENDING_CEO"
    assert "$0 cost" in revised["body"]

    # 7. CEO approves all deliverables & activates campaign
    assert client.post(f"/api/deals/{deal_id}/approve-all").status_code == 200
    act_resp = client.post(f"/api/deals/{deal_id}/activate")
    assert act_resp.status_code == 200
    assert act_resp.json()["deal"]["status"] == "ACTIVE"

    # 8. Dispatch an approved X post -> Ready-to-Publish queue + share intent at $0
    disp_resp = client.post(f"/api/deliverables/{first_x['id']}/dispatch")
    assert disp_resp.status_code == 200
    dispatched = disp_resp.json()["deliverable"]
    assert dispatched["publish_status"] == "READY_DISPATCHED"
    assert dispatched["publish_result"]["share_intent_url"].startswith("https://twitter.com/intent/tweet")

    # 9. Global CEO Kill Switch immediately pauses active deals & blocks everything
    kill_resp = client.post("/api/ceo/kill-switch", json={"reason": "CEO testing emergency halt"})
    assert kill_resp.status_code == 200
    assert kill_resp.json()["agency"]["status"] == "FROZEN"

    after_kill_deal = client.get(f"/api/deals/{deal_id}").json()["deal"]
    assert after_kill_deal["status"] == "PAUSED"

    # Cannot dispatch or prepare pitches while frozen
    second_deliv = next(d for d in deliverables if d["id"] != first_x["id"])
    assert client.post(f"/api/deliverables/{second_deliv['id']}/dispatch").status_code == 403
    assert client.post(f"/api/deals/{deal_id}/prepare-meeting").status_code == 403

    # 10. CEO resumes agency and terminates the deal permanently
    assert client.post("/api/ceo/resume", json={"reason": "Resume check"}).status_code == 200
    term_resp = client.post(f"/api/deals/{deal_id}/terminate")
    assert term_resp.status_code == 200
    assert term_resp.json()["deal"]["status"] == "TERMINATED"

    # Verify audit ledger captured the full chain of CEO commands
    ledger = client.get("/api/ledger").json()["ledger"]
    commands = {entry["command"] for entry in ledger}
    assert {
        "CREATE_DEAL",
        "START_DEAL_PITCH",
        "RENDER_VIDEO_MP4",
        "REQUEST_REVISION",
        "APPROVE_ALL_DELIVERABLES",
        "ACTIVATE_DEAL_CAMPAIGN",
        "READY_QUEUE_DISPATCH",
        "GLOBAL_KILL_SWITCH",
        "GLOBAL_RESUME",
        "TERMINATE_DEAL",
    }.issubset(commands)
