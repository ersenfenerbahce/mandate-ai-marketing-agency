from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from backend.config import get_runtime_config
from backend.database import AgencyDB
from backend.llm import ZeroCostLLMClient
from backend.org_chart import AGENCY_DEPARTMENTS, MAX_PARALLEL_PODS, flat_agent_roster
from backend.video_engine import render_promo_video
from backend.web_recon import format_recon_report, inspect_website

AGENT_ROSTER = flat_agent_roster()


def _slug_tag(text: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "", text.title())
    return f"#{clean[:18]}" if clean else "#CampaignLaunch"


def _budget_label(budget_usd: float) -> str:
    if budget_usd <= 0:
        return "$0 (100% Organic / Zero-Ad-Spend Mode)"
    return f"${budget_usd:,.0f}"


def _fallback_strategy_and_creative(deal: dict[str, Any], pod_slot: int) -> dict[str, Any]:
    company = deal["company_name"]
    overview = deal["company_overview"]
    product = deal["product_offering"]
    budget = float(deal["client_budget_usd"])
    timeline = deal["campaign_timeline"]
    first_word = re.sub(r"[^A-Za-z0-9]", "", company.split()[0]).upper() or "BRAND"

    paid_note = (
        "100% organic social, GEO/SEO, PR, and creator seeding ($0 media spend)"
        if budget <= 0
        else f"Blended organic + ${_budget_fmt(budget)} paid amplification & creator seeding"
    )

    return {
        "pod_slot": pod_slot,
        "campaign_codename": f"{first_word} MOMENTUM",
        "inferred_audience": f"High-intent buyers & early adopters actively searching for {product}",
        "core_angle": (
            f"Position {company} as the category standout for {product}: "
            f"translate what {company} does ({overview[:110]}) into clear, proof-first storytelling."
        ),
        "meeting_summary": (
            f"Client Pod {pod_slot} completed the full 6-department campaign package for {company} "
            f"({product}) over a {timeline} campaign window ({_budget_label(budget)}). "
            f"Social strategy, brand creative ideas, PR, influencer meeting schedule, GEO/SEO, "
            f"and rendered 9:16 MP4 videos are staged for CEO approval."
        ),
        "brand_creative_ideas": [
            f"\"{first_word} First\" — Bold hero tagline framing {product} as the new default standard.",
            f"\"Built for Real Outcomes\" — Split-screen before/after visual identity contrasting legacy options vs. {company}.",
            f"\"The {timeline} Switch\" — Time-boxed challenge campaign inviting buyers to test {product} and share results.",
        ],
        "visual_direction": (
            f"Editorial high-contrast cards, kinetic 9:16 captions, clean product close-ups, and trust-first stat overlays for {company}."
        ),
        "creative_qa_score": "9.4 / 10 (Pre-screened by Creative Director AUTEUR)",
        "key_hooks": [
            f"Why buyers are switching to {company} for {product}.",
            f"Inside {company}: how {product} solves the biggest bottleneck in its category.",
            f"What {timeline} with {product} actually looks like — no hype, just proof.",
        ],
        "rollout_cadence": [
            f"Phase 1 (Days 1–7 of {timeline}): PR announcement, X launch thread, TikTok & YouTube Shorts drop, GEO schema live",
            f"Phase 2 (Mid-{timeline}): Influencer meetings & creator wave, LinkedIn executive memo, paid/retargeting sprint ({paid_note})",
            f"Phase 3 (Final stretch of {timeline}): Conversion/CRO push, email closing sequence, KPI report & renewal pitch",
        ],
        "ops_plan": (
            f"CLIENT POD {pod_slot} EXECUTION PLAN ({timeline})\n"
            f"• COO Capacity Check: Assigned to Client Pod {pod_slot} of {MAX_PARALLEL_PODS} parallel slots.\n"
            f"• Client Campaign Budget: {_budget_label(budget)} | Agency AI Overhead: $0.00.\n"
            f"• Traffic Milestones:\n"
            f"  1. CEO Approval Gate (Day 0): Review & sign off all staged deliverables.\n"
            f"  2. Launch Wave (Week 1): Publish social posts, 9:16 MP4 videos, PR release, and GEO/SEO metadata.\n"
            f"  3. Creator & Growth Wave (Mid-Campaign): Execute approved influencer meetings & CRO funnel tests.\n"
            f"  4. Executive Scorecard & Upsell (End of {timeline}): Deliver Analytics ROI deck & Business Dev retainer renewal."
        ),
        "growth_cro_plan": (
            f"CONVERSION & GROWTH LOOP FOR {company.upper()}\n"
            f"• Hero Landing Page Hook: Lead with {product} outcome in <8 words + immediate social proof bar.\n"
            f"• Frictionless CTA Test: A/B test a quick interactive product preview vs. direct checkout/demo booking.\n"
            f"• Viral Referral Loop: Offer early buyers from the {timeline} launch an instant bonus for sharing their experience.\n"
            f"• Retargeting Capture: Pair every TikTok/YouTube Short with a tracked UTM link and lead magnet."
        ),
    }


def _budget_fmt(amount: float) -> str:
    return f"{amount:,.0f}"


def _fallback_social(deal: dict[str, Any], strategy: dict[str, Any], feedback: str = "") -> dict[str, Any]:
    company = deal["company_name"]
    overview = deal["company_overview"]
    product = deal["product_offering"]
    timeline = deal["campaign_timeline"]
    audience = strategy.get("inferred_audience", "modern buyers")
    tag = _slug_tag(company)
    rev = f"\n\n[CEO Directive Applied: {feedback}]" if feedback else ""

    x_thread = (
        f"1/ Meet {company} — and why {product} is getting serious attention right now.\n\n"
        f"A quick breakdown of what they built and why it matters 🧵👇\n\n"
        f"2/ What {company} actually does:\n{overview}\n\n"
        f"3/ The flagship offer: {product}.\n"
        f"Designed specifically for {audience} who are tired of bloated, slow alternatives.\n\n"
        f"4/ Over the next {timeline}, {company} is rolling out its launch showcase across video, community, and creator drops.\n\n"
        f"5/ Check out {product} from {company} via the link in bio. {tag} #ProductLaunch #Marketing"
        f"{rev}"
    )

    x_single = (
        f"Most solutions overpromise. {company} built {product} to actually deliver.\n\n"
        f"{overview[:130]}\n\n"
        f"See it in action via the link in bio. {tag}"
        f"{rev}"
    )

    linkedin_post = (
        f"Spotlight on {company}: launching {product} ({timeline} Campaign).\n\n"
        f"About {company}:\n{overview}\n\n"
        f"Why this matters now:\n"
        f"Buyers want clear outcomes, transparent value, and fast execution. "
        f"{company}'s {product} addresses that gap head-on.\n\n"
        f"Over the next {timeline}, our campaign pairs executive storytelling, short-form product video, "
        f"and creator partnerships to put {product} in front of decision-makers.\n\n"
        f"Explore {company} today — link in comments.\n\n{tag} #Growth #BrandStrategy #Launch"
        f"{rev}"
    )

    ig_caption = (
        f"Introducing {product} by {company}. ✨\n\n"
        f"{overview[:180]}\n\n"
        f"Save this post & drop a comment with 'INFO' if you want the full breakdown. {tag} #NewLaunch #CreatorDrop"
        f"{rev}"
    )

    return {
        "x_thread": {
            "title": f"X Launch Thread — {company} ({product[:36]})",
            "body": x_thread,
            "hashtags": [tag, "#ProductLaunch", "#Growth"],
            "scheduled_for": "Day 1 · 9:00 AM (Launch Kickoff)",
        },
        "x_single": {
            "title": f"X High-Signal Product Post — {company}",
            "body": x_single,
            "hashtags": [tag, "#Launch"],
            "scheduled_for": "Day 3 · 11:30 AM (Proof Spike)",
        },
        "linkedin": {
            "title": f"LinkedIn Brand & Product Spotlight — {company}",
            "body": linkedin_post,
            "hashtags": [tag, "#BrandStrategy", "#Launch"],
            "scheduled_for": "Day 2 · 8:30 AM (Executive Feed Window)",
        },
        "instagram": {
            "title": f"Instagram Reel / Carousel Caption — {company}",
            "body": ig_caption,
            "hashtags": [tag, "#NewLaunch", "#Reels"],
            "scheduled_for": "Day 2 · 5:00 PM (Evening Discovery)",
        },
    }


