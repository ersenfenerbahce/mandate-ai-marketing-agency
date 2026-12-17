from __future__ import annotations

import json
import re
from typing import Any

from backend.config import get_runtime_config
from backend.database import AgencyDB
from backend.llm import ZeroCostLLMClient
from backend.video_engine import render_promo_video

AGENT_ROSTER = [
    {
        "id": "strategist",
        "name": "Chief Strategist",
        "codename": "VANGUARD",
        "focus": "Deal positioning, launch angles, audience hooks & meeting agenda",
        "cost": "$0.00",
    },
    {
        "id": "social",
        "name": "Social Media Director",
        "codename": "DISPATCH",
        "focus": "X/Twitter launch threads, single posts, LinkedIn memos & IG captions",
        "cost": "$0.00",
    },
    {
        "id": "video",
        "name": "Short-Form Video Producer",
        "codename": "FRAMEWORKS",
        "focus": "9:16 TikTok & YouTube Shorts scripts, storyboards & FFmpeg MP4 rendering",
        "cost": "$0.00",
    },
    {
        "id": "promo",
        "name": "Growth & Promo Scout",
        "codename": "CATALYST",
        "focus": "$0 organic growth plays, partner co-marketing & viral deal hooks",
        "cost": "$0.00",
    },
    {
        "id": "ops",
        "name": "Campaign Ops Controller",
        "codename": "SENTINEL",
        "focus": "CEO approval enforcement, publishing queue & instant kill-switch lock",
        "cost": "$0.00",
    },
]


def _slug_tag(text: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "", text.title())
    return f"#{clean[:18]}" if clean else "#DealLaunch"


def _fallback_strategy(deal: dict[str, Any]) -> dict[str, Any]:
    partner = deal["partner_name"]
    title = deal["title"]
    audience = deal["target_audience"]
    val_prop = deal["value_proposition"]
    return {
        "campaign_codename": f"{partner.upper().split()[0]} LAUNCH SPRINT",
        "core_angle": f"Turn the {partner} deal into a high-trust proof point for {audience}: {val_prop}",
        "meeting_summary": (
            f"Prepared full $0 launch package for '{title}' with {partner}. "
            f"All social posts, rendered 9:16 videos, and organic promo plays are staged for CEO sign-off."
        ),
        "key_hooks": [
            f"We just signed a strategic deal with {partner} — here is what changes for {audience}.",
            f"Zero fluff, real execution: how {title} delivers {val_prop}.",
            f"Behind the signed deal: why we partnered with {partner} right now.",
        ],
        "rollout_cadence": [
            "T+0h: X/Twitter launch thread + TikTok 9:16 announcement video",
            "T+4h: YouTube Shorts breakdown + LinkedIn executive deal note",
            "T+24h: High-signal X follow-up + partner co-marketing cross-drop",
        ],
    }


