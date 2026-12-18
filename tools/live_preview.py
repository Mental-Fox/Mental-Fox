#!/usr/bin/env python3
"""
Live previews for the GitHub profile README.

Opens each site in headless Chromium, plays a short scenario (waits, clicks,
scrolls), records it, and turns the recording into an animated WebP inside a
browser-window frame with a pulsing LIVE indicator.

Usage:
    pip install playwright pillow && playwright install --with-deps chromium
    python3 tools/live_preview.py --out dist
    python3 tools/live_preview.py --out dist --only penumbra
"""
import argparse
import glob
import os
import shutil
import subprocess
import tempfile
import time

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

# ---------------------------------------------------------------------------
# Sites and what to do on them. Actions run in order while recording:
#   ("wait", ms) · ("click_text", "text" or ["variant 1", ...], optional (x, y) fallback)
#   ("click_xy", x, y) · ("scroll", px)
# ---------------------------------------------------------------------------
SITES = [
    {
        "name": "penumbra",
        "url": "https://poluten.netlify.app",
        "settle": 2500,                       # ms to let the page load before recording counts
        "actions": [
            ("wait", 3000),
            ("click_text", ["Войти в систему", "Enter the system"]),
            ("wait", 7000),
        ],
    },
    {
        "name": "miskatonic",
        "url": "https://rlyeh-archive.netlify.app",
        "settle": 2000,
        "actions": [
            ("wait", 2500),
            ("click_text", ["Энциклопедия мифов Ктулху", "Бестиарий"], (640, 380)),  # open the book
            ("wait", 6000),
        ],
    },
]

VIEWPORT = (1280, 720)
OUT_WIDTH = 880          # width of the page inside the frame, px
FPS = 10
QUALITY = 70             # WebP quality; keep the file well under 5 MB for GitHub

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def click_text(page, texts):
    """Click the first visible element whose text matches any of the variants."""
    if isinstance(texts, str):
        texts = [texts]
    for t in texts:
        for loc in (page.get_by_role("button", name=t), page.get_by_role("link", name=t),
                    page.get_by_text(t, exact=False)):
            try:
                loc.first.wait_for(state="visible", timeout=4000)
                loc.first.click(timeout=4000)
                return
            except Exception:
                continue
    raise RuntimeError(f"nothing to click with text {texts}")