def _clip(text: str, max_len: int) -> str:
    clean = " ".join(str(text or "").split())
    if len(clean) <= max_len:
        return clean
    clipped = clean[: max_len - 1].rsplit(" ", 1)[0].rstrip(",.;:- ")
    return (clipped or clean[: max_len - 1]) + "…"


def _fallback_video_plan(deal: dict[str, Any], platform: str, feedback: str = "") -> dict[str, Any]:
    company = deal["company_name"]
    overview = deal["company_overview"]
    product = deal["product_offering"]
    timeline = deal["campaign_timeline"]
    tag = _slug_tag(company)

    if platform == "tiktok":
        hook_text = _clip(feedback, 54) if feedback else f"Stop scrolling: meet {company}."
        scenes = [
            {
                "label": "01 • HOOK (0–3s)",
                "on_screen_text": hook_text,
                "visual_subtext": f"Introducing {_clip(product, 50)}",
                "narration": f"Stop scrolling. Have you seen what {company} just launched?",
                "duration_sec": 3.4,
            },
            {
                "label": "02 • THE PRODUCT (3–7s)",
                "on_screen_text": _clip(product, 56),
                "visual_subtext": _clip(overview, 82),
                "narration": f"They built {product} so you get faster, cleaner results every single day.",
                "duration_sec": 4.0,
            },
            {
                "label": "03 • WHY IT WINS (7–11s)",
                "on_screen_text": f"Built by {company}",
                "visual_subtext": f"{timeline} launch showcase — real proof, zero fluff",
                "narration": f"Here is what makes {company} different: {_clip(overview, 88)}",
                "duration_sec": 4.0,
            },
            {
                "label": "04 • CALL TO ACTION (11–15s)",
                "on_screen_text": f"Try {company} Today",
                "visual_subtext": "Tap link in bio for launch details",
                "narration": f"Ready to try {product}? Tap the link in bio to check out {company} now.",
                "duration_sec": 3.4,
            },
        ]
        return {
            "title": f"TikTok 9:16 Promo Video — {company}",
            "caption": f"Meet {product} by {company}. {_clip(overview, 115)} Tap link in bio! {tag} #TikTokFinds #Launch",
            "hashtags": [tag, "#TikTokFinds", "#ProductLaunch", "#Shorts"],
            "scheduled_for": "Day 1 · 12:00 PM (Short-Form Wave 1)",
            "scenes": scenes,
        }

    hook_text = _clip(feedback, 54) if feedback else f"{company}: {_clip(product, 36)}"
    scenes = [
        {
            "label": "01 • OPENING HOOK",
            "on_screen_text": hook_text,
            "visual_subtext": f"Official {timeline} Campaign Spotlight",
            "narration": f"Here is a 15-second look at {product} from {company}.",
            "duration_sec": 3.5,
        },
        {
            "label": "02 • WHAT THEY DO",
            "on_screen_text": f"Inside {company}",
            "visual_subtext": _clip(overview, 86),
            "narration": f"{company} focuses on one mission: {_clip(overview, 92)}",
            "duration_sec": 4.0,
        },
        {
            "label": "03 • THE OFFER",
            "on_screen_text": _clip(product, 54),
            "visual_subtext": "Designed for speed, quality & measurable impact",
            "narration": f"With {product}, customers get an immediate upgrade without complexity.",
            "duration_sec": 4.0,
        },
        {
            "label": "04 • NEXT STEP",
            "on_screen_text": f"Explore {company}",
            "visual_subtext": "Full link & details in description",
            "narration": f"Check the description link to explore {company} today.",
            "duration_sec": 3.4,
        },
    ]
    return {
        "title": f"YouTube Short 9:16 Breakdown — {company}",
        "caption": f"{company} — {product}\n\n{overview}\n\nExplore the launch offer in the link below.",
        "hashtags": [tag, "#Shorts", "#ProductReview", "#Launch"],
        "scheduled_for": "Day 2 · 2:00 PM (YouTube Shorts Drop)",
        "scenes": scenes,
    }


