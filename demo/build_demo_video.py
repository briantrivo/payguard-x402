"""Build a polished 1920x1080 ~2-minute narrated Hackathon demo video for PayGuard x402.

Captures genuine live screenshots from a running PayGuard x402 server connected to
Solana Devnet & HashKey Chain Testnet via Playwright, narrates with edge_tts,
composites crisp 1080p presentation frames via Pillow, and encodes H.264 MP4 via ffmpeg.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from server import PayGuardState, create_server  # noqa: E402

DEMO_DIR = ROOT / "demo"
FRAMES_DIR = DEMO_DIR / "frames"
AUDIO_DIR = DEMO_DIR / "audio"
OUTPUT_MP4 = DEMO_DIR / "payguard_x402_demo_1080p.mp4"

VOICE = "en-US-AndrewNeural"
W, H = 1920, 1080

SCENES = [
    {
        "id": "01_intro",
        "tag": "01 / 06  •  THE PROBLEM & PAYGUARD X402",
        "title": "PayGuard x402: Non-Custodial Spending Firewall for AI Agents",
        "subtitle": "Safe autonomous HTTP 402 micropayments with live Solana Devnet & HashKey Chain Testnet telemetry.",
        "narration": (
            "Autonomous AI agents can now pay APIs, data feeds, and GPU nodes machine-to-machine "
            "using HTTP 402 stablecoin micropayments. But no human or business can safely hand an AI agent "
            "an unlimited hot wallet. One prompt injection or runaway loop can drain the treasury in seconds. "
            "Meet PayGuard x402: a non-custodial spending policy firewall connecting live to Solana Devnet "
            "and HashKey Chain Testnet."
        ),
    },
    {
        "id": "02_settled",
        "tag": "02 / 06  •  END-TO-END HTTP 402 SETTLEMENT",
        "title": "Approved Agent Payments: HTTP 402 → Policy Check → Live Slot Anchor → 200 OK",
        "subtitle": "Market Alpha (0.25 USDC) and GPU Inference (0.40 USDC) pass guardrails & settle automatically.",
        "narration": (
            "Let's see PayGuard x402 in action. When our AI agent requests the Market Alpha feed for 0.25 USDC "
            "and a GPU inference node for 0.40 USDC, each merchant replies with a genuine HTTP 402 challenge header. "
            "PayGuard checks the per-transaction cap, 24-hour budget, allowlist, and rate limit, anchors the receipt "
            "to the live Solana Devnet slot, and delivers HTTP 200 data — updating the cryptographic audit ledger in real time."
        ),
    },
    {
        "id": "03_blocked",
        "tag": "03 / 06  •  STOPPING OVERRUNS & PROMPT INJECTION",
        "title": "Real-Time Threat Defense: Over-Cap & Prompt-Injected Drainer Blocked",
        "subtitle": "2.50 USDC invoice blocked by Per-TX Cap; evil-drainer.xyz blocked by Domain Allowlist.",
        "narration": (
            "Now let's attack the agent. First, an overpriced 2.50 USDC invoice exceeds our 0.50 USDC per-transaction cap "
            "and is instantly blocked. Next, a prompt-injected malicious endpoint at evil-drainer.xyz tries to steal "
            "just 0.10 USDC — well under the cap — yet PayGuard blocks it immediately via the merchant domain allowlist. "
            "Zero funds leave the wallet."
        ),
    },
    {
        "id": "04_forged_freeze",
        "tag": "04 / 06  •  FORGED HEADER DEFENSE & KILL SWITCH",
        "title": "Strict X-PAYMENT Verifier + 1-Click Emergency Freeze Switch",
        "subtitle": "Spoofed X-PAYMENT signatures return HTTP 402; Emergency Freeze halts all outbound agent spend.",
        "narration": (
            "Security goes both ways. If an attacker sends a forged X-PAYMENT signature directly to a protected merchant, "
            "the merchant verifier rejects it with HTTP 402 and issues a fresh nonce challenge. "
            "And whenever a human operator spots unusual behavior, one click on Emergency Freeze flips the kill switch "
            "and freezes every outbound agent payment immediately."
        ),
    },
    {
        "id": "05_dual_rail",
        "tag": "05 / 06  •  MULTI-CHAIN AGENT-TO-AGENT SETTLEMENT",
        "title": "Live Dual-Rail Settlement: Switching to HashKey Chain Testnet (Chain ID 133)",
        "subtitle": "Fetches live block height from testnet.hsk.xyz and settles 0x-prefixed USDT receipts.",
        "narration": (
            "PayGuard x402 is chain-agnostic by design. With a single click, operators can switch the settlement rail "
            "from Solana Devnet USDC to HashKey Chain Testnet USDT on Chain ID 133. "
            "The dashboard queries testnet.hsk.xyz live for current block height and latency, switches to the EVM x402 protocol, "
            "and anchors approved agent receipts with 0x hashes directly to the HashKey Chain explorer."
        ),
    },
    {
        "id": "06_outro",
        "tag": "06 / 06  •  OPEN SOURCE, ZERO DEPENDENCIES, 10/10 TESTS PASSING",
        "title": "Try the Live Browser Sandbox or Run Locally in 10 Seconds",
        "subtitle": "github.com/briantrivo/payguard-x402  •  briantrivo.github.io/payguard-x402",
        "narration": (
            "PayGuard x402 ships with zero required Python dependencies, a real HTTP 402 AI agent client, "
            "ten passing automated unit and end-to-end HTTP tests, and a live zero-setup browser sandbox "
            "connected directly to Solana Devnet and HashKey Chain Testnet. "
            "Try the live demo today at briantrivo.github.io/payguard-x402. Thank you for watching!"
        ),
    },
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def capture_live_screenshots(base_url: str) -> dict[str, Path]:
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    shots: dict[str, Path] = {}
    with sync_playwright() as p:
        browser = None
        for ch in ("chrome", "msedge", None):
            try:
                browser = p.chromium.launch(headless=True, **({"channel": ch} if ch else {}))
                break
            except Exception:
                continue
        if browser is None:
            raise RuntimeError("No Chromium/Chrome/Edge browser available for Playwright.")
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.25)
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_timeout(1400)

        # Scene 1: Fresh dashboard with live Solana Devnet telemetry
        p1 = FRAMES_DIR / "raw_01_intro.png"
        page.screenshot(path=str(p1), full_page=False)
        shots["01_intro"] = p1

        # Scene 2: Run 2 approved agent payments
        page.locator("button.sim-btn").nth(0).click()
        page.wait_for_timeout(900)
        page.locator("button.sim-btn").nth(1).click()
        page.wait_for_timeout(900)
        p2 = FRAMES_DIR / "raw_02_settled.png"
        page.screenshot(path=str(p2), full_page=False)
        shots["02_settled"] = p2

        # Scene 3: Run Over-Cap + Malicious Drainer blocks
        page.locator("button.sim-btn").nth(2).click()
        page.wait_for_timeout(800)
        page.locator("button.sim-btn").nth(3).click()
        page.wait_for_timeout(900)
        page.evaluate("window.scrollTo(0, 220)")
        page.wait_for_timeout(400)
        p3 = FRAMES_DIR / "raw_03_blocked.png"
        page.screenshot(path=str(p3), full_page=False)
        shots["03_blocked"] = p3

        # Scene 4: Forged X-PAYMENT header + Emergency Freeze
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        page.locator("button.sim-btn").nth(4).click()
        page.wait_for_timeout(800)
        page.locator("#freezeBtn").click()
        page.wait_for_timeout(700)
        p4 = FRAMES_DIR / "raw_04_forged_freeze.png"
        page.screenshot(path=str(p4), full_page=False)
        shots["04_forged_freeze"] = p4

        # Scene 5: Unfreeze -> Switch to HashKey Chain Testnet -> Settle 0x payment
        page.locator("#freezeBtn").click()
        page.wait_for_timeout(600)
        page.locator("#tab-hsk").click()
        page.wait_for_timeout(1500)
        page.locator("button.sim-btn").nth(0).click()
        page.wait_for_timeout(1000)
        p5 = FRAMES_DIR / "raw_05_dual_rail.png"
        page.screenshot(path=str(p5), full_page=False)
        shots["05_dual_rail"] = p5

        browser.close()
    return shots


def compose_slide(scene: dict[str, str], screenshot_path: Path | None, out_path: Path) -> None:
    img = Image.new("RGB", (W, H), (9, 12, 22))
    draw = ImageDraw.Draw(img)

    # Top header bar
    draw.rectangle([0, 0, W, 118], fill=(15, 20, 36))
    draw.line([0, 118, W, 118], fill=(38, 49, 82), width=2)

    f_tag = load_font(20, bold=True)
    f_title = load_font(34, bold=True)
    f_sub = load_font(22, bold=False)
    f_big = load_font(48, bold=True)
    f_med = load_font(28, bold=True)
    f_mono = load_font(23, bold=False)

    draw.text((54, 18), scene["tag"], fill=(20, 241, 149), font=f_tag)
    draw.text((54, 52), scene["title"], fill=(238, 242, 255), font=f_title)

    if screenshot_path and screenshot_path.exists():
        shot = Image.open(screenshot_path).convert("RGB")
        # Fit nicely inside [54, 136, W-54, H-114]
        max_w = W - 108
        max_h = H - 252
        scale = min(max_w / shot.width, max_h / shot.height)
        nw, nh = int(shot.width * scale), int(shot.height * scale)
        shot_resized = shot.resize((nw, nh), Image.Resampling.LANCZOS)
        x0 = (W - nw) // 2
        y0 = 136 + (max_h - nh) // 2
        # Subtle glow border
        draw.rounded_rectangle([x0 - 4, y0 - 4, x0 + nw + 4, y0 + nh + 4], radius=14, outline=(153, 69, 255), width=3)
        img.paste(shot_resized, (x0, y0))
    else:
        # Scene 6 Outro architecture & verification card
        draw.rounded_rectangle([80, 160, W - 80, H - 140], radius=24, fill=(19, 24, 41), outline=(36, 45, 74), width=3)
        draw.text((130, 205), "PayGuard x402 — Ready for Production Agentic Payments", fill=(20, 241, 149), font=f_big)

        bullets = [
            "1. Dual-Rail Live Testnets: Solana Devnet (USDC) + HashKey Chain Testnet (USDT, ID 133)",
            "2. Six Deterministic Guardrails: Per-TX Cap, 24h Budget, Allowlist, Loop Guard, Nonce, Kill Switch",
            "3. Genuine HTTP 402 Merchant Gateway with Strict X-PAYMENT Forged-Header Rejection",
            "4. Zero External Dependencies (Python 3.10+)  •  10 / 10 Automated Unit & HTTP E2E Tests PASSED",
            "5. Live Interactive Browser Sandbox (Direct Browser RPC Calls, Zero Setup)",
        ]
        y = 305
        for b in bullets:
            draw.rounded_rectangle([130, y, W - 130, y + 66], radius=12, fill=(12, 17, 32), outline=(45, 58, 96), width=2)
            draw.text((158, y + 17), b, fill=(232, 238, 255), font=f_med)
            y += 84

        draw.rounded_rectangle([130, 748, W - 130, 888], radius=16, fill=(24, 18, 48), outline=(153, 69, 255), width=3)
        draw.text((160, 772), "GitHub Repo:   https://github.com/briantrivo/payguard-x402", fill=(238, 242, 255), font=f_mono)
        draw.text((160, 822), "Live Sandbox:  https://briantrivo.github.io/payguard-x402/", fill=(20, 241, 149), font=f_mono)

    # Bottom subtitle bar
    draw.rectangle([0, H - 96, W, H], fill=(13, 18, 33))
    draw.line([0, H - 96, W, H - 96], fill=(38, 49, 82), width=2)
    draw.text((54, H - 64), scene["subtitle"], fill=(215, 224, 248), font=f_sub)

    img.save(out_path)


async def generate_audio_segments() -> dict[str, Path]:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for sc in SCENES:
        out_mp3 = AUDIO_DIR / f"{sc['id']}.mp3"
        comm = edge_tts.Communicate(sc["narration"], VOICE, rate="+3%")
        await comm.save(str(out_mp3))
        paths[sc["id"]] = out_mp3
    return paths


def probe_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


def render_video(slide_paths: dict[str, Path], audio_paths: dict[str, Path]) -> dict[str, float]:
    segment_mp4s: list[Path] = []
    durations: dict[str, float] = {}
    for sc in SCENES:
        sid = sc["id"]
        dur = probe_duration(audio_paths[sid]) + 0.65
        durations[sid] = round(dur, 2)
        seg = FRAMES_DIR / f"seg_{sid}.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loop",
                "1",
                "-i",
                str(slide_paths[sid]),
                "-i",
                str(audio_paths[sid]),
                "-c:v",
                "libx264",
                "-tune",
                "stillimage",
                "-r",
                "30",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-t",
                f"{dur:.2f}",
                "-shortest",
                str(seg),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        segment_mp4s.append(seg)

    concat_txt = FRAMES_DIR / "concat.txt"
    concat_txt.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in segment_mp4s),
        encoding="utf-8",
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(OUTPUT_MP4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return durations


def main() -> None:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    state = PayGuardState(enable_live_devnet=True)
    srv = create_server("127.0.0.1", 0, state=state)
    port = srv.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    time.sleep(0.4)

    try:
        print("1. Capturing live Playwright screenshots against real Solana Devnet & HashKey Testnet...")
        shots = capture_live_screenshots(base_url)
    finally:
        srv.shutdown()
        srv.server_close()

    print("2. Compositing 1920x1080 presentation slides...")
    slides: dict[str, Path] = {}
    for sc in SCENES:
        sid = sc["id"]
        out_slide = FRAMES_DIR / f"slide_{sid}.png"
        compose_slide(sc, shots.get(sid), out_slide)
        slides[sid] = out_slide

    print("3. Generating English voiceover tracks with edge_tts...")
    audio_paths = asyncio.run(generate_audio_segments())

    print("4. Rendering 1080p MP4 with ffmpeg...")
    durations = render_video(slides, audio_paths)
    total_dur = probe_duration(OUTPUT_MP4)
    size_mb = round(OUTPUT_MP4.stat().st_size / (1024 * 1024), 2)
    print(
        json.dumps(
            {
                "output": str(OUTPUT_MP4),
                "total_duration_sec": round(total_dur, 2),
                "size_mb": size_mb,
                "scene_durations": durations,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
