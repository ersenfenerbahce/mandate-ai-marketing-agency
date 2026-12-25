from __future__ import annotations

import ipaddress
import json
import re
import socket
import urllib.parse
from datetime import datetime, timezone
from typing import Any

import httpx
from bs4 import BeautifulSoup

from backend.llm import ZeroCostLLMClient

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def normalize_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if not url:
        raise ValueError("Website URL is required.")
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Please enter a valid web address (e.g., https://example.com).")
    return parsed.geturl()


def _assert_public_host(url: str) -> str:
    """Block loopback/private/link-local hosts to prevent SSRF."""
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "ip6-localhost") or host.endswith((".local", ".internal", ".localhost")):
        raise PermissionError("Private or local network URLs cannot be scanned.")

    # Check direct IP literal
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise PermissionError("Private or reserved IP addresses cannot be scanned.")
        return host
    except ValueError:
        pass

    # Best-effort DNS resolution check (if online)
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            addr = info[4][0]
            ip = ipaddress.ip_address(addr)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                raise PermissionError("URL resolves to a private/internal IP and cannot be scanned.")
    except socket.gaierror:
        # Let httpx surface network/DNS errors cleanly later
        pass
    return host


def _registrable_domain(host: str) -> str:
    clean = host.lower().strip(".")
    if clean.startswith("www."):
        clean = clean[4:]
    parts = clean.split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "net", "gov", "ac", "edu") and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return clean


def _format_domain_age(reg_iso: str) -> dict[str, Any]:
    try:
        clean_iso = reg_iso.replace("Z", "+00:00")
        reg_dt = datetime.fromisoformat(clean_iso)
        if reg_dt.tzinfo is None:
            reg_dt = reg_dt.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        days = max(0, (now - reg_dt).days)
        years = days / 365.25
        if years >= 1.0:
            label = f"{years:.1f} years (registered {reg_dt.date().isoformat()})"
        elif days >= 30:
            months = round(days / 30.4)
            label = f"~{months} month{'s' if months != 1 else ''} (registered {reg_dt.date().isoformat()})"
        else:
            label = f"{days} day{'s' if days != 1 else ''} old — brand-new domain (registered {reg_dt.date().isoformat()})"
        return {
            "registered_on": reg_dt.date().isoformat(),
            "age_days": days,
            "age_label": label,
            "is_new_domain": days < 180,
        }
    except Exception:
        return {"registered_on": reg_iso, "age_days": None, "age_label": f"Registered {reg_iso}", "is_new_domain": False}


async def lookup_domain_age(domain: str) -> dict[str, Any]:
    """Free public RDAP lookup to determine domain registration date and web age."""
    try:
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
            resp = await client.get(
                f"https://rdap.org/domain/{domain}",
                headers={"Accept": "application/rdap+json, application/json", "User-Agent": USER_AGENT},
            )
            if resp.status_code != 200:
                return {"registered_on": "", "age_days": None, "age_label": "Unavailable (RDAP not published)", "is_new_domain": False}
            data = resp.json()
            for ev in data.get("events", []):
                if str(ev.get("eventAction", "")).lower() == "registration" and ev.get("eventDate"):
                    return _format_domain_age(str(ev["eventDate"]))
    except Exception:
        pass
    return {"registered_on": "", "age_days": None, "age_label": "Unavailable (offline or private WHOIS)", "is_new_domain": False}


