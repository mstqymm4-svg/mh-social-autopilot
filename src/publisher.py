import os
import time
from pathlib import Path
from typing import Any, Dict

import requests

META_API_VERSION = os.getenv("META_API_VERSION", "v21.0")
GRAPH_BASE = f"https://graph.facebook.com/{META_API_VERSION}"


def upload_to_cloudinary(file_path: Path, is_video: bool) -> str:
    """Upload PNG or MP4 to Cloudinary so Instagram Graph API can pull via public HTTPS URL."""
    import cloudinary
    import cloudinary.uploader

    cloudinary_url = os.getenv("CLOUDINARY_URL", "").strip()
    if not cloudinary_url:
        raise RuntimeError(
            "CLOUDINARY_URL is required to publish to Instagram (Instagram Graph API requires a public HTTPS media URL)."
        )
    cloudinary.config(cloudinary_url=cloudinary_url, secure=True)
    resource_type = "video" if is_video else "image"
    res = cloudinary.uploader.upload(
        str(file_path),
        resource_type=resource_type,
        folder="mh-social-autopilot",
        overwrite=True,
    )
    return res["secure_url"]


def _check_response(resp: requests.Response, label: str) -> Dict[str, Any]:
    try:
        payload = resp.json()
    except Exception:
        resp.raise_for_status()
        raise
    if not resp.ok or "error" in payload:
        raise RuntimeError(f"Meta API error during {label}: {payload}")
    return payload


def publish_facebook_photo(page_id: str, token: str, image_path: Path, caption: str) -> Dict[str, Any]:
    url = f"{GRAPH_BASE}/{page_id}/photos"
    with image_path.open("rb") as f:
        resp = requests.post(
            url,
            data={"caption": caption, "access_token": token},
            files={"source": f},
            timeout=120,
        )
    return _check_response(resp, "Facebook Photo Publish")


def publish_facebook_video(page_id: str, token: str, video_path: Path, caption: str) -> Dict[str, Any]:
    url = f"{GRAPH_BASE}/{page_id}/videos"
    with video_path.open("rb") as f:
        resp = requests.post(
            url,
            data={"description": caption, "access_token": token},
            files={"source": f},
            timeout=300,
        )
    return _check_response(resp, "Facebook Video Publish")


def _wait_for_ig_container(creation_id: str, token: str, max_wait_sec: int = 180) -> None:
    deadline = time.time() + max_wait_sec
    while time.time() < deadline:
        resp = requests.get(
            f"{GRAPH_BASE}/{creation_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=30,
        )
        data = _check_response(resp, "Instagram Container Status")
        code = data.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram media processing failed: {data}")
        time.sleep(5)
    raise TimeoutError(f"Timed out waiting for Instagram container {creation_id} to finish.")


def publish_instagram_media(
    ig_user_id: str,
    token: str,
    public_url: str,
    caption: str,
    is_reel: bool,
) -> Dict[str, Any]:
    create_payload: Dict[str, Any] = {
        "caption": caption,
        "access_token": token,
    }
    if is_reel:
        create_payload["media_type"] = "REELS"
        create_payload["video_url"] = public_url
        create_payload["share_to_feed"] = "true"
    else:
        create_payload["image_url"] = public_url

    create_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data=create_payload,
        timeout=60,
    )
    created = _check_response(create_resp, "Instagram Create Container")
    creation_id = created["id"]

    _wait_for_ig_container(creation_id, token)

    pub_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": creation_id, "access_token": token},
        timeout=60,
    )
    return _check_response(pub_resp, "Instagram Media Publish")


def publish_to_meta(
    media_path: Path,
    caption: str,
    fmt: str,
) -> Dict[str, Any]:
    """Publish a Post or Reel to both Facebook Page and Instagram Business Account."""
    token = os.getenv("META_ACCESS_TOKEN", "").strip()
    fb_page_id = os.getenv("FB_PAGE_ID", "").strip()
    ig_user_id = os.getenv("IG_USER_ID", "").strip()

    if not token:
        raise RuntimeError("META_ACCESS_TOKEN environment variable is missing.")

    is_video = fmt == "reel"
    results: Dict[str, Any] = {}

    if fb_page_id:
        if is_video:
            results["facebook"] = publish_facebook_video(fb_page_id, token, media_path, caption)
        else:
            results["facebook"] = publish_facebook_photo(fb_page_id, token, media_path, caption)
    else:
        results["facebook"] = {"skipped": "FB_PAGE_ID not configured"}

    if ig_user_id:
        public_url = upload_to_cloudinary(media_path, is_video=is_video)
        results["media_url"] = public_url
        results["instagram"] = publish_instagram_media(
            ig_user_id=ig_user_id,
            token=token,
            public_url=public_url,
            caption=caption,
            is_reel=is_video,
        )
    else:
        results["instagram"] = {"skipped": "IG_USER_ID not configured"}

    return results