def _fallback_social(deal: dict[str, Any], strategy: dict[str, Any], feedback: str = "") -> dict[str, Any]:
    partner = deal["partner_name"]
    title = deal["title"]
    summary = deal["deal_summary"]
    val_prop = deal["value_proposition"]
    audience = deal["target_audience"]
    cta = deal["cta"]
    partner_tag = _slug_tag(partner)
    revision_note = f"\n\n[CEO Directive Applied: {feedback}]" if feedback else ""

    x_thread = (
        f"1/ Big milestone: we just signed a new deal with {partner} — introducing {title}.\n\n"
        f"Here's why it matters for {audience} (and what launches next) 🧵👇\n\n"
        f"2/ The problem we kept seeing: {audience} want real results without bloated overhead.\n"
        f"This deal is built around one promise: {val_prop}.\n\n"
        f"3/ What's inside the partnership with {partner}:\n"
        f"• {summary}\n"
        f"• Built for immediate impact from day one\n"
        f"• Backed by full launch execution across every channel\n\n"
        f"4/ We're rolling this out starting now. {cta} {partner_tag} #Partnership #Launch"
        f"{revision_note}"
    )

    x_single = (
        f"Official: we just signed a deal with {partner} on {title}.\n\n"
        f"Built for {audience}: {val_prop}.\n\n"
        f"{cta} {partner_tag} #Announcement"
        f"{revision_note}"
    )

    linkedin_post = (
        f"Excited to share that we have officially signed a strategic deal with {partner}: {title}.\n\n"
        f"Why we did this deal:\n{summary}\n\n"
        f"What this unlocks for {audience}:\n→ {val_prop}\n\n"
        f"Our focus is disciplined execution and measurable outcomes. "
        f"Thank you to the {partner} team for moving decisively.\n\n"
        f"{cta}\n\n{partner_tag} #BusinessDeal #Growth #Strategy"
        f"{revision_note}"
    )

    ig_caption = (
        f"Deal signed with {partner}. 🚀\n\n"
        f"{title} is officially underway — built for {audience} so you get {val_prop}.\n\n"
        f"Drop a comment if you want early access. {cta}"
        f"{revision_note}"
    )

    return {
        "x_thread": {
            "title": f"X Launch Thread — {partner} Deal Breakdown",
            "body": x_thread,
            "hashtags": [partner_tag, "#Partnership", "#Launch"],
            "scheduled_for": "T+0h (Immediately on CEO Activation)",
        },
        "x_single": {
            "title": f"X Punchy Deal Announcement — {title}",
            "body": x_single,
            "hashtags": [partner_tag, "#Announcement"],
            "scheduled_for": "T+24h (Follow-up Spike)",
        },
        "linkedin": {
            "title": f"LinkedIn Executive Deal Memo — {partner}",
            "body": linkedin_post,
            "hashtags": [partner_tag, "#BusinessDeal", "#Strategy"],
            "scheduled_for": "T+4h (Business Hours Window)",
        },
        "instagram": {
            "title": f"Instagram Reel / Post Caption — {title}",
            "body": ig_caption,
            "hashtags": [partner_tag, "#NewDeal", "#BehindTheScenes"],
            "scheduled_for": "T+6h (Evening Feed Drop)",
        },
    }


def _fallback_video_plan(deal: dict[str, Any], platform: str, feedback: str = "") -> dict[str, Any]:
    partner = deal["partner_name"]
    title = deal["title"]
    summary = deal["deal_summary"]
    val_prop = deal["value_proposition"]
    audience = deal["target_audience"]
    cta = deal["cta"]
    partner_tag = _slug_tag(partner)

    if platform == "tiktok":
        hook_text = f"We just signed a deal with {partner}."
        if feedback:
            hook_text = f"{feedback[:54]}"
        scenes = [
            {
                "label": "01 • HOOK (0-3s)",
                "on_screen_text": hook_text,
                "visual_subtext": f"Official Deal: {title}",
                "narration": f"Stop scrolling. We just signed a brand-new deal with {partner}.",
                "duration_sec": 3.4,
            },
            {
                "label": "02 • THE VALUE (3-7s)",
                "on_screen_text": val_prop[:62],
                "visual_subtext": f"Built directly for {audience}",
                "narration": f"If you are in {audience}, this gives you {val_prop}.",
                "duration_sec": 4.0,
            },
            {
                "label": "03 • THE DEAL (7-11s)",
                "on_screen_text": summary[:68],
                "visual_subtext": "Zero fluff. Live rollout.",
                "narration": f"Here is the deal: {summary}",
                "duration_sec": 4.0,
            },
            {
                "label": "04 • CALL TO ACTION (11-15s)",
                "on_screen_text": cta[:56],
                "visual_subtext": f"{partner} × Official Launch",
                "narration": f"Want in first? {cta}.",
                "duration_sec": 3.4,
            },
        ]
        return {
            "title": f"TikTok 9:16 Promo — {partner} Deal Drop",
            "caption": f"Deal signed with {partner}! {val_prop}. {cta} {partner_tag} #TikTokBusiness #Launch",
            "hashtags": [partner_tag, "#TikTokBusiness", "#DealSigned", "#Launch"],
            "scheduled_for": "T+1h (Short-Form Wave 1)",
            "scenes": scenes,
        }

    # YouTube Shorts
    hook_text = f"{partner} Deal: What Just Happened"
    if feedback:
        hook_text = f"{feedback[:54]}"
    scenes = [
        {
            "label": "01 • BRIEFING OPEN",
            "on_screen_text": hook_text,
            "visual_subtext": title,
            "narration": f"Quick executive update: we just closed a major deal with {partner}.",
            "duration_sec": 3.5,
        },
        {
            "label": "02 • WHY IT MATTERS",
            "on_screen_text": f"For {audience}",
            "visual_subtext": val_prop[:88],
            "narration": f"For {audience}, this unlocks {val_prop}.",
            "duration_sec": 4.0,
        },
        {
            "label": "03 • HOW IT WORKS",
            "on_screen_text": "Signed & Ready to Roll",
            "visual_subtext": summary[:92],
            "narration": f"Together with {partner}, {summary}",
            "duration_sec": 4.0,
        },
        {
            "label": "04 • NEXT STEP",
            "on_screen_text": cta[:56],
            "visual_subtext": "Subscribe & tap description link",
            "narration": f"Full details are ready now. {cta}.",
            "duration_sec": 3.4,
        },
    ]
    return {
        "title": f"YouTube Short — {title} ({partner})",
        "caption": f"{title} — Official Partnership with {partner}.\n\n{val_prop}\n\n{cta}",
        "hashtags": [partner_tag, "#Shorts", "#BusinessDeal", "#Launch"],
        "scheduled_for": "T+4h (YouTube Shorts Drop)",
        "scenes": scenes,
    }


