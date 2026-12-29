"""python build.py            download the file of the Ministry and write the whole site in out/ (and data/latest.json, the figures of the week)
python build.py FILE.mdb   the same with a file already here
data/embalses.json: the name, the place and the villages of each reservoir (not in the file of the Ministry). Run every week by .github/workflows/weekly.yml."""
import csv,html,io,json,re,shutil,sys
from pathlib import Path
import levels as L, picture
HERE=Path(__file__).parent; OUT=HERE/"out"; BASE="https://cesio.es/embalses/"; esc=html.escape
BASIN={"Miño - Sil":("Miño-Sil","mino-sil"),"Cuenca Mediterránea Andaluza":("Mediterránea Andaluza","mediterranea-andaluza"),"Cuencas Internas de Cataluña":("Cuencas internas de Cataluña","cataluna"),"Cuencas Internas del País Vasco":("Cuencas internas del País Vasco","pais-vasco"),
 "Galicia Costa":("Galicia Costa","galicia-costa"),"Cantábrico Occidental":("Cantábrico Occidental","cantabrico-occidental"),"Cantábrico Oriental":("Cantábrico Oriental","cantabrico-oriental"),"Guadalete-Barbate":("Guadalete-Barbate","guadalete-barbate"),"Tinto, Odiel y Piedras":("Tinto, Odiel y Piedras","tinto-odiel-piedras"),
 **{b:(b,s) for b,s in dict(Duero="duero",Tajo="tajo",Guadiana="guadiana",Guadalquivir="guadalquivir",Segura="segura",Júcar="jucar",Ebro="ebro").items()}}
def TITLE(n): return 'Embalses de las c'+n[1:] if n.startswith('Cuencas') else 'Embalses de la cuenca '+('' if n.startswith('Medit') else 'de ' if n=='Galicia Costa' else 'del ')+n
DEL=set("Ebro Eume Porma Cenajo Talave Regajo Rumblar Negratín Tranco Jándula Chanza Andévalo Zújar Bembézar Guadalmellato Guadalmena Guadalén Huesna Retortillo Quiebrajano Burguillo Víboras Limonero Corumbel Odiel Piedras Sancho Torcón Guajaraz Borbollón Boquerón Búrdalo Ruecas Cubilar Jarrama Celemín Barbate Guadarranque Agrio Arenoso Arlanzón Águeda Jerte Salor Pintado Argos Bao Atazar Arquillo Conde Pontón Puerto Cancho Molino Horno Huesna".split())
def EMB(n):
    """'Embalse de Riaño', 'Embalse del Ebro', 'Embalses del sistema Escarra'"""
    if n.startswith("Sistema "): return "Embalses del sistema "+n[8:]
    if n.startswith("El "): return "Embalse del "+n[3:]
    return "Embalse "+("del " if n.split()[0] in DEL else "de ")+n
def cap(s): return s[0].upper()+s[1:]
def num(x,d=0): s=f"{x:,.{d}f}".replace(",","·").replace(".",",").replace("·","."); return s if s.strip("0,-") else s.lstrip("-")
def pct(x,d=0): return num(x,d)+"&nbsp;%"
def signed(x): return "igual que" if round(x)==0 else (f"{num(x)}&nbsp;hm³ más que" if x>0 else f"{num(-x)}&nbsp;hm³ menos que")
def month(s): return f"{L.MONTH[int(s[5:7])-1]} de {s[:4]}"
def spread(m,gap):
    """[(value, text)], the first ones first: only the labels that have room at their own line"""
    o=[]
    for v,t in m:
        if 2<v<96 and all(abs(v-w)>=gap for w,_ in o): o.append((v,t))
    return o
def years(F,Y):
    """the ten years before: last year, the fullest, the emptiest, then the rest from the newest"""
    S={y:v for y,v in F["same"].items() if y>=Y-10}
    if not S: return []
    first=[Y-1,max(S,key=S.get),min(S,key=S.get)]; return [(S[y],f"{y}&ensp;{num(S[y])}&nbsp;%") for y in dict.fromkeys(first+sorted(S,reverse=True)) if y in S]
