from flask import Flask, request, send_file, jsonify
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from io import BytesIO
import math
import os
import re

app = Flask(__name__, static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024  # 1 MB JSON request limit

MAX_CHARS = 500
MAX_STROKES_PER_GLYPH = 100
MAX_POINTS_PER_STROKE = 500
MAX_TOTAL_POINTS = 20000
CANVAS_SIZE = 300


def glyph_name(ch):
    return "uni%04X" % ord(ch)


def circle_points(cx, cy, r, n=12):
    return [
        (cx + math.cos(2 * math.pi * i / n) * r,
         cy + math.sin(2 * math.pi * i / n) * r)
        for i in range(n)
    ]


def add_polygon(pen, pts):
    if len(pts) < 3:
        return
    pen.moveTo(pts[0])
    for point in pts[1:]:
        pen.lineTo(point)
    pen.closePath()


def make_glyph(strokes, weight, canvas_w=CANVAS_SIZE, canvas_h=CANVAS_SIZE):
    pen = TTGlyphPen(None)
    sx, sy = 760 / canvas_w, 760 / canvas_h
    radius = max(1.0, weight * 0.5)
    for stroke in strokes or []:
        pts = stroke["points"]
        mapped = [(120 + x * sx, 120 + (canvas_h - y) * sy) for x, y in pts]
        if len(mapped) == 1:
            add_polygon(pen, circle_points(mapped[0][0], mapped[0][1], radius))
            continue
        for a, b in zip(mapped, mapped[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            if length < 0.01:
                continue
            nx, ny = -dy / length * radius, dx / length * radius
            add_polygon(pen, [
                (a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny),
                (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)
            ])
            add_polygon(pen, circle_points(a[0], a[1], radius))
            add_polygon(pen, circle_points(b[0], b[1], radius))
    return pen.glyph()


def bounded_number(value, default, low, high, integer=False):
    try:
        number = float(value)
        if not math.isfinite(number):
            return default
        number = max(low, min(high, number))
        return int(number) if integer else number
    except (TypeError, ValueError, OverflowError):
        return default


def validate_payload(data):
    if not isinstance(data, dict):
        raise ValueError("요청 형식이 올바르지 않아요.")

    raw_chars = data.get("chars", [])
    glyphs_data = data.get("glyphs", {})
    if not isinstance(raw_chars, list) or not isinstance(glyphs_data, dict):
        raise ValueError("글자 데이터 형식이 올바르지 않아요.")

    chars = []
    for ch in raw_chars:
        if not isinstance(ch, str) or len(ch) != 1:
            continue
        if ch not in chars and ch not in "\r\n\t":
            chars.append(ch)
    if not chars:
        raise ValueError("글자를 먼저 추가해 주세요.")
    if len(chars) > MAX_CHARS:
        raise ValueError(f"한 번에 최대 {MAX_CHARS}자까지 만들 수 있어요.")

    font_name = data.get("fontName", "My Pink Font")
    if not isinstance(font_name, str):
        font_name = "My Pink Font"
    family = re.sub(r"[^0-9A-Za-z가-힣 _-]", "", font_name).strip()[:48] or "My Pink Font"

    weight = bounded_number(data.get("weight", 12), 12, 2, 36)
    spacing = bounded_number(data.get("spacing", 40), 40, -100, 300, integer=True)

    clean_glyphs = {}
    total_points = 0
    for ch in chars:
        raw_strokes = glyphs_data.get(ch, [])
        if not isinstance(raw_strokes, list):
            raw_strokes = []
        if len(raw_strokes) > MAX_STROKES_PER_GLYPH:
            raise ValueError("글자 하나의 획이 너무 많아요. 획을 줄여 주세요.")
        clean_strokes = []
        for stroke in raw_strokes:
            if not isinstance(stroke, dict) or not isinstance(stroke.get("points"), list):
                continue
            raw_points = stroke["points"]
            if len(raw_points) > MAX_POINTS_PER_STROKE:
                raise ValueError("한 획의 점이 너무 많아요. 글자를 간단하게 그려 주세요.")
            points = []
            for point in raw_points:
                if not isinstance(point, (list, tuple)) or len(point) != 2:
                    continue
                x = bounded_number(point[0], -1, 0, CANVAS_SIZE)
                y = bounded_number(point[1], -1, 0, CANVAS_SIZE)
                points.append((x, y))
            if points:
                total_points += len(points)
                clean_strokes.append({"points": points})
        clean_glyphs[ch] = clean_strokes
    if total_points > MAX_TOTAL_POINTS:
        raise ValueError("전체 획 데이터가 너무 커요. 글자를 나누어 만들어 주세요.")

    return chars, clean_glyphs, family, weight, spacing


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/healthz")
def health_check():
    return jsonify(status="ok")


@app.post("/generate")
def generate():
    data = request.get_json(silent=True)
    try:
        chars, glyphs_data, family, weight, spacing = validate_payload(data)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    fb = FontBuilder(1000, isTTF=True)
    order = [".notdef", "space"]
    cmap = {32: "space"}
    for ch in chars:
        if ch == " ":
            continue
        name = glyph_name(ch)
        if name not in order:
            order.append(name)
            cmap[ord(ch)] = name

    glyph_dict = {}
    notdef_pen = TTGlyphPen(None)
    glyph_dict[".notdef"] = notdef_pen.glyph()
    space_pen = TTGlyphPen(None)
    glyph_dict["space"] = space_pen.glyph()
    for ch in chars:
        if ch != " ":
            glyph_dict[glyph_name(ch)] = make_glyph(glyphs_data.get(ch, []), weight)

    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyph_dict)
    metrics = {".notdef": (600, 0), "space": (max(100, 300 + spacing), 0)}
    for ch in chars:
        if ch != " ":
            metrics[glyph_name(ch)] = (max(200, 1000 + spacing), 0)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    ps_name = re.sub(r"[^A-Za-z0-9-]", "", family.replace(" ", "-"))[:48] or "My-Pink-Font"
    fb.setupNameTable({
        "familyName": family,
        "styleName": "Regular",
        "uniqueFontIdentifier": family + " Regular",
        "fullName": family + " Regular",
        "psName": ps_name + "-Regular",
        "version": "Version 1.0"
    })
    fb.setupOS2(sTypoAscender=880, sTypoDescender=-120, usWinAscent=880, usWinDescent=120)
    fb.setupPost()
    fb.setupMaxp()
    output = BytesIO()
    fb.save(output)
    output.seek(0)
    safe_name = re.sub(r"[^0-9A-Za-z가-힣_-]+", "_", family)[:48] or "My_Pink_Font"
    return send_file(output, mimetype="font/ttf", as_attachment=True, download_name=safe_name + ".ttf")


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify(error="요청 데이터가 너무 커요. 글자 수나 획을 줄여 주세요."), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8765, debug=False)