def _fallback_promos(deal: dict[str, Any], feedback: str = "") -> dict[str, Any]:
    partner = deal["partner_name"]
    title = deal["title"]
    audience = deal["target_audience"]
    val_prop = deal["value_proposition"]
    rev = f" (Adjusted per CEO note: {feedback})" if feedback else ""
    return {
        "ideas": [
            {
                "title": f"$0 Co-Marketing Cross-Drop with {partner}",
                "channel": "x",
                "body": (
                    f"Coordinate a synchronized 24-hour launch quote-tweet & pinned post with {partner}'s official account. "
                    f"Both sides share the 15-second 9:16 deal promo video natively, doubling organic reach to {audience} at $0 ad spend.{rev}"
                ),
                "expected_impact": "2x organic reach via partner audience overlap",
                "effort": "Low (15 min coordination)",
            },
            {
                "title": f"Micro-Creator & Newsletter Seed Kit ($0)",
                "channel": "youtube",
                "body": (
                    f"Send 10 niche creators and industry newsletters serving {audience} a 3-bullet exclusive 'Deal Signed' brief + "
                    f"the pre-rendered vertical promo clip explaining {val_prop}. Zero sponsorship fee — pitched as breaking news.{rev}"
                ),
                "expected_impact": "3–5 organic mentions & backlinks",
                "effort": "Medium (30 min outreach)",
            },
            {
                "title": f"Comment-Triggered Early Access / Bonus Hook",
                "channel": "tiktok",
                "body": (
                    f"Pin a comment under the TikTok & YouTube Short for '{title}' offering a free checklist/early-access perk to anyone "
                    f"who comments a keyword (e.g., 'DEAL'). Boosts algorithm velocity in the first 60 minutes at $0 cost.{rev}"
                ),
                "expected_impact": "Higher watch-through & comment velocity",
                "effort": "Low (5 min setup)",
            },
        ]
    }


def _format_video_body(plan: dict[str, Any]) -> str:
    lines = [f"CAPTION: {plan.get('caption', '')}", "", "STORYBOARD & SCRIPT:"]
    for idx, scene in enumerate(plan.get("scenes", []), start=1):
        lines.append(
            f"Scene {idx} [{scene.get('label', '')}]:\n"
            f"  On-Screen: {scene.get('on_screen_text', '')}\n"
            f"  Visual: {scene.get('visual_subtext', '')}\n"
            f"  Voiceover: \"{scene.get('narration', '')}\""
        )
    return "\n".join(lines)


