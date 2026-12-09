"""Read text, native tables and native charts from a .pptx (CONTRACTS.md).

Only file-local data is read: no macros run, no external links are followed.
Chart values come from the data cached inside the file."""
import zipfile

from pptx import Presentation
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE

from .errors import InvalidDeckError

MAX_TEXT_PER_SLIDE = 4000
MAX_TABLE_ROWS = 60
MAX_SLIDES = 30

SUPPORTED_CHART_TYPES = {
    XL_CHART_TYPE.COLUMN_CLUSTERED, XL_CHART_TYPE.COLUMN_STACKED,
    XL_CHART_TYPE.BAR_CLUSTERED, XL_CHART_TYPE.BAR_STACKED,
    XL_CHART_TYPE.LINE, XL_CHART_TYPE.LINE_MARKERS,
}


def _iter_shapes(shapes):
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _iter_shapes(shape.shapes)
        else:
            yield shape


def _shape_text(shape):
    if not getattr(shape, "has_text_frame", False) or not shape.has_text_frame:
        return ""
    return "\n".join(p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip())


def _slide_title(slide, texts):
    title_shape = slide.shapes.title
    if title_shape is not None and _shape_text(title_shape):
        return _shape_text(title_shape)
    for shape, text in texts:
        if text and any(key in (shape.name or "").lower() for key in ("title", "headline", "judul")):
            return text
    return texts[0][1] if texts else ""


def _chart(shape, slide_no):
    chart = shape.chart
    title = ""
    if chart.has_title and chart.chart_title.has_text_frame:
        title = chart.chart_title.text_frame.text.strip()
    info = {"title": title, "chart_type": str(chart.chart_type).split(" ")[0],
            "series": [], "warnings": []}
    if chart.chart_type not in SUPPORTED_CHART_TYPES:
        info["warnings"].append(
            f"Slide {slide_no}: tipe chart {info['chart_type']} belum didukung; nilainya tidak dibaca.")
        return info
    for plot in chart.plots:
        categories = [str(c) for c in plot.categories]
        for series in plot.series:
            values = list(series.values)
            if len(values) != len(categories):
                info["warnings"].append(
                    f"Slide {slide_no}: seri '{series.name}' tidak lengkap; dilewati.")
                continue
            info["series"].append({
                "name": str(series.name or ""),
                "points": [{"category": c, "value": v} for c, v in zip(categories, values)],
            })
    return info


def extract_pptx(pptx_path):
    """-> {slides: [{number, title, text, tables, charts}], warnings: [str]}.

    Raises InvalidDeckError for a corrupt or non-pptx file. A valid blank deck
    returns empty content, not an error."""
    if not zipfile.is_zipfile(pptx_path):
        raise InvalidDeckError("Not a .pptx package")
    try:
        prs = Presentation(pptx_path)
    except Exception as exc:  # python-pptx raises several types for bad packages
        raise InvalidDeckError(type(exc).__name__) from exc

    slides, warnings = [], []
    for number, slide in enumerate(prs.slides, start=1):
        if number > MAX_SLIDES:
            warnings.append(f"Hanya {MAX_SLIDES} slide pertama yang dibaca.")
            break
        texts, tables, charts, pictures = [], [], [], 0
        for shape in _iter_shapes(slide.shapes):
            if getattr(shape, "has_table", False) and shape.has_table:
                rows = [[cell.text.strip() for cell in row.cells] for row in shape.table.rows]
                if len(rows) > MAX_TABLE_ROWS:
                    warnings.append(f"Slide {number}: tabel dipotong ke {MAX_TABLE_ROWS} baris.")
                    rows = rows[:MAX_TABLE_ROWS]
                tables.append(rows)
            elif getattr(shape, "has_chart", False) and shape.has_chart:
                info = _chart(shape, number)
                warnings.extend(info["warnings"])
                charts.append(info)
            elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                pictures += 1
            else:
                text = _shape_text(shape)
                if text:
                    texts.append((shape, text))
        if pictures:
            warnings.append(
                f"Slide {number}: {pictures} gambar tidak dibaca; angka di dalam gambar belum bisa diverifikasi.")

        body = "\n".join(text for _, text in texts)
        if len(body) > MAX_TEXT_PER_SLIDE:
            warnings.append(f"Slide {number}: teks dipotong ke {MAX_TEXT_PER_SLIDE} karakter.")
            body = body[:MAX_TEXT_PER_SLIDE]
        slides.append({
            "number": number,
            "title": _slide_title(slide, texts),
            "text": body,
            "tables": tables,
            "charts": charts,
        })
    return {"slides": slides, "warnings": warnings}
