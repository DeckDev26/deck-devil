"""Copy a sample deck and insert one "content top line" slide as slide 2.

The slide's numbers come from the synthetic Topline KB
(kb-deck-devil-synthetic/topline-kb/topline_monthly.csv), so the Number check
can verify them. One YoY claim is deliberately wrong (WRONG_VIDEO_YOY) to show
a mismatch in the demo. The source deck is never modified.

Usage:
  .venv\\Scripts\\python.exe tools\\make_demo_deck.py "<source.pptx>" "<output.pptx>"
"""
import copy
import csv
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Pt

ROOT = Path(__file__).resolve().parent.parent
TOPLINE = ROOT / "kb-deck-devil-synthetic" / "topline-kb" / "topline_monthly.csv"
BEFORE, AFTER = "2025-06", "2026-06"
WRONG_VIDEO_YOY = "+52%"          # the real synthetic value is shown in the console
CRIMSON = RGBColor(0x8B, 0x1A, 0x2B)
INK = RGBColor(0x2A, 0x1A, 0x1B)


def topline():
    with open(TOPLINE, encoding="utf-8") as f:
        return {(r["month"], r["scope"], r["metric"]): Decimal(r["value"]) for r in csv.DictReader(f)}


def money_m(v):
    return f"${(v / Decimal(1_000_000)).quantize(Decimal('0.01'), ROUND_HALF_UP)}M"


def count_k(v):
    return f"{(v / Decimal(1_000)).quantize(Decimal('1'), ROUND_HALF_UP)}K"


def yoy(after, before):
    return ((after - before) / before * 100).quantize(Decimal("0.1"), ROUND_HALF_UP)


def textbox(slide, left, top, width, height, text, size, bold=False, color=INK):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    for i, line in enumerate(text.split("\n")):
        para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        run = para.add_run()
        run.text = line
        run.font.size, run.font.bold, run.font.color.rgb = Pt(size), bold, color
    return box


def main(src, out):
    data = topline()
    prs = Presentation(src)
    width, height = prs.slide_width, prs.slide_height
    layout = prs.slides[1].slide_layout
    slide = prs.slides.add_slide(layout)
    for shape in list(slide.placeholders):
        shape._element.getparent().remove(shape._element)

    live_yoy = yoy(data[(AFTER, "live", "avg_daily_gmv")], data[(BEFORE, "live", "avg_daily_gmv")])
    video_yoy = yoy(data[(AFTER, "video", "avg_daily_gmv")], data[(BEFORE, "video", "avg_daily_gmv")])
    margin = Emu(int(width * 0.05))
    textbox(slide, margin, Emu(int(height * 0.06)), width - 2 * margin, Emu(int(height * 0.12)),
            "Content top line | Live and Video outgrew the platform.", 24, bold=True)
    textbox(slide, margin, Emu(int(height * 0.18)), width - 2 * margin, Emu(int(height * 0.12)),
            f"Live ADG grew +{live_yoy}% YoY and Video ADG grew {WRONG_VIDEO_YOY} YoY in June 2026.\n"
            "Content is where the next point of platform growth comes from.", 14, color=CRIMSON)

    rows = [["Period", "Scope", "ADG", "ADO"]]
    for scope, label in (("live", "Live"), ("video", "Video")):
        for month, name in ((BEFORE, "Jun-25"), (AFTER, "Jun-26")):
            rows.append([name, label, money_m(data[(month, scope, "avg_daily_gmv")]),
                         count_k(data[(month, scope, "avg_daily_orders")])])
    table = slide.shapes.add_table(len(rows), 4, margin, Emu(int(height * 0.36)),
                                   Emu(int(width * 0.55)), Emu(int(height * 0.42))).table
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.text = value
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size, run.font.bold = Pt(13), r == 0
    textbox(slide, margin, Emu(int(height * 0.88)), width - 2 * margin, Emu(int(height * 0.08)),
            "Sample deck for tool testing. All figures and MCN names are illustrative, not actual data.", 9)

    # Move the new slide to position 2.
    ids = prs.slides._sldIdLst
    new = ids[-1]
    ids.remove(new)
    ids.insert(1, new)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    prs.save(out)
    print(f"saved {out}")
    print(f"slide 2: Live ADG YoY +{live_yoy}% (true) | Video ADG YoY {WRONG_VIDEO_YOY} on slide, "
          f"true +{video_yoy}% -> expect MISMATCH")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
