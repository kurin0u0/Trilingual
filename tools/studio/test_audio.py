"""Play and record the offline voice test in Chromium. No microphone or external requests.

Optional test: install Python Playwright and Chromium, then run this script with
the original eSpeak NG .tgz as its argument. See docs/trilingual-v1/tdd-neon.md.
"""

import argparse
import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
from threading import Thread

# Tap the same sources that feed the browser output. Keep the actual destination,
# AudioContext, engine, event handling and playback clock in the loop.
RECORD = """
() => {
  const start = AudioBufferSourceNode.prototype.start;
  window.segments = [];
  const chunks = [];
  let tap, recorder;
  AudioBufferSourceNode.prototype.start = function(...args) {
    if (!tap) {
      tap = this.context.createMediaStreamDestination();
      recorder = new MediaRecorder(tap.stream, {mimeType: "audio/webm;codecs=opus"});
      recorder.ondataavailable = e => chunks.push(e.data);
      recorder.start();
    }
    this.connect(tap);
    const analyser = this.context.createAnalyser();
    this.connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    const segment = {seconds: this.buffer.duration, peak: 0};
    segments.push(segment);
    const timer = setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      for (const x of samples) segment.peak = Math.max(segment.peak, Math.abs(x));
    }, 10);
    this.addEventListener('ended', () => clearInterval(timer));
    return start.apply(this, args);
  };
  window.finish = () => new Promise(resolve => {
    recorder.onstop = () => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(',')[1]);
      reader.readAsDataURL(new Blob(chunks));
    };
    recorder.stop();
  });
}
"""


def run(args, url):
    from playwright.sync_api import sync_playwright

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium, ignore_default_args=["--mute-audio"])
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.on("pageerror", lambda error: errors.append(str(error)))

        def local_only(route):
            if route.request.url.startswith((url, "blob:")):
                route.continue_()
            else:
                errors.append("Unexpected request outside Studio")
                route.abort()

        page.route("**/*", local_only)
        page.goto(url)
        page.locator("#voiceDetails summary").click()
        page.set_input_files("#voiceFile", args.pack)
        page.wait_for_function("document.querySelector('#voiceMode').value === 'pack' || "
                               "document.querySelector('#voiceFile').disabled === false")
        assert page.input_value("#voiceMode") == "pack", page.inner_text("#packStatus")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.evaluate(RECORD)
        page.click("#btnTest")
        page.wait_for_function("/finished|Cannot/i.test(document.querySelector('#speechStatus').textContent)")
        assert page.inner_text("#speechStatus").startswith("Test finished"), page.inner_text("#speechStatus")
        segments = page.evaluate("segments")
        print(segments)
        assert len(segments) == 5
        assert all(s["peak"] > 0.01 and s["seconds"] > 0.05 for s in segments)
        data = base64.b64decode(page.evaluate("finish()"))
        assert len(data) > 1000
        if args.output:
            args.output.write_bytes(data)

        page.fill("#inputJa", "職場でミーティングを確認する。")
        page.click("#btnSpeak")
        page.wait_for_selector('#richOutput [data-idx="0-0"].speaking')
        assert not page.locator('#richOutput [data-idx="0-1"].speaking').count()
        page.click("#btnStop")
        page.wait_for_timeout(800)
        assert page.evaluate("segments.length === 6")
        assert not page.locator(".speaking").count()
        assert not errors, errors
        browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--studio", type=Path, default=Path(__file__).resolve().parents[2] / "studio")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument("--output", type=Path, help="Save the test utterance as WebM/Opus")
    args = parser.parse_args()
    handler = partial(SimpleHTTPRequestHandler, directory=str(args.studio))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run(args, f"http://127.0.0.1:{server.server_port}/")
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
