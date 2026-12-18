from flask import Flask, request, send_file, jsonify
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from io import BytesIO
import math, os, re

app = Flask(__name__, static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
N = 300
INITIAL = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
MEDIAL = list("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")
FINAL = [''] + list("ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ")
VCLASS = {v: ('horizontal' if v in 'ㅗㅛㅜㅠㅡ' else 'vertical' if v in 'ㅏㅐㅑㅒㅓㅔㅕㅖㅣ' else 'compound') for v in MEDIAL}
SPECIAL_CHARS = ['-', ',', '.', '&', '@', '!', '?', '#', '%', '+', '=', '/', ':', ';', '(', ')', '[', ']', '_', chr(92), "'", '"', '~', '$', '*', '{', '}', '<', '>', '|', '^', '₩']

def gname(ch): return 'uni%04X' % ord(ch)
def polygon(pen, pts):
    if len(pts) < 3: return
    pen.moveTo(pts[0])
    for p in pts[1:]: pen.lineTo(p)
    pen.closePath()
def circles(cx, cy, r): return [(cx + math.cos(i * math.pi / 6) * r, cy + math.sin(i * math.pi / 6) * r) for i in range(12)]
def draw_strokes(pen, strokes, box, weight):
    x0, y0, w, h = box
    for st in strokes:
        rad = max(1, float(st.get('width', weight)) / 2)
        pts = st.get('points', [])
        mapped = [(x0 + x * w / N, y0 + (N - y) * h / N) for x, y in pts]
        if len(mapped) == 1:
            polygon(pen, circles(*mapped[0], rad)); continue
        for a, b in zip(mapped, mapped[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy)
            if ln < .01: continue
            nx, ny = -dy / ln * rad, dx / ln * rad
            polygon(pen, [(a[0]+nx,a[1]+ny),(b[0]+nx,b[1]+ny),(b[0]-nx,b[1]-ny),(a[0]-nx,a[1]-ny)])
            polygon(pen, circles(*a, rad)); polygon(pen, circles(*b, rad))
def glyph_for(ch, components, weight):
    # A directly drawn complete Hangul syllable overrides the composed jamo version.
    direct = components.get('G:' + ch)
    pen = TTGlyphPen(None)
    if isinstance(direct, list) and any(s.get('points') for s in direct if isinstance(s, dict)):
        draw_strokes(pen, direct, (100, 100, 800, 800), weight)
        return pen.glyph()
    cp = ord(ch) - 0xAC00
    ini, med, fin = INITIAL[cp // 588], MEDIAL[(cp % 588) // 28], FINAL[cp % 28]
    cls = VCLASS[med]
    if cls == 'vertical': boxes = [('I:'+ini+':vertical',(95,180,330,620)), ('V:'+med,(490,180,390,620))]
    elif cls == 'horizontal': boxes = [('I:'+ini+':horizontal',(170,430,660,330)), ('V:'+med,(170,100,660,260))]
    else: boxes = [('I:'+ini+':compound',(95,180,330,620)), ('V:'+med,(490,180,390,620))]
    if fin: boxes.append(('F:'+fin,(170,30,660,170)))
    for key, box in boxes: draw_strokes(pen, components.get(key, []), box, weight)
    return pen.glyph()

def symbol_glyph(ch):
    pen = TTGlyphPen(None)
    def poly(points): polygon(pen, points)
    if ch in ('♥', '♡'):
        pts=[]
        for i in range(80):
            t=2*math.pi*i/80
            x=16*math.sin(t)**3
            y=13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t)
            pts.append((500+x*18, 470+y*18))
        poly(pts)
        if ch == '♡':
            inner=[]
            for i in range(80):
                t=2*math.pi*i/80
                x=16*math.sin(t)**3
                y=13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t)
                inner.append((500+x*12, 470+y*12))
            poly(list(reversed(inner)))
    elif ch in ('★','☆'):
        pts=[]
        for i in range(10):
            a=math.pi/2+i*math.pi/5
            r=360 if i%2==0 else 155
            pts.append((500+math.cos(a)*r,500+math.sin(a)*r))
        poly(pts)
        if ch=='☆':
            inner=[]
            for i in range(10):
                a=math.pi/2+i*math.pi/5
                r=235 if i%2==0 else 85
                inner.append((500+math.cos(a)*r,500+math.sin(a)*r))
            poly(list(reversed(inner)))
    elif ch=='☺':
        poly(circles(500,500,390))
        poly(circles(370,590,38)); poly(circles(630,590,38))
        # simple smiling curve as a thick segmented stroke
        draw_strokes(pen,[{'points':[[330,390],[400,320],[500,285],[600,320],[670,390]]}],(230,210,540,300),70)
    elif ch=='✓':
        draw_strokes(pen,[{'points':[[180,500],[400,270],[830,760]]}],(100,100,800,800),95)
    elif ch in ('♪','♫'):
        draw_strokes(pen,[{'points':[[650,250],[650,800],[820,760],[820,330]]}],(120,100,760,800),75)
        poly(circles(560,220,95))
        if ch=='♫': poly(circles(730,160,95))
    return pen.glyph()

@app.get('/')
def home(): return app.send_static_file('index.html')
@app.get('/healthz')
def health(): return jsonify(status='ok')

@app.post('/ai/generate')
def ai_generate():
    """Generate editable Hangul jamo stroke vectors through a server-side OpenAI API key."""
    api_key = os.environ.get('OPENAI_API_KEY')
    if not api_key:
        return jsonify(error='AI 연결 설정이 아직 없어요. Render 환경 변수에 OPENAI_API_KEY를 등록해야 해요.'), 503
    try:
        import requests
        data = request.get_json(silent=True) or {}
        mode = data.get('mode', 'blank')
        prompt = str(data.get('prompt', '읽기 쉬운 부드러운 손글씨'))[:240]
        reference = data.get('reference', {}) if mode == 'learn' else {}
        if not isinstance(reference, dict): reference = {}
        # Core editable units: 19 initials in three layouts, 21 vowels, and 27 finals.
        keys = [f'I:{c}:{v}' for c in INITIAL for v in ('vertical','horizontal','compound')]
        keys += [f'V:{c}' for c in MEDIAL]
        keys += [f'F:{c}' for c in FINAL if c]
        reference_json = json.dumps(reference, ensure_ascii=False)[:14000]
        system = ('You design original Korean handwriting fonts. Return ONLY valid JSON with a components object. '
                  'Each components value is an array of strokes; each stroke has points as arrays of 2 numbers in 0..300 and width 3..22. '
                  'Use 1..4 strokes per glyph, 2..8 points per stroke. Draw recognizable, coherent Korean jamo, not text descriptions. '
                  'Keep glyphs centered in a 300x300 square, consistent baseline and style. Do not include markdown.')
        task = ('Create an original, legible handwriting style: '+prompt+'. '
                'Generate every requested key with a complete vector drawing. Keys: '+json.dumps(keys, ensure_ascii=False)+'.')
        if mode == 'learn' and reference:
            task += (' Use these user-drawn stroke samples as visual style references. Preserve their general stroke character, proportions, and irregularities while completing missing keys. '
                     'Reference components JSON: '+reference_json)
        else:
            task += ' Start from a blank project; do not require any user-provided strokes.'
        payload = {'model': os.environ.get('OPENAI_MODEL','gpt-4o-mini'), 'messages':[{'role':'system','content':system},{'role':'user','content':task}], 'response_format':{'type':'json_object'}, 'temperature':0.8, 'max_tokens':12000}
        resp = requests.post('https://api.openai.com/v1/chat/completions', headers={'Authorization':'Bearer '+api_key,'Content-Type':'application/json'}, json=payload, timeout=120)
        if resp.status_code >= 400:
            app.logger.error('AI provider error %s: %s', resp.status_code, resp.text[:500])
            return jsonify(error='AI 서비스 응답에 문제가 있어요. API 설정과 사용 가능 상태를 확인해 주세요.'), 502
        content = resp.json()['choices'][0]['message']['content']
        result = json.loads(content)
        raw = result.get('components', {})
        if not isinstance(raw, dict): raise ValueError('invalid components')
        clean = {}
        for key in keys:
            strokes = raw.get(key, [])
            if not isinstance(strokes, list): continue
            valid=[]
            for st in strokes[:6]:
                if not isinstance(st, dict) or not isinstance(st.get('points'), list): continue
                pts=[]
                for pt in st['points'][:12]:
                    if isinstance(pt,list) and len(pt)==2:
                        try: pts.append([max(0,min(300,float(pt[0]))),max(0,min(300,float(pt[1])))])
                        except (TypeError,ValueError): pass
                if pts: valid.append({'points':pts,'width':max(2,min(36,float(st.get('width',10))))})
            if valid: clean[key]=valid
        if len(clean) < 70: raise ValueError('too few glyphs returned')
        return jsonify(components=clean, generated=len(clean), total=len(keys))
    except requests.exceptions.Timeout:
        return jsonify(error='AI 생성 시간이 초과됐어요. 다시 시도해 주세요.'), 504
    except Exception as exc:
        app.logger.exception('AI handwriting generation failed: %s', exc)
        return jsonify(error='AI 결과를 글자 데이터로 변환하지 못했어요. 다시 생성해 주세요.'), 502

@app.post('/generate')
def generate():
    data = request.get_json(silent=True) or {}
    comps = data.get('components', {})
    if not isinstance(comps, dict): return jsonify(error='글자 데이터가 올바르지 않아요.'), 400
    total = 0; clean = {}
    for key, strokes in list(comps.items())[:200]:
        if not isinstance(key, str) or not isinstance(strokes, list): continue
        clean[key] = []
        for s in strokes[:80]:
            pts = s.get('points', []) if isinstance(s, dict) else []
            if not isinstance(pts, list): continue
            normalized = []
            for p in pts[:300]:
                if isinstance(p, (list, tuple)) and len(p) == 2:
                    try: normalized.append([max(0, min(300, float(p[0]))), max(0, min(300, float(p[1])))])
                    except (TypeError, ValueError): pass
            total += len(normalized); 
            try: stroke_width = max(1, min(48, float(s.get('width', data.get('weight', 12)))))
            except (TypeError, ValueError): stroke_width = 12
            clean[key].append({'points': normalized, 'width': stroke_width})
    if total > 30000: return jsonify(error='획이 너무 많아요. 나누어 저장해 주세요.'), 413
    name = re.sub(r'[^0-9A-Za-z가-힣 _-]', '', str(data.get('fontName','Pink Handwriting')))[:40].strip() or 'Pink Handwriting'
    try: weight = max(2, min(36, float(data.get('weight', 12))))
    except (TypeError, ValueError): weight = 12
    try: spacing = max(-100, min(300, int(data.get('spacing', 0))))
    except (TypeError, ValueError): spacing = 0
    fb = FontBuilder(1000, isTTF=True)
    order = ['.notdef', 'space']; cmap = {32:'space'}
    gd = {'.notdef':TTGlyphPen(None).glyph(), 'space':TTGlyphPen(None).glyph()}
    metrics = {'.notdef':(600,0), 'space':(350+spacing,0)}
    for code in range(0xAC00, 0xD7A4):
        ch = chr(code); gn = gname(ch); order.append(gn); cmap[code] = gn
        gd[gn] = glyph_for(ch, clean, weight); metrics[gn] = (max(300, 1000+spacing), 0)
    # Standalone compatibility jamo let users inspect saved consonants/vowels directly.
    for ch in INITIAL + MEDIAL + [x for x in FINAL if x]:
        code = ord(ch)
        if code in cmap: continue
        gn = gname(ch); order.append(gn); cmap[code] = gn
        pen = TTGlyphPen(None)
        if ch in INITIAL:
            draw_strokes(pen, clean.get('I:'+ch+':vertical', []), (150,150,700,700), weight)
        elif ch in MEDIAL:
            draw_strokes(pen, clean.get('V:'+ch, []), (150,150,700,700), weight)
        else:
            draw_strokes(pen, clean.get('F:'+ch, []), (150,150,700,700), weight)
        gd[gn] = pen.glyph(); metrics[gn] = (max(300, 1000+spacing), 0)
    # User-drawn Latin letters and digits, each independently editable.
    for ch in '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz':
        code=ord(ch); gn=gname(ch); order.append(gn); cmap[code]=gn
        pen=TTGlyphPen(None)
        draw_strokes(pen, clean.get('A:'+ch, []), (100,100,800,800), weight)
        gd[gn]=pen.glyph(); metrics[gn]=(1000+spacing,0)
    # User-drawn punctuation and common special characters. Each has its own editable glyph.
    for ch in SPECIAL_CHARS:
        code=ord(ch); gn=gname(ch); order.append(gn); cmap[code]=gn
        pen=TTGlyphPen(None)
        draw_strokes(pen, clean.get('S:'+ch, []), (100,100,800,800), weight)
        gd[gn]=pen.glyph(); metrics[gn]=(1000+spacing,0)
    for ch in ['♡','♥','☆','★','☺','✓','♪','♫']:
        code=ord(ch); gn=gname(ch); order.append(gn); cmap[code]=gn
        gd[gn]=symbol_glyph(ch); metrics[gn]=(1000+spacing,0)
    fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(gd)
    fb.setupHorizontalMetrics(metrics); fb.setupHorizontalHeader(ascent=900, descent=-100)
    ps = re.sub(r'[^A-Za-z0-9-]', '', name.replace(' ','-'))[:40] or 'Pink-Handwriting'
    fb.setupNameTable({'familyName':name,'styleName':'Regular','uniqueFontIdentifier':name+' Regular','fullName':name+' Regular','psName':ps+'-Regular','version':'Version 10.0'})
    fb.setupOS2(sTypoAscender=900,sTypoDescender=-100,usWinAscent=900,usWinDescent=100)
    fb.setupPost(); fb.setupMaxp(); out = BytesIO(); fb.save(out); out.seek(0)
    filename = re.sub(r'[^0-9A-Za-z가-힣_-]', '_', name) + '.ttf'
    preview = request.args.get('preview') == '1'
    return send_file(out, mimetype='font/ttf', as_attachment=not preview, download_name=filename, max_age=0)
@app.errorhandler(413)
def large(e): return jsonify(error='입력 데이터가 너무 커요. 저장한 글자 수를 줄여 주세요.'), 413

@app.errorhandler(Exception)
def unexpected(e):
    app.logger.exception('요청 처리 중 오류가 발생했습니다.')
    return jsonify(error='폰트 생성 중 문제가 발생했어요. 저장한 글자 모양을 확인한 뒤 다시 시도해 주세요.'), 500
if __name__ == '__main__': app.run(host='0.0.0.0', port=int(os.environ.get('PORT',8765)))
