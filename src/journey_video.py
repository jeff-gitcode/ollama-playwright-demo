"""Record a scripted user journey as video and connect it to live evidence surfaces."""

from __future__ import annotations

import asyncio
import json
import os
import re
import wave
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tests" / "e2e") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests" / "e2e"))

from playwright.sync_api import expect, sync_playwright  # noqa: E402

from pages.cart_page import CartPage  # noqa: E402
from pages.checkout_page import CheckoutPage  # noqa: E402
from pages.inventory_page import InventoryPage  # noqa: E402
from pages.login_page import LoginPage  # noqa: E402

SAUCEDEMO_URL = "https://www.saucedemo.com/"


@dataclass
class JourneyStep:
    index: int
    name: str
    started_at: float
    duration_s: float
    result: str
    detail: str = ""
    screenshot: str | None = None


@dataclass
class JourneyRecord:
    started_at_utc: str
    duration_s: float
    steps: list[JourneyStep] = field(default_factory=list)
    video_path: str | None = None
    trace_path: str | None = None
    screenshots_dir: str | None = None


@dataclass
class SurfaceResult:
    name: str
    url: str
    ok: bool
    title: str = ""
    detail: str = ""
    screenshot: str | None = None
    started_at: float = 0.0
    duration_s: float = 0.0