GAUGE="".join(f'<i style="bottom:{n}%">{n if n else ""}</i>' for n in range(0,100,10))
# a line of text that the water line would cut goes down under it (the big figure is cut on purpose)
DODGE='<script>(function(){var t=document.currentScript.previousElementSibling,L=[].map.call(t.querySelectorAll(".dry,.wet"),function(l){return l.querySelectorAll(".hm,.vs li,.say .lead,nav,h1,.h1")});function f(){var y,i,a;L.forEach(function(l){l.forEach(function(e){e.style.marginTop=""})});y=t.getBoundingClientRect().top+t.clientHeight*(1-getComputedStyle(t).getPropertyValue("--to")/100);for(i=0;i<L[0].length;i++){a=L[0][i].getBoundingClientRect();if(a.top+2<y&&a.bottom-2>y){a=y-a.top+5+(parseFloat(getComputedStyle(L[0][i]).marginTop)||0);L[0][i].style.marginTop=L[1][i].style.marginTop=a+"px"}}}f();addEventListener("resize",f);document.fonts&&document.fonts.ready.then(f)})()</script>'
def tank(F,head,body,marks,start,cls="",gap=3,note=""):
    """The first screen is the reservoir: its wall, the staff with the marks and the water at the height of this week. The words are there twice, dark on the wall and light in the water, cut at the water line."""
    sp=spread(marks,gap); lab="".join(f'<b style="bottom:{v:.2f}%">{t}</b>' for v,t in sp)+(f'<em style="bottom:{max(v for v,_ in marks)+gap*.7:.2f}%">{note}</em>' if note and sp else ""); lines="".join(f'<u style="bottom:{v:.2f}%"></u>' for v,_ in (marks if note else sp))
    inner=f'<div class="say">{body}</div><div class="marks">{lab}{lines}</div>'
    return f'<section class="tank {cls}" style="--to:{min(100,F["p"]):.2f};--from:{min(100,start):.2f}"><div class="water"></div><div class="staff" aria-hidden="true">{GAUGE}</div><div class="dry">{head}{inner}</div><div class="wet" aria-hidden="true" inert>{head.replace("<h1","<p class=h1").replace("</h1>","</p>")}{inner}</div></section>{DODGE}'
def chart(r,F):
    """Every week since 1988: the water line."""
    k=sorted(r); d0=L.day(k[0]).toordinal(); W=(L.day(k[-1]).toordinal()-d0)/7; X=lambda d:(L.day(d).toordinal()-d0)/7; seg=[]; last=None
    for d in k:
        x=X(d); y=100-min(100,100*r[d][0]/r[d][1])
        if last is None or x-last>9: seg.append([]) 
        seg[-1].append((round(x),round(y))); last=x
    path=""
    for s in seg:
        path+=f"M{s[0][0]} 100V{s[0][1]}"; px,py=s[0]
        for x,y in s[1:]: path+=f"l{x-px} {y-py}"; px,py=x,y
        path+=f"V100z"
    path=path.replace(" -","-"); y0=int(k[0][:4]); Y=int(k[-1][:4]); step=10 if Y-y0>14 else 2 if Y-y0<9 else 4
    ticks="".join(f'<span style="left:{100*x/W:.2f}%">{y}</span>' for y in range(y0,Y+1) if y%step==0 and 2<100*(x:=X(f"{y}-01-01"))/W<94)
    low=""
    if F["low"]:
        x=100*X(F["low"][1])/W; low=f'<b class="{"r" if x>55 else ""}" style="left:{x:.2f}%;bottom:{F["low"][0]:.1f}%"><s></s><span>{lowest(F["low"][0])}, {month(F["low"][1])}</span></b>'
    return f'<div class="chart"><svg viewBox="0 0 {round(W)} 100" preserveAspectRatio="none" aria-hidden="true"><path d="{path}"/></svg>{low}<div class="years">{ticks}</div></div>'