def parse_html_signals(url: str, html: str) -> dict[str, Any]:
    """Extract structured brand, product, social, SEO, and GEO signals from raw HTML."""
    soup = BeautifulSoup(html or "", "html.parser")
    parsed_url = urllib.parse.urlparse(url)
    domain = _registrable_domain(parsed_url.hostname or "")

    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""

    def meta_val(attr: str, key: str) -> str:
        tag = soup.find("meta", attrs={attr: key})
        if tag and tag.get("content"):
            return str(tag["content"]).strip()
        return ""

    meta_desc = meta_val("name", "description") or meta_val("property", "og:description")
    og_site = meta_val("property", "og:site_name")
    og_title = meta_val("property", "og:title")
    og_image = meta_val("property", "og:image")

    h1s = [h.get_text(" ", strip=True) for h in soup.find_all("h1") if h.get_text(strip=True)][:4]
    h2s = [h.get_text(" ", strip=True) for h in soup.find_all("h2") if h.get_text(strip=True)][:8]

    # JSON-LD structured data detection (crucial for GEO / AI search citations)
    json_ld_types: list[str] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw_json = script.string or script.get_text() or ""
        try:
            obj = json.loads(raw_json)
            items = obj if isinstance(obj, list) else [obj]
            for it in items:
                if isinstance(it, dict) and it.get("@type"):
                    t = it["@type"]
                    json_ld_types.extend(t if isinstance(t, list) else [str(t)])
        except Exception:
            continue

    # Social links & internal about/pricing links
    social_links: dict[str, str] = {}
    secondary_links: list[str] = []
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        lower = href.lower()
        if ("twitter.com/" in lower or "x.com/" in lower) and "x" not in social_links:
            social_links["x"] = href
        elif "tiktok.com/" in lower and "tiktok" not in social_links:
            social_links["tiktok"] = href
        elif ("youtube.com/" in lower or "youtu.be/" in lower) and "youtube" not in social_links:
            social_links["youtube"] = href
        elif "linkedin.com/" in lower and "linkedin" not in social_links:
            social_links["linkedin"] = href
        elif "instagram.com/" in lower and "instagram" not in social_links:
            social_links["instagram"] = href
        elif any(k in lower for k in ("/about", "/pricing", "/product", "/features")):
            full = urllib.parse.urljoin(url, href)
            if urllib.parse.urlparse(full).hostname == parsed_url.hostname and full not in secondary_links:
                secondary_links.append(full)

    # Clean visible text excerpt
    for bad in soup(["script", "style", "noscript", "svg", "iframe"]):
        bad.decompose()
    text_chunks = [line.strip() for line in soup.get_text("\n").splitlines() if len(line.strip()) > 2]
    visible_text = " ".join(text_chunks)
    visible_text = re.sub(r"\s+", " ", visible_text).strip()[:3200]

    return {
        "url": url,
        "domain": domain,
        "https": parsed_url.scheme == "https",
        "title": title,
        "og_site_name": og_site,
        "og_title": og_title,
        "og_image": bool(og_image),
        "meta_description": meta_desc,
        "h1s": h1s,
        "h2s": h2s,
        "json_ld_types": list(dict.fromkeys(json_ld_types)),
        "social_links": social_links,
        "secondary_links": secondary_links[:2],
        "visible_text": visible_text,
    }


def _infer_purpose_from_text(text: str) -> str:
    low = text.lower()
    if any(w in low for w in ("order food", "delivery", "restaurant", "menu", "checkout", "cart", "add to bag", "shop")):
        return "E-Commerce / Online Ordering & Direct-to-Consumer"
    if any(w in low for w in ("saas", "api", "dashboard", "workspace", "start free trial", "sign up free", "platform", "software")):
        return "SaaS / Web Application"
    if any(w in low for w in ("marketplace", "buyers and sellers", "listings", "compare")):
        return "Online Marketplace / Platform"
    if any(w in low for w in ("agency", "consulting", "book a call", "clients", "services")):
        return "Service Business / Agency"
    if any(w in low for w in ("newsletter", "magazine", "news", "articles", "blog", "podcast")):
        return "Media / Publication / Content Hub"
    return "Brand & Product Website"


