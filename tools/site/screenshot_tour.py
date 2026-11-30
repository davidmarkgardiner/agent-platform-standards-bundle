"""Build the strict site in a temporary directory and screenshot the tour pages."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import screenshot_site

ROOT = Path(__file__).resolve().parents[2]
PAGES = {
    "home": "index.html",
    "tour": "tour.html",
    "architecture": "architecture/overview.html",
    "agent": "agents/uk8s-sentinel-investigator.html",
    "skill": "skills/securing-an-agent/SKILL.html",
}


def main():
    chromium = shutil.which(os.environ.get("AGENT_MAP_CHROMIUM") or "chromium")
    if chromium is None:
        print("docs-screenshots: Chromium is required", file=sys.stderr)
        return 2
    try:
        with TemporaryDirectory(prefix="agent-platform-docs-") as directory:
            temp = Path(directory)
            site = temp / "site"
            subprocess.run(["bash", str(ROOT / "scripts/build-docs.sh"), str(site)], check=True)
            with screenshot_site.serve(site) as port:
                for name, path in PAGES.items():
                    if not (site / path).is_file():
                        raise OSError(f"built page is missing: {path}")
                    url = f"http://{screenshot_site.HOST}:{port}/{path}"
                    screenshot_site.render(chromium, url, temp / f"{name}.png", "light")
            out = ROOT / "docs" / "screenshots"
            out.mkdir(parents=True, exist_ok=True)
            for name in PAGES:
                shutil.copyfile(temp / f"{name}.png", out / f"{name}.png")
    except (OSError, subprocess.CalledProcessError, screenshot_site.screenshot.Failed) as error:
        print(f"docs-screenshots: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