def lead(F,Y): s=L.rank(F,Y); return f'<p class="lead">{s}</p>' if s else ""
def S0(r): return min(r)[:4]
def lowest(p): return pct(p) if p>=.5 else "menos del 1&nbsp;%"
def head(title,desc,path,img,ld,n=0):
    up="../"*n
    return f'''<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><meta name="description" content="{esc(desc)}"><meta name="robots" content="max-image-preview:large"><link rel="canonical" href="{BASE}{path}">
<meta property="og:type" content="website"><meta property="og:locale" content="es_ES"><meta property="og:site_name" content="Embalses"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{BASE}{path}"><meta property="og:image" content="{BASE}{img}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="675"><meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#d3d6cf">
<link rel="icon" href="{up}icon.svg" type="image/svg+xml"><link rel="preload" href="{up}barlow-bold.woff2" as="font" type="font/woff2" crossorigin><link rel="stylesheet" href="{up}style.css"><script type="application/ld+json">{json.dumps(ld,ensure_ascii=False,separators=(",",":")).replace("</","<\\/")}</script></head>'''
SEARCH='<form class="ask" role="search"><label for="q">¿Cuál es el tuyo?</label><input id="q" type="search" placeholder="Tu pueblo o el embalse" autocomplete="off" autocapitalize="words" spellcheck="false" enterkeyhint="search"><div id="hits" role="status"></div></form>'
def foot(last,up): return f'''<footer><p>Datos: Ministerio para la Transición Ecológica y el Reto Demográfico (MITECO), <a href="https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/boletin-hidrologico.html">Boletín hidrológico semanal</a>, del {L.say_day(last)}. Se pueden usar citando la fuente. Son provisionales: el ministerio los revisa. Los porcentajes y las comparaciones son cuentas nuestras; esta página no es del ministerio.</p>
<p>Solo salen los embalses de la Península de más de 5 hm³, que son los del boletín. Faltan los de Canarias y Baleares. Un hectómetro cúbico (hm³) son mil millones de litros. La media es la de esta misma semana en los diez años anteriores.</p>
<p>El sitio de cada embalse y los pueblos: Nomenclátor Geográfico Básico de España, CC BY 4.0 <a href="https://www.ign.es/">scne.es</a>. Las distancias son en línea recta.</p><p><a href="{up}">Todos los embalses</a> · <a href="https://cesio.es/">cesio.es</a> · <a href="mailto:hello@cesio.dev">hello@cesio.dev</a></p></footer>'''
CUTS='<p>Con este dato no se sabe si habrá cortes de agua. Eso lo deciden la confederación hidrográfica y tu ayuntamiento. Qué zonas tienen escasez lo dice cada mes <a href="https://www.miteco.gob.es/es/agua/temas/observatorio-nacional-de-la-sequia/informes-mapas-seguimiento.html">el mapa del ministerio</a>.</p>'
def picture_part(path,what,up): return f'''<section class="pic"><h2>La imagen de la semana</h2><img src="{up}{path}nivel.png" width="1200" height="675" loading="lazy" alt="{esc(what)}"><p>Puedes mandarla o publicarla gratis si dejas la firma. Cada semana se renueva sola en la misma dirección.</p><p class="do"><a class="btn" href="{up}{path}nivel.png" download="embalses-{path.strip("/").replace("/","-") or "espana"}.png" data-ev="print">Guardar la imagen</a><button class="btn" data-share hidden>Mandar esta página</button><button class="btn" data-copy="{BASE}{path}nivel.png">Copiar su dirección</button></p></section>'''
def versus(F,d=0):
    """last week, last year, the ten-year middle: always the three, and when one is missing it is said"""
    a=f'<li>{cap(signed(F["week"]))} hace una semana</li>' if F["week"] is not None else "<li>Falta el dato de la semana pasada</li>"
    b=f'<li>Hace un año: <strong>{pct(F["year"][1],d)}</strong></li>' if F["year"] else "<li>Falta el dato de hace un año</li>"
    c=f'<li>Media de diez años: <strong>{pct(F["mean"][1],d)}</strong></li>' if F["mean"] else "<li>No hay diez años de datos para la media</li>"
    return f'<ul class="vs">{a}{b}{c}</ul>'
def facts_list(F):
    o=[]
    if F["low"]: o.append(f'Lo más bajo de estos años: {lowest(F["low"][0])}, el {L.say_day(F["low"][1])}.')
    if F["full"]: o.append("Ahora está casi lleno, por encima del 95&nbsp;%." if F["p"]>=95 else f'La última vez que pasó del 95&nbsp;% fue en {month(F["full"])}.')
    else: o.append(f'En estos años no ha llegado al 95&nbsp;%. Lo más alto fue el {pct(F["high"][0])}, en {month(F["high"][1])}.')
    if F["still"][0]>=12: o.append(f'El ministerio da la misma cifra desde el {L.say_day(F["still"][1])}.')
    return "<p>"+" ".join(o)+"</p>"