def _deterministic_site_analysis(signals: dict[str, Any], domain_age: dict[str, Any], has_llms_txt: bool) -> dict[str, Any]:
    domain_root = signals["domain"].split(".")[0].replace("-", " ").replace("_", " ").title() if signals["domain"] else "Client Brand"
    raw_title = signals["og_site_name"] or signals["title"] or domain_root
    company_name = re.split(r"\s*[\|\-–—:]\s*", raw_title)[0].strip() or domain_root
    if len(company_name) > 55:
        company_name = domain_root

    h1_first = signals["h1s"][0] if signals["h1s"] else ""
    desc = signals["meta_description"] or ""
    snippet = signals["visible_text"][:260]

    overview = desc or (f"{company_name} — {h1_first}. {snippet[:160]}".strip() if h1_first else snippet[:220])
    if not overview:
        overview = f"Web platform hosted at {signals['domain']}."

    product_offering = h1_first or (signals["title"] if signals["title"] != company_name else "") or f"{company_name} online product & service"
    if len(product_offering) > 140:
        product_offering = product_offering[:137].rsplit(" ", 1)[0] + "…"

    purpose = _infer_purpose_from_text(f"{signals['title']} {desc} {h1_first} {signals['visible_text'][:800]}")

    gaps: list[str] = []
    score = 20
    if signals["https"]:
        score += 15
    else:
        gaps.append("Missing HTTPS encryption (hurts user trust and search rankings).")
    if signals["title"]:
        score += 10
    else:
        gaps.append("Missing HTML <title> tag.")
    if desc:
        score += 15
    else:
        gaps.append("Missing meta description (weak Google & social link previews).")
    if signals["h1s"]:
        score += 10
    else:
        gaps.append("No clear <h1> headline explaining the core offer above the fold.")
    if signals["og_image"]:
        score += 5
    else:
        gaps.append("Missing OpenGraph social preview image (og:image) for X & LinkedIn shares.")
    if signals["json_ld_types"]:
        score += 15
    else:
        gaps.append("Missing JSON-LD structured schema (reduces AI search / GEO citations).")
    if has_llms_txt:
        score += 10
    else:
        gaps.append("No /llms.txt file found (add one so Gemini, ChatGPT & Perplexity cite the brand accurately).")
    if not signals["social_links"]:
        gaps.append("No linked social profiles (X, TikTok, YouTube, Instagram) detected on homepage.")
    if domain_age.get("is_new_domain"):
        gaps.append("Young domain (<6 months old) — prioritize Launch Promotion Sprint + PR/GEO authority signals.")

    return {
        "company_name": company_name,
        "company_overview": overview,
        "product_offering": product_offering,
        "site_purpose": purpose,
        "geo_seo_score": min(100, score),
        "gaps": gaps,
        "recommended_mode": "launch_promo" if domain_age.get("is_new_domain") or score < 65 else "full_marketing",
    }


def format_recon_report(recon: dict[str, Any]) -> str:
    gaps_lines = "\n".join(f"• {g}" for g in recon.get("gaps", [])) or "• Strong technical baseline detected."
    socials = recon.get("social_links") or {}
    social_str = ", ".join(f"{k.upper()}: {v}" for k, v in socials.items()) if socials else "None detected on homepage"
    json_ld = ", ".join(recon.get("json_ld_types", [])) or "None detected"
    return (
        f"LIVE WEBSITE INTELLIGENCE & SITE RECON DOSSIER (Agent SCOUT)\n"
        f"• Scanned URL: {recon.get('url', '')}\n"
        f"• Inferred Brand / Company: {recon.get('company_name', '')}\n"
        f"• Website Purpose: {recon.get('site_purpose', '')}\n"
        f"• Domain / Web Age: {recon.get('domain_age', {}).get('age_label', 'Unknown')}\n"
        f"• GEO & Technical Readiness Score: {recon.get('geo_seo_score', 0)} / 100\n"
        f"• HTTPS: {'Yes' if recon.get('https') else 'No'} | JSON-LD Schema: {json_ld} | /llms.txt: {'Present' if recon.get('has_llms_txt') else 'Missing'}\n"
        f"• Detected Social Channels: {social_str}\n\n"
        f"WHAT THIS WEBSITE IS FOR:\n{recon.get('company_overview', '')}\n\n"
        f"CORE OFFER / PRODUCT DETECTED:\n{recon.get('product_offering', '')}\n\n"
        f"CONVERSION, SEO & GEO GAPS TO FIX:\n{gaps_lines}\n\n"
        f"RECOMMENDED AGENCY PLAYBOOK: "
        f"{'Launch Promotion Sprint (Fast Hype + Distribution)' if recon.get('recommended_mode') == 'launch_promo' else 'Full-Service Marketing Agency Campaign'}"
    )


