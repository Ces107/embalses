"""The weekly file of the Ministry (Boletin hidrologico, Historico de embalses) -> what the pages say.
read(mdb) -> {(basin, name in the file): {date: (hm3 now, hm3 when full)}}
Comparisons are made as the Ministry makes them in its own weekly table: the same week in order of each year (the 51st with the 51st), and the mean of the ten years before."""
import datetime as D,io,time,urllib.request,zipfile
from pathlib import Path
URL="https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/boletin-hidrologico/Historico-de-embalses/BD-Embalses.zip"
MONTH="enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
def fetch(out):
    """The server sometimes cuts the file short: go on from where it stopped."""
    d=b""
    for i in range(12):
        try:
            with urllib.request.urlopen(urllib.request.Request(URL,headers={"User-Agent":"embalses/1.0",**({"Range":f"bytes={len(d)}-"} if d else {})}),timeout=180) as r:
                if d and r.status!=206: d=b""
                while c:=r.read(1<<16): d+=c
        except Exception as e: print("again:",repr(e)[:90])
        try: z=zipfile.ZipFile(io.BytesIO(d)); n=next(n for n in z.namelist() if n.lower().endswith((".mdb",".accdb"))); out.write_bytes(z.read(n)); return out
        except (zipfile.BadZipFile,StopIteration): time.sleep(5)
    raise SystemExit("the file of the Ministry could not be read")
def read(p):
    from access_parser import AccessParser
    a=AccessParser(str(p)); T=a.parse_table(next(n for n in a.catalog if n.startswith("T_Datos Embalses"))); R={}; clean=lambda s:str(s).strip("' ")
    num=lambda s:float(clean(s).replace(".","").replace(",","."))
    for d,b,e,c,v in zip(T["FECHA"],T["AMBITO_NOMBRE"],T["EMBALSE_NOMBRE"],T["AGUA_TOTAL"],T["AGUA_ACTUAL"]):
        if v is None or c is None or clean(v)=="" or clean(c)=="": continue
        if num(c)>0: R.setdefault((clean(b),clean(e)),{})[clean(d)[:10]]=(num(v),num(c))
    return R
def total(L):
    """Several reservoirs as one."""
    S={}
    for r in L:
        for d,(v,c) in r.items(): a,b=S.get(d,(0,0)); S[d]=(a+v,b+c)
    return S
day=D.date.fromisoformat
def say_day(s,year=True): return f"{int(s[8:])} de {MONTH[int(s[5:7])-1]}"+(f" de {s[:4]}" if year else "")
def facts(r,last,weeks):
    """weeks: every date of the file. None where the file has no figure."""
    k=sorted(r); v,c=r[last]; pc=lambda d:100*r[d][0]/r[d][1]; Y=int(last[:4]); by={}
    for d in weeks: by.setdefault(int(d[:4]),[]).append(d)
    n=by[Y].index(last); same={}
    for y,l in by.items():
        if y<Y and l[0][5:7]=="01" and n<len(l) and l[n] in r: same[y]=l[n]
    i=weeks.index(last); w=weeks[i-1] if i and weeks[i-1] in r and (day(last)-day(weeks[i-1])).days<=9 else None
    # one week far below both neighbours is a slip of the file (Tous, 22 Sep 2026)
    slip={b for a,b,z in zip(k,k[1:],k[2:]) if r[b][0]<.6*min(r[a][0],r[z][0]) and min(r[a][0],r[z][0])-r[b][0]>.02*r[b][1]}
    # the first filling is not a drought: the lowest is looked for after the first time it reached 40 %
    f=next((d for d in k if pc(d)>=40),None); s=[d for d in k if f and d>=f and d not in slip]; low=min(s,key=pc) if s else None; full=[d for d in k if pc(d)>=95]; high=max(k,key=pc)
    ten=[same[y] for y in range(Y-10,Y) if y in same]; mean=(sum(r[d][0] for d in ten)/len(ten),sum(r[d][1] for d in ten)/len(ten)) if len(ten)==10 else None
    still=0
    while still+1<len(k) and r[k[-2-still]][0]==v: still+=1
    years={y:pc(d) for y,d in same.items() if not f or d>=f}
    return dict(v=v,c=c,p=100*v/c,week=v-r[w][0] if w else None,year=(r[same[Y-1]][0],pc(same[Y-1])) if Y-1 in same else None,mean=(mean[0],100*mean[0]/mean[1]) if mean else None,
        same=years,low=(pc(low),low) if low else None,full=full[-1] if full else None,high=(pc(high),high),first=k[0],still=(still,k[-1-still]))
def rank(F,Y):
    """One sentence that is only of this place: how this week stands among the same week of every year."""
    p,S=F["p"],F["same"]
    if len(S)<8: return ""
    y0=min(S); more=[y for y in S if S[y]>=p]; less=[y for y in S if S[y]<=p]; hi=max(more,default=None); lo=max(less,default=None)
    if not more: return f"Nunca había estado tan lleno en esta semana del año. Hay datos desde {y0}."
    if not less: return f"Nunca había estado tan vacío en esta semana del año. Hay datos desde {y0}."
    if Y-hi>=5: return f"No estaba tan lleno en esta semana del año desde {hi}."
    if Y-lo>=5: return f"No estaba tan vacío en esta semana del año desde {lo}."
    n=len(S); m=sum(S[y]>p for y in S); of=f"de los últimos {n}" if Y-y0==n else f"de los {n} con datos"
    return f"En esta misma semana estuvo más lleno en {m} {of.replace(" con datos"," años con datos") if "datos" in of else of+" años"}." if m>1 else ("En esta misma semana estuvo más lleno solo un año, "+str(max(S,key=S.get))+f", {of}." if m else "")
