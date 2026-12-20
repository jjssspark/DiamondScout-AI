"""예시 기록으로 인쇄용 종이 두 장을 만들고, 크롬으로 PDF와 사진을 뽑아 한 장에 들어가는지 본다.

실행: ./venv/bin/python scripts/check_print_sheet.py
"""

import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.make_virtual_pitcher import OUT_PATH, PITCHER  # noqa: E402
from services.scouting_agent.pitch_log import load_pitch_log  # noqa: E402
from services.scouting_agent.print_sheet import (  # noqa: E402
    build_feedback_sheet, build_scout_sheet, game_dates)
from ui.print_sheet import render_sheet_html  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "output" / "print_check"
SHOT_DIR = ROOT / "output" / "screenshots"
CHROME_PATHS = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "google-chrome", "chromium", "chromium-browser"]
A4_WINDOW = "1240,1754"  # A4 세로 비율(1:1.414)


def find_chrome() -> str | None:
    for path in CHROME_PATHS:
        if Path(path).exists() or shutil.which(path):
            return path
    return None


def count_pages(pdf: Path) -> int:
    data = pdf.read_bytes()
    return len(re.findall(rb"/Type\s*/Page(?!s)", data))


def run_chrome(chrome: str, *args: str) -> None:
    subprocess.run([chrome, "--headless", "--disable-gpu", "--hide-scrollbars", *args],
                   check=True, capture_output=True, timeout=60)


def main() -> None:
    chrome = find_chrome()
    if chrome is None:
        print("크롬이 없어 확인하지 못함")
        return
    log = load_pitch_log(str(OUT_PATH))
    last_day = game_dates(log, PITCHER)[-1]
    sheets = {"scout": build_scout_sheet(log, PITCHER),
              "feedback": build_feedback_sheet(log, PITCHER, last_day)}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    for kind, sheet in sheets.items():
        html = OUT_DIR / f"{kind}.html"
        html.write_text(render_sheet_html(sheet, date.today().isoformat()), encoding="utf-8")
        pdf = OUT_DIR / f"{kind}.pdf"
        run_chrome(chrome, f"--print-to-pdf={pdf}", "--no-pdf-header-footer", html.as_uri())
        shot = SHOT_DIR / f"print-sheet-{kind}.png"
        run_chrome(chrome, f"--screenshot={shot}", f"--window-size={A4_WINDOW}", html.as_uri())
        print(f"{kind}: {count_pages(pdf)}쪽, {pdf.relative_to(ROOT)}, {shot.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