def _fallback_pr_and_influencers(deal: dict[str, Any], feedback: str = "") -> dict[str, Any]:
    company = deal["company_name"]
    overview = deal["company_overview"]
    product = deal["product_offering"]
    budget = float(deal["client_budget_usd"])
    timeline = deal["campaign_timeline"]
    creator_budget = round(budget * 0.25) if budget > 0 else 0
    rev = f"\n\n[CEO Directive Applied: {feedback}]" if feedback else ""

    pr_body = (
        f"FOR IMMEDIATE RELEASE\n"
        f"HEADLINE: {company} Launches {product} in High-Impact {timeline} Market Push\n\n"
        f"SUMMARY:\n{company} — known for {overview} — today announced its {timeline} showcase for {product}, "
        f"bringing customers a sharper, more reliable way to experience the category.\n\n"
        f"EXECUTIVE QUOTE (FOR CEO APPROVAL):\n"
        f"\"Customers deserve products that deliver real value from day one. With {product}, {company} is raising "
        f"the bar for speed, clarity, and everyday impact.\"\n\n"
        f"MEDIA PITCH ANGLES (ACCOUNT DIRECTOR SOVEREIGN):\n"
        f"1. Trade & Industry Press: How {company} is modernizing its niche with {product}.\n"
        f"2. Founder / Product Newsletter Pitch: Behind-the-scenes build story + exclusive reader trial.\n"
        f"3. Podcast Guesting Hook: 20-minute founder interview tied to the {timeline} campaign milestone."
        f"{rev}"
    )

    comp_terms = (
        "Product gifting + affiliate revenue share (0% upfront cash — $0 budget mode)"
        if creator_budget <= 0
        else f"Allocated Creator Pool: ${creator_budget:,.0f} (mix of flat-fee micro-creators + product seeding)"
    )

    influencer_body = (
        f"INFLUENCER & CREATOR MEETING SCHEDULE ({timeline})\n"
        f"Budget Model: {comp_terms}\n\n"
        f"PROPOSED MEETINGS (STAGED FOR CEO SIGN-OFF):\n"
        f"• Meeting 1 — Week 1, Tue 10:00 AM (20 min) | Tier-1 Niche TikTok Creators (25k–100k followers, 3 candidates)\n"
        f"  Agenda: Product demo of {product}, 15-sec hook alignment, usage rights & launch date lock.\n"
        f"• Meeting 2 — Week 1, Thu 2:00 PM (20 min) | YouTube Shorts & Review Creators (15k–75k subs, 2 candidates)\n"
        f"  Agenda: Hands-on review brief, pinned link tracking UTM, Q&A talking points.\n"
        f"• Meeting 3 — Week 2, Mon 11:00 AM (25 min) | Industry Newsletter & LinkedIn Voices (2 partners)\n"
        f"  Agenda: Co-marketing feature drop + exclusive audience perk.\n\n"
        f"OUTREACH DM TEMPLATE:\n"
        f"\"Hey [Creator] — love your recent breakdown on [Topic]. We're running the {timeline} launch for {company}'s "
        f"{product}. Would love to send you an early sample and jump on a quick 15-min collab call next week—open to it?\""
        f"{rev}"
    )

    return {
        "pr_title": f"PR Press Release & Media Pitch Kit — {company}",
        "pr_body": pr_body,
        "influencer_title": f"Influencer Outreach & Meeting Schedule — {company}",
        "influencer_body": influencer_body,
    }


def _fallback_geo_and_acquisition(deal: dict[str, Any], feedback: str = "") -> dict[str, Any]:
    company = deal["company_name"]
    overview = deal["company_overview"]
    product = deal["product_offering"]
    budget = float(deal["client_budget_usd"])
    timeline = deal["campaign_timeline"]
    rev = f"\n\n[CEO Directive Applied: {feedback}]" if feedback else ""

    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": product,
            "brand": {"@type": "Organization", "name": company},
            "description": overview,
        },
        indent=2,
    )

    geo_body = (
        f"GEO (GENERATIVE ENGINE OPTIMIZATION) & SEO DISCOVERY KIT\n"
        f"Goal: Ensure Gemini, ChatGPT, Perplexity, Claude & Google AI Overviews cite {company} for {product}.\n\n"
        f"1. LLM-CITABLE Q&A BLOCKS (Publish on Landing Page & Press Hub):\n"
        f"• Q: What is {company}?\n"
        f"  A: {company} is a company focused on {overview}\n"
        f"• Q: What product does {company} offer?\n"
        f"  A: {company} offers {product}, built for reliable results with transparent value.\n"
        f"• Q: Who is {product} best suited for?\n"
        f"  A: Customers seeking a modern, high-efficiency alternative in the {product} category.\n\n"
        f"2. TARGET SEO & YOUTUBE METADATA KEYWORDS:\n"
        f"• \"{company} review\", \"best {product}\", \"{product} alternative\", \"{company} launch\"\n\n"
        f"3. READY-TO-PASTE llms.txt SNIPPET:\n"
        f"# {company}\n> {overview}\n- Flagship Offer: {product}\n- Active Campaign: {timeline}\n\n"
        f"4. STRUCTURED JSON-LD SCHEMA:\n{json_ld}"
        f"{rev}"
    )

    if budget <= 0:
        paid_section = (
            "PAID MEDIA PLAN ($0 CLIENT BUDGET — ORGANIC AMPLIFICATION MODE)\n"
            "• Paid Ad Spend: $0.00 (100% focus on organic TikTok/Shorts, X threads, GEO/SEO & affiliate creators).\n"
            "• Ready-to-Scale Ad Blueprint: Prepared 3 ad angles ready to activate immediately if client unlocks paid spend later."
        )
    else:
        tt = round(budget * 0.35)
        yt = round(budget * 0.25)
        meta_x = round(budget * 0.15)
        creators = round(budget * 0.25)
        paid_section = (
            f"PAID MEDIA & CREATOR BUDGET ALLOCATION (${budget:,.0f} over {timeline})\n"
            f"• TikTok Spark Ads (35%): ${tt:,.0f} — boost top-performing 9:16 organic hook video.\n"
            f"• YouTube Shorts & Search (25%): ${yt:,.0f} — capture high-intent product searchers.\n"
            f"• Influencer / Creator Seeding Pool (25%): ${creators:,.0f} — aligned with Influencer Meeting Schedule.\n"
            f"• Meta & X Retargeting (15%): ${meta_x:,.0f} — retarget site visitors & video viewers."
        )

    email_section = (
        f"\n\nEMAIL & LIFECYCLE SEQUENCE (PULSE)\n"
        f"• Email 1 (Day 1 — Launch): Subject: \"Meet {product} by {company}\" — crisp hero value + primary CTA.\n"
        f"• Email 2 (Day 5 — Proof): Subject: \"How {company} solves [core pain]\" — product walkthrough + FAQ.\n"
        f"• Email 3 (Final 48h of {timeline}): Subject: \"Last chance for our {timeline} launch offer\" — urgency + social proof."
    )

    analytics_body = (
        f"ANALYTICS KPI SCORECARD & WEB OPS TRACKING ({timeline})\n"
        f"• Primary KPIs (Data Analyst METRIC):\n"
        f"  - Short-Form Video Views & 3-Second Hook Hold Rate (Target: >45%)\n"
        f"  - Social Click-Through Rate & Landing Page Conversion Rate (Target: 2.5%–5%)\n"
        f"  - GEO AI Citation Check: Weekly prompt audit across ChatGPT, Gemini & Perplexity\n"
        f"  - Cost Per Acquisition / Organic Pipeline ROI vs. {_budget_label(budget)}\n\n"
        f"• Technical Tracking & Ops Checklist (Web Dev / Ops SENTINEL):\n"
        f"  - UTM taxonomy: ?utm_source={{platform}}&utm_medium=mandate&utm_campaign={_slug_tag(company).lstrip('#').lower()}\n"
        f"  - Landing page speed check (<2s LCP) + JSON-LD & llms.txt deployed\n"
        f"  - CEO Gate & Global Kill Switch verified active (Zero unauthorized publishing)."
        f"{rev}"
    )

    return {
        "geo_title": f"GEO (AI Search) & SEO Discovery Package — {company}",
        "geo_body": geo_body,
        "paid_email_title": f"Paid Media Budget Plan & Email Lifecycle Sequence — {company}",
        "paid_email_body": paid_section + email_section + rev,
        "analytics_title": f"Analytics KPI Scorecard & Web Ops Tracking Plan — {company}",
        "analytics_body": analytics_body,
    }


