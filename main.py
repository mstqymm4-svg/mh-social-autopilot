import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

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
        choices=["post", "reel"],
        default=None,
        help="Force output format instead of daily alternating rotation.",
    )
    parser.add_argument(
        "--niche",
        default=None,
        help="Force a specific niche id from config/niches.json.",
    )
    parser.add_argument(
        "--demo-image",
        default=None,
        help="Use a local mockup image instead of calling Gemini image generation (useful for offline tests).",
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

    niche, niche_idx, fmt = pick_next_job(
        niches=niches,
        state=state,
        forced_niche_id=args.niche,
        forced_format=args.format,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    run_dir = ROOT / "output" / f"{stamp}_{niche['id']}_{fmt}"
    work_dir = run_dir / "work"
    run_dir.mkdir(parents=True, exist_ok=True)

    print(f"[MH Autopilot] Niche #{niche_idx + 1}/{len(niches)}: {niche['name_ar']} ({niche['id']})")
    print(f"[MH Autopilot] Format: {fmt.upper()} | Dry run: {args.dry_run}")

    # 1. Generate Arabic copy + strict no-humans visual prompt
    if args.offline_copy or not os.getenv("GEMINI_API_KEY"):
        if not args.offline_copy:
            print("[MH Autopilot] GEMINI_API_KEY not set — falling back to offline copy.")
        content = get_offline_demo_content(niche, brand)
    else:
        print("[MH Autopilot] Generating Arabic copy via Gemini 4 Hydrogen...")
        content = generate_copy_and_prompt(niche, brand, fmt)

    hashtags_str = " ".join(content.get("hashtags", []))
    full_caption = f"{content['caption_ar'].strip()}\n\n{hashtags_str}".strip()
    (run_dir / "caption.txt").write_text(full_caption, encoding="utf-8")
    (run_dir / "metadata.json").write_text(
        json.dumps({"niche": niche, "format": fmt, "content": content}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 2. Generate or load base mockup image (strictly zero humans)
    if args.demo_image:
        mockup_img = Path(args.demo_image).resolve()
        if not mockup_img.exists():
            raise FileNotFoundError(f"Demo image not found: {mockup_img}")
    else:
        print("[MH Autopilot] Generating zero-humans mockup via Gemini Nano Banana 2.1...", flush=True)
        mockup_img = generate_mockup_image(
            niche=niche,
            content=content,
            fmt=fmt,
            out_path=work_dir / "mockup_base.png",
        )
        if mockup_img is None:
            mockup_img = render_fallback_mockup(
                niche=niche,
                content=content,
                fmt=fmt,
                out_png=work_dir / "mockup_fallback.png",
                work_dir=work_dir,
            )

    # 3. Render branded MH post or animated Reel
    logo_path = ROOT / brand["logo_path"]
    if fmt == "reel":
        final_media = run_dir / f"mh_reel_{niche['id']}.mp4"
        print("[MH Autopilot] Rendering 1080x1920 animated Reel MP4...")
        render_reel(mockup_img, logo_path, niche, content, brand, final_media, work_dir)
    else:
        final_media = run_dir / f"mh_post_{niche['id']}.png"
        print("[MH Autopilot] Rendering 1080x1350 branded Post PNG...")
        render_post(mockup_img, logo_path, niche, content, brand, final_media, work_dir)

    print(f"[MH Autopilot] Final media ready: {final_media}")

    # 4. Publish to Facebook Page + Instagram Business Account
    if args.dry_run:
        print("[MH Autopilot] Dry-run enabled — skipping Meta API publish and state update.")
        print("\n--- Caption Preview ---\n" + full_caption + "\n-----------------------")
        return 0

    print("[MH Autopilot] Publishing to Facebook & Instagram via Meta Graph API...")
    pub_result = publish_to_meta(final_media, full_caption, fmt)
    print("[MH Autopilot] Publish result:", json.dumps(pub_result, ensure_ascii=False))

    updated_state = record_publish(
        state=state,
        niche=niche,
        niche_idx=niche_idx,
        total_niches=len(niches),
        fmt=fmt,
        publish_result=pub_result,
    )
    save_state(state_path, updated_state)
    print(
        f"[MH Autopilot] Done! Next run will target niche index "
        f"{updated_state['next_niche_index']} ({updated_state['next_format'].upper()})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
