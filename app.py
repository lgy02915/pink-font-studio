from flask import Flask, request, send_file, jsonify
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from io import BytesIO
import math, os, re
app=Flask(__name__,static_folder="static")
app.config["MAX_CONTENT_LENGTH"]=5*1024*1024
N=300
INITIAL=list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
MEDIAL=list("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")
FINAL=['']+list("ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ")
VCLASS={v:('horizontal' if v in 'ㅗㅛㅜㅠㅡ' else 'vertical' if v in 'ㅏㅐㅑㅒㅓㅔㅕㅖㅣ' else 'compound') for v in MEDIAL}
def gname(ch): return 'uni%04X'%ord(ch)
def polygon(pen,pts):
 if len(pts)<3:return
 pen.moveTo(pts[0]);[pen.lineTo(p) for p in pts[1:]];pen.closePath()
def circles(cx,cy,r): return [(cx+math.cos(i*math.pi/6)*r,cy+math.sin(i*math.pi/6)*r) for i in range(12)]
def draw_strokes(pen,strokes,box,weight):
 x0,y0,w,h=box;rad=max(1,weight/2)
 for st in strokes:
  pts=st.get('points',[]); mapped=[(x0+x*w/N, y0+(N-y)*h/N) for x,y in pts]
  if len(mapped)==1: polygon(pen,circles(*mapped[0],rad));continue
  for a,b in zip(mapped,mapped[1:]):
   dx,dy=b[0]-a[0],b[1]-a[1];ln=math.hypot(dx,dy)
   if ln<.01:continue
   nx,ny=-dy/ln*rad,dx/ln*rad
   polygon(pen,[(a[0]+nx,a[1]+ny),(b[0]+nx,b[1]+ny),(b[0]-nx,b[1]-ny),(a[0]-nx,a[1]-ny)])
   polygon(pen,circles(*a,rad));polygon(pen,circles(*b,rad))
def glyph_for(ch,components,weight):
 pen=TTGlyphPen(None); cp=ord(ch)-0xAC00; L=cp//588; V=(cp%588)//28; T=cp%28
 ini=INITIAL[L]; med=MEDIAL[V]; fin=FINAL[T]
 # Layout regions: vertical vowels put consonant left; horizontal vowels put it above.
 cls=VCLASS[med]
 if cls=='vertical': boxes=[('I:'+ini+':vertical',(95,180,330,620)),('V:'+med,(490,180,390,620))]
 elif cls=='horizontal': boxes=[('I:'+ini+':horizontal',(170,430,660,330)),('V:'+med,(170,100,660,260))]
 else: boxes=[('I:'+ini+':compound',(95,180,330,620)),('V:'+med,(490,180,390,620))]
 if fin: boxes.append(('F:'+fin,(170,30,660,170)))
 for key,box in boxes: draw_strokes(pen,components.get(key,[]),box,weight)
 return pen.glyph()
@app.get('/')
def home():return app.send_static_file('index.html')
@app.get('/healthz')
def health():return jsonify(status='ok')
@app.post('/generate')
def generate():
 data=request.get_json(silent=True) or {}; comps=data.get('components',{})
 if not isinstance(comps,dict):return jsonify(error='글자 데이터가 올바르지 않아요.'),400
 total=0;clean={}
 for key,strokes in list(comps.items())[:200]:
  if not isinstance(key,str) or not isinstance(strokes,list):continue
  clean[key]=[]
  for s in strokes[:80]:
   pts=s.get('points',[]) if isinstance(s,dict) else []
   if not isinstance(pts,list):continue
   pts=[[max(0,min(300,float(p[0]))),max(0,min(300,float(p[1])))] for p in pts[:300] if isinstance(p,(list,tuple)) and len(p)==2]
   total+=len(pts);clean[key].append({'points':pts})
 if total>30000:return jsonify(error='획이 너무 많아요. 나누어 저장해 주세요.'),413
 name=re.sub(r'[^0-9A-Za-z가-힣 _-]','',str(data.get('fontName','Pink Handwriting')))[:40].strip() or 'Pink Handwriting'
 weight=max(2,min(36,float(data.get('weight',12))))
 fb=FontBuilder(1000,isTTF=True);order=['.notdef','space'];cmap={32:'space'};gd={'.notdef':TTGlyphPen(None).glyph(),'space':TTGlyphPen(None).glyph()};metrics={'.notdef':(600,0),'space':(350,0)}
 # Hangul Unicode syllables: 19 x 21 x 28 = 11,172. Missing components intentionally produce blank portions.
 for code in range(0xAC00,0xD7A4):
  ch=chr(code);gn=gname(ch);order.append(gn);cmap[code]=gn;gd[gn]=glyph_for(ch,clean,weight);metrics[gn]=(1000,0)
 fb.setupGlyphOrder(order);fb.setupCharacterMap(cmap);fb.setupGlyf(gd);fb.setupHorizontalMetrics(metrics);fb.setupHorizontalHeader(ascent=900,descent=-100)
 ps=re.sub(r'[^A-Za-z0-9-]','',name.replace(' ','-'))[:40] or 'Pink-Handwriting'
 fb.setupNameTable({'familyName':name,'styleName':'Regular','uniqueFontIdentifier':name+' Regular','fullName':name+' Regular','psName':ps+'-Regular','version':'Version 2.0'})
 fb.setupOS2(sTypoAscender=900,sTypoDescender=-100,usWinAscent=900,usWinDescent=100);fb.setupPost();fb.setupMaxp();out=BytesIO();fb.save(out);out.seek(0)
 return send_file(out,mimetype='font/ttf',as_attachment=True,download_name=re.sub(r'[^0-9A-Za-z가-힣_-]','_',name)+'.ttf')
@app.errorhandler(413)
def large(e):return jsonify(error='입력 데이터가 너무 커요.'),413
if __name__=='__main__':app.run(host='0.0.0.0',port=int(os.environ.get('PORT',8765)))
