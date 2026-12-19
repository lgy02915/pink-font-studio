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
    # TrueType glyf coordinates must be integers. Canvas strokes arrive as floats;
    # round them before passing them to TTGlyphPen to avoid compile-time failures.
    if len(pts) < 3: return
    clean = []
    for point in pts:
        try:
            x, y = int(round(float(point[0]))), int(round(float(point[1])))
        except (TypeError, ValueError, OverflowError, IndexError):
            continue
        if not clean or (x, y) != clean[-1]: clean.append((x, y))
    if len(clean) < 3: return
    pen.moveTo(clean[0])
    for point in clean[1:]: pen.lineTo(point)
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
    # Expanded symbol gallery. Every symbol can be hand-drawn in the editor;
    # when no custom strokes exist, use a clean built-in outline where supported.
    EXTRA_SYMBOLS = list('○●◯◎◉◌◍◐◑◒◓◔◕◖◗◦•∙□■▢▣▤▥▦▧▨▩▪▫▬▭▮▯△▲▽▼▷▶◁◀◇◆◈◊⬠⬡❥❣ღდ۵✦✧✩✪✫✬✭✮✯✰❀✿❁❃❋☘♧♣♤♠♦♢←↑→↓↔↕↖↗↘↙⇐⇑⇒⇓⇔⇕➜➝➞➟➠➡⬅⬆⬇↩↪↶↷♬♩♭♮♯✔✕✖✗✘☑☒☀☁☂☃☄☾☽☻☹⚑⚐⚡♨€£¥¢₹₽₺₫₴₦₱₲₡₵₸₼₾٪‰°℃℉№§¶†‡…·※¿¡')
    ALL_SYMBOLS = list(dict.fromkeys(['♡','♥','☆','★','☺','✓','♪','♫'] + SPECIAL_CHARS + EXTRA_SYMBOLS))
    for ch in ALL_SYMBOLS:
        code=ord(ch); gn=gname(ch)
        if code in cmap: continue
        order.append(gn); cmap[code]=gn
        custom = clean.get('S:'+ch, [])
        if custom:
            pen=TTGlyphPen(None)
            draw_strokes(pen, custom, (100,100,800,800), weight)
            gd[gn]=pen.glyph()
        elif ch in ['♡','♥','☆','★','☺','✓','♪','♫']:
            gd[gn]=symbol_glyph(ch)
        else:
            # Generic fallback: a visible compact glyph placeholder; user can replace it
            # with their own handwriting in the special-character editor.
            pen=TTGlyphPen(None)
            if ch in '○◯◎◉●□■▢△▲▽▼◇◆◈◊':
                draw_strokes(pen,[{'points':[[150,150],[850,150],[850,850],[150,850],[150,150]],'width':max(24,weight)}],(100,100,800,800),weight)
            elif ch in '←↑→↓↔↕':
                paths={'←':[[800,500],[180,500],[390,280],[180,500],[390,720]],'→':[[180,500],[820,500],[610,280],[820,500],[610,720]],'↑':[[500,150],[500,820],[280,610],[500,820],[720,610]],'↓':[[500,820],[500,150],[280,360],[500,150],[720,360]],'↔':[[120,500],[880,500],[650,280],[880,500],[650,720]],'↕':[[500,120],[500,880],[280,650],[500,880],[720,650]]}
                draw_strokes(pen,[{'points':paths[ch],'width':max(28,weight)}],(100,100,800,800),weight)
            else:
                draw_strokes(pen,[{'points':[[180,500],[820,500]],'width':max(24,weight)}],(100,100,800,800),weight)
            gd[gn]=pen.glyph()
        metrics[gn]=(1000+spacing,0)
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
