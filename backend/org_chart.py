from __future__ import annotations

from typing import Any

MAX_PARALLEL_PODS = 4

AGENCY_DEPARTMENTS: list[dict[str, Any]] = [
    {
        "id": "executive",
        "name": "1. Executive & Leadership",
        "human_equivalent": "2–3 people",
        "roles": [
            {
                "id": "ceo",
                "title": "CEO / Founder",
                "codename": "HUMAN CEO",
                "type": "human",
                "department": "Executive & Leadership",
                "description": "Sets agency direction, closes major business deals, provides client intake, holds final approval, and owns profitability & kill switch.",
                "cost": "Human Authority",
            },
            {
                "id": "coo",
                "title": "Director of Operations (COO)",
                "codename": "ATLAS",
                "type": "ai",
                "department": "Executive & Leadership",
                "description": "Keeps delivery efficient, manages 4-pod parallel client capacity, campaign budget guardrails, and internal SOPs.",
                "cost": "$0.00",
            },
            {
                "id": "bizdev",
                "title": "Business Development / Sales Lead",
                "codename": "CLOSER",
                "type": "ai",
                "department": "Executive & Leadership",
                "description": "Identifies expansion opportunities, drafts agency retainer pitches, renewal hooks, and upsell angles.",
                "cost": "$0.00",
            },
        ],
    },
    {
        "id": "client_services",
        "name": "2. Client Services & Project Delivery",
        "human_equivalent": "5–7 people",
        "roles": [
            {
                "id": "account_director",
                "title": "Account Director",
                "codename": "SOVEREIGN",
                "type": "ai",
                "department": "Client Services & Project Delivery",
                "description": "Owns executive client positioning, public relations narratives, upsells, and high-level campaign reviews.",
                "cost": "$0.00",
            },
            {
                "id": "account_manager",
                "title": "Account Manager",
                "codename": "BRIDGE",
                "type": "ai",
                "department": "Client Services & Project Delivery",
                "description": "Main pod lead per client company; translates the CEO's 5-field brief into full department briefs and runs the CEO Deal Meeting.",
                "cost": "$0.00",
            },
            {
                "id": "project_manager",
                "title": "Project / Traffic Manager",
                "codename": "CADENCE",
                "type": "ai",
                "department": "Client Services & Project Delivery",
                "description": "Builds campaign timelines, assigns cross-department workstreams, and makes sure every asset hits CEO approval gates on schedule.",
                "cost": "$0.00",
            },
        ],
    },
    {
        "id": "strategy",
        "name": "3. Strategy & Research",
        "human_equivalent": "2–3 people",
        "roles": [
            {
                "id": "brand_strategist",
                "title": "Marketing / Brand Strategist",
                "codename": "VANGUARD",
                "type": "ai",
                "department": "Strategy & Research",
                "description": "Researches the market, defines positioning, target audience, social marketing strategy, campaign angles, and channel mix.",
                "cost": "$0.00",
            },
            {
                "id": "growth_cro",
                "title": "Growth / Conversion (CRO) Specialist",
                "codename": "CATALYST",
                "type": "ai",
                "department": "Strategy & Research",
                "description": "Designs conversion funnels, landing-page experiments, and organic/viral growth loops to maximize ROI.",
                "cost": "$0.00",
            },
        ],
    },
    {
        "id": "creative",
        "name": "4. Creative, Content & Video Studio",
        "human_equivalent": "8–12 people",
        "roles": [
            {
                "id": "creative_director",
                "title": "Creative Director",
                "codename": "AUTEUR",
                "type": "ai",
                "department": "Creative, Content & Video Studio",
                "description": "Generates brand naming & campaign creative ideas, guards visual/voice consistency, and QA-reviews all work before CEO presentation.",
                "cost": "$0.00",
            },
            {
                "id": "copywriter",
                "title": "Copywriter / Content Strategist",
                "codename": "QUILL",
                "type": "ai",
                "department": "Creative, Content & Video Studio",
                "description": "Writes X/Twitter threads, LinkedIn memos, PR press releases, ad copy, landing pages, and video scripts.",
                "cost": "$0.00",
            },
            {
                "id": "social_manager",
                "title": "Social Media Manager",
                "codename": "DISPATCH",
                "type": "ai",
                "department": "Creative, Content & Video Studio",
                "description": "Runs multi-platform publishing calendars, platform trends, hashtags, and audience/community engagement plans.",
                "cost": "$0.00",
            },
            {
                "id": "video_producer",
                "title": "Video Producer / Short-Form Editor",
                "codename": "FRAMEWORKS",
                "type": "ai",
                "department": "Creative, Content & Video Studio",
                "description": "Produces 9:16 TikTok & YouTube Shorts promo videos with hooks, voiceover, kinetic captions, and real FFmpeg MP4 rendering.",
                "cost": "$0.00",
            },
            {
                "id": "graphic_designer",
                "title": "Graphic / Motion Designer",
                "codename": "PRISM",
                "type": "ai",
                "department": "Creative, Content & Video Studio",
                "description": "Creates visual direction boards, static carousel concepts, brand deck aesthetics, and thumbnail/motion specs.",
                "cost": "$0.00",
            },
        ],
    },
    {
        "id": "acquisition",
        "name": "5. Acquisition, Media & Partnerships",
        "human_equivalent": "5–8 people",
        "roles": [
            {
                "id": "paid_media",
                "title": "Paid Media Manager",
                "codename": "VELOCITY",
                "type": "ai",
                "department": "Acquisition, Media & Partnerships",
                "description": "Plans, allocates, and optimizes paid ad campaigns across TikTok, YouTube/Google, Meta, and X tailored to client budget.",
                "cost": "$0.00",
            },
            {
                "id": "seo_geo",
                "title": "SEO & GEO Specialist",
                "codename": "ORACLE",
                "type": "ai",
                "department": "Acquisition, Media & Partnerships",
                "description": "Optimizes web, YouTube metadata, and Generative Engine Optimization (GEO — JSON-LD schema, LLM Q&A, llms.txt) for AI search citations.",
                "cost": "$0.00",
            },
            {
                "id": "email_lifecycle",
                "title": "Email / Lifecycle Marketer",
                "codename": "PULSE",
                "type": "ai",
                "department": "Acquisition, Media & Partnerships",
                "description": "Builds launch, nurture, and retention email/SMS sequences that convert campaign traffic into repeat buyers.",
                "cost": "$0.00",
            },
            {
                "id": "influencer_mgr",
                "title": "Influencer & Partnerships Manager",
                "codename": "CONNECTOR",
                "type": "ai",
                "department": "Acquisition, Media & Partnerships",
                "description": "Sources creators, prepares the Influencer Meeting Schedule, pitches co-marketing drops, and manages creator seeding.",
                "cost": "$0.00",
            },
        ],
    },
    {
        "id": "analytics_tech",
        "name": "6. Analytics, Tech & Support",
        "human_equivalent": "3–5 people",
        "roles": [
            {
                "id": "data_analyst",
                "title": "Marketing Data Analyst",
                "codename": "METRIC",
                "type": "ai",
                "department": "Analytics, Tech & Support",
                "description": "Defines KPIs, attribution models, ROI projections, and prepares executive campaign performance reports.",
                "cost": "$0.00",
            },
            {
                "id": "web_ops",
                "title": "Web Developer / Marketing Ops Engineer",
                "codename": "SENTINEL",
                "type": "ai",
                "department": "Analytics, Tech & Support",
                "description": "Specs landing pages, tracking pixels/UTMs, API/publishing automations, and hard-enforces CEO approvals and the Kill Switch.",
                "cost": "$0.00",
            },
        ],
    },
]


def flat_agent_roster() -> list[dict[str, Any]]:
    roles: list[dict[str, Any]] = []
    for dept in AGENCY_DEPARTMENTS:
        for role in dept["roles"]:
            roles.append(role)
    return roles