def main(R):
    if OUT.exists(): shutil.rmtree(OUT)
    shutil.copytree(HERE/"assets",OUT); R={k:{d:x for d,x in r.items() if d>="1988"} for k,r in R.items()}   # one lonely week of 1987
    W=sorted({d for r in R.values() for d in r}); last=W[-1]; Y=int(last[:4]); P=json.loads((HERE/"data/embalses.json").read_text(encoding="utf-8")); known={(p["basin"],p["file"]):p for p in P}
    old=HERE/"data/latest.json"; before=json.loads(old.read_text(encoding="utf-8")) if old.exists() else None
    now={k:r for k,r in R.items() if last in r}
    if len(now)<340: raise SystemExit(f"only {len(now)} reservoirs have a figure on {last}: nothing written")
    if before and before["date"]>last: raise SystemExit("the file is older than what is published: nothing written")
    new=[k for k in now if k not in known]; gone=[k for k in known if k not in now]
    for b,e in new: known[b,e]=dict(basin=b,file=e,name=e,slug=re.sub(r"[^a-z0-9]+","-",picture.flat(e)).strip("-"))
    if new: print("not in data/embalses.json (no place, no villages):",new)
    if gone: print("without a figure this week:",gone)
    S=L.total(R.values()); F=L.facts(S,last,W)
    if not 10<F["p"]<100: raise SystemExit("the total cannot be right")
    E=[]   # every reservoir with a figure
    for k,r in now.items():
        f=L.facts(r,last,W); p=known[k]
        if not 0<=f["p"]<=130: raise SystemExit(f"{k}: {f['p']}")
        page=len(r)>=150 and len({r[d][0] for d in sorted(r)[-104:]})>1   # a page of its own only when there is something to say: three years of figures, and they move
        E.append(dict(p,F=f,r=r,page=page))
    E.sort(key=lambda e:-e["F"]["c"]); B={}
    for b in BASIN: 
        r=L.total([R[k] for k in R if k[0]==b]); B[b]=dict(name=BASIN[b][0],slug="cuenca/"+BASIN[b][1]+"/",r=r,F=L.facts(r,last,W),E=[e for e in E if e["basin"]==b])
    if set(k[0] for k in now)-set(BASIN): raise SystemExit("a basin that is not known")
    date=L.say_day(last); short=L.say_day(last,False)
    link=lambda e,up:f'<a href="{up}{e["slug"]}/">{esc(e["name"])}</a>' if e["page"] else esc(e["name"])
    def strip(b,up): return '<div class="strip">'+"".join(f'<{"a" if e["page"] else "span"}{f" href={chr(34)}{up}{e["slug"]}/{chr(34)}" if e["page"] else ""} style="--c:{e["F"]["c"]:g};--p:{min(100,e["F"]["p"]):.0f}" title="{esc(e["name"])}: {num(e["F"]["p"])} %" tabindex="-1"></{"a" if e["page"] else "span"}>' for e in b["E"])+"</div>"
    ld=lambda name,path,F,desc:{"@context":"https://schema.org","@type":"Dataset","name":name,"description":desc,"url":BASE+path,"inLanguage":"es","dateModified":last,"isAccessibleForFree":True,"license":"https://www.miteco.gob.es/es/atencion-al-ciudadano/aviso-legal.html","creator":{"@type":"Organization","name":"MITECO, Boletín hidrológico"},"publisher":{"@type":"Organization","name":"Cesio","url":"https://cesio.es/"},"variableMeasured":[{"@type":"PropertyValue","name":"Agua embalsada","value":F["v"],"unitText":"hm³"},{"@type":"PropertyValue","name":"Nivel","value":round(F["p"],1),"unitText":"%"}],"distribution":[{"@type":"DataDownload","encodingFormat":"text/csv","contentUrl":BASE+"datos.csv"}]}
    def put(path,t): f=OUT/path/"index.html"; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(t,encoding="utf-8",newline="\n")
    def script(up,block): return f'<script>window.HOME="{up}";window.BLOCK={block}</script><script src="{up}page.js" defer></script></body></html>\n'
    # ---- Spain
    title=f'Embalses de España: están al {num(F["p"],1)} % esta semana'; desc=f'El {short} hay {num(F["v"])} hm³ de agua embalsada, el {num(F["p"],1)} %. '+(f'Hace un año, el {num(F["year"][1],1)} %; la media de diez años es el {num(F["mean"][1],1)} %. ' if F["year"] and F["mean"] else "")+"Busca el embalse de tu pueblo."
    body=f'<p class="big">{num(F["p"],1)}<small>&nbsp;%</small></p><p class="hm">{num(F["v"])} de {num(F["c"])} hm³ <br>el {date}</p>{versus(F,1)}{lead(F,Y)}'
    marks=years(F,Y)
    rows="".join(f'<section class="basin"><h3><a href="{b["slug"]}">{b["name"]}</a><b>{pct(b["F"]["p"])}</b></h3>{strip(b,"")}<p>{cap(signed(b["F"]["week"]))} hace una semana. Hace un año, {pct(b["F"]["year"][1])}; media de diez años, {pct(b["F"]["mean"][1])}.</p></section>' for b in sorted(B.values(),key=lambda b:-b["F"]["c"]))
    drowned=[e for e in E if e.get("before")]; under="".join(f'<li>{link(e,"")}: '+", ".join(f'<a href="/pueblos-sumergidos/{s}/">{esc(n)}</a>' for n,s in e["before"])+"</li>" for e in sorted(drowned,key=lambda e:picture.flat(e["name"])))
    every="".join(f'<li>{link(e,"")} <b>{pct(e["F"]["p"])}</b></li>' for e in sorted(E,key=lambda e:re.sub(r"^(el|la|los|las|os|as|a) ","",picture.flat(e["name"]))))
    up7=[e for e in E if e["F"]["week"]]; more=sorted(up7,key=lambda e:-e["F"]["week"])[:3]; less=sorted(up7,key=lambda e:e["F"]["week"])[:3]; ch=lambda M,w:"; ".join(f'{link(e,"")}, {num(abs(e["F"]["week"]))} hm³' for e in M if (e["F"]["week"]>0)==w)
    moved=f'<p>Los que más agua han ganado en una semana: {ch(more,True) or "ninguno"}. Los que más han perdido: {ch(less,False) or "ninguno"}.</p>'
    put(".",head(title,desc,"","nivel.png",ld("Nivel de los embalses de España",'',F,desc))+f'''<body>{tank(F,'<h1>Embalses de España</h1>',body,marks,F["year"][1] if F["year"] else F["p"],"home",note="Misma semana<br>de otros años")}
<main>{SEARCH}<section><h2>Cada semana desde {S0(S)}</h2>{chart(S,F)}{facts_list(F)}{moved}{CUTS}</section>
<section class="wall"><h2>Cuenca a cuenca</h2><p>Cada hueco es un embalse, ancho según el agua que cabe en él.</p>{rows}</section>
{picture_part("",title,"")}
<section><h2>Pueblos de antes del embalse</h2><p>En el sitio de {len(drowned)} de estos embalses había algún pueblo. Aquí tienes su mapa antiguo, con el agua de hoy encima.</p><ul class="under">{under}</ul><p><a data-ev="book" href="https://www.amazon.es/dp/B0HXZ972R8">El libro: Atlas de los pueblos sumergidos</a></p></section>
<section id="todos"><h2>Los {len(E)}, uno a uno</h2><p><a href="datos.csv" download data-ev="print">Descargar la tabla (CSV)</a></p><ul class="all">{every}</ul></section></main>
{foot(last,"./")}{script("",-1)}''')
    # ---- basins
    for b in B.values():
        f=b["F"]; up="../../"; t=TITLE(b['name'])
        d=f'El {short} los embalses están al {num(f["p"],1)} %: {num(f["v"])} hm³. Los {len(b["E"])} embalses de la cuenca, con la semana pasada, el año pasado y la media de diez años.'
        cell=lambda x:pct(x[1]) if x else "falta"; wk=lambda x:"falta" if x is None else "0" if round(x)==0 else ("+" if x>0 else "−")+num(abs(x))
        table="".join(f'<tr><th scope="row">{link(e,up)}</th><td class="v"><i style="--p:{min(100,e["F"]["p"]):.0f}"></i>{pct(e["F"]["p"])}</td><td>{num(e["F"]["v"])}<small> de {num(e["F"]["c"])}</small></td><td>{wk(e["F"]["week"])}</td><td>{cell(e["F"]["year"])}</td><td>{cell(e["F"]["mean"])}</td></tr>' for e in b["E"])
        marks=years(f,Y)
        put(b["slug"],head(f'{t}: al {num(f["p"],1)} % esta semana',d,b["slug"],b["slug"]+"nivel.png",ld(t,b["slug"],f,d),2)+f'''<body>{tank(f,f'<nav><a href="{up}">Embalses de España</a></nav><h1>{t}</h1>',f'<p class="big">{num(f["p"],1)}<small>&nbsp;%</small></p><p class="hm">{num(f["v"])} de {num(f["c"])} hm³ <br>el {date}</p>{versus(f,1)}{lead(f,Y)}',marks,f["year"][1],note="Misma semana<br>de otros años")}
<main>{SEARCH}<section><h2>Cada semana desde {S0(b["r"])}</h2>{chart(b["r"],f)}{facts_list(f)}</section>
<section><h2>Sus {len(b["E"])} embalses</h2><div class="scroll"><table><thead><tr><th>Embalse</th><th>Lleno</th><th>Agua, hm³</th><th>En una semana, hm³</th><th>Hace un año</th><th>Media de diez años</th></tr></thead><tbody>{table}</tbody></table></div>{CUTS}</section>{picture_part(b["slug"],t,up)}</main>{foot(last,up)}{script(up,-1)}''')
    # ---- reservoirs
    paged=[e for e in E if e["page"]]
    for e in paged:
        f=e["F"]; up="../"; b=B[e["basin"]]; n=e["name"]; nr=e.get("near",[]); vill=[x[0].split("/")[-1] for x in nr]
        t=f'{EMB(n)}: al {num(f["p"])} % esta semana'; near="Cerca de "+(", ".join(vill[:-1])+" y "+vill[-1])+". " if vill else ""
        d=f'{num(f["v"])} de {num(f["c"])} hm³ el {short}. '+(f'Hace un año, el {num(f["year"][1])} %. ' if f["year"] else "")+(f'Media de diez años, el {num(f["mean"][1])} %. ' if f["mean"] else "")+near
        marks=[m for m in ((f["year"][1],"Hace un año") if f["year"] else None,(f["mean"][1],"Media de 10 años") if f["mean"] else None,) if m]
        a=e.get("before"); was=""
        if a: was=f'<section class="was"><h2>Antes del agua</h2><p>Aquí {"estaba" if len(a)==1 else "estaban"} '+", ".join(f'<a href="/pueblos-sumergidos/{s}/">{esc(m)}</a>' for m,s in a[:-1])+(" y " if len(a)>1 else "")+f'<a href="/pueblos-sumergidos/{a[-1][1]}/">{esc(a[-1][0])}</a>. Mira {"su mapa antiguo" if len(a)==1 else "sus mapas antiguos"}, con el embalse de hoy encima.</p></section>'
        towns=""
        if nr: towns='<section><h2>Los pueblos más cercanos</h2><ul class="under">'+"".join(f'<li><a href="/pueblos/{s}/">{esc(m)}</a>'+("" if e.get("beside") else f', a unos {max(1,round(k))} km')+"</li>" for m,s,k,_ in nr)+"</ul></section>"
        i=b["E"].index(next(x for x in b["E"] if x["slug"]==e["slug"])); other=[x for x in b["E"] if x["page"] and x is not e]
        other=sorted(other,key=lambda x:(x["x"]-e["x"])**2*.58+(x["y"]-e["y"])**2 if "x" in x and "x" in e else 99)[:5]
        put(e["slug"],head(t,d.strip(),e["slug"]+"/",e["slug"]+"/nivel.png",ld(f"{EMB(n)}: nivel",e["slug"]+"/",f,d.strip()),1)+f'''<body>{tank(f,f'<nav><a href="{up}">Embalses de España</a></nav><h1>{esc(EMB(n))}</h1>',f'<p class="big">{num(f["p"])}<small>&nbsp;%</small></p><p class="hm">{num(f["v"])} de {num(f["c"])} hm³ <br>el {date}</p>{versus(f)}{lead(f,Y)}',marks,f["year"][1] if f["year"] else f["p"],gap=5)}
<main><section><h2>Cada semana desde {S0(e["r"])}</h2>{chart(e["r"],f)}{facts_list(f)}</section>{was}{towns}{picture_part(e["slug"]+"/",t,up)}
<section><h2>Otros embalses cerca</h2><ul class="under">{"".join(f"<li>{link(x,up)} <b>{pct(x['F']['p'])}</b></li>" for x in other)}</ul><p><a href="{up}{b["slug"]}">Todos los {TITLE(b["name"])[9:]}</a></p>{CUTS}</section>{SEARCH}</main>{foot(last,up)}{script(up,nr[0][3] if nr else -1)}''')
    # ---- the figures, the list of the search, the map of the site
    c=io.StringIO(); w=csv.writer(c,delimiter=";",lineterminator="\n"); w.writerow(["fecha","cuenca","embalse","agua_hm3","capacidad_hm3","porcentaje","cambio_semana_hm3","hace_un_ano_porcentaje","media_diez_anos_porcentaje","fuente"]); z=lambda x,k=1:"" if x is None else num(x,k).replace(".","")
    for e in E: f=e["F"]; w.writerow([last,B[e["basin"]]["name"],e["name"],z(f["v"],0),z(f["c"],0),z(f["p"]),z(f["week"],0),z(f["year"] and f["year"][1]),z(f["mean"] and f["mean"][1]),"MITECO, Boletín hidrológico; cuentas de cesio.es/embalses"])
    (OUT/"datos.csv").write_text("\ufeff"+c.getvalue(),encoding="utf-8",newline="")
    (OUT/"lista.json").write_text(json.dumps([[e["name"],e["slug"] if e["page"] else "",e.get("x"),e.get("y"),round(e["F"]["p"]),B[e["basin"]]["name"],e["file"]] for e in E]+[[b["name"],b["slug"][:-1],None,None,round(b["F"]["p"]),"Cuenca",b["name"]] for b in B.values()],ensure_ascii=False,separators=(",",":")),encoding="utf-8",newline="\n")
    urls=[""]+[b["slug"] for b in B.values()]+[e["slug"]+"/" for e in paged]
    (OUT/"sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+"".join(f"<url><loc>{BASE}{u}</loc><lastmod>{last}</lastmod></url>\n" for u in urls)+"</urlset>\n",encoding="utf-8",newline="\n"); (OUT/".nojekyll").touch()
    # ---- the pictures
    say=lambda f,d:[(f["year"] and f'Hace un año: {num(f["year"][1],d)} %'),(f["mean"] and f'Media de diez años: {num(f["mean"][1],d)} %')]
    picture.draw(OUT/"nivel.png","Embalses de España",F,num(F["p"],1),f'{num(F["v"])} hm³, el {date}',say(F,1),"cesio.es/embalses")
    for b in B.values(): picture.draw(OUT/b["slug"]/"nivel.png","Embalses: "+b["name"],b["F"],num(b["F"]["p"],1),f'{num(b["F"]["v"])} hm³, el {date}',say(b["F"],1),"cesio.es/embalses")
    for e in paged: picture.draw(OUT/e["slug"]/"nivel.png",EMB(e["name"]),e["F"],num(e["F"]["p"]),f'{num(e["F"]["v"])} hm³, el {date}',say(e["F"],0),"cesio.es/embalses/"+e["slug"])
    old.write_text(json.dumps(dict(source="MITECO, Boletín hidrológico",date=last,hm3=F["v"],capacity=F["c"],percent=round(F["p"],2),reservoirs={e["slug"]:[e["F"]["v"],e["F"]["c"]] for e in E}),ensure_ascii=False,indent=0),encoding="utf-8",newline="\n")
    print(last,len(E),"reservoirs,",len(paged),"with a page,",num(F["p"],2),"%")
if __name__=="__main__":
    f=Path(sys.argv[1]) if len(sys.argv)>1 else L.fetch(HERE/"_file.mdb"); R=L.read(f)
    if len(sys.argv)<2: f.unlink()
    main(R)
