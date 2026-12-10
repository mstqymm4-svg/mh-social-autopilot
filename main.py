import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv

from src.content_generator import (
    generate_copy_and_prompt,
    generate_mockup_image,
    get_offline_demo_content,
)
from src.publisher import publish_to_meta
from src.renderer import render_fallback_mockup, render_post, render_reel
from src.state import load_state, pick_next_job, record_publish, save_state

ROOT = Path(__file__).resolve().parent


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def build_and_publish_single(
    fmt: str,
    niche: Dict[str, Any],
    brand: Dict[str, Any],
    content: Dict[str, Any],
    full_caption: str,
    run_dir: Path,
    dry_run: bool,
    demo_image: str | None = None,
) -> Dict[str, Any]:
    work_dir = run_dir / f"work_{fmt}"
    work_dir.mkdir(parents=True, exist_ok=True)

    # Generate or load zero-humans base mockup
    if demo_image:
        mockup_img = Path(demo_image).resolve()
        if not mockup_img.exists():
            raise FileNotFoundError(f"Demo image not found: {mockup_img}")
    else:
        print(f"[MH Autopilot] Preparing {fmt.upper()} base mockup (strictly zero humans)...", flush=True)
        mockup_img = generate_mockup_image(
            niche=niche,
            content=content,
            fmt=fmt,
            out_path=work_dir / f"mockup_{fmt}.png",
        )
        if mockup_img is None:
            mockup_img = render_fallback_mockup(
                niche=niche,
                content=content,
                fmt=fmt,
                out_png=work_dir / f"mockup_{fmt}_fallback.png",
                work_dir=work_dir,
            )

    logo_path = ROOT / brand["logo_path"]
    if fmt == "reel":
        final_media = run_dir / f"mh_reel_{niche['id']}.mp4"
        print("[MH Autopilot] Rendering 1080x1920 animated Reel MP4...", flush=True)
        render_reel(mockup_img, logo_path, niche, content, brand, final_media, work_dir)
    else:
        final_media = run_dir / f"mh_post_{niche['id']}.png"
        print("[MH Autopilot] Rendering 1080x1350 branded Post PNG...", flush=True)
        render_post(mockup_img, logo_path, niche, content, brand, final_media, work_dir)

    print(f"[MH Autopilot] Final {fmt.upper()} ready: {final_media}", flush=True)

    if dry_run:
        return {"dry_run": True, "file": str(final_media)}

    print(f"[MH Autopilot] Publishing {fmt.upper()} to Facebook & Instagram via Meta Graph API...", flush=True)
    res = publish_to_meta(final_media, full_caption, fmt)
    print(f"[MH Autopilot] {fmt.upper()} publish result: {json.dumps(res, ensure_ascii=False)}", flush=True)
    return res


def main() -> int:
    load_dotenv(ROOT / ".env")

    parser = argparse.ArgumentParser(
        description="MH Daily Social Media Autopilot (Instagram + Facebook)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate content & render media without publishing to Instagram/Facebook.",
    )
    parser.add_argument(
        "--format",
        choices=["both", "post", "reel"],
        default=None,
        help="Output format: 'both' (Post + Reel together, default), 'post', or 'reel'.",
    )
    parser.add_argument(
        "--niche",
        default=None,
        help="Force a specific niche id from config/niches.json.",
    )
    parser.add_argument(
        "--demo-image",
        default=None,
        help="Use a local mockup image instead of calling Gemini image generation.",
    )
    parser.add_argument(
        "--offline-copy",
        action="store_true",
        help="Use offline fallback Arabic copy instead of calling Gemini text generation.",
    )
    args = parser.parse_args()

    brand = load_json(ROOT / "config" / "brand.json")
    niches = load_json(ROOT / "config" / "niches.json")
    state_path = ROOT / "state" / "history.json"
    state = load_state(state_path)

    default_fmt = brand.get("daily_format", "both")
    niche, niche_idx, fmt = pick_next_job(
        niches=niches,
        state=state,
        default_format=default_fmt,
        forced_niche_id=args.niche,
        forced_format=args.format,
    )

    formats_to_run: List[str] = ["post", "reel"] if fmt == "both" else [fmt]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    run_dir = ROOT / "output" / f"{stamp}_{niche['id']}_{fmt}"
    run_dir.mkdir(parents=True, exist_ok=True)

    print(
        f"[MH Autopilot] Niche #{niche_idx + 1}/{len(niches)}: {niche['name_ar']} ({niche['id']})",
        flush=True,
    )
    print(f"[MH Autopilot] Mode: {fmt.upper()} ({', '.join(formats_to_run)}) | Dry run: {args.dry_run}", flush=True)

    # 1. Generate Arabic copy once for today's niche
    if args.offline_copy or not os.getenv("GEMINI_API_KEY"):
        if not args.offline_copy:
            print("[MH Autopilot] GEMINI_API_KEY not set — falling back to offline copy.", flush=True)
        content = get_offline_demo_content(niche, brand)
    else:
        content = generate_copy_and_prompt(niche, brand, fmt)

    hashtags_str = " ".join(content.get("hashtags", []))
    full_caption = f"{content['caption_ar'].strip()}\n\n{hashtags_str}".strip()
    (run_dir / "caption.txt").write_text(full_caption, encoding="utf-8")
    (run_dir / "metadata.json").write_text(
        json.dumps({"niche": niche, "format": fmt, "content": content}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 2. Render & publish each format (Post + Reel when mode is 'both')
    all_results: Dict[str, Any] = {}
    for idx, item_fmt in enumerate(formats_to_run):
        if idx > 0 and not args.dry_run:
            time.sleep(5)
        all_results[item_fmt] = build_and_publish_single(
            fmt=item_fmt,
            niche=niche,
            brand=brand,
            content=content,
            full_caption=full_caption,
            run_dir=run_dir,
            dry_run=args.dry_run,
            demo_image=args.demo_image,
        )

    if args.dry_run:
        print("[MH Autopilot] Dry-run enabled — skipping state update.", flush=True)
        print("\n--- Caption Preview ---\n" + full_caption + "\n-----------------------", flush=True)
        return 0

    updated_state = record_publish(
        state=state,
        niche=niche,
        niche_idx=niche_idx,
        total_niches=len(niches),
        fmt=fmt,
        publish_result=all_results,
    )
    save_state(state_path, updated_state)
    print(
        f"[MH Autopilot] Done! Published {', '.join(formats_to_run).upper()} successfully. "
        f"Next run will target niche index {updated_state['next_niche_index']}.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
