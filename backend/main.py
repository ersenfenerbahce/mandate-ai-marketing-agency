from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.agents import AGENT_ROSTER, AgencyOrchestrator
from backend.config import FRONTEND_DIR, MEDIA_DIR, get_runtime_config
from backend.database import AgencyDB, utc_now
from backend.llm import ZeroCostLLMClient
from backend.org_chart import AGENCY_DEPARTMENTS, MAX_PARALLEL_PODS
from backend.publishers import CampaignPublisher, build_share_intent
from backend.web_recon import inspect_website


class SiteReconRequest(BaseModel):
    url: str = Field(..., min_length=3, max_length=500)


class ClientDealCreateRequest(BaseModel):
    # CEO's core intake inputs — agents handle everything else (or auto-filled via URL scan)
    company_name: str = Field(..., min_length=1, max_length=140)
    company_overview: str = Field(..., min_length=5, max_length=1500)
    product_offering: str = Field(..., min_length=3, max_length=600)
    client_budget_usd: float = Field(default=0.0, ge=0.0)
    campaign_timeline: str = Field(default="30 days", min_length=2, max_length=120)
    campaign_mode: str = Field(default="full_marketing", pattern="^(full_marketing|launch_promo)$")
    website_url: str = Field(default="", max_length=500)
    site_recon: dict[str, Any] = Field(default_factory=dict)
    # Optional overrides
    title: str = Field(default="", max_length=180)
    platforms: list[str] = Field(default_factory=lambda: ["x", "tiktok", "youtube", "linkedin", "instagram"])
    ceo_notes: str = Field(default="", max_length=1000)


class ParallelPitchRequest(BaseModel):
    deal_ids: list[str] = Field(..., min_length=1, max_length=MAX_PARALLEL_PODS)


class DecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    note: str = Field(default="", max_length=600)


class RevisionRequest(BaseModel):
    feedback: str = Field(..., min_length=3, max_length=800)


class KillSwitchRequest(BaseModel):
    reason: str = Field(default="Immediate halt ordered by CEO.", max_length=400)


class SettingsUpdateRequest(BaseModel):
    LLM_PROVIDER: str | None = None
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str | None = None
    GROQ_API_KEY: str | None = None
    GROQ_MODEL: str | None = None
    OPENROUTER_API_KEY: str | None = None
    OPENROUTER_MODEL: str | None = None
    OLLAMA_BASE_URL: str | None = None
    OLLAMA_MODEL: str | None = None
    X_ACCESS_TOKEN: str | None = None
    YOUTUBE_ACCESS_TOKEN: str | None = None
    TIKTOK_ACCESS_TOKEN: str | None = None


INDEPENDENT_SAMPLE_CLIENTS: list[dict[str, Any]] = [
    {
        "company_name": "Solstice Roasters",
        "company_overview": (
            "Direct-to-consumer specialty coffee roaster crafting small-batch single-origin cold brew "
            "concentrates brewed with clean spring water and zero added sugar."
        ),
        "product_offering": "Solstice 15-Serving Craft Cold Brew Concentrate Subscription Box",
        "client_budget_usd": 4500.0,
        "campaign_timeline": "30 days",
        "ceo_notes": "Focus on morning routine creators, coffee lovers tired of $7 cafe drinks, and strong TikTok/YouTube Shorts hooks.",
    },
    {
        "company_name": "AeroPulse Wearables",
        "company_overview": (
            "Consumer health-tech hardware company designing ultralight titanium smart rings "
            "that track sleep, HRV recovery, and readiness without a monthly subscription fee."
        ),
        "product_offering": "AeroPulse Ring Gen 2 (Subscription-Free Titanium Recovery Ring)",
        "client_budget_usd": 12000.0,
        "campaign_timeline": "45 days",
        "ceo_notes": "Highlight the zero-subscription advantage in PR, GEO/AI search answers, and fitness creator meetings.",
    },
    {
        "company_name": "VeloGrid Solar",
        "company_overview": (
            "Clean-energy hardware startup building compact portable home backup power stations "
            "and foldable solar panels for apartments, road trips, and outage readiness."
        ),
        "product_offering": "VeloGrid 1200W Portable Solar Backup Station",
        "client_budget_usd": 0.0,
        "campaign_timeline": "30 days",
        "ceo_notes": "Zero paid ad spend test — maximize organic video, PR, GEO citations, and creator seeding.",
    },
]