def run_recorded_journey(
    out_dir: Path, headless: bool = True, step_pause_s: float = 0.0
) -> JourneyRecord:
    """Execute UJ-001…UJ-004 with assertions inside a recorded Chromium context."""
    out_dir = Path(out_dir)
    shots = out_dir / "screenshots"
    video_dir = out_dir / "video"
    for d in (shots, video_dir):
        d.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    started_utc = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    steps: list[JourneyStep] = []
    state: dict = {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(
            base_url=SAUCEDEMO_URL,
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(video_dir),
            record_video_size={"width": 1280, "height": 720},
        )
        trace_path = out_dir / "journey-trace.zip"
        context.tracing.start(screenshots=True, snapshots=True, sources=False)
        page = context.new_page()
        page.set_default_timeout(20000)

        def step(name: str, action) -> None:
            t0 = time.perf_counter()
            detail = action()
            dt = round(time.perf_counter() - t0, 2)
            shot = shots / f"{len(steps) + 1:02d}-{name}.png"
            page.screenshot(path=str(shot), animations="disabled")
            steps.append(
                JourneyStep(
                    index=len(steps) + 1,
                    name=name,
                    started_at=round(t0 - started, 1),
                    duration_s=dt,
                    result="PASS",
                    detail=str(detail or ""),
                    screenshot=str(shot),
                )
            )
            print(f"[journey +{t0 - started:5.1f}s] {name}: {detail}")
            if step_pause_s > 0:
                page.wait_for_timeout(int(step_pause_s * 1000))

        login = LoginPage(page)
        inventory = InventoryPage(page)

        def _form():
            login.open()
            login.expect_form_visible()
            state["creds"] = login.demo_credentials()
            assert state["creds"]["usernames"] and state["creds"]["password"]
            return "form visible; demo credentials read from page"

        step("UJ-001 login form and page credentials", _form)

        def _login():
            state["inventory"] = login.login_with_demo_user()
            state["inventory"].expect_loaded()
            return "logged in; inventory loaded (Products, 6 items)"

        step("UJ-001 login submit", _login)

        def _sort():
            inv = state["inventory"]
            inv.sort_by("lohi")
            prices = inv.wait_for_sorted_prices()
            assert prices == sorted(prices) and len(prices) == 6
            state["prices_sorted"] = prices
            return f"prices ascending: {prices}"

        step("UJ-002 sort: Price low to high", _sort)

        def _add():
            inv = state["inventory"]
            added = inv.add_first_products(2)
            assert len(added) == 2
            expect(inv.cart_badge).to_have_text("2")
            state["added"] = added
            return "added: " + ", ".join(f"{a['name']} (${a['price']})" for a in added)

        step("UJ-003 add first two products", _add)

        def _cart():
            inv = state["inventory"]
            cart: CartPage = inv.open_cart()
            cart.expect_loaded()
            cart.expect_item_count(2)
            added = state["added"]
            assert cart.names() == [a["name"] for a in added]
            assert cart.prices() == [a["price"] for a in added]
            state["cart"] = cart
            return f"cart has 2 items: {cart.prices()}"

        step("UJ-003 cart count and prices match", _cart)

        def _checkout():
            cart: CartPage = state["cart"]
            checkout: CheckoutPage = cart.checkout()
            checkout.submit_info("Test", "User", "10001")
            checkout.expect_summary()
            added = state["added"]
            expected = round(sum(a["price"] for a in added), 2)
            assert checkout.item_total() == expected
            assert checkout.total() == round(checkout.item_total() + checkout.tax(), 2)
            state["checkout"] = checkout
            return (
                f"Item total ${checkout.item_total():.2f} == sum of item prices; "
                f"Total ${checkout.total():.2f} == Item total + Tax ${checkout.tax():.2f}"
            )

        step("UJ-004 checkout totals match cart", _checkout)

        def _finish():
            checkout: CheckoutPage = state["checkout"]
            checkout.finish()
            checkout.expect_complete()
            return "order confirmation: Thank you for your order!"

        step("UJ-004 finish order", _finish)

        context.tracing.stop(path=str(trace_path))
        video = page.video
        context.close()
        browser.close()
        video_path = Path(video.path())
        browser.close() if False else None

    duration = round(time.perf_counter() - started, 2)
    record = JourneyRecord(
        started_at_utc=started_utc,
        duration_s=duration,
        steps=steps,
        video_path=str(video_path),
        trace_path=str(trace_path),
        screenshots_dir=str(shots),
    )
    (out_dir / "journey-steps.json").write_text(
        json.dumps(
            {"started_at_utc": started_utc, "duration_s": duration, "steps": [asdict(s) for s in steps]},
            indent=2,
        ),
        encoding="utf-8",
    )
    return record


def run_recorded_journey_in_thread(out_dir: Path, headless: bool = True) -> JourneyRecord:
    """Run :func:`run_recorded_journey` in a worker thread.

    The Playwright sync API refuses to start inside a running asyncio loop; pytest
    plugins (pytest-playwright) may have one active in the test thread, so tests
    should call this wrapper.
    """
    result: dict = {}

    def _target() -> None:
        try:
            result["record"] = run_recorded_journey(out_dir, headless=headless)
        except BaseException as exc:  # noqa: BLE001
            result["error"] = exc

    thread = threading.Thread(target=_target, name="journey-video-recorder")
    thread.start()
    thread.join()
    if "error" in result:
        raise result["error"]
    return result["record"]


# --------------------------------------------------------------------------- #
# Live evidence surfaces
# --------------------------------------------------------------------------- #

def _http_ok(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


class _Service:
    """Background process for a local evidence dashboard."""

    def __init__(
        self,
        name: str,
        url: str,
        cmd: list[str],
        health_url: str,
        env: dict[str, str] | None = None,
    ) -> None:
        self.name = name
        self.url = url
        self.cmd = cmd
        self.health_url = health_url
        self.env = env
        self.proc: subprocess.Popen | None = None

    def ensure(self, timeout_s: float = 90.0) -> bool:
        if _http_ok(self.health_url):
            return True
        env = os.environ.copy()
        if self.env:
            env.update(self.env)
        self.proc = subprocess.Popen(
            self.cmd,
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=env,
        )
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if _http_ok(self.health_url):
                return True
            time.sleep(1)
        return False

    def stop(self) -> None:
        if self.proc is not None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except Exception:
                pass
            try:
                self.proc.wait(timeout=5)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
            self.proc = None


def _tour_wait(page, text: str, timeout: int = 25000) -> None:
    page.get_by_text(text).first.wait_for(timeout=timeout)


def _surface_streamlit(page, url: str) -> str:
    page.goto(url, wait_until="domcontentloaded")
    _tour_wait(page, "UI Journey Tester", 30000)
    page.get_by_role("tab", name="Verify a run").click()
    _tour_wait(page, "Verification checks", 15000)
    return "Streamlit: Verify a run tab with checks and step table"


def _surface_gradio(page, url: str) -> str:
    page.goto(url, wait_until="domcontentloaded")
    _tour_wait(page, "UI Journey Tester", 30000)
    page.get_by_role("tab", name="Verify a run").click()
    page.get_by_role("button", name="Verify").click()
    _tour_wait(page, "Verification checks", 20000)
    return "Gradio: Verify a run tab with checks and step table"


def _surface_allure(page, url: str) -> str:
    page.goto(url, wait_until="domcontentloaded")
    _tour_wait(page, "Allure Report", 20000)
    page.wait_for_timeout(1500)
    return f"Allure 3 report loaded: {page.title()}"


def _surface_grafana(page, url: str) -> str:
    page.goto(url, wait_until="domcontentloaded")
    _tour_wait(page, "Total journey runs", 30000)
    page.wait_for_timeout(2500)
    return "Grafana dashboard UI Journey Evidence loaded"


def _surface_phoenix(page, url: str) -> str:
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(2500)
    return f"Phoenix UI loaded: {page.title()}"


def _surface_prometheus(page, url: str) -> str:
    page.goto(url, wait_until="domcontentloaded")
    expect(page).to_have_title(re.compile(r"Prometheus"), timeout=25000)
    page.wait_for_timeout(2000)
    return "Prometheus query journey_runs_total loaded"


def _surface_pages(page, url: str) -> str:
    page.goto(url, wait_until="domcontentloaded")
    _tour_wait(page, "Allure Report", 25000)
    page.wait_for_timeout(1200)
    return f"GitHub Pages Allure report loaded: {page.title()}"


def _surface_actions(page, url: str) -> str:
    page.goto(url, wait_until="domcontentloaded")
    expect(page).to_have_title(re.compile(r"Actions|Workflow|GitHub"), timeout=25000)
    page.wait_for_timeout(2000)
    return "GitHub Actions workflow runs page loaded"


def _dwell(page, seconds: float) -> None:
    """Scroll through the page for the requested time so the video shows its content."""
    if seconds <= 0:
        return
    end = time.monotonic() + seconds
    direction = 1
    while time.monotonic() < end:
        page.mouse.wheel(0, 380 * direction)
        remaining = end - time.monotonic()
        page.wait_for_timeout(int(max(0.0, min(1.2, remaining)) * 1000))
        if direction == 1 and page.evaluate("window.scrollY + window.innerHeight >= document.body.scrollHeight - 4"):
            page.mouse.wheel(0, -100000)
        elif direction == -1:
            direction = 1


def record_evidence_tour(
    out_dir: Path,
    services: list[_Service] | None = None,
    headless: bool = True,
    dwell_s: float = 0.0,
) -> tuple[list[SurfaceResult], str | None]:
    """Visit every live evidence surface in one recorded browser context."""
    out_dir = Path(out_dir)
    shots = out_dir / "tour-screenshots"
    video_dir = out_dir / "tour-video"
    for d in (shots, video_dir):
        d.mkdir(parents=True, exist_ok=True)

    for svc in services or []:
        svc.ensure()

    surfaces = [
        ("streamlit", "http://127.0.0.1:8511/", _surface_streamlit),
        ("gradio", "http://127.0.0.1:7860/", _surface_gradio),
        ("allure-local", "http://127.0.0.1:8099/allure-report/index.html", _surface_allure),
        ("grafana", "http://127.0.0.1:3300/d/journey-evidence?orgId=1&from=now-7d&to=now&kiosk", _surface_grafana),
        ("prometheus", "http://127.0.0.1:9190/graph?g0.expr=journey_runs_total&g0.tab=0", _surface_prometheus),
        ("phoenix", "http://127.0.0.1:6006/", _surface_phoenix),
        ("github-pages", "https://jeff-gitcode.github.io/ollama-playwright-demo/", _surface_pages),
        ("github-actions", "https://github.com/jeff-gitcode/ollama-playwright-demo/actions", _surface_actions),
    ]
    results: list[SurfaceResult] = []
    tour_start = time.perf_counter()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(video_dir),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()
        page.set_default_timeout(20000)
        for index, (name, url, handler) in enumerate(surfaces, 1):
            t0 = time.perf_counter()
            shot = shots / f"{index:02d}-{name}.png"
            try:
                detail = handler(page, url)
                page.screenshot(path=str(shot), animations="disabled")
                _dwell(page, dwell_s)
                res = SurfaceResult(
                    name=name,
                    url=url,
                    ok=True,
                    title=page.title(),
                    detail=detail,
                    screenshot=str(shot),
                    started_at=round(t0 - tour_start, 2),
                    duration_s=round(time.perf_counter() - t0, 2),
                )
            except Exception as exc:  # noqa: BLE001
                try:
                    page.screenshot(path=str(shot), animations="disabled")
                    shot_path: str | None = str(shot)
                except Exception:
                    shot_path = None
                res = SurfaceResult(
                    name=name,
                    url=url,
                    ok=False,
                    title="",
                    detail=f"{type(exc).__name__}: {str(exc).splitlines()[0][:160]}",
                    screenshot=shot_path,
                    started_at=round(t0 - tour_start, 2),
                    duration_s=round(time.perf_counter() - t0, 2),
                )
            print(f"[tour] {name}: {'OK' if res.ok else 'FAIL'} ({time.perf_counter() - t0:.1f}s) {res.detail[:90]}")
            results.append(res)
        video = page.video
        context.close()
        browser.close()
        video_path = Path(video.path())
    return results, str(video_path)


def record_live_agent_journey(
    out_dir: Path,
    streamlit_url: str = "http://127.0.0.1:8511/",
    scenario: str = "login_demo.md",
    headless: bool = True,
    poll_s: float = 2.0,
    max_wait_s: float = 600.0,
    screenshot_interval_s: float = 10.0,
) -> tuple[dict, str]:
    """Drive the Streamlit Run journey tab for a live LLM agent run and record it.

    The Streamlit server must already be running (the orchestrator starts it with
    PHOENIX_COLLECTOR_ENDPOINT so the agent subprocess exports traces to Phoenix).
    """
    out_dir = Path(out_dir)
    shots = out_dir / "live-screenshots"
    video_dir = out_dir / "live-video"
    for d in (shots, video_dir):
        d.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    screenshots: list[str] = []
    body = ""
    finished = False
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(video_dir),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()
        page.set_default_timeout(30000)
        page.goto(streamlit_url, wait_until="domcontentloaded")
        page.get_by_text("UI Journey Tester").first.wait_for(timeout=40000)
        page.get_by_role("combobox").first.click()
        page.get_by_role("option", name=scenario).click()
        page.wait_for_timeout(800)
        if not page.get_by_label("Headless browser").is_checked():
            page.locator("label", has_text="Headless browser").click()
        page.get_by_role("button", name="Run journey").click()
        next_shot = time.perf_counter()
        index = 0
        while time.perf_counter() - started < max_wait_s:
            try:
                body = page.locator("body").inner_text(timeout=2500)
            except Exception:
                pass
            elapsed = time.perf_counter() - started
            # Follow the growing log so the recording shows every detail.
            try:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            except Exception:
                pass
            if elapsed >= next_shot - started:
                index += 1
                shot = shots / f"live-{index:02d}.png"
                try:
                    page.screenshot(path=str(shot), animations="disabled")
                    screenshots.append(str(shot))
                except Exception:
                    pass
                next_shot = time.perf_counter() + screenshot_interval_s
            if "Journey finished" in body or "Latest run" in body:
                finished = True
                break
            page.wait_for_timeout(int(poll_s * 1000))
        page.wait_for_timeout(2500)
        final_shot = shots / "live-final.png"
        try:
            page.screenshot(path=str(final_shot), animations="disabled")
            screenshots.append(str(final_shot))
        except Exception:
            pass
        duration = round(time.perf_counter() - started, 2)
        video = page.video
        context.close()
        browser.close()
        video_path = Path(video.path())
    verdict = "UNKNOWN"
    if "RESULT: PASS" in body:
        verdict = "PASS"
    elif "RESULT: FAIL" in body or "timeout after" in body:
        verdict = "FAIL"
    info = {
        "scenario": scenario,
        "streamlit_url": streamlit_url,
        "finished": finished,
        "verdict": verdict,
        "duration_s": duration,
        "video_path": str(video_path),
        "screenshots": screenshots,
        "ok": bool(finished and verdict == "PASS"),
    }
    (out_dir / "live-agent.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info, str(video_path)


def record_summary_dwell(
    out_dir: Path, html_path: Path, seconds: float, headless: bool = True
) -> str:
    """Record a dwell clip scrolling through the summary evidence page."""
    video_dir = out_dir / "summary-video"
    video_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(video_dir),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()
        page.goto(Path(html_path).resolve().as_uri(), wait_until="domcontentloaded")
        page.wait_for_timeout(1500)
        _dwell(page, seconds)
        video = page.video
        context.close()
        browser.close()
        return str(Path(video.path()))


def video_duration_s(path: str | Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not Path(path).exists():
        return 0.0
    proc = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    try:
        return float(json.loads(proc.stdout)["format"]["duration"])
    except Exception:
        return 0.0


# --------------------------------------------------------------------------- #
# Video combination + verification
# --------------------------------------------------------------------------- #

def combine_videos(inputs: list[str], output: Path) -> Path:
    """Concatenate the recorded clips into one playable video."""
    output.parent.mkdir(parents=True, exist_ok=True)
    list_file = output.parent / "concat.txt"
    list_file.write_text("".join(f"file '{Path(p).resolve()}'\n" for p in inputs), encoding="utf-8")
    mp4 = output.with_suffix(".mp4")
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p", "-an", str(mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0 and mp4.exists() and mp4.stat().st_size > 0:
        return mp4
    # fallback: stream-copy webm concatenation
    webm = output.with_suffix(".webm")
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(webm)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0 and webm.exists() and webm.stat().st_size > 0:
        return webm
    raise RuntimeError(f"ffmpeg concat failed: {proc.stderr[-300:]}")


def _mean_brightness(img: Image.Image) -> float:
    stat = ImageStat.Stat(img.convert("RGB"))
    return sum(stat.mean) / 3.0


def verify_video(path: Path, frames_dir: Path | None = None) -> dict:
    """Verify duration/resolution and sample non-blank, distinct frames."""
    path = Path(path)
    result: dict = {"ok": False, "path": str(path), "errors": [], "frames": []}
    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    if not path.exists() or path.stat().st_size == 0:
        result["errors"].append("video missing or empty")
        return result
    if not ffprobe or not ffmpeg:
        result["errors"].append("ffmpeg/ffprobe not found")
        return result
    meta = subprocess.run(
        [
            ffprobe, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,codec_name",
            "-show_entries", "format=duration", "-of", "json", str(path),
        ],
        capture_output=True, text=True,
    )
    try:
        data = json.loads(meta.stdout)
        stream = data["streams"][0]
        duration = float(data["format"]["duration"])
        width, height, codec = stream["width"], stream["height"], stream["codec_name"]
    except Exception as exc:  # noqa: BLE001
        result["errors"].append(f"ffprobe parse failed: {exc}")
        return result
    result.update({"duration_s": round(duration, 2), "width": width, "height": height, "codec": codec, "size_bytes": path.stat().st_size})
    if duration < 2.0 or width != 1280 or height != 720:
        result["errors"].append(f"unexpected video metadata: duration={duration} size={width}x{height}")
    imgs: list[Image.Image] = []
    target_dir = Path(frames_dir) if frames_dir else path.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for label, frac in (("early", 0.1), ("middle", 0.5), ("late", 0.9)):
            at = max(0.0, duration * frac)
            out = Path(tmp) / f"{label}.png"
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", str(path), "-frames:v", "1", str(out)],
                capture_output=True, text=True,
            )
            if not out.exists():
                result["errors"].append(f"frame {label} not extracted")
                continue
            img = Image.open(out).convert("RGB")
            imgs.append(img)
            saved = target_dir / f"{path.stem}-frame-{label}.png"
            img.save(saved)
            bright = round(_mean_brightness(img), 1)
            result["frames"].append({"label": label, "at_s": round(at, 2), "brightness": bright, "saved": str(saved)})
            if bright < 3.0:
                result["errors"].append(f"frame {label} is blank (brightness {bright})")
    distinct = False
    if len(imgs) >= 2:
        distinct = all(
            ImageChops.difference(imgs[i], imgs[j]).getbbox() is not None
            for i in range(len(imgs))
            for j in range(i + 1, len(imgs))
        )
    result["distinct_frames"] = distinct
    if not distinct:
        result["errors"].append("sampled frames are not distinct")
    result["ok"] = not result["errors"]
    return result


# --------------------------------------------------------------------------- #
# Allure result for the video journey
# --------------------------------------------------------------------------- #

def _copy_attach(out_dir: Path, src: str | Path, name: str, mime: str, dest_name: str) -> dict | None:
    src = Path(src)
    if not src.exists():
        return None
    target = out_dir / dest_name
    shutil.copyfile(src, target)
    return {"name": name, "source": target.name, "type": mime}


def build_video_allure_result(
    record: JourneyRecord,
    tour: list[SurfaceResult],
    video_path: Path,
    video_ok: dict,
    manifest: dict,
    out_dir: Path,
    live_agent: dict | None = None,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    started_ms = int(time.time() * 1000) - int(record.duration_s * 1000)
    # Verdict is driven by the journey + video verification; surface results are
    # recorded individually in the manifest and as parameters.
    live_ok = (not live_agent) or bool(live_agent.get("ok"))
    status = "passed" if (video_ok.get("ok") and all(s.result == "PASS" for s in record.steps) and live_ok) else "failed"

    def _step_status(step: JourneyStep) -> str:
        return "passed" if step.result == "PASS" else "failed"

    steps = [
        {
            "name": s.name,
            "status": _step_status(s),
            "stage": "finished",
            "start": started_ms + int(s.started_at * 1000),
            "stop": started_ms + int((s.started_at + s.duration_s) * 1000),
            "steps": [],
            "attachments": [],
            "parameters": [],
        }
        for s in record.steps
    ]
    cursor_ms = started_ms + int(record.duration_s * 1000)
    if live_agent:
        live_ms = int(live_agent.get("duration_s", 0) * 1000)
        steps.append(
            {
                "name": f"Live LLM agent journey via Streamlit Run tab ({live_agent.get('scenario', '')})",
                "status": "passed" if live_agent.get("ok") else "failed",
                "stage": "finished",
                "start": cursor_ms,
                "stop": cursor_ms + live_ms,
                "steps": [],
                "attachments": [],
                "parameters": [],
            }
        )
        cursor_ms += live_ms
    for surf in tour:
        steps.append(
            {
                "name": f"Live evidence surface: {surf.name} — {surf.detail[:80]}",
                "status": "passed" if surf.ok else "failed",
                "stage": "finished",
                "start": cursor_ms,
                "stop": cursor_ms + 1000,
                "steps": [],
                "attachments": [],
                "parameters": [],
            }
        )
        cursor_ms += 1000
    attachments: list[dict] = []
    attach = _copy_attach(out_dir, video_path, "journey-evidence-video", "video/mp4", "journey-evidence-video.mp4")
    if attach:
        attachments.append(attach)
    attach = _copy_attach(out_dir, record.trace_path, "playwright-trace.zip", "application/zip", "journey-trace.zip")
    if attach:
        attachments.append(attach)
    for i, s in enumerate(record.steps, 1):
        if s.screenshot:
            attach = _copy_attach(out_dir, s.screenshot, f"step-{i:02d}-{s.name}.png", "image/png", f"step-{i:02d}.png")
            if attach:
                attachments.append(attach)
    if live_agent:
        for i, shot in enumerate(live_agent.get("screenshots", []), 1):
            attach = _copy_attach(out_dir, shot, f"live-{i:02d}.png", "image/png", f"live-{i:02d}.png")
            if attach:
                attachments.append(attach)
    for i, surf in enumerate(tour, 1):
        if surf.screenshot:
            attach = _copy_attach(out_dir, surf.screenshot, f"surface-{i:02d}-{surf.name}.png", "image/png", f"surface-{i:02d}-{surf.name}.png")
            if attach:
                attachments.append(attach)
    attach = _copy_attach(out_dir, video_path.parent / "evidence-manifest.json", "evidence-manifest.json", "application/json", "evidence-manifest.json")
    if attach:
        attachments.append(attach)
    for key in ("srt", "vtt"):
        sub = (manifest.get("video", {}).get("subtitles") or {}).get(key)
        if sub:
            attach = _copy_attach(out_dir, sub, f"subtitles.{key}", "text/plain", f"journey-evidence.{key}")
            if attach:
                attachments.append(attach)

    uid = str(uuid.uuid4())
    payload = {
        "uuid": uid,
        "historyId": "journey-evidence-video",
        "testCaseId": "journey-evidence-video",
        "name": "Journey evidence video — UJ-001…UJ-004 + live evidence surfaces",
        "fullName": "journeys.video_evidence",
        "status": status,
        "stage": "finished",
        "start": started_ms,
        "stop": started_ms + int(record.duration_s * 1000),
        "description": "Recorded scripted user journey connected to live evidence surfaces (Streamlit, Gradio, Allure 3, Grafana, Prometheus, Phoenix, GitHub Pages).",
        "steps": steps,
        "attachments": attachments,
        "labels": [
            {"name": "suite", "value": "user-journey-video"},
            {"name": "framework", "value": "ollama-playwright-demo"},
            {"name": "story", "value": "journey-evidence-video"},
        ],
        "parameters": [
            {"name": "video_duration_s", "value": str(video_ok.get("duration_s", ""))},
            {"name": "surfaces_ok", "value": f"{sum(1 for s in tour if s.ok)}/{len(tour)}"},
            {"name": "live_agent_ok", "value": str(bool(live_agent.get("ok"))) if live_agent else "skipped"},
            {"name": "video_ok", "value": str(bool(video_ok.get('ok')))},
        ],
    }
    (out_dir / f"{uid}-result.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


# --------------------------------------------------------------------------- #
# Subtitles and voice narration
# --------------------------------------------------------------------------- #

@dataclass
class Caption:
    start: float
    end: float
    text: str


def _srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_subtitles(captions: list[Caption], out_dir: Path, stem: str = "journey-evidence") -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    srt = out_dir / f"{stem}.srt"
    vtt = out_dir / f"{stem}.vtt"
    lines = []
    for i, c in enumerate(captions, 1):
        lines.append(f"{i}\n{_srt_time(c.start)} --> {_srt_time(c.end)}\n{c.text}\n")
    srt.write_text("\n".join(lines), encoding="utf-8")
    vlines = ["WEBVTT", ""]
    for c in captions:
        vlines.append(f"{_srt_time(c.start).replace(',', '.')} --> {_srt_time(c.end).replace(',', '.')}\n{c.text}\n")
    vtt.write_text("\n".join(vlines), encoding="utf-8")
    return srt, vtt


def _clean(text: str, limit: int = 110) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def build_captions(
    manifest: dict, clip_durations: list[float], pad_used: bool = False
) -> list[Caption]:
    """Build chapter/step captions aligned to the concatenated clip timeline."""
    caps: list[Caption] = []
    jd = clip_durations[0] if clip_durations else 0.0
    for step in manifest["journey"]["steps"]:
        start = max(0.0, float(step["started_at"]))
        end = min(jd, start + max(2.5, float(step["duration_s"]) + 5.0))
        text = f"{step['index']}. {step['name']} — {step['detail']}"
        caps.append(Caption(start, end, _clean(text)))

    idx = 1
    if manifest.get("live_agent"):
        ld = clip_durations[idx]; offset = sum(clip_durations[:idx]); idx += 1
        la = manifest["live_agent"]
        caps.append(Caption(offset + 0.5, offset + 7.0,
                            _clean(f"2. Live LLM agent journey — Streamlit Run tab ({la.get('scenario')})")))
        t = 25.0
        while t < ld - 8.0:
            caps.append(Caption(offset + t, offset + t + 6.0,
                                f"Agent working… {int(t)}s elapsed — watch the heartbeat and log"))
            t += 25.0
        caps.append(Caption(offset + max(0.0, ld - 7.0), offset + ld,
                            _clean(f"Live agent finished: RESULT: {la.get('verdict')} in {la.get('duration_s')}s")))

    if manifest.get("surfaces"):
        offset = sum(clip_durations[:idx]); idx += 1
        for s in manifest["surfaces"]:
            start = offset + float(s.get("started_at", 0.0))
            end = start + max(2.0, float(s.get("duration_s", 10.0)))
            status = "OK" if s.get("ok") else "FAILED"
            caps.append(Caption(start, end, _clean(f"3. Evidence surface: {s['name']} ({status}) — {s['detail']}")))

    if pad_used and len(clip_durations) > idx:
        offset = sum(clip_durations[:idx])
        caps.append(Caption(offset + 0.5, offset + max(2.0, clip_durations[idx] - 0.5),
                            "4. Summary of connected evidence — video, screenshots, trace, manifest and Allure report"))

    caps.sort(key=lambda c: c.start)
    for i, c in enumerate(caps):
        c.start = max(0.0, c.start)
        if i + 1 < len(caps):
            c.end = min(c.end, caps[i + 1].start - 0.05)
        if c.end <= c.start + 0.3:
            c.end = c.start + 0.3
    return caps


async def _synth_all(captions: list[Caption], voice: str, work: Path) -> None:
    import edge_tts

    sem = asyncio.Semaphore(4)

    async def one(i: int, text: str) -> None:
        async with sem:
            await edge_tts.Communicate(text, voice).save(str(work / f"cap-{i:03d}.mp3"))

    await asyncio.gather(*(one(i, c.text) for i, c in enumerate(captions)))


def synthesize_narration(
    captions: list[Caption],
    video_duration: float,
    out_dir: Path,
    voice: str = "en-US-AriaNeural",
) -> Path:
    """Synthesize speech per caption with edge-tts and assemble a timeline-aligned WAV."""
    out_dir = Path(out_dir)
    work = out_dir / "narration"
    work.mkdir(parents=True, exist_ok=True)
    asyncio.run(_synth_all(captions, voice, work))
    sample_rate = 24000
    timeline = bytearray()
    cursor = 0.0
    for i, cap in enumerate(captions):
        mp3 = work / f"cap-{i:03d}.mp3"
        wav = work / f"cap-{i:03d}.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", str(sample_rate),
                        "-sample_fmt", "s16", str(wav)], check=True)
        with wave.open(str(wav), "rb") as w:
            frames = w.readframes(w.getnframes())
            dur = w.getnframes() / float(w.getframerate())
        window = max(0.8, cap.end - cap.start)
        if dur > window:
            factor = min(2.0, dur / window)
            sped = work / f"cap-{i:03d}-fast.wav"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-filter:a", f"atempo={factor:.3f}",
                            str(sped)], check=True)
            with wave.open(str(sped), "rb") as w:
                frames = w.readframes(w.getnframes())
        start_samp = int(cap.start * sample_rate)
        cursor_samp = int(cursor * sample_rate)
        if start_samp > cursor_samp:
            timeline.extend(b"\x00\x00" * (start_samp - cursor_samp))
        timeline.extend(frames)
        cursor = max(cursor, len(timeline) / 2.0 / sample_rate)
    total_samp = int(video_duration * sample_rate)
    cur_samp = len(timeline) // 2
    if total_samp > cur_samp:
        timeline.extend(b"\x00\x00" * (total_samp - cur_samp))
    else:
        timeline = timeline[: total_samp * 2]
    narration = out_dir / "narration.wav"
    with wave.open(str(narration), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sample_rate)
        w.writeframes(bytes(timeline))
    return narration


def mux_narration_and_subtitles(
    video: Path, narration: Path, srt: Path, out_mp4: Path, work_dir: Path
) -> Path:
    """Burn the SRT into the video and add the narration audio track."""
    out_mp4 = Path(out_mp4)
    style = "FontName=DejaVu Sans,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=1,Shadow=0"
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-i", str(Path(video).resolve()),
        "-i", str(Path(narration).resolve()),
        "-vf", f"subtitles={srt.name}:force_style='{style}'",
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart",
        str(out_mp4.resolve()),
    ]
    proc = subprocess.run(cmd, cwd=str(Path(work_dir).resolve()), capture_output=True, text=True)
    if proc.returncode != 0 or not out_mp4.exists():
        raise RuntimeError(f"ffmpeg mux failed: {proc.stderr[-400:]}")
    return out_mp4


def audio_stream_info(path: str | Path) -> dict:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {"has_audio": False}
    proc = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=codec_name,sample_rate,channels", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    try:
        streams = json.loads(proc.stdout).get("streams") or []
        if streams:
            s = streams[0]
            return {"has_audio": True, "codec": s.get("codec_name"), "sample_rate": s.get("sample_rate"),
                    "channels": s.get("channels")}
    except Exception:
        pass
    return {"has_audio": False}
