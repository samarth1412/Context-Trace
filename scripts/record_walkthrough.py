"""Capture the local Atlas UI and real SDK results in a 30-second silent MP4."""

import html
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

from contexttrace.quickstart import run_example
from contexttrace.verify.ci import compare_for_ci

DOCS = Path(__file__).resolve().parents[1] / "docs"
DEST = DOCS / "assets/demos/atlas-walkthrough.mp4"
CAPTIONS = [
    "A returns assistant still says “30 days.” What happened to the eligibility rule?",
    "The answer still scores 100%. Only three of four required items survived.",
    "Reranking kept the clause. Compression dropped “The item must be unused.”",
    "The repair keeps both lines of the eligibility FAQ during compression.",
    "A fresh run retains all four items. Answer support stays at 100%.",
    "Run the same checks in CI. The regression blocks and the repair passes.",
]


def terminal(work):
    run_example(work)
    parts = []
    for name in ("candidate", "fixed"):
        result = compare_for_ci(work / "baseline.json", work / f"{name}.json")
        status = result["status"]
        requirements = result["requirements"]
        parts.append(
            f"<p>$ contexttrace compare baseline.json {name}.json --ci</p>"
            f'<b class="{status}">{status.upper()}</b> &nbsp;'
            f"{result['answer_support']['after']:.0%} support &nbsp; · &nbsp; "
            f"{requirements['retained']}/{requirements['expected']} required items kept"
        )
    return (
        """
    <style>
      body{margin:0;min-height:100vh;background:linear-gradient(130deg,#f9faff,#e8e5ff);display:grid;place-items:center;
      font:24px/1.6 monospace;color:#d1d2ee}
      section{background:#18192c;border-radius:24px;padding:42px 65px;width:1040px;box-shadow:0 22px 45px #34279029}
      h1{color:#fff;font:650 35px system-ui;letter-spacing:-1px;margin:0}
      p{color:#fff;margin:40px 0 8px}
      .block{color:#ff96a6}.pass{color:#6fe2b0}small{color:#b8abff;font:20px system-ui;display:block;margin-top:35px}
    </style><section><h1>ContextTrace &nbsp; / &nbsp; Atlas returns</h1>
    """
        + "".join(parts)
        + "<small>Reproduce locally with &nbsp; <code>contexttrace quickstart</code></small></section>"
    )


def capture(work):
    with sync_playwright() as api:
        browser = api.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(
            viewport={"width": 1440, "height": 810},
            offline=True,
            reduced_motion="reduce",
        )
        page.set_default_timeout(4000)
        page.set_content("""
        <style>
        body{margin:0;background:#191a2b;color:white;font:550 25px system-ui}
        iframe{display:block;width:1440px;height:704px;border:0}
        footer{height:101px;display:flex;align-items:center;gap:28px;padding:0 62px}
        b{font:22px monospace;color:#bcafff;padding-right:26px;border-right:1px solid #4a4b67}
        </style>
        <iframe></iframe><footer><b></b><span></span></footer>
        """)
        frame = page.frames[1]

        def shot(index):
            page.locator("footer b").evaluate(
                "(e,t)=>e.textContent=t", f"0{index + 1} / 06"
            )
            page.locator("footer span").evaluate(
                "(e,t)=>e.textContent=t", CAPTIONS[index]
            )
            page.screenshot(path=work / f"{index}.png", animations="disabled")

        frame.set_content((DOCS / "index.html").read_text(encoding="utf-8"))
        frame.add_style_tag(content=".hero .split{padding-block:54px}")
        shot(0)
        frame.goto("about:blank")
        frame.set_content((DOCS / "demo/index.html").read_text(encoding="utf-8"))
        frame.wait_for_selector("#plot .ribbon")
        assert frame.inner_text("#badge") == "Blocked"
        shot(1)
        frame.evaluate("window.scrollTo(0,document.querySelector('#chart').offsetTop-78)")
        assert frame.inner_text(".loss s") == "The item must be unused."
        shot(2)
        frame.evaluate("window.scrollTo(0,0)")
        frame.click("#fix")
        frame.wait_for_selector("#restore")
        shot(3)
        frame.click("#restore")
        assert frame.inner_text("#badge") == "Passed"
        shot(4)
        frame.goto("about:blank")
        frame.set_content(
            "<!doctype html><html><body>" + terminal(work) + "</body></html>"
        )
        shot(5)
        browser.close()


def build():
    with TemporaryDirectory() as directory:
        work = Path(directory)
        capture(work)
        # Hold each browser state for five seconds. A slim playback bar tracks elapsed time.
        graph = (
            "[0:v]fps=24,format=yuv420p[base];"
            "color=c=0x927fff:s=1440x6:r=24:d=30[bar];"
            "[base][bar]overlay=x=-W+W*t/30:y=804:shortest=1"
        )
        video = work / "atlas.mp4"
        subprocess.run(
            [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-v",
                "error",
                "-framerate",
                "1/5",
                "-i",
                str(work / "%d.png"),
                "-filter_complex",
                graph,
                "-c:v",
                "libx264",
                "-threads",
                "4",
                "-crf",
                "16",
                "-movflags",
                "+faststart",
                str(video),
            ],
            check=True,
        )
        DEST.write_bytes(video.read_bytes())
        cues = [
            f"00:00:{i * 5:02d}.000 --> 00:00:{(i + 1) * 5:02d}.000\n{html.escape(text, quote=False)}"
            for i, text in enumerate(CAPTIONS)
        ]
        DEST.with_suffix(".vtt").write_text(
            "WEBVTT\n\n" + "\n\n".join(cues) + "\n", encoding="utf-8"
        )
        print(DEST)


if __name__ == "__main__":
    build()