def create_app(db_path=None) -> FastAPI:
    db = AgencyDB(db_path=db_path) if db_path else AgencyDB()
    orchestrator = AgencyOrchestrator(db)
    publisher = CampaignPublisher(db)

    app = FastAPI(
        title="MANDATE — Independent Full-Service CEO-Commanded $0 AI Marketing Agency",
        version="2.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/media/videos", StaticFiles(directory=str(MEDIA_DIR)), name="videos")
    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_index():
        index_file = FRONTEND_DIR / "index.html"
        if not index_file.exists():
            return {"message": "MANDATE API is running. Frontend not yet built."}
        return FileResponse(index_file)

    # ---- Agency Status, Capacity, Org Chart & Kill Switch ----

    @app.get("/api/overview")
    async def get_overview() -> dict[str, Any]:
        agency = db.get_agency_state()
        deals = db.list_deals()
        capacity = db.get_pod_capacity()
        runtime = get_runtime_config(db.get_settings())
        safe_runtime = {
            "llm_provider": runtime["llm_provider"],
            "providers": runtime["providers"],
            "connectors": runtime["connectors"],
        }
        return {
            "agency": agency,
            "departments": AGENCY_DEPARTMENTS,
            "roster": AGENT_ROSTER,
            "capacity": capacity,
            "runtime": safe_runtime,
            "metrics": {
                "total_deals": len(deals),
                "in_meeting": sum(1 for d in deals if d["status"] == "IN_MEETING"),
                "active_campaigns": sum(1 for d in deals if d["status"] == "ACTIVE"),
                "pending_approvals": sum(d["counts"]["pending"] for d in deals),
                "approved_assets": sum(d["counts"]["approved"] for d in deals),
                "dispatched_assets": sum(d["counts"]["published"] for d in deals),
                "total_cost_usd": round(float(agency["estimated_cost_usd"]), 4),
                "ai_agent_roles": sum(1 for r in AGENT_ROSTER if r["type"] == "ai"),
                "departments_count": len(AGENCY_DEPARTMENTS),
            },
        }

    @app.post("/api/ceo/kill-switch")
    async def trigger_kill_switch(req: KillSwitchRequest) -> dict[str, Any]:
        state = db.set_agency_status("FROZEN", reason=req.reason)
        return {"agency": state, "message": "ALL AGENCY OPERATIONS FROZEN BY CEO COMMAND."}

    @app.post("/api/ceo/resume")
    async def resume_agency(req: KillSwitchRequest) -> dict[str, Any]:
        state = db.set_agency_status("OPERATIONAL", reason=req.reason or "CEO resumed operations.")
        return {"agency": state, "message": "Agency operations resumed under CEO command."}

    @app.get("/api/config")
    async def get_config() -> dict[str, Any]:
        runtime = get_runtime_config(db.get_settings())
        return {
            "llm_provider": runtime["llm_provider"],
            "providers": runtime["providers"],
            "connectors": runtime["connectors"],
            "departments": AGENCY_DEPARTMENTS,
            "roster": AGENT_ROSTER,
            "capacity": db.get_pod_capacity(),
        }

    @app.post("/api/config")
    async def save_config(req: SettingsUpdateRequest) -> dict[str, Any]:
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        db.update_settings(updates)
        db.log_command(
            actor="CEO",
            command="UPDATE_AGENCY_CONFIG",
            detail=f"Updated $0 agency settings keys: {', '.join(sorted(updates.keys()))}",
        )
        runtime = get_runtime_config(db.get_settings())
        return {
            "llm_provider": runtime["llm_provider"],
            "providers": runtime["providers"],
            "connectors": runtime["connectors"],
        }

    # ---- Web Intelligence & Site Recon Agent (SCOUT) ----

    @app.post("/api/recon/scan")
    async def scan_website(req: SiteReconRequest) -> dict[str, Any]:
        agency = db.get_agency_state()
        if agency["status"] != "OPERATIONAL":
            raise HTTPException(status_code=403, detail="Agency is FROZEN. Resume operations before scanning websites.")
        runtime = get_runtime_config(db.get_settings())
        llm = ZeroCostLLMClient(runtime)
        try:
            recon = await inspect_website(req.url, llm=llm)
            db.log_command(
                actor="Agent:SCOUT (Web Intelligence)",
                command="CEO_SITE_RECON_SCAN",
                detail=(
                    f"Scanned {recon['url']} — Purpose: {recon['site_purpose']} | "
                    f"Domain Age: {recon['domain_age']['age_label']} | GEO/SEO Score: {recon['geo_seo_score']}/100."
                ),
            )
            return {"recon": recon}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    # ---- Client Companies, Single & Parallel Deal Meetings ----

    @app.get("/api/deals")
    async def list_deals() -> dict[str, Any]:
        return {"deals": db.list_deals(), "capacity": db.get_pod_capacity()}

    @app.post("/api/deals")
    async def create_deal(req: ClientDealCreateRequest) -> dict[str, Any]:
        deal = db.create_deal(req.model_dump())
        return {"deal": deal}

    @app.post("/api/deals/seed-demo")
    async def seed_demo_deal() -> dict[str, Any]:
        """Load 1 standalone external client company in DRAFT for quick CEO testing."""
        deal = db.create_deal(INDEPENDENT_SAMPLE_CLIENTS[0])
        return {"deal": deal}

    @app.post("/api/deals/seed-parallel-demo")
    async def seed_parallel_demo_deals() -> dict[str, Any]:
        """Load 3 independent external client companies in DRAFT to run in parallel across agency pods."""
        created = [db.create_deal(sample) for sample in INDEPENDENT_SAMPLE_CLIENTS]
        return {"deals": created, "count": len(created)}

    @app.post("/api/deals/prepare-parallel")
    async def prepare_parallel_meetings(req: ParallelPitchRequest) -> dict[str, Any]:
        """CEO Command: Run up to 4 client company pitches concurrently across parallel pods."""
        try:
            deals = await orchestrator.prepare_parallel_meetings(req.deal_ids)
            for deal in deals:
                for item in deal["deliverables"]:
                    item["share_intent_url"] = build_share_intent(item)
            return {"deals": deals, "capacity": db.get_pod_capacity()}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/api/deals/{deal_id}")
    async def get_deal(deal_id: str) -> dict[str, Any]:
        deal = db.get_deal(deal_id)
        if not deal:
            raise HTTPException(status_code=404, detail="Client deal not found")
        for item in deal["deliverables"]:
            item["share_intent_url"] = build_share_intent(item)
        return {"deal": deal, "ledger": db.list_ledger(limit=40, deal_id=deal_id)}

    @app.post("/api/deals/{deal_id}/prepare-meeting")
    async def prepare_meeting(deal_id: str) -> dict[str, Any]:
        try:
            deal = await orchestrator.prepare_deal_meeting(deal_id)
            for item in deal["deliverables"]:
                item["share_intent_url"] = build_share_intent(item)
            return {"deal": deal, "capacity": db.get_pod_capacity()}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/deals/{deal_id}/approve-all")
    async def approve_all_deliverables(deal_id: str) -> dict[str, Any]:
        deal = db.get_deal(deal_id)
        if not deal:
            raise HTTPException(status_code=404, detail="Client deal not found")
        if deal["status"] == "TERMINATED":
            raise HTTPException(status_code=403, detail="Cannot approve deliverables on a terminated client deal.")
        count = 0
        for item in deal["deliverables"]:
            if item["approval_status"] != "REJECTED":
                db.update_deliverable(item["id"], approval_status="APPROVED")
                count += 1
        db.log_command(
            actor="CEO",
            command="APPROVE_ALL_DELIVERABLES",
            deal_id=deal_id,
            detail=f"CEO approved all {count} staged deliverables in Deal Meeting for '{deal['company_name']}'.",
        )
        updated = db.get_deal(deal_id)
        for item in updated["deliverables"]:  # type: ignore[index]
            item["share_intent_url"] = build_share_intent(item)
        return {"deal": updated}

    @app.post("/api/deals/{deal_id}/activate")
    async def activate_deal(deal_id: str) -> dict[str, Any]:
        agency = db.get_agency_state()
        if agency["status"] != "OPERATIONAL":
            raise HTTPException(status_code=403, detail="Agency is FROZEN. Resume operations before activating campaigns.")
        deal = db.get_deal(deal_id)
        if not deal:
            raise HTTPException(status_code=404, detail="Client deal not found")
        if deal["status"] == "TERMINATED":
            raise HTTPException(status_code=403, detail="Terminated deals cannot be reactivated.")

        approved = [d for d in deal["deliverables"] if d["approval_status"] == "APPROVED"]
        if not approved:
            raise HTTPException(
                status_code=400,
                detail="CEO Gate: Approve at least one deliverable before activating this client campaign.",
            )
        try:
            pod_slot = db.assign_pod_slot(deal_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))

        now = utc_now()
        for item in approved:
            if item["publish_status"] == "LOCKED":
                db.update_deliverable(item["id"], publish_status="QUEUED")
        updated = db.update_deal_fields(
            deal_id,
            status="ACTIVE",
            pod_slot=pod_slot,
            approved_at=deal.get("approved_at") or now,
            activated_at=now,
        )
        db.log_command(
            actor="CEO",
            command="ACTIVATE_DEAL_CAMPAIGN",
            deal_id=deal_id,
            detail=f"CEO signed off & ACTIVATED '{deal['company_name']}' on Pod {pod_slot} ({len(approved)} approved assets unlocked).",
        )
        for item in updated["deliverables"]:  # type: ignore[index]
            item["share_intent_url"] = build_share_intent(item)
        return {"deal": updated, "capacity": db.get_pod_capacity()}

    @app.post("/api/deals/{deal_id}/pause")
    async def pause_deal(deal_id: str) -> dict[str, Any]:
        deal = db.get_deal(deal_id)
        if not deal:
            raise HTTPException(status_code=404, detail="Client deal not found")
        updated = db.update_deal_fields(deal_id, status="PAUSED")
        db.log_command(
            actor="CEO",
            command="PAUSE_DEAL",
            deal_id=deal_id,
            detail=f"CEO paused campaign for '{deal['company_name']}'. Client pod freed and pending dispatches halted.",
        )
        return {"deal": updated, "capacity": db.get_pod_capacity()}

    @app.post("/api/deals/{deal_id}/terminate")
    async def terminate_deal(deal_id: str) -> dict[str, Any]:
        deal = db.get_deal(deal_id)
        if not deal:
            raise HTTPException(status_code=404, detail="Client deal not found")
        for item in deal["deliverables"]:
            if item["publish_status"] in ("QUEUED", "LOCKED"):
                db.update_deliverable(item["id"], publish_status="TERMINATED")
        updated = db.update_deal_fields(deal_id, status="TERMINATED", pod_slot=0, terminated_at=utc_now())
        db.log_command(
            actor="CEO",
            command="TERMINATE_DEAL",
            deal_id=deal_id,
            detail=f"CEO permanently terminated client engagement '{deal['company_name']}'. All agency activity ended.",
        )
        return {"deal": updated, "capacity": db.get_pod_capacity()}

    @app.post("/api/deals/{deal_id}/dispatch-approved")
    async def dispatch_all_approved(deal_id: str) -> dict[str, Any]:
        deal = db.get_deal(deal_id)
        if not deal:
            raise HTTPException(status_code=404, detail="Client deal not found")
        dispatched = []
        for item in deal["deliverables"]:
            if item["approval_status"] == "APPROVED" and item["publish_status"] in ("QUEUED", "LOCKED"):
                try:
                    res = await publisher.dispatch_deliverable(item["id"])
                    dispatched.append(res)
                except PermissionError as exc:
                    raise HTTPException(status_code=403, detail=str(exc))
        updated = db.get_deal(deal_id)
        for item in updated["deliverables"]:  # type: ignore[index]
            item["share_intent_url"] = build_share_intent(item)
        return {"dispatched_count": len(dispatched), "deal": updated}

    # ---- Individual Deliverable CEO Controls ----

    @app.post("/api/deliverables/{deliverable_id}/decision")
    async def decide_deliverable(deliverable_id: str, req: DecisionRequest) -> dict[str, Any]:
        deliv = db.get_deliverable(deliverable_id)
        if not deliv:
            raise HTTPException(status_code=404, detail="Deliverable not found")
        deal = db.get_deal(deliv["deal_id"])
        if not deal or deal["status"] == "TERMINATED":
            raise HTTPException(status_code=403, detail="Cannot modify deliverables on a terminated deal.")

        pub_status = deliv["publish_status"]
        if req.decision == "APPROVED" and deal["status"] == "ACTIVE" and pub_status == "LOCKED":
            pub_status = "QUEUED"
        elif req.decision == "REJECTED":
            pub_status = "LOCKED"

        updated = db.update_deliverable(
            deliverable_id,
            approval_status=req.decision,
            ceo_feedback=req.note,
            publish_status=pub_status,
        )
        db.log_command(
            actor="CEO",
            command=f"DELIVERABLE_{req.decision}",
            deal_id=deliv["deal_id"],
            deliverable_id=deliverable_id,
            detail=f"CEO marked '{deliv['title']}' as {req.decision}" + (f" — Note: {req.note}" if req.note else ""),
        )
        updated["share_intent_url"] = build_share_intent(updated)  # type: ignore[index]
        return {"deliverable": updated}

    @app.post("/api/deliverables/{deliverable_id}/revise")
    async def revise_deliverable(deliverable_id: str, req: RevisionRequest) -> dict[str, Any]:
        try:
            updated = await orchestrator.revise_deliverable(deliverable_id, req.feedback)
            updated["share_intent_url"] = build_share_intent(updated)
            return {"deliverable": updated}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/deliverables/{deliverable_id}/dispatch")
    async def dispatch_deliverable(deliverable_id: str) -> dict[str, Any]:
        try:
            updated = await publisher.dispatch_deliverable(deliverable_id)
            updated["share_intent_url"] = build_share_intent(updated)
            return {"deliverable": updated}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    # ---- Command Ledger & Active Queue ----

    @app.get("/api/queue")
    async def get_queue() -> dict[str, Any]:
        deals_by_id = {d["id"]: d for d in db.list_deals()}
        items = []
        for d in db.list_deliverables():
            if d["approval_status"] == "APPROVED":
                deal = deals_by_id.get(d["deal_id"], {})
                d["deal_title"] = deal.get("title", "")
                d["deal_status"] = deal.get("status", "")
                d["company_name"] = deal.get("company_name", "")
                d["pod_slot"] = deal.get("pod_slot", 0)
                d["share_intent_url"] = build_share_intent(d)
                items.append(d)
        return {"queue": items}

    @app.get("/api/ledger")
    async def get_ledger(limit: int = 80) -> dict[str, Any]:
        return {"ledger": db.list_ledger(limit=limit)}

    return app


app = create_app()