class AgencyOrchestrator:
    """Runs the 5-agent marketing pitch pipeline strictly under CEO command."""

    def __init__(self, db: AgencyDB) -> None:
        self.db = db

    def _assert_agency_operational(self) -> None:
        state = self.db.get_agency_state()
        if state["status"] != "OPERATIONAL":
            raise PermissionError(
                f"Agency is currently {state['status']}. Resume operations as CEO before commanding agents."
            )

    async def prepare_deal_meeting(self, deal_id: str) -> dict[str, Any]:
        """CEO Command: Dispatch all marketing agents to build posts, videos & promo ideas for Deal Meeting."""
        self._assert_agency_operational()
        deal = self.db.get_deal(deal_id)
        if not deal:
            raise ValueError("Deal not found")
        if deal["status"] == "TERMINATED":
            raise PermissionError("Deal is terminated and cannot be re-run.")

        runtime_cfg = get_runtime_config(self.db.get_settings())
        llm = ZeroCostLLMClient(runtime_cfg)

        self.db.update_deal_fields(deal_id, status="AGENT_WORKING")
        self.db.clear_deal_deliverables(deal_id)
        self.db.log_command(
            actor="CEO",
            command="START_DEAL_PITCH",
            deal_id=deal_id,
            detail=f"CEO commanded agency agents to prepare full campaign pitch & videos for '{deal['title']}' (provider: {runtime_cfg['llm_provider']}).",
        )

        total_tokens = 0
        platforms = set(p.lower() for p in deal["platforms"])

        # 1. Chief Strategist Agent
        strat_prompt = (
            f"Signed business deal:\n"
            f"- Title: {deal['title']}\n- Partner: {deal['partner_name']}\n"
            f"- Summary: {deal['deal_summary']}\n- Value prop: {deal['value_proposition']}\n"
            f"- Audience: {deal['target_audience']}\n- Tone: {deal['tone']}\n- CTA: {deal['cta']}\n"
            f"- CEO Notes: {deal['ceo_notes']}\n\n"
            "Return JSON with keys: campaign_codename (str), core_angle (str), meeting_summary (str), "
            "key_hooks (list of 3 strings), rollout_cadence (list of 3 strings)."
        )
        strategy, meta_strat = await llm.generate_json(
            system_prompt="You are Chief Strategist VANGUARD of a $0-budget high-efficiency AI marketing agency.",
            user_prompt=strat_prompt,
            fallback_fn=lambda: _fallback_strategy(deal),
        )
        total_tokens += meta_strat["tokens"]
        self.db.log_command(
            actor="Agent:VANGUARD (Strategist)",
            command="SUBMIT_STRATEGY",
            deal_id=deal_id,
            detail=f"Prepared campaign strategy '{strategy.get('campaign_codename', 'LAUNCH')}' via {meta_strat['provider']} ($0.00).",
        )

        # 2. Social Media Director Agent
        social_prompt = (
            f"Deal: {deal['title']} with {deal['partner_name']}.\n"
            f"Summary: {deal['deal_summary']}\nValue Prop: {deal['value_proposition']}\n"
            f"Audience: {deal['target_audience']}\nTone: {deal['tone']}\nCTA: {deal['cta']}\n"
            f"Strategy Angle: {strategy.get('core_angle', '')}\n\n"
            "Return JSON with keys: x_thread, x_single, linkedin, instagram. "
            "Each key must be an object with: title (str), body (str), hashtags (list[str]), scheduled_for (str)."
        )
        social_pack, meta_social = await llm.generate_json(
            system_prompt="You are Social Media Director DISPATCH. Write crisp, high-converting posts for X, LinkedIn, and Instagram.",
            user_prompt=social_prompt,
            fallback_fn=lambda: _fallback_social(deal, strategy),
        )
        total_tokens += meta_social["tokens"]

        social_map = [
            ("x", "x_thread", "social_thread"),
            ("x", "x_single", "social_post"),
            ("linkedin", "linkedin", "social_post"),
            ("instagram", "instagram", "social_post"),
        ]
        for platform, key, kind in social_map:
            if platform in platforms and isinstance(social_pack.get(key), dict):
                item = social_pack[key]
                self.db.create_deliverable(
                    deal_id,
                    {
                        "agent_role": "Social Media Director (DISPATCH)",
                        "kind": kind,
                        "platform": platform,
                        "title": item.get("title", f"{platform.upper()} Post"),
                        "body": item.get("body", ""),
                        "hashtags": item.get("hashtags", []),
                        "scheduled_for": item.get("scheduled_for", "On CEO Activation"),
                        "metadata": {
                            "provider": meta_social["provider"],
                            "cost_usd": 0.0,
                            "char_count": len(item.get("body", "")),
                        },
                    },
                )
        self.db.log_command(
            actor="Agent:DISPATCH (Social)",
            command="SUBMIT_SOCIAL_PACK",
            deal_id=deal_id,
            detail=f"Submitted social media posts for {', '.join(sorted(platforms & {'x', 'linkedin', 'instagram'}))} ($0.00).",
        )

        # 3. Short-Form Video Producer Agent (TikTok + YouTube Shorts + real $0 MP4 rendering)
        video_platforms = [p for p in ("tiktok", "youtube") if p in platforms]
        if not video_platforms:
            video_platforms = ["tiktok"]

        for vplat in video_platforms:
            # Respect kill switch mid-run
            self._assert_agency_operational()
            vid_prompt = (
                f"Create a 15-second vertical 9:16 {vplat.upper()} promo video script for signed deal:\n"
                f"Title: {deal['title']} | Partner: {deal['partner_name']}\n"
                f"Summary: {deal['deal_summary']}\nValue prop: {deal['value_proposition']}\n"
                f"Audience: {deal['target_audience']}\nCTA: {deal['cta']}\n\n"
                "Return JSON with keys: title (str), caption (str), hashtags (list[str]), scheduled_for (str), "
                "scenes (list of 4 objects, each with: label, on_screen_text, visual_subtext, narration, duration_sec)."
            )
            plan, meta_vid = await llm.generate_json(
                system_prompt="You are Short-Form Video Producer FRAMEWORKS. Craft viral 15-second TikTok & YouTube Shorts promos.",
                user_prompt=vid_prompt,
                fallback_fn=lambda vp=vplat: _fallback_video_plan(deal, vp),
            )
            total_tokens += meta_vid["tokens"]

            created = self.db.create_deliverable(
                deal_id,
                {
                    "agent_role": "Video Producer (FRAMEWORKS)",
                    "kind": "video_promo",
                    "platform": vplat,
                    "title": plan.get("title", f"{vplat.title()} Promo Video"),
                    "body": _format_video_body(plan),
                    "hashtags": plan.get("hashtags", []),
                    "scheduled_for": plan.get("scheduled_for", "T+2h"),
                    "metadata": {
                        "provider": meta_vid["provider"],
                        "caption": plan.get("caption", ""),
                        "scenes": plan.get("scenes", []),
                        "cost_usd": 0.0,
                    },
                },
            )
            render_info = await render_promo_video(
                deliverable_id=created["id"],
                version=1,
                platform=vplat,
                deal_title=deal["title"],
                partner_name=deal["partner_name"],
                scenes=plan.get("scenes", []),
            )
            updated_meta = {**created["metadata"], **render_info}
            self.db.update_deliverable(
                created["id"],
                media_path=render_info["media_path"],
                metadata=updated_meta,
            )
            self.db.log_command(
                actor="Agent:FRAMEWORKS (Video)",
                command="RENDER_VIDEO_MP4",
                deal_id=deal_id,
                deliverable_id=created["id"],
                detail=(
                    f"Rendered 9:16 {vplat.upper()} MP4 ({render_info['duration_sec']}s, "
                    f"{render_info['size_kb']} KB, audio: {render_info['audio_source']}) at $0.00."
                ),
            )

        # 4. Growth & Promo Scout Agent ($0 Promotion Ideas)
        promo_prompt = (
            f"Generate 3 concrete $0-budget organic promotion ideas for deal '{deal['title']}' with {deal['partner_name']}.\n"
            f"Audience: {deal['target_audience']} | Value: {deal['value_proposition']}\n"
            "Return JSON with key 'ideas': list of 3 objects with keys: title, channel (x|tiktok|youtube|linkedin), "
            "body, expected_impact, effort."
        )
        promo_pack, meta_promo = await llm.generate_json(
            system_prompt="You are Growth & Promo Scout CATALYST. Specialize in zero-dollar viral & partner promotion tactics.",
            user_prompt=promo_prompt,
            fallback_fn=lambda: _fallback_promos(deal),
        )
        total_tokens += meta_promo["tokens"]
        for idea in promo_pack.get("ideas", [])[:3]:
            self.db.create_deliverable(
                deal_id,
                {
                    "agent_role": "Growth & Promo Scout (CATALYST)",
                    "kind": "promo_idea",
                    "platform": str(idea.get("channel", "x")).lower(),
                    "title": idea.get("title", "Organic Promotion Play"),
                    "body": idea.get("body", ""),
                    "hashtags": [],
                    "scheduled_for": "Campaign Week 1",
                    "metadata": {
                        "provider": meta_promo["provider"],
                        "expected_impact": idea.get("expected_impact", "High organic leverage"),
                        "effort": idea.get("effort", "Low"),
                        "cost_usd": 0.0,
                    },
                },
            )
        self.db.log_command(
            actor="Agent:CATALYST (Growth)",
            command="SUBMIT_PROMO_IDEAS",
            deal_id=deal_id,
            detail="Submitted 3 zero-cost promotion ideas for Deal Meeting review ($0.00).",
        )

        self.db.record_usage(tokens=total_tokens, cost_usd=0.0)
        updated_deal = self.db.update_deal_fields(
            deal_id,
            status="IN_MEETING",
            strategy=strategy,
            meeting_summary=strategy.get("meeting_summary", "All assets staged for CEO review."),
        )
        self.db.log_command(
            actor="Agent:SENTINEL (Ops)",
            command="DEAL_MEETING_READY",
            deal_id=deal_id,
            detail="Deal Meeting room opened. All deliverables LOCKED awaiting CEO Approval.",
        )
        return updated_deal  # type: ignore[return-value]

    async def revise_deliverable(self, deliverable_id: str, ceo_feedback: str) -> dict[str, Any]:
        """CEO Command: Send a single deliverable back to its owning agent for targeted revision."""
        self._assert_agency_operational()
        deliv = self.db.get_deliverable(deliverable_id)
        if not deliv:
            raise ValueError("Deliverable not found")
        deal = self.db.get_deal(deliv["deal_id"])
        if not deal:
            raise ValueError("Deal not found")

        runtime_cfg = get_runtime_config(self.db.get_settings())
        llm = ZeroCostLLMClient(runtime_cfg)
        next_version = int(deliv["version"]) + 1

        self.db.log_command(
            actor="CEO",
            command="REQUEST_REVISION",
            deal_id=deal["id"],
            deliverable_id=deliverable_id,
            detail=f"CEO requested v{next_version} revision on '{deliv['title']}': \"{ceo_feedback}\"",
        )

        if deliv["kind"] == "video_promo":
            vid_prompt = (
                f"Revise this {deliv['platform'].upper()} 9:16 promo video script for deal '{deal['title']}' ({deal['partner_name']}).\n"
                f"Previous script:\n{deliv['body']}\n\n"
                f"MANDATORY CEO REVISION DIRECTIVE: {ceo_feedback}\n\n"
                "Return JSON with keys: title, caption, hashtags, scheduled_for, scenes (4 scene objects with label, on_screen_text, visual_subtext, narration, duration_sec)."
            )
            plan, meta_vid = await llm.generate_json(
                system_prompt="You are Video Producer FRAMEWORKS. Strictly apply the CEO's revision directive.",
                user_prompt=vid_prompt,
                fallback_fn=lambda: _fallback_video_plan(deal, deliv["platform"], feedback=ceo_feedback),
            )
            render_info = await render_promo_video(
                deliverable_id=deliverable_id,
                version=next_version,
                platform=deliv["platform"],
                deal_title=deal["title"],
                partner_name=deal["partner_name"],
                scenes=plan.get("scenes", []),
            )
            self.db.record_usage(tokens=meta_vid["tokens"], cost_usd=0.0)
            updated = self.db.update_deliverable(
                deliverable_id,
                title=plan.get("title", deliv["title"]),
                body=_format_video_body(plan),
                hashtags=plan.get("hashtags", deliv["hashtags"]),
                media_path=render_info["media_path"],
                metadata={
                    **deliv["metadata"],
                    "provider": meta_vid["provider"],
                    "caption": plan.get("caption", ""),
                    "scenes": plan.get("scenes", []),
                    **render_info,
                },
                version=next_version,
                approval_status="PENDING_CEO",
                ceo_feedback=ceo_feedback,
                publish_status="LOCKED",
            )
        else:
            rev_prompt = (
                f"Revise this marketing deliverable for deal '{deal['title']}' with {deal['partner_name']}.\n"
                f"Platform: {deliv['platform']} | Kind: {deliv['kind']}\n"
                f"Current Title: {deliv['title']}\nCurrent Body:\n{deliv['body']}\n\n"
                f"MANDATORY CEO REVISION DIRECTIVE: {ceo_feedback}\n\n"
                "Return JSON with keys: title (str), body (str), hashtags (list[str])."
            )

            def _fallback_rev() -> dict[str, Any]:
                if deliv["kind"] == "promo_idea":
                    ideas = _fallback_promos(deal, feedback=ceo_feedback)["ideas"]
                    return {"title": deliv["title"], "body": ideas[0]["body"], "hashtags": deliv["hashtags"]}
                social = _fallback_social(deal, deal.get("strategy", {}), feedback=ceo_feedback)
                key = "x_thread" if deliv["kind"] == "social_thread" else (
                    "x_single" if deliv["platform"] == "x" else deliv["platform"]
                )
                picked = social.get(key, social["x_single"])
                return {
                    "title": picked["title"],
                    "body": picked["body"],
                    "hashtags": picked.get("hashtags", deliv["hashtags"]),
                }

            revised, meta_rev = await llm.generate_json(
                system_prompt=f"You are {deliv['agent_role']}. Apply the CEO's exact directive concisely.",
                user_prompt=rev_prompt,
                fallback_fn=_fallback_rev,
            )
            self.db.record_usage(tokens=meta_rev["tokens"], cost_usd=0.0)
            updated = self.db.update_deliverable(
                deliverable_id,
                title=revised.get("title", deliv["title"]),
                body=revised.get("body", deliv["body"]),
                hashtags=revised.get("hashtags", deliv["hashtags"]),
                metadata={**deliv["metadata"], "provider": meta_rev["provider"], "char_count": len(revised.get("body", ""))},
                version=next_version,
                approval_status="PENDING_CEO",
                ceo_feedback=ceo_feedback,
                publish_status="LOCKED",
            )

        self.db.log_command(
            actor=f"Agent:{deliv['agent_role']}",
            command="SUBMIT_REVISION",
            deal_id=deal["id"],
            deliverable_id=deliverable_id,
            detail=f"Submitted v{next_version} revision back to Deal Meeting for CEO review.",
        )
        return updated  # type: ignore[return-value]
