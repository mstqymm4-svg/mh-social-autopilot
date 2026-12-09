import base64
import html
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict


def _file_to_data_uri(path: Path) -> str:
    suffix = path.suffix.lower()
    mime = "image/png" if suffix == ".png" else "image/jpeg"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _find_chrome() -> str:
    for candidate in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(candidate)
        if found:
            return found
    raise RuntimeError("No Chrome/Chromium binary found in PATH.")


def _chrome_screenshot(
    html_content: str,
    out_png: Path,
    work_dir: Path,
    width: int,
    height: int,
    transparent: bool = False,
) -> Path:
    chrome = _find_chrome()
    work_dir.mkdir(parents=True, exist_ok=True)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    html_file = work_dir / f"{out_png.stem}.html"
    html_file.write_text(html_content, encoding="utf-8")

    cmd = [
        chrome,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--disable-dev-shm-usage",
        "--disable-extensions",
        "--disable-background-networking",
        "--disable-sync",
        "--no-first-run",
        "--hide-scrollbars",
        f"--window-size={width},{height}",
        "--force-device-scale-factor=1",
        "--virtual-time-budget=5000",
        f"--screenshot={out_png}",
    ]
    if transparent:
        cmd.append("--default-background-color=00000000")
    cmd.append(f"file://{html_file.resolve()}")

    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    return out_png


