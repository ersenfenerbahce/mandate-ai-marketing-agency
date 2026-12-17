from __future__ import annotations

import json
import urllib.parse
from pathlib import Path
from typing import Any

import httpx

from backend.config import EXPORT_DIR, get_runtime_config
from backend.database import AgencyDB, utc_now


def _first_tweet_text(body: str) -> str:
    """Extract tweet-sized snippet (<=280 chars) for X Web Intent or single post."""
    first_para = body.split("\n\n")[0].strip() if "\n\n" in body else body.strip()
    if len(first_para) <= 275:
        return first_para
    return first_para[:272].rstrip() + "..."


def build_share_intent(deliverable: dict[str, Any]) -> str:
    platform = deliverable["platform"].lower()
    if platform == "x":
        text = _first_tweet_text(deliverable["body"])
        return f"https://twitter.com/intent/tweet?text={urllib.parse.quote(text)}"
    if platform == "linkedin":
        text = deliverable["body"][:1200]
        return f"https://www.linkedin.com/feed/?shareActive=true&mini=true&text={urllib.parse.quote(text)}"
    if platform == "youtube":
        return "https://studio.youtube.com/"
    if platform == "tiktok":
        return "https://www.tiktok.com/creator-center/upload"
    return ""


class CampaignPublisher:
    """Executes publishing strictly behind CEO approval + active deal + operational kill switch."""

    def __init__(self, db: AgencyDB) -> None:
        self.db = db

    def _assert_can_publish(self, deal: dict[str, Any], deliverable: dict[str, Any]) -> None:
        agency = self.db.get_agency_state()
        if agency["status"] != "OPERATIONAL":
            raise PermissionError("BLOCKED BY KILL SWITCH: Agency operations are frozen by CEO.")
        if deal["status"] != "ACTIVE":
            raise PermissionError(
                f"BLOCKED BY CEO GATE: Deal status is '{deal['status']}'. Activate the deal with CEO sign-off first."
            )
        if deliverable["approval_status"] != "APPROVED":
            raise PermissionError(
                f"BLOCKED BY CEO GATE: Deliverable '{deliverable['title']}' has approval status '{deliverable['approval_status']}'."
            )

    async def dispatch_deliverable(self, deliverable_id: str) -> dict[str, Any]:
        deliverable = self.db.get_deliverable(deliverable_id)
        if not deliverable:
            raise ValueError("Deliverable not found")
        deal = self.db.get_deal(deliverable["deal_id"])
        if not deal:
            raise ValueError("Deal not found")

        self._assert_can_publish(deal, deliverable)
        runtime_cfg = get_runtime_config(self.db.get_settings())
        secrets = runtime_cfg["secrets"]
        platform = deliverable["platform"].lower()

        live_result: dict[str, Any] | None = None
        if platform == "x" and secrets.get("X_ACCESS_TOKEN"):
            live_result = await self._publish_x(deliverable, secrets["X_ACCESS_TOKEN"])
        elif platform == "youtube" and secrets.get("YOUTUBE_ACCESS_TOKEN") and deliverable.get("media_path"):
            live_result = await self._publish_youtube(deliverable, secrets["YOUTUBE_ACCESS_TOKEN"])
        elif platform == "tiktok" and secrets.get("TIKTOK_ACCESS_TOKEN") and deliverable.get("media_path"):
            live_result = await self._publish_tiktok(deliverable, secrets["TIKTOK_ACCESS_TOKEN"])

        if live_result and live_result.get("ok"):
            updated = self.db.update_deliverable(
                deliverable_id,
                publish_status="PUBLISHED",
                publish_result=live_result,
                published_at=utc_now(),
            )
            self.db.log_command(
                actor="Agent:SENTINEL (Ops)",
                command="LIVE_PUBLISH_SUCCESS",
                deal_id=deal["id"],
                deliverable_id=deliverable_id,
                detail=f"Published '{deliverable['title']}' live to {platform.upper()} via API ($0.00).",
            )
            return updated  # type: ignore[return-value]

        # Zero-cost Ready-to-Publish bundle export + one-click share intent
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        bundle_path = EXPORT_DIR / f"{deal['id']}_{deliverable['id']}.json"
        intent_url = build_share_intent(deliverable)
        bundle = {
            "deal_id": deal["id"],
            "deal_title": deal["title"],
            "partner_name": deal["partner_name"],
            "deliverable_id": deliverable["id"],
            "platform": platform,
            "kind": deliverable["kind"],
            "title": deliverable["title"],
            "body": deliverable["body"],
            "caption": deliverable["metadata"].get("caption", ""),
            "hashtags": deliverable["hashtags"],
            "media_url": deliverable.get("media_url", ""),
            "media_path": deliverable.get("media_path", ""),
            "share_intent_url": intent_url,
            "dispatched_at": utc_now(),
            "mode": "READY_QUEUE",
            "live_api_attempt": live_result,
        }
        bundle_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")

        result_payload = {
            "ok": True,
            "mode": "READY_QUEUE",
            "share_intent_url": intent_url,
            "export_file": str(bundle_path),
            "note": (
                f"Staged in Ready-to-Publish queue for {platform.upper()} at $0.00. "
                "Add platform OAuth token in Agency Config for direct API auto-posting."
            ),
        }
        if live_result and not live_result.get("ok"):
            result_payload["live_api_error"] = live_result.get("error", "")

        updated = self.db.update_deliverable(
            deliverable_id,
            publish_status="READY_DISPATCHED",
            publish_result=result_payload,
            published_at=utc_now(),
        )
        self.db.log_command(
            actor="Agent:SENTINEL (Ops)",
            command="READY_QUEUE_DISPATCH",
            deal_id=deal["id"],
            deliverable_id=deliverable_id,
            detail=f"Dispatched CEO-approved '{deliverable['title']}' to {platform.upper()} Ready-to-Publish queue ($0.00).",
        )
        return updated  # type: ignore[return-value]

    async def _publish_x(self, deliverable: dict[str, Any], access_token: str) -> dict[str, Any]:
        try:
            text = _first_tweet_text(deliverable["body"])
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.twitter.com/2/tweets",
                    headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
                    json={"text": text},
                )
                if resp.status_code in (200, 201):
                    data = resp.json().get("data", {})
                    tweet_id = data.get("id", "")
                    return {
                        "ok": True,
                        "mode": "LIVE_API",
                        "platform": "x",
                        "external_id": tweet_id,
                        "url": f"https://x.com/i/web/status/{tweet_id}" if tweet_id else "",
                    }
                return {"ok": False, "error": f"X API HTTP {resp.status_code}: {resp.text[:240]}"}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    async def _publish_youtube(self, deliverable: dict[str, Any], access_token: str) -> dict[str, Any]:
        video_file = Path(deliverable["media_path"])
        if not video_file.exists():
            return {"ok": False, "error": "Rendered MP4 not found"}
        try:
            snippet = {
                "snippet": {
                    "title": deliverable["title"][:95],
                    "description": deliverable["metadata"].get("caption") or deliverable["body"][:4500],
                    "tags": [h.lstrip("#") for h in deliverable.get("hashtags", [])][:10],
                    "categoryId": "22",
                },
                "status": {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False},
            }
            files = {
                "metadata": ("metadata.json", json.dumps(snippet), "application/json"),
                "media": (video_file.name, video_file.read_bytes(), "video/mp4"),
            }
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=multipart&part=snippet,status",
                    headers={"Authorization": f"Bearer {access_token}"},
                    files=files,
                )
                if resp.status_code in (200, 201):
                    vid_id = resp.json().get("id", "")
                    return {
                        "ok": True,
                        "mode": "LIVE_API",
                        "platform": "youtube",
                        "external_id": vid_id,
                        "url": f"https://youtube.com/shorts/{vid_id}" if vid_id else "",
                    }
                return {"ok": False, "error": f"YouTube API HTTP {resp.status_code}: {resp.text[:240]}"}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    async def _publish_tiktok(self, deliverable: dict[str, Any], access_token: str) -> dict[str, Any]:
        video_file = Path(deliverable["media_path"])
        if not video_file.exists():
            return {"ok": False, "error": "Rendered MP4 not found"}
        try:
            size_bytes = video_file.stat().st_size
            async with httpx.AsyncClient(timeout=45.0) as client:
                init_resp = await client.post(
                    "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/",
                    headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
                    json={
                        "source_info": {
                            "source": "FILE_UPLOAD",
                            "video_size": size_bytes,
                            "chunk_size": size_bytes,
                            "total_chunk_count": 1,
                        }
                    },
                )
                if init_resp.status_code != 200:
                    return {"ok": False, "error": f"TikTok Init HTTP {init_resp.status_code}: {init_resp.text[:240]}"}
                data = init_resp.json().get("data", {})
                upload_url = data.get("upload_url", "")
                if not upload_url:
                    return {"ok": False, "error": "TikTok init did not return upload_url"}
                put_resp = await client.put(
                    upload_url,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Range": f"bytes 0-{size_bytes - 1}/{size_bytes}",
                    },
                    content=video_file.read_bytes(),
                )
                if put_resp.status_code in (200, 201, 206):
                    return {
                        "ok": True,
                        "mode": "LIVE_API",
                        "platform": "tiktok",
                        "external_id": data.get("publish_id", ""),
                        "note": "Uploaded to TikTok Drafts inbox for final creator tap.",
                    }
                return {"ok": False, "error": f"TikTok Upload HTTP {put_resp.status_code}"}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
