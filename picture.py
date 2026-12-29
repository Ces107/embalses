"""nivel.png of each page, 1200x675: the same vessel as the page. It is also the preview of the link."""
import unicodedata
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
HERE=Path(__file__).parent; WALL="#d3d6cf"; INK="#14211f"; WATER="#0f4b48"; WET="#eef6f1"; RED="#c8202a"
flat=lambda s:"".join(c for c in unicodedata.normalize("NFD",s.lower()) if not unicodedata.combining(c))
@lru_cache(99)
def font(w,s): return ImageFont.truetype(str(HERE/f"data/{w}.ttf"),s)
def draw(path,name,F,big,under,lines,sign):
    W,H=1200,675; y=round(H*(1-min(100,F["p"])/100))
    def layer(bg,ink,red):
        im=Image.new("RGB",(W,H),bg); d=ImageDraw.Draw(im); s=66
        while font("bold",s).getlength(name)>980: s-=2
        d.text((150,34),name,font=font("bold",s),fill=ink); d.text((140,86),big,font=font("bold",300),fill=ink); d.text((150+font("bold",300).getlength(big),238),"%",font=font("bold",130),fill=ink)
        d.text((150,430),under,font=font("medium",44),fill=ink); t=488
        for l in lines:
            if l: d.text((150,t),l,font=font("medium",44),fill=ink); t+=52
        d.text((150,620),sign,font=font("bold",32),fill=ink); c="Datos: MITECO, Boletín hidrológico"; d.text((W-34-font("medium",28).getlength(c),623),c,font=font("medium",28),fill=ink)
        return im
    im=layer(WALL,INK,RED); wet=layer(WATER,WET,WET); im.paste(wet.crop((0,y,W,H)),(0,y)); d=ImageDraw.Draw(im)
    d.rectangle((0,0,104,H),fill="#f6f7f3")
    for n in range(0,100,2):   # the staff: a mark each two per cent, a number each ten
        a=H-H*n/100
        if n%10==0: d.text((12,a-40),str(n) if n else "",font=font("bold",34),fill=RED)
        if (n//2)%2==0: d.rectangle((62 if n%10 else 50,a-H/50,104,a),fill=INK)
    if y<H:
        o=Image.new("RGB",(104,H-y),WATER); im.paste(Image.blend(im.crop((0,y,104,H)),o,.5),(0,y))
    im.quantize(48,dither=Image.Dither.NONE).save(path,optimize=True)