def render_post(
    mockup_img: Path,
    logo_path: Path,
    niche: Dict[str, Any],
    content: Dict[str, Any],
    brand: Dict[str, Any],
    out_png: Path,
    work_dir: Path,
) -> Path:
    """Render a 1080x1350 branded Arabic Instagram/Facebook post image."""
    bg_uri = _file_to_data_uri(mockup_img)
    logo_uri = _file_to_data_uri(logo_path)

    accent = brand["colors"]["accent_gold"]
    accent2 = brand["colors"]["accent_gold_deep"]
    badge_text = html.escape(niche["badge_ar"])
    h1 = html.escape(content["headline_line1"])
    h2 = html.escape(content["headline_line2"])
    features = [html.escape(f) for f in content["features"][:3]]
    phone = html.escape(brand["phone"])
    tagline = html.escape(brand["brand_tagline_ar"])
    cta_text = html.escape(brand["cta_button_ar"])

    chips_html = "\n".join(
        f'<div class="chip"><span>✓</span>{feat}</div>' for feat in features
    )

    page_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px;
    height: 1350px;
    overflow: hidden;
    font-family: 'Noto Kufi Arabic', 'Noto Sans Arabic', sans-serif;
    background: #032016;
    color: #ffffff;
  }}
  .canvas {{
    position: relative;
    width: 1080px;
    height: 1350px;
    background-image: url('{bg_uri}');
    background-size: cover;
    background-position: center 52%;
  }}
  .vignette-top {{
    position: absolute;
    inset: 0 0 auto 0;
    height: 430px;
    background: linear-gradient(180deg, rgba(2, 24, 17, 0.96) 0%, rgba(2, 24, 17, 0.78) 58%, rgba(2, 24, 17, 0) 100%);
  }}
  .vignette-bottom {{
    position: absolute;
    inset: auto 0 0 0;
    height: 430px;
    background: linear-gradient(0deg, rgba(2, 24, 17, 0.98) 0%, rgba(2, 24, 17, 0.86) 56%, rgba(2, 24, 17, 0) 100%);
  }}
  .top-content {{
    position: relative;
    z-index: 2;
    padding: 52px 60px 0;
    text-align: center;
  }}
  .badge {{
    display: inline-flex;
    align-items: center;
    gap: 10px;
    padding: 10px 26px;
    border-radius: 999px;
    background: rgba(241, 215, 176, 0.14);
    border: 1px solid rgba(241, 215, 176, 0.42);
    color: {accent};
    font-size: 21px;
    font-weight: 700;
    margin-bottom: 22px;
  }}
  .dot {{
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: {accent};
    box-shadow: 0 0 12px {accent};
  }}
  h1 {{
    font-size: 54px;
    font-weight: 800;
    line-height: 1.40;
    color: #ffffff;
    text-shadow: 0 6px 26px rgba(0, 0, 0, 0.55);
  }}
  .gold {{
    background: linear-gradient(90deg, #fff1d6 0%, {accent} 48%, {accent2} 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
  }}
  .bottom-content {{
    position: absolute;
    z-index: 2;
    left: 54px;
    right: 54px;
    bottom: 46px;
    display: flex;
    flex-direction: column;
    gap: 24px;
  }}
  .features {{
    display: flex;
    justify-content: center;
    gap: 14px;
  }}
  .chip {{
    flex: 1;
    text-align: center;
    padding: 15px 12px;
    border-radius: 18px;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(241, 215, 176, 0.22);
    backdrop-filter: blur(12px);
    font-size: 20px;
    font-weight: 700;
    color: #f7f9f8;
    line-height: 1.35;
  }}
  .chip span {{
    color: {accent};
    margin-left: 6px;
  }}
  .footer {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 20px;
    border-top: 1px solid rgba(241, 215, 176, 0.22);
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 16px;
  }}
  .logo-box {{
    width: 68px;
    height: 68px;
    border-radius: 16px;
    overflow: hidden;
    border: 2px solid rgba(241, 215, 176, 0.55);
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.45);
    flex-shrink: 0;
  }}
  .logo-box img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }}
  .brand-text {{
    display: flex;
    flex-direction: column;
    gap: 3px;
  }}
  .brand-phone {{
    display: inline-flex;
    align-items: center;
    gap: 10px;
    font-size: 28px;
    font-weight: 800;
    color: {accent};
    direction: ltr;
    text-align: right;
    letter-spacing: 1px;
  }}
  .brand-phone svg {{
    width: 24px;
    height: 24px;
    fill: {accent};
    flex-shrink: 0;
  }}
  .brand-sub {{
    font-size: 17px;
    color: #c8dcd4;
    font-weight: 600;
  }}
  .cta {{
    padding: 16px 32px;
    border-radius: 999px;
    background: linear-gradient(135deg, #f7e1bc, {accent2});
    color: #032016;
    font-size: 23px;
    font-weight: 800;
    box-shadow: 0 10px 28px rgba(207, 165, 107, 0.34);
  }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="vignette-top"></div>
    <div class="vignette-bottom"></div>

    <div class="top-content">
      <div class="badge"><span class="dot"></span>{badge_text}</div>
      <h1>{h1}<br><span class="gold">{h2}</span></h1>
    </div>

    <div class="bottom-content">
      <div class="features">
        {chips_html}
      </div>

      <div class="footer">
        <div class="brand">
          <div class="logo-box"><img src="{logo_uri}" alt="MH"></div>
          <div class="brand-text">
            <div class="brand-phone"><svg viewBox="0 0 24 24"><path d="M6.62 10.79a15.05 15.05 0 006.59 6.59l2.2-2.2a1 1 0 011.01-.24c1.12.37 2.33.57 3.58.57a1 1 0 011 1V20a1 1 0 01-1 1C10.61 21 3 13.39 3 4a1 1 0 011-1h3.5a1 1 0 011 1c0 1.25.2 2.46.57 3.58a1 1 0 01-.25 1.01l-2.2 2.2z"/></svg><span>{phone}</span></div>
            <div class="brand-sub">{tagline}</div>
          </div>
        </div>
        <div class="cta">{cta_text} ←</div>
      </div>
    </div>
  </div>
</body>
</html>
"""
    return _chrome_screenshot(page_html, out_png, work_dir, 1080, 1350, transparent=False)


def render_reel(
    mockup_img: Path,
    logo_path: Path,
    niche: Dict[str, Any],
    content: Dict[str, Any],
    brand: Dict[str, Any],
    out_mp4: Path,
    work_dir: Path,
) -> Path:
    """Render an 8-second 1080x1920 30fps animated Reels video with MH branding and ambient sound."""
    logo_uri = _file_to_data_uri(logo_path)
    accent = brand["colors"]["accent_gold"]
    accent2 = brand["colors"]["accent_gold_deep"]

    badge_text = html.escape(niche["badge_ar"])
    h1 = html.escape(content["headline_line1"])
    h2 = html.escape(content["headline_line2"])
    sub_pill = html.escape(content["reel_sub_pill"])
    scene2_title = html.escape(content["reel_scene2_title"])
    features = [html.escape(f) for f in content["features"][:3]]
    phone = html.escape(brand["phone"])
    cta_text = html.escape(brand["cta_button_ar"])

    ov1_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden; background: transparent;
    font-family: 'Noto Kufi Arabic', 'Noto Sans Arabic', sans-serif;
  }}
  .wrap {{ position: relative; width: 1080px; height: 1920px; }}
  .top-grad {{
    position: absolute; inset: 0 0 auto 0; height: 560px;
    background: linear-gradient(180deg, rgba(2,24,17,0.88) 0%, rgba(2,24,17,0.45) 60%, rgba(2,24,17,0) 100%);
  }}
  .top-box {{ position: relative; z-index: 2; padding: 125px 68px 0; text-align: center; }}
  .brand-mini {{
    display: inline-flex; align-items: center; gap: 14px; margin-bottom: 26px;
    padding: 10px 24px 10px 28px; border-radius: 999px;
    background: rgba(3, 38, 27, 0.85); border: 1px solid rgba(241, 215, 176, 0.45);
  }}
  .brand-mini img {{ width: 44px; height: 44px; border-radius: 10px; object-fit: cover; }}
  .brand-mini span {{ color: {accent}; font-size: 23px; font-weight: 700; }}
  h1 {{
    font-size: 60px; font-weight: 800; line-height: 1.42; color: #ffffff;
    text-shadow: 0 6px 26px rgba(0, 0, 0, 0.55);
  }}
  .accent {{ color: {accent}; }}
  .bottom-hint {{ position: absolute; left: 68px; right: 68px; bottom: 185px; text-align: center; }}
  .sub-pill {{
    display: inline-block; padding: 20px 38px; border-radius: 24px;
    background: rgba(3, 38, 27, 0.88); border: 1px solid rgba(241, 215, 176, 0.38);
    color: #fff8ee; font-size: 29px; font-weight: 700;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.35);
  }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="top-grad"></div>
    <div class="top-box">
      <div class="brand-mini">
        <img src="{logo_uri}" alt="MH">
        <span>{badge_text}</span>
      </div>
      <h1>{h1}<br><span class="accent">{h2}</span></h1>
    </div>
    <div class="bottom-hint">
      <div class="sub-pill">{sub_pill}</div>
    </div>
  </div>
</body>
</html>
"""

    items_html = "\n".join(
        f'<div class="item"><span class="check">✓</span><span>{feat}</span></div>'
        for feat in features
    )

    ov2_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden; background: transparent;
    font-family: 'Noto Kufi Arabic', 'Noto Sans Arabic', sans-serif;
  }}
  .wrap {{ position: relative; width: 1080px; height: 1920px; }}
  .top-grad {{
    position: absolute; inset: 0 0 auto 0; height: 390px;
    background: linear-gradient(180deg, rgba(2,24,17,0.86) 0%, rgba(2,24,17,0) 100%);
  }}
  .bot-grad {{
    position: absolute; inset: auto 0 0 0; height: 680px;
    background: linear-gradient(0deg, rgba(2,24,17,0.94) 0%, rgba(2,24,17,0.68) 62%, rgba(2,24,17,0) 100%);
  }}
  .top-box {{ position: relative; z-index: 2; padding: 130px 68px 0; text-align: center; }}
  .title {{
    font-size: 52px; font-weight: 800; color: #ffffff;
    text-shadow: 0 6px 24px rgba(0, 0, 0, 0.55);
  }}
  .card {{
    position: absolute; z-index: 2; left: 58px; right: 58px; bottom: 140px;
    background: rgba(3, 36, 25, 0.94);
    border: 1.5px solid rgba(241, 215, 176, 0.42);
    border-radius: 32px; padding: 36px 38px;
    box-shadow: 0 24px 56px rgba(0, 0, 0, 0.52); color: #ffffff;
  }}
  .list {{ display: flex; flex-direction: column; gap: 18px; margin-bottom: 28px; }}
  .item {{ display: flex; align-items: center; gap: 16px; font-size: 27px; font-weight: 700; }}
  .check {{
    width: 40px; height: 40px; border-radius: 50%;
    background: linear-gradient(135deg, {accent}, {accent2});
    color: #032016; display: flex; align-items: center; justify-content: center;
    font-size: 22px; font-weight: 900; flex-shrink: 0;
  }}
  .cta-bar {{
    display: flex; align-items: center; justify-content: space-between;
    padding-top: 22px; border-top: 1.5px solid rgba(241, 215, 176, 0.24);
  }}
  .brand {{ display: flex; align-items: center; gap: 14px; }}
  .brand img {{
    width: 64px; height: 64px; border-radius: 14px; object-fit: cover;
    border: 1.5px solid rgba(241, 215, 176, 0.5);
  }}
  .phone {{ display: inline-flex; align-items: center; gap: 10px; font-size: 28px; font-weight: 800; color: {accent}; direction: ltr; }}
  .phone svg {{ width: 24px; height: 24px; fill: {accent}; flex-shrink: 0; }}
  .btn {{
    padding: 16px 32px; border-radius: 999px;
    background: linear-gradient(135deg, #f7e1bc, {accent2});
    color: #032016; font-size: 25px; font-weight: 800;
  }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="top-grad"></div>
    <div class="bot-grad"></div>
    <div class="top-box"><div class="title">{scene2_title}</div></div>
    <div class="card">
      <div class="list">{items_html}</div>
      <div class="cta-bar">
        <div class="brand">
          <img src="{logo_uri}" alt="MH">
          <div class="phone"><svg viewBox="0 0 24 24"><path d="M6.62 10.79a15.05 15.05 0 006.59 6.59l2.2-2.2a1 1 0 011.01-.24c1.12.37 2.33.57 3.58.57a1 1 0 011 1V20a1 1 0 01-1 1C10.61 21 3 13.39 3 4a1 1 0 011-1h3.5a1 1 0 011 1c0 1.25.2 2.46.57 3.58a1 1 0 01-.25 1.01l-2.2 2.2z"/></svg><span>{phone}</span></div>
        </div>
        <div class="btn">{cta_text} ←</div>
      </div>
    </div>
  </div>
</body>
</html>
"""

    ov1_png = _chrome_screenshot(ov1_html, work_dir / "reel_ov1.png", work_dir, 1080, 1920, transparent=True)
    ov2_png = _chrome_screenshot(ov2_html, work_dir / "reel_ov2.png", work_dir, 1080, 1920, transparent=True)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(mockup_img),
        "-loop", "1", "-t", "8", "-i", str(ov1_png),
        "-loop", "1", "-t", "8", "-i", str(ov2_png),
        "-f", "lavfi", "-t", "8", "-i",
        "aevalsrc='0.055*(sin(2*PI*196*t)+0.7*sin(2*PI*246.94*t)+0.6*sin(2*PI*293.66*t)+0.45*sin(2*PI*369.99*t))*(0.85+0.15*sin(2*PI*0.35*t))':s=44100:c=stereo",
        "-filter_complex",
        (
            "[0:v]scale=1242:2208:force_original_aspect_ratio=increase,crop=1242:2208,"
            "zoompan=z='min(zoom+0.00055,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=240:s=1080x1920:fps=30,format=rgba[bg];"
            "[1:v]format=rgba,fade=t=in:st=0.25:d=0.55:alpha=1,fade=t=out:st=3.4:d=0.5:alpha=1[ov1];"
            "[2:v]format=rgba,fade=t=in:st=3.85:d=0.6:alpha=1,fade=t=out:st=7.4:d=0.5:alpha=1[ov2];"
            "[bg][ov1]overlay=0:0:shortest=1[tmp];"
            "[tmp][ov2]overlay=0:0:shortest=1,format=yuv420p[vout];"
            "[3:a]afade=t=in:st=0:d=1.0,afade=t=out:st=6.5:d=1.5[aout]"
        ),
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        "-t", "8",
        str(out_mp4),
    ]
    subprocess.run(ffmpeg_cmd, check=True)
    return out_mp4
