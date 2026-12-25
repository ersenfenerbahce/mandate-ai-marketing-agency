# MANDATE — Independent Full-Service CEO-Commanded $0 AI Marketing Agency

An independent, standalone full-service AI digital marketing & promotion agency structured like a **medium-sized agency** (**7 departments, 24 roles: 1 Human CEO + 23 specialized AI agents**) running at **$0.00 agency overhead**.

## CEO Workflow (URL Auto-Recon or 5 Inputs → Full Agency Execution → CEO Approval)

As CEO, you can either **paste a client's website URL** for **Agent SCOUT** to inspect automatically (reading the web page to understand what it's for, checking its RDAP domain/web age, and auditing SEO/GEO gaps) OR enter 5 quick inputs directly:
1. **Company Name**
2. **What the Company Does**
3. **Product / Service They Offer & Sell**
4. **Client Campaign Budget** (`$0` organic-only or paid campaign budget)
5. **Campaign Timeframe / Duration** (e.g., `14 days`, `30 days`, `6 weeks`)

Then pick your **Agency Playbook Mode**:
- **Full Marketing Agency (All 7 Departments)** — full strategy, brand creative, social posts, 9:16 TikTok/YouTube MP4s, PR, Influencer Meeting Schedule, Promotion & Launch Squad, GEO/SEO (`JSON-LD` + `llms.txt`), Paid Media, Email Lifecycle & Analytics/Ops.
- **Launch Promotion Sprint (Fast Hype & Distribution)** — fast, focused launch kit for a brand-new website or product: Live Website Recon, Launch Countdown & Product Hunt/Giveaway kit, Community/Reddit/Discord drops, Podcast/PR pitches & Promo Codes, Social launch blast, 9:16 TikTok/YouTube MP4 videos, Influencer Meeting Schedule, and quick GEO/SEO metadata.

Run **1 client company at a time or up to 4 companies in parallel** across dedicated Client Pods (`Pod 1`–`Pod 4`). Nothing starts without your command, nothing activates without your CEO sign-off, and everything stops immediately on **HALT ALL OPERATIONS**.

## Agency Org Chart (7 Departments · 24 Roles)

1. **Executive & Leadership:** CEO / Founder *(Human)*, Director of Operations (COO · `ATLAS`), Business Development / Sales Lead (`CLOSER`)
2. **Client Services & Project Delivery:** Account Director (`SOVEREIGN`), Account Manager (`BRIDGE`), Project / Traffic Manager (`CADENCE`)
3. **Strategy & Research:** **Web Intelligence & Site Recon Agent (`SCOUT`)**, Marketing / Brand Strategist (`VANGUARD`), Growth / Conversion (CRO) Specialist (`CATALYST`)
4. **Creative, Content & Video Studio:** Creative Director (`AUTEUR`), Copywriter / Content Strategist (`QUILL`), Social Media Manager (`DISPATCH`), Video Producer / Short-Form Editor (`FRAMEWORKS`), Graphic / Motion Designer (`PRISM`)
5. **Acquisition, Media & Partnerships:** Paid Media Manager (`VELOCITY`), **SEO & GEO Specialist (`ORACLE`)**, Email / Lifecycle Marketer (`PULSE`), Influencer & Partnerships Manager (`CONNECTOR`)
6. **Analytics, Tech & Support:** Marketing Data Analyst (`METRIC`), Web Developer / Marketing Ops Engineer (`SENTINEL`)
7. **Promotion & Launch Squad:** **Launch & Hype Director (`IGNITE`)**, **Community & Guerrilla Promo Scout (`SPARK`)**, **Digital PR & Podcast Booker (`AMPLIFY`)**, **Affiliate & Promo Code Manager (`MAGNET`)**

## Quick Start ($0 Local Setup — Zero External FFmpeg Install Needed)

> Prerequisite: Python 3.12+. FFmpeg is bundled automatically via `imageio-ffmpeg` on macOS, Windows, and Linux.

**Mac / Linux:**
```bash
git clone https://github.com/ersenfenerbahce/mandate-ai-marketing-agency.git
cd mandate-ai-marketing-agency
./run.sh
```

**Windows:**
```cmd
git clone https://github.com/ersenfenerbahce/mandate-ai-marketing-agency.git
cd mandate-ai-marketing-agency
run.bat
```

Open `http://127.0.0.1:8787` in your browser. To run automated tests: `.venv/bin/pytest -v`.