async def inspect_website(
    raw_url: str,
    llm: ZeroCostLLMClient | None = None,
    *,
    test_html: str | None = None,
    test_domain_age: dict[str, Any] | None = None,
    test_has_llms_txt: bool | None = None,
) -> dict[str, Any]:
    """Visit a live web address, understand what the website is for, check domain age, and audit SEO/GEO gaps."""
    url = normalize_url(raw_url)
    host = _assert_public_host(url)
    domain = _registrable_domain(host)
    parsed = urllib.parse.urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"

    fetch_note = "Live page fetched"
    if test_html is not None:
        html = test_html
        final_url = url
        status_code = 200
        has_llms_txt = bool(test_has_llms_txt)
        domain_age = test_domain_age or {"registered_on": "2026-09-01", "age_days": 115, "age_label": "~4 months (registered 2026-09-01)", "is_new_domain": True}
    else:
        html = ""
        final_url = url
        status_code = 0
        has_llms_txt = False
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            try:
                resp = await client.get(url)
                status_code = resp.status_code
                final_url = str(resp.url)
                html = resp.text[:350_000]
            except Exception as exc:
                raise RuntimeError(f"Could not reach {url}: {exc}") from exc

            # Quick check for /llms.txt (GEO readiness)
            try:
                llms_resp = await client.get(f"{origin}/llms.txt", timeout=4.0)
                has_llms_txt = llms_resp.status_code == 200 and len(llms_resp.text.strip()) > 10
            except Exception:
                has_llms_txt = False

        domain_age = await lookup_domain_age(domain)

    signals = parse_html_signals(final_url, html)
    baseline = _deterministic_site_analysis(signals, domain_age, has_llms_txt)

    if llm is not None and llm.provider != "studio_zero":
        prompt = (
            f"Analyze this live website scraped by Web Intelligence Agent SCOUT:\n"
            f"- URL: {final_url}\n- Domain Age: {domain_age['age_label']}\n"
            f"- Page Title: {signals['title']}\n- Meta Description: {signals['meta_description']}\n"
            f"- H1s: {signals['h1s']}\n- H2s: {signals['h2s']}\n"
            f"- JSON-LD Types: {signals['json_ld_types']}\n- Has /llms.txt: {has_llms_txt}\n"
            f"- Social Links: {signals['social_links']}\n"
            f"- Visible Page Excerpt: {signals['visible_text'][:2200]}\n\n"
            "Return JSON with keys: company_name, company_overview (2 crisp sentences explaining what the site/company is for), "
            "product_offering (what product/service they sell), site_purpose, gaps (list of 3–5 concrete marketing/GEO/conversion gaps), "
            "recommended_mode ('launch_promo' or 'full_marketing')."
        )
        ai_out, meta = await llm.generate_json(
            system_prompt="You are Web Intelligence & Site Recon Agent SCOUT. Accurately explain what a website is for and identify marketing/GEO gaps.",
            user_prompt=prompt,
            fallback_fn=lambda: baseline,
        )
        analysis = {
            **baseline,
            "company_name": ai_out.get("company_name") or baseline["company_name"],
            "company_overview": ai_out.get("company_overview") or baseline["company_overview"],
            "product_offering": ai_out.get("product_offering") or baseline["product_offering"],
            "site_purpose": ai_out.get("site_purpose") or baseline["site_purpose"],
            "gaps": ai_out.get("gaps") or baseline["gaps"],
            "recommended_mode": ai_out.get("recommended_mode") if ai_out.get("recommended_mode") in ("launch_promo", "full_marketing") else baseline["recommended_mode"],
            "provider": meta["provider"],
        }
    else:
        analysis = {**baseline, "provider": "studio_zero"}

    recon = {
        "url": final_url,
        "domain": signals["domain"],
        "http_status": status_code,
        "https": signals["https"],
        "has_llms_txt": has_llms_txt,
        "json_ld_types": signals["json_ld_types"],
        "social_links": signals["social_links"],
        "page_title": signals["title"],
        "h1s": signals["h1s"],
        "domain_age": domain_age,
        "fetch_note": fetch_note,
        **analysis,
    }
    recon["report_text"] = format_recon_report(recon)
    return recon