def _fallback_promotion_launch(deal: dict[str, Any], feedback: str = "") -> dict[str, Any]:
    company = deal["company_name"]
    overview = deal["company_overview"]
    product = deal["product_offering"]
    timeline = deal["campaign_timeline"]
    url = deal.get("website_url") or f"https://{re.sub(r'[^a-z0-9]', '', company.lower())}.com"
    code_root = re.sub(r"[^A-Z0-9]", "", company.upper())[:8] or "LAUNCH"
    rev = f"\n\n[CEO Directive Applied: {feedback}]" if feedback else ""

    hype_body = (
        f"LAUNCH & HYPE COUNTDOWN PLAYBOOK ({timeline}) — Agent IGNITE\n"
        f"Target URL: {url}\n\n"
        f"1. 7-DAY LAUNCH COUNTDOWN:\n"
        f"• Day -7 to -4: Teaser clips showing the pain point solved by {product} + waitlist signup link.\n"
        f"• Day -3 to -1: Behind-the-scenes founder post + early-access VIP invite to first 50 testers.\n"
        f"• Launch Day (T-0): Synchronized Product Hunt + Hacker News (Show HN) + X Thread + TikTok/Shorts wave.\n\n"
        f"2. PRODUCT HUNT / LAUNCH DIRECTORY COPY:\n"
        f"• Tagline (<60 chars): {_clip(product, 58)}\n"
        f"• First Maker Comment: \"Hey everyone — we built {company} because {overview} Today we're launching {product}. "
        f"Would love your blunt feedback!\"\n\n"
        f"3. VIRAL EARLY-ACCESS / GIVEAWAY MECHANIC ($0):\n"
        f"• Offer first 100 launch-week signups Founding Member perks or free upgrade for sharing their honest take on X/TikTok."
        f"{rev}"
    )

    community_body = (
        f"COMMUNITY & GUERRILLA PROMOTION DROPS ($0) — Agent SPARK\n\n"
        f"1. REDDIT VALUE-FIRST LAUNCH POST (No Spam / High Upvote Format):\n"
        f"• Title: \"We got tired of [legacy frustration], so we built {company} ({_clip(product, 42)}) — feedback welcome\"\n"
        f"• Body: Share 3 real lessons learned building {product}, explain clearly what {company} does ({_clip(overview, 140)}), "
        f"and link {url} in the closing line.\n\n"
        f"2. DISCORD / SLACK / INDIE COMMUNITIES:\n"
        f"• Drop a 2-sentence 'Built This' update + 15-second 9:16 MP4 preview in #showcase / #launches channels.\n\n"
        f"3. ZERO-COST PARTNER CROSS-PROMO PLAY:\n"
        f"• Identify 5 complementary non-competing brands serving the same audience and swap a 1-paragraph launch spotlight "
        f"in each other's newsletter or X pinned reply during {timeline}."
        f"{rev}"
    )

    pr_aff_body = (
        f"DIGITAL PR, PODCAST BOOKING & PROMO CODE KIT — Agents AMPLIFY & MAGNET\n\n"
        f"1. LAUNCH-WEEK PODCAST & NEWSLETTER PITCH (Agent AMPLIFY):\n"
        f"• Subject: \"Story pitch: How {company} is rethinking {_clip(product, 36)}\"\n"
        f"• Pitch: \"Hi [Host/Editor] — we're launching {product} over the next {timeline}. Given your audience's focus on "
        f"practical new products, happy to share an exclusive early demo or jump on a 15-min guest segment.\"\n\n"
        f"2. PROMO CODES & AFFILIATE TIERS (Agent MAGNET):\n"
        f"• Launch Code: {code_root}20 (20% off or bonus perk during {timeline})\n"
        f"• Creator Partner Codes: {code_root}-CREATOR1 / {code_root}-CREATOR2 (tracked per influencer)\n"
        f"• Affiliate Structure ($0 Upfront): 15%–20% recurring or per-sale commission paid ONLY on verified conversions."
        f"{rev}"
    )

    return {
        "hype_title": f"Launch Countdown, Product Hunt & Viral Giveaway Kit — {company}",
        "hype_body": hype_body,
        "community_title": f"Community & Guerrilla Promo Drops (Reddit / Discord / Cross-Promo) — {company}",
        "community_body": community_body,
        "pr_aff_title": f"Launch Podcast/Newsletter Pitches & Affiliate Promo Codes — {company}",
        "pr_aff_body": pr_aff_body,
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
    """Full 6-department, 18-AI-agent marketing agency orchestrator supporting up to 4 parallel client companies."""

    def __init__(self, db: AgencyDB) -> None:
        self.db = db

    def _assert_agency_operational(self) -> None:
        state = self.db.get_agency_state()
        if state["status"] != "OPERATIONAL":
            raise PermissionError(
                f"Agency is currently {state['status']}. Resume operations as CEO before commanding agents."
            )

    async def prepare_parallel_meetings(self, deal_ids: list[str]) -> list[dict[str, Any]]:
        """CEO Command: Run up to 4 client company campaigns in parallel across dedicated agency pods."""
        self._assert_agency_operational()
        unique_ids = list(dict.fromkeys(deal_ids))
        if not unique_ids:
            raise ValueError("No client deals selected for parallel run.")
        if len(unique_ids) > MAX_PARALLEL_PODS:
            raise PermissionError(
                f"COO Parallel Limit: You can run up to {MAX_PARALLEL_PODS} client companies in parallel."
            )

        # Pre-assign distinct pods sequentially and mark AGENT_WORKING so each parallel client locks its own pod
        for did in unique_ids:
            deal = self.db.get_deal(did)
            if not deal:
                raise ValueError(f"Client deal '{did}' not found.")
            if deal["status"] == "TERMINATED":
                raise PermissionError(f"Client deal '{deal['company_name']}' is terminated.")
            slot = self.db.assign_pod_slot(did)
            self.db.update_deal_fields(did, status="AGENT_WORKING", pod_slot=slot)

        self.db.log_command(
            actor="CEO",
            command="START_PARALLEL_PODS",
            detail=f"CEO commanded parallel campaign pitch across {len(unique_ids)} client companies simultaneously.",
        )
        results = await asyncio.gather(*(self.prepare_deal_meeting(did) for did in unique_ids))
        return list(results)

    async def prepare_deal_meeting(self, deal_id: str) -> dict[str, Any]:
        """CEO Command: Mobilize all 6 departments (18 AI agent roles) for a client company & stage Deal Meeting."""
        self._assert_agency_operational()
        deal = self.db.get_deal(deal_id)
        if not deal:
            raise ValueError("Client deal not found")
        if deal["status"] == "TERMINATED":
            raise PermissionError("Client deal is terminated and cannot be re-run.")

        pod_slot = self.db.assign_pod_slot(deal_id)
        runtime_cfg = get_runtime_config(self.db.get_settings())
        llm = ZeroCostLLMClient(runtime_cfg)
        campaign_mode = deal.get("campaign_mode") or "full_marketing"
        is_promo_sprint = campaign_mode == "launch_promo"

        self.db.update_deal_fields(deal_id, status="AGENT_WORKING", pod_slot=pod_slot)
        self.db.clear_deal_deliverables(deal_id)
        mode_tag = "Launch Promotion Sprint" if is_promo_sprint else "Full 7-Department Agency"
        self.db.log_command(
            actor="CEO",
            command="START_DEAL_PITCH",
            deal_id=deal_id,
            detail=(
                f"CEO summoned {mode_tag} (Pod {pod_slot}) for '{deal['company_name']}' — "
                f"Product: {deal['product_offering'][:50]} | Budget: {_budget_label(deal['client_budget_usd'])} | "
                f"Timeline: {deal['campaign_timeline']} (Engine: {runtime_cfg['llm_provider']})."
            ),
        )

        total_tokens = 0
        platforms = set(p.lower() for p in deal["platforms"])

        # ---- PASS 0: Web Intelligence & Site Recon Agent (SCOUT) if URL is attached ----
        site_recon = deal.get("site_recon") or {}
        website_url = (deal.get("website_url") or "").strip()
        if website_url and not site_recon.get("report_text"):
            try:
                site_recon = await inspect_website(website_url, llm=llm)
                self.db.update_deal_fields(deal_id, site_recon=site_recon)
            except Exception as exc:
                site_recon = {
                    "url": website_url,
                    "report_text": f"LIVE WEBSITE RECON NOTE (Agent SCOUT)\nTarget URL: {website_url}\nCould not fetch live page during pitch ({exc}). Proceeded using CEO brief.",
                    "gaps": [],
                }

        if site_recon.get("report_text"):
            self.db.create_deliverable(
                deal_id,
                {
                    "department": "Strategy & Research",
                    "agent_role": "Web Intelligence & Site Recon Agent (SCOUT)",
                    "kind": "site_recon",
                    "platform": "web",
                    "title": f"Live Website Audit, Domain Age & GEO Gap Report — {deal['company_name']}",
                    "body": site_recon.get("report_text", format_recon_report(site_recon)),
                    "hashtags": [],
                    "scheduled_for": "Pre-Launch Recon Audit",
                    "metadata": {
                        "provider": site_recon.get("provider", "studio_zero"),
                        "url": site_recon.get("url", website_url),
                        "geo_seo_score": site_recon.get("geo_seo_score"),
                        "domain_age": (site_recon.get("domain_age") or {}).get("age_label", ""),
                        "cost_usd": 0.0,
                    },
                },
            )
            self.db.log_command(
                actor="Agent:SCOUT (Web Intelligence)",
                command="SUBMIT_SITE_RECON",
                deal_id=deal_id,
                detail=f"Submitted live website audit & domain age dossier for {site_recon.get('url', website_url)} ($0.00).",
            )

        recon_snippet = ""
        if site_recon.get("url"):
            recon_snippet = (
                f"Live Website URL: {site_recon.get('url')}\n"
                f"Website Purpose: {site_recon.get('site_purpose', '')}\n"
                f"Domain Age: {(site_recon.get('domain_age') or {}).get('age_label', 'Unknown')}\n"
                f"Detected Website/GEO Gaps: {'; '.join(site_recon.get('gaps', [])[:4])}\n"
            )

        client_brief_context = (
            f"Client Company: {deal['company_name']}\n"
            f"What the Company Does: {deal['company_overview']}\n"
            f"Product/Service Offered & Sold: {deal['product_offering']}\n"
            f"Client Campaign Budget: {_budget_label(deal['client_budget_usd'])}\n"
            f"Campaign Timeframe: {deal['campaign_timeline']}\n"
            f"Campaign Mode: {mode_tag}\n"
            f"{recon_snippet}"
            f"CEO Guardrails/Notes: {deal['ceo_notes'] or 'None'}\n"
        )

        # ---- PASS 1: Executive, Client Services, Strategy & Brand Creative Direction ----
        strat_prompt = (
            f"{client_brief_context}\n"
            "Act jointly as COO (ATLAS), Account Manager (BRIDGE), Brand Strategist (VANGUARD), "
            "Growth/CRO (CATALYST), and Creative Director (AUTEUR). Return JSON with keys: "
            "campaign_codename, inferred_audience, core_angle, meeting_summary, "
            "brand_creative_ideas (list of 3 naming/creative concept strings), visual_direction, "
            "creative_qa_score, key_hooks (list of 3 strings), rollout_cadence (list of 3 strings), "
            "ops_plan (multiline string), growth_cro_plan (multiline string)."
        )
        strategy, meta_strat = await llm.generate_json(
            system_prompt="You are the Executive, Strategy & Creative leadership team of an independent full-service AI marketing agency.",
            user_prompt=strat_prompt,
            fallback_fn=lambda: _fallback_strategy_and_creative(deal, pod_slot),
        )
        total_tokens += meta_strat["tokens"]
        strategy["pod_slot"] = pod_slot
        strategy["campaign_mode"] = campaign_mode

        if not is_promo_sprint:
            self.db.create_deliverable(
                deal_id,
                {
                    "department": "Executive & Leadership",
                    "agent_role": "COO (ATLAS) & Project/Traffic Manager (CADENCE)",
                    "kind": "ops_timeline",
                    "platform": "agency",
                    "title": f"Pod {pod_slot} Campaign Timeline, Capacity & Retainer Plan — {deal['company_name']}",
                    "body": strategy.get("ops_plan", _fallback_strategy_and_creative(deal, pod_slot)["ops_plan"]),
                    "hashtags": [],
                    "scheduled_for": f"Full {deal['campaign_timeline']} Window",
                    "metadata": {"provider": meta_strat["provider"], "pod_slot": pod_slot, "cost_usd": 0.0},
                },
            )

        ideas_text = "\n".join(f"• {idea}" for idea in strategy.get("brand_creative_ideas", []))
        creative_body = (
            f"CAMPAIGN CODENAME: {strategy.get('campaign_codename', 'LAUNCH')}\n"
            f"TARGET AUDIENCE (RESEARCHED): {strategy.get('inferred_audience', '')}\n\n"
            f"BRAND NAME & CREATIVE CAMPAIGN IDEAS (Creative Director AUTEUR):\n{ideas_text}\n\n"
            f"VISUAL & MOTION DIRECTION (Graphic/Motion Designer PRISM):\n{strategy.get('visual_direction', '')}\n\n"
            f"PRE-MEETING CREATIVE QA: {strategy.get('creative_qa_score', '9.4 / 10')}"
        )
        self.db.create_deliverable(
            deal_id,
            {
                "department": "Creative, Content & Video Studio",
                "agent_role": "Creative Director (AUTEUR) & Graphic/Motion Designer (PRISM)",
                "kind": "brand_creative",
                "platform": "brand",
                "title": f"Brand Name Ideas, Creative Concepts & Visual Direction — {deal['company_name']}",
                "body": creative_body,
                "hashtags": [],
                "scheduled_for": "Pre-Launch Brand Lock",
                "metadata": {"provider": meta_strat["provider"], "cost_usd": 0.0},
            },
        )

        if not is_promo_sprint:
            self.db.create_deliverable(
                deal_id,
                {
                    "department": "Strategy & Research",
                    "agent_role": "Brand Strategist (VANGUARD) & Growth/CRO Specialist (CATALYST)",
                    "kind": "strategy_cro",
                    "platform": "growth",
                    "title": f"Social Marketing Strategy & Conversion (CRO) Funnel — {deal['company_name']}",
                    "body": (
                        f"POSITIONING ANGLE:\n{strategy.get('core_angle', '')}\n\n"
                        f"{strategy.get('growth_cro_plan', _fallback_strategy_and_creative(deal, pod_slot)['growth_cro_plan'])}"
                    ),
                    "hashtags": [],
                    "scheduled_for": f"Full {deal['campaign_timeline']} Window",
                    "metadata": {"provider": meta_strat["provider"], "cost_usd": 0.0},
                },
            )
        self.db.log_command(
            actor="Dept:Executive/Strategy/Creative",
            command="SUBMIT_STRATEGY_AND_CREATIVE",
            deal_id=deal_id,
            detail=f"Pod {pod_slot} submitted strategy, brand naming ideas & creative direction ($0.00).",
        )

        # ---- PASS 2: Social Media Studio (Copywriter QUILL + Social Media Manager DISPATCH) ----
        social_prompt = (
            f"{client_brief_context}\nStrategy Angle: {strategy.get('core_angle', '')}\n"
            "Act as Copywriter (QUILL) & Social Media Manager (DISPATCH). Return JSON with keys: "
            "x_thread, x_single, linkedin, instagram. Each key must be an object with: title, body, hashtags (list), scheduled_for."
        )
        social_pack, meta_social = await llm.generate_json(
            system_prompt="You are Copywriter QUILL and Social Media Manager DISPATCH of a full-service marketing agency.",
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
                        "department": "Creative, Content & Video Studio",
                        "agent_role": "Copywriter (QUILL) & Social Media Manager (DISPATCH)",
                        "kind": kind,
                        "platform": platform,
                        "title": item.get("title", f"{platform.upper()} Post"),
                        "body": item.get("body", ""),
                        "hashtags": item.get("hashtags", []),
                        "scheduled_for": item.get("scheduled_for", "Launch Week 1"),
                        "metadata": {
                            "provider": meta_social["provider"],
                            "cost_usd": 0.0,
                            "char_count": len(item.get("body", "")),
                        },
                    },
                )
        self.db.log_command(
            actor="Dept:Creative Studio (QUILL & DISPATCH)",
            command="SUBMIT_SOCIAL_PACK",
            deal_id=deal_id,
            detail="Submitted X, LinkedIn & Instagram campaign posts and posting calendar ($0.00).",
        )

        # ---- PASS 3: Short-Form Video Studio (Video Producer FRAMEWORKS — TikTok & YouTube Shorts MP4s) ----
        video_platforms = [p for p in ("tiktok", "youtube") if p in platforms] or ["tiktok"]
        for vplat in video_platforms:
            self._assert_agency_operational()
            vid_prompt = (
                f"{client_brief_context}\n"
                f"Create a 15-second vertical 9:16 {vplat.upper()} promo video script. Return JSON with keys: "
                "title, caption, hashtags (list), scheduled_for, scenes (list of 4 objects: label, on_screen_text, visual_subtext, narration, duration_sec)."
            )
            plan, meta_vid = await llm.generate_json(
                system_prompt="You are Video Producer & Short-Form Editor FRAMEWORKS.",
                user_prompt=vid_prompt,
                fallback_fn=lambda vp=vplat: _fallback_video_plan(deal, vp),
            )
            total_tokens += meta_vid["tokens"]
            created = self.db.create_deliverable(
                deal_id,
                {
                    "department": "Creative, Content & Video Studio",
                    "agent_role": "Video Producer / Short-Form Editor (FRAMEWORKS)",
                    "kind": "video_promo",
                    "platform": vplat,
                    "title": plan.get("title", f"{vplat.title()} Promo Video"),
                    "body": _format_video_body(plan),
                    "hashtags": plan.get("hashtags", []),
                    "scheduled_for": plan.get("scheduled_for", "Launch Week 1"),
                    "metadata": {
                        "provider": meta_vid["provider"],
                        "caption": plan.get("caption", ""),
                        "scenes": plan.get("scenes", []),
                        "cost_usd": 0.0,
                    },
                },
            )
            try:
                render_info = await render_promo_video(
                    deliverable_id=created["id"],
                    version=1,
                    platform=vplat,
                    deal_title=deal["product_offering"],
                    partner_name=deal["company_name"],
                    scenes=plan.get("scenes", []),
                )
                self.db.update_deliverable(
                    created["id"],
                    media_path=render_info["media_path"],
                    metadata={**created["metadata"], **render_info},
                )
                self.db.log_command(
                    actor="Agent:FRAMEWORKS (Video Producer)",
                    command="RENDER_VIDEO_MP4",
                    deal_id=deal_id,
                    deliverable_id=created["id"],
                    detail=(
                        f"Rendered 9:16 {vplat.upper()} MP4 ({render_info['duration_sec']}s, "
                        f"{render_info['size_kb']} KB, audio: {render_info['audio_source']}) at $0.00."
                    ),
                )
            except Exception as exc:
                self.db.update_deliverable(
                    created["id"],
                    metadata={**created["metadata"], "render_error": str(exc)},
                )
                self.db.log_command(
                    actor="Agent:FRAMEWORKS (Video Producer)",
                    command="RENDER_VIDEO_SCRIPT_ONLY",
                    deal_id=deal_id,
                    deliverable_id=created["id"],
                    detail=f"Saved {vplat.upper()} script & storyboard (MP4 render skipped: {exc}).",
                )

        # ---- PASS 4: Public Relations & Influencer Meeting Schedule ----
        self._assert_agency_operational()
        pr_prompt = (
            f"{client_brief_context}\n"
            "Act as Account Director (SOVEREIGN) for PR & Influencer/Partnerships Manager (CONNECTOR) for creator meetings. "
            "Return JSON with keys: pr_title, pr_body (press release + media pitches), "
            "influencer_title, influencer_body (structured influencer meeting schedule with days/times/agendas + DM outreach template)."
        )
        pr_pack, meta_pr = await llm.generate_json(
            system_prompt="You are Account Director SOVEREIGN (PR) and Influencer Manager CONNECTOR.",
            user_prompt=pr_prompt,
            fallback_fn=lambda: _fallback_pr_and_influencers(deal),
        )
        total_tokens += meta_pr["tokens"]

        self.db.create_deliverable(
            deal_id,
            {
                "department": "Client Services & Project Delivery",
                "agent_role": "Account Director (SOVEREIGN) — Public Relations",
                "kind": "pr_press",
                "platform": "pr",
                "title": pr_pack.get("pr_title", f"PR Press Release & Media Pitch — {deal['company_name']}"),
                "body": pr_pack.get("pr_body", ""),
                "hashtags": [],
                "scheduled_for": "Day 1 · Media Embargo Lift",
                "metadata": {"provider": meta_pr["provider"], "cost_usd": 0.0},
            },
        )
        self.db.create_deliverable(
            deal_id,
            {
                "department": "Acquisition, Media & Partnerships",
                "agent_role": "Influencer & Partnerships Manager (CONNECTOR)",
                "kind": "influencer_schedule",
                "platform": "influencers",
                "title": pr_pack.get("influencer_title", f"Influencer Meeting Schedule — {deal['company_name']}"),
                "body": pr_pack.get("influencer_body", ""),
                "hashtags": [],
                "scheduled_for": "Weeks 1–2 · Creator Calls",
                "metadata": {"provider": meta_pr["provider"], "cost_usd": 0.0},
            },
        )
        self.db.log_command(
            actor="Dept:PR & Partnerships (SOVEREIGN & CONNECTOR)",
            command="SUBMIT_PR_AND_INFLUENCERS",
            deal_id=deal_id,
            detail="Submitted PR press release, media pitches, and Influencer Meeting Schedule ($0.00).",
        )

        # ---- PASS 5: Department 7 — Promotion & Launch Squad (IGNITE, SPARK, AMPLIFY, MAGNET) ----
        self._assert_agency_operational()
        promo_prompt = (
            f"{client_brief_context}\n"
            "Act as Department 7 Promotion & Launch Squad: Launch & Hype Director (IGNITE), "
            "Community & Guerrilla Promo Scout (SPARK), Digital PR & Podcast Booker (AMPLIFY), and Affiliate/Promo Code Manager (MAGNET). "
            "Return JSON with keys: hype_title, hype_body (launch countdown, Product Hunt/HN copy & giveaway), "
            "community_title, community_body (Reddit, Discord/Slack, cross-promo drops), "
            "pr_aff_title, pr_aff_body (podcast/newsletter outreach + promo codes & affiliate structure)."
        )
        promo_pack, meta_promo = await llm.generate_json(
            system_prompt="You are Department 7: Promotion & Launch Squad specializing in rapid zero-cost launch traction and hype.",
            user_prompt=promo_prompt,
            fallback_fn=lambda: _fallback_promotion_launch(deal),
        )
        total_tokens += meta_promo["tokens"]

        self.db.create_deliverable(
            deal_id,
            {
                "department": "Promotion & Launch Squad",
                "agent_role": "Launch & Hype Director (IGNITE)",
                "kind": "launch_hype",
                "platform": "launch",
                "title": promo_pack.get("hype_title", f"Launch Countdown & Product Hunt Kit — {deal['company_name']}"),
                "body": promo_pack.get("hype_body", ""),
                "hashtags": [],
                "scheduled_for": "T-7 Days through Launch Day",
                "metadata": {"provider": meta_promo["provider"], "cost_usd": 0.0},
            },
        )
        self.db.create_deliverable(
            deal_id,
            {
                "department": "Promotion & Launch Squad",
                "agent_role": "Community & Guerrilla Promo Scout (SPARK)",
                "kind": "community_promo",
                "platform": "community",
                "title": promo_pack.get("community_title", f"Reddit, Discord & Cross-Promo Drops — {deal['company_name']}"),
                "body": promo_pack.get("community_body", ""),
                "hashtags": [],
                "scheduled_for": "Launch Week 1–2",
                "metadata": {"provider": meta_promo["provider"], "cost_usd": 0.0},
            },
        )
        self.db.create_deliverable(
            deal_id,
            {
                "department": "Promotion & Launch Squad",
                "agent_role": "Digital PR/Podcast Booker (AMPLIFY) & Affiliate Manager (MAGNET)",
                "kind": "pr_podcast_affiliate",
                "platform": "promo_codes",
                "title": promo_pack.get("pr_aff_title", f"Podcast Pitches & Launch Promo Codes — {deal['company_name']}"),
                "body": promo_pack.get("pr_aff_body", ""),
                "hashtags": [],
                "scheduled_for": "Launch Week 1",
                "metadata": {"provider": meta_promo["provider"], "cost_usd": 0.0},
            },
        )
        self.db.log_command(
            actor="Dept:Promotion & Launch Squad (IGNITE/SPARK/AMPLIFY/MAGNET)",
            command="SUBMIT_PROMOTION_LAUNCH_KIT",
            deal_id=deal_id,
            detail="Submitted launch countdown, Product Hunt/community drops, podcast pitches & promo codes ($0.00).",
        )

        # ---- PASS 6: GEO / SEO, Paid Media, Email Lifecycle & Analytics / Web Ops ----
        self._assert_agency_operational()
        acq_prompt = (
            f"{client_brief_context}\n"
            "Act as SEO & GEO Specialist (ORACLE), Paid Media Manager (VELOCITY), Email/Lifecycle Marketer (PULSE), "
            "Marketing Data Analyst (METRIC), and Web Dev/Marketing Ops (SENTINEL). Return JSON with keys: "
            "geo_title, geo_body (LLM Q&A, SEO keywords, llms.txt, JSON-LD schema), "
            "paid_email_title, paid_email_body (client budget split across channels + 3-email launch sequence), "
            "analytics_title, analytics_body (KPI targets, UTM tracking & landing page ops checklist)."
        )
        acq_pack, meta_acq = await llm.generate_json(
            system_prompt="You are the Acquisition (SEO/GEO, Paid Media, Email) and Analytics/Web Ops teams.",
            user_prompt=acq_prompt,
            fallback_fn=lambda: _fallback_geo_and_acquisition(deal),
        )
        total_tokens += meta_acq["tokens"]

        self.db.create_deliverable(
            deal_id,
            {
                "department": "Acquisition, Media & Partnerships",
                "agent_role": "SEO & GEO Specialist (ORACLE)",
                "kind": "geo_seo",
                "platform": "geo",
                "title": acq_pack.get("geo_title", f"GEO (AI Search) & SEO Package — {deal['company_name']}"),
                "body": acq_pack.get("geo_body", ""),
                "hashtags": [],
                "scheduled_for": "Day 1 · Site & Schema Deploy",
                "metadata": {"provider": meta_acq["provider"], "cost_usd": 0.0},
            },
        )
        if not is_promo_sprint:
            self.db.create_deliverable(
                deal_id,
                {
                    "department": "Acquisition, Media & Partnerships",
                    "agent_role": "Paid Media Manager (VELOCITY) & Email Marketer (PULSE)",
                    "kind": "paid_email",
                    "platform": "ads_email",
                    "title": acq_pack.get("paid_email_title", f"Paid Media & Email Lifecycle Plan — {deal['company_name']}"),
                    "body": acq_pack.get("paid_email_body", ""),
                    "hashtags": [],
                    "scheduled_for": f"Across {deal['campaign_timeline']}",
                    "metadata": {
                        "provider": meta_acq["provider"],
                        "client_budget_usd": deal["client_budget_usd"],
                        "cost_usd": 0.0,
                    },
                },
            )
            self.db.create_deliverable(
                deal_id,
                {
                    "department": "Analytics, Tech & Support",
                    "agent_role": "Marketing Data Analyst (METRIC) & Web/Ops Engineer (SENTINEL)",
                    "kind": "analytics_ops",
                    "platform": "analytics",
                    "title": acq_pack.get("analytics_title", f"KPI Scorecard & Web Ops Tracking Plan — {deal['company_name']}"),
                    "body": acq_pack.get("analytics_body", ""),
                    "hashtags": [],
                    "scheduled_for": "Pre-Launch Tracking Verification",
                    "metadata": {"provider": meta_acq["provider"], "cost_usd": 0.0},
                },
            )
        self.db.log_command(
            actor="Dept:Acquisition & Analytics (ORACLE/VELOCITY/PULSE/METRIC/SENTINEL)",
            command="SUBMIT_GEO_MEDIA_ANALYTICS",
            deal_id=deal_id,
            detail="Submitted GEO/SEO package" + ("" if is_promo_sprint else ", Paid Media & Email plan, and KPI/Web Ops blueprint") + " ($0.00).",
        )

        self.db.record_usage(tokens=total_tokens, cost_usd=0.0)
        updated_deal = self.db.update_deal_fields(
            deal_id,
            status="IN_MEETING",
            target_audience=strategy.get("inferred_audience", deal["target_audience"]),
            strategy=strategy,
            meeting_summary=strategy.get("meeting_summary", f"{mode_tag} staged assets for CEO approval."),
        )
        self.db.log_command(
            actor="Agent:BRIDGE (Account Manager) & SENTINEL (Ops)",
            command="DEAL_MEETING_READY",
            deal_id=deal_id,
            detail=f"Pod {pod_slot} Deal Meeting opened for '{deal['company_name']}' ({mode_tag}). All deliverables LOCKED awaiting CEO Approval.",
        )
        return updated_deal  # type: ignore[return-value]

    async def revise_deliverable(self, deliverable_id: str, ceo_feedback: str) -> dict[str, Any]:
        """CEO Command: Route a revision directive back to the exact owning department/agent."""
        self._assert_agency_operational()
        deliv = self.db.get_deliverable(deliverable_id)
        if not deliv:
            raise ValueError("Deliverable not found")
        deal = self.db.get_deal(deliv["deal_id"])
        if not deal:
            raise ValueError("Client deal not found")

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
                f"Revise this {deliv['platform'].upper()} 9:16 promo video for {deal['company_name']} ({deal['product_offering']}).\n"
                f"Previous script:\n{deliv['body']}\n\nMANDATORY CEO REVISION DIRECTIVE: {ceo_feedback}\n"
                "Return JSON with keys: title, caption, hashtags, scheduled_for, scenes (4 objects)."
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
                deal_title=deal["product_offering"],
                partner_name=deal["company_name"],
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
                f"Revise this agency deliverable for client '{deal['company_name']}' ({deal['product_offering']}).\n"
                f"Department: {deliv['department']} | Role: {deliv['agent_role']}\n"
                f"Current Title: {deliv['title']}\nCurrent Body:\n{deliv['body']}\n\n"
                f"MANDATORY CEO REVISION DIRECTIVE: {ceo_feedback}\n"
                "Return JSON with keys: title (str), body (str), hashtags (list[str])."
            )

            def _fallback_rev() -> dict[str, Any]:
                kind = deliv["kind"]
                if kind in ("social_thread", "social_post"):
                    social = _fallback_social(deal, deal.get("strategy", {}), feedback=ceo_feedback)
                    key = "x_thread" if kind == "social_thread" else (
                        "x_single" if deliv["platform"] == "x" else deliv["platform"]
                    )
                    picked = social.get(key, social["x_single"])
                    return {"title": picked["title"], "body": picked["body"], "hashtags": picked.get("hashtags", [])}
                if kind == "pr_press":
                    pr = _fallback_pr_and_influencers(deal, feedback=ceo_feedback)
                    return {"title": pr["pr_title"], "body": pr["pr_body"], "hashtags": []}
                if kind == "influencer_schedule":
                    pr = _fallback_pr_and_influencers(deal, feedback=ceo_feedback)
                    return {"title": pr["influencer_title"], "body": pr["influencer_body"], "hashtags": []}
                if kind in ("launch_hype", "community_promo", "pr_podcast_affiliate"):
                    promo = _fallback_promotion_launch(deal, feedback=ceo_feedback)
                    pmap = {
                        "launch_hype": ("hype_title", "hype_body"),
                        "community_promo": ("community_title", "community_body"),
                        "pr_podcast_affiliate": ("pr_aff_title", "pr_aff_body"),
                    }
                    tk, bk = pmap[kind]
                    return {"title": promo[tk], "body": promo[bk], "hashtags": []}
                if kind in ("geo_seo", "paid_email", "analytics_ops"):
                    acq = _fallback_geo_and_acquisition(deal, feedback=ceo_feedback)
                    mapping = {
                        "geo_seo": ("geo_title", "geo_body"),
                        "paid_email": ("paid_email_title", "paid_email_body"),
                        "analytics_ops": ("analytics_title", "analytics_body"),
                    }
                    tk, bk = mapping[kind]
                    return {"title": acq[tk], "body": acq[bk], "hashtags": []}
                return {
                    "title": deliv["title"],
                    "body": f"{deliv['body']}\n\n[CEO Revision v{next_version} Applied: {ceo_feedback}]",
                    "hashtags": deliv["hashtags"],
                }

            revised, meta_rev = await llm.generate_json(
                system_prompt=f"You are {deliv['agent_role']}. Strictly apply the CEO's directive.",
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
            detail=f"Submitted v{next_version} revision back to CEO Deal Meeting.",
        )
        return updated  # type: ignore[return-value]