def ffmpeg_exe():
    """System ffmpeg, or the one bundled with the imageio-ffmpeg package."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise SystemExit("ffmpeg not found: apt install ffmpeg or pip install imageio-ffmpeg")


def record(site, workdir):
    """Record the scenario; return (video path, seconds to skip at the start)."""
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=[
            "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
            "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required",
        ])
        ctx = browser.new_context(
            viewport={"width": VIEWPORT[0], "height": VIEWPORT[1]},
            record_video_dir=workdir,
            record_video_size={"width": VIEWPORT[0], "height": VIEWPORT[1]},
            color_scheme="dark",
        )
        page = ctx.new_page()
        t0 = time.monotonic()
        page.goto(site["url"], wait_until="load", timeout=60_000)
        page.wait_for_timeout(site.get("settle", 2000))
        skip = time.monotonic() - t0

        for action in site["actions"]:
            kind = action[0]
            try:
                if kind == "wait":
                    page.wait_for_timeout(action[1])
                elif kind == "click_text":
                    try:
                        click_text(page, action[1])
                    except Exception:
                        if len(action) < 3:
                            raise
                        page.mouse.click(*action[2])   # fallback: click at a point
                elif kind == "click_xy":
                    page.mouse.click(action[1], action[2])
                elif kind == "scroll":
                    page.mouse.wheel(0, action[1])
            except Exception as e:  # a missing button must not kill the whole preview
                print(f"  [{site['name']}] {kind} skipped: {e}")

        video = page.video.path()
        ctx.close()
        browser.close()
    return video, skip


def extract_frames(video, skip, workdir):
    pattern = os.path.join(workdir, "f_%04d.png")
    subprocess.run(
        [ffmpeg_exe(), "-loglevel", "error", "-y", "-ss", f"{skip:.2f}", "-i", video,
         "-vf", f"fps={FPS},scale={OUT_WIDTH}:-1:flags=lanczos", pattern],
        check=True,
    )
    return sorted(glob.glob(os.path.join(workdir, "f_*.png")))


def browser_frame(shot, url, live_on):
    """Wrap a page screenshot in a dark browser window with a LIVE badge."""
    bar, pad, r = 38, 14, 12
    w, h = shot.size
    W, H = w + pad * 2, h + bar + pad * 2
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # window + soft green outline
    d.rounded_rectangle([pad - 2, pad - 2, W - pad + 1, H - pad + 1], r + 2, fill=(53, 168, 114, 90))
    d.rounded_rectangle([pad, pad, W - pad - 1, H - pad - 1], r, fill=(22, 27, 34, 255))

    # traffic lights
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx, cy = pad + 20 + i * 18, pad + bar // 2
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=c)

    # address bar
    f = ImageFont.truetype(FONT, 13)
    fb = ImageFont.truetype(FONT_BOLD, 12)
    ax0, ax1 = pad + 90, W - pad - 110
    d.rounded_rectangle([ax0, pad + 8, ax1, pad + bar - 8], 11, fill=(13, 17, 23, 255))
    lx0, ly = ax0 + 12, pad + bar // 2           # little padlock
    d.arc([lx0 + 1, ly - 8, lx0 + 9, ly], 180, 360, fill=(125, 255, 184), width=2)
    d.rounded_rectangle([lx0, ly - 3, lx0 + 10, ly + 5], 2, fill=(125, 255, 184))
    d.text((ax0 + 32, pad + bar // 2), url.replace("https://", ""), font=f, fill=(200, 210, 220), anchor="lm")

    # LIVE badge (dot pulses)
    lx = W - pad - 84
    d.rounded_rectangle([lx, pad + 9, lx + 66, pad + bar - 9], 10, fill=(40, 14, 18, 255))
    dot = (255, 71, 87) if live_on else (120, 40, 48)
    d.ellipse([lx + 10, pad + bar // 2 - 4, lx + 18, pad + bar // 2 + 4], fill=dot)
    d.text((lx + 25, pad + bar // 2), "LIVE", font=fb, fill=(255, 120, 130), anchor="lm")

    # page, with rounded bottom corners
    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, -r, w - 1, h - 1], r, fill=255)
    img.paste(shot.convert("RGBA"), (pad, pad + bar), mask)
    return img


def build(site, out_dir):
    work = tempfile.mkdtemp(prefix=f"prev_{site['name']}_")
    try:
        print(f"Recording {site['name']} → {site['url']}")
        video, skip = record(site, work)
        frames = extract_frames(video, skip, work)
        if not frames:
            raise RuntimeError("no frames captured")
        half = max(FPS // 2, 1)
        images = [browser_frame(Image.open(fp), site["url"], (i // half) % 2 == 0)
                  for i, fp in enumerate(frames)]
        out = os.path.join(out_dir, f"{site['name']}.webp")
        images[0].save(out, save_all=True, append_images=images[1:],
                       duration=int(1000 / FPS), loop=0, quality=QUALITY, method=4)
        images[len(images) // 2].save(os.path.join(out_dir, f"{site['name']}.png"))
        print(f"  saved {out} ({len(images)} frames, {os.path.getsize(out) / 1e6:.1f} MB)")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist")
    ap.add_argument("--only", help="build just this site name")
    ap.add_argument("--url", help="override the site's URL (for testing)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    failed, built = [], 0
    for site in SITES:
        if a.only and site["name"] != a.only:
            continue
        if a.url:
            site = {**site, "url": a.url}
        if "REPLACE-ME" in site["url"]:
            print(f"Skipping {site['name']}: set its URL in SITES first")
            continue
        try:
            build(site, a.out)
            built += 1
        except Exception as e:
            print(f"  [{site['name']}] FAILED: {e}")
            failed.append(site["name"])
    if not built and not failed:
        print("Nothing to record: fill in the URLs in SITES")
    if failed:
        raise SystemExit(f"Failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
