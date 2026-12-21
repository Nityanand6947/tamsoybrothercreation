"""GHAT / case di lago — handmade architectural kit and streetside props.

Build the procedural tile atlas first, then model in Blender:
    python art/villages.py --atlas
    blender --background --factory-startup --threads 2 --python-exit-code 1 --python art/villages.py

The atlas pass uses NumPy, Pillow and SciPy. Blender uses its bundled NumPy.
The saved gallery includes the editable structures and their hidden distance
variants. The browser reads SER1 geometry followed by the AOM1 occlusion data.

Blender coordinates are metres, Z up, +Y into the house. The front entrance is
the local origin. No imported meshes, photographs, or network dependencies.
"""
from pathlib import Path
from math import *
from random import Random
import os, struct, sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SURFACE = ROOT/'public'/'surface'/'villages.webp'
MODELS = ROOT/'public'/'models'/'villages.bin'
SIZE = 376
PADDING = 4
SIGNS = [
    ('PANIFICIO','FORNO DI SERA', '#633923', '#f7d99d'),
    ('ARTIGIANALE','GELATERIA', '#ede4c2', '#326359'),
    ('BOTTEGA','BELVEDERE', '#2d463b', '#e7d29a'),
    ('LAGO DI SERA','ALBERGO', '#6e3228', '#eddcb0'),
    ('FIORI E PIANTE','FLORA', '#e5cdb1', '#6d4231'),
    ('TRATTORIA','DUE PINI', '#27524e', '#e8d396'),
    ('OFFICINA','MOTORE', '#293d4b', '#ebe0be'),
    ('CASA','BELLAVISTA', '#ded0a6', '#49322a'),
    ('CAFFETTERIA','CAFFÈ LUNA', '#322621', '#edd69c'),
    ('PENSIONE','VILLA ALBA', '#393933', '#ddd6a8'),
    ('LIBRERIA','CENTRALE', '#7b392a', '#f0d7a4'),
    ('RIFUGIO','STELLA', '#384839', '#ffedce'),
    ('GASTRONOMIA','ALIMENTARI', '#beae82', '#574438'),
    ('HOTEL','LA ROCCA', '#244247', '#efd38c'),
    ('CARTOLERIA','SAN LUCA', '#c4b598', '#524134'),
    ('BICICLETTE','CICLI ALPI', '#203a3e', '#e7d2af'),
]
PLASTER, STONE, LIMESTONE, COBBLES, COPPI, SLATE, WOOD, IRON = range(8)
LOUVER, GLASS, DRAPES, DISPLAY, OAK, ROLLER, CANVAS, ROSETTE = range(8,16)
CLOCK, LEAD, PANEL, BRICK, BRONZE, PATINA, RAIL, PLANT = range(16,24)
SIGN, CREST, CHALK, TILE, SHUT, CIRCLE, ORNAMENT, MOSS, BRASS = 24,40,41,42,43,44,45,46,47
SNACKS, OLIVES, BERRIES, TULIPS, BRACKEN, LAVENDER, LYRE, SUNDIAL = range(48,56)
BANNER, PLATFORM, FACADE, BRICKS, BROOM, GRAVEL, BRUSHED, PLAIN = range(56,64)

def atlas():
    from PIL import Image, ImageDraw, ImageFont
    from scipy.ndimage import map_coordinates, gaussian_filter
    rng=Random(471)
    rg=np.random.default_rng(411)
    u=rng.uniform
    n=SIZE
    Y,X=np.mgrid[:n,:n].astype(np.float32)/n
    table=Image.new('RGBA',(8*(n+2*PADDING),)*2)
    def field(nx,ny=None):
        ny=ny or nx
        return map_coordinates(rg.standard_normal((ny,nx),dtype=np.float32),[Y*ny,X*nx],order=3,mode='grid-wrap')
    cloud=field(4)*.43+field(11)*.311+field(25)*.21+field(47)*.207+field(108)*.165+field(212)*.121
    rough=rg.standard_normal(X.shape,dtype=np.float32)
    grit=field(118)*.5+rough*.5
    scale=lambda c,s:tuple(round(max(0,min(i*s,255))) for i in c[:3])
    def normal(c,noise,mask=255):
        m=np.asarray(c,dtype=np.float32)
        pixels=(m+noise[:,:,None])
        return image(pixels,mask)
    def image(pixels,mask=255):
        p=np.zeros((n,n,4),np.uint8)
        p[:,:,:3]=np.clip(pixels,0,255).astype(np.uint8)
        p[:,:,3]=mask
        return Image.fromarray(p)
    def put(slot,im,tile=False):
        a=np.array(im.convert('RGBA'))
        a=np.pad(a,((PADDING,PADDING),(PADDING,PADDING),(0,0)),mode='wrap' if tile else 'edge')
        table.paste(Image.fromarray(a),(slot%8*(n+PADDING*2),slot//8*(n+PADDING*2)))
    def lamp(im):
        return ImageDraw.Draw(im)
    def splash(im,s=.2,b=0):
        arr=np.array(im.convert('RGBA'),dtype=np.float32)
        light=(cloud*15+grit*16+rough*3)*s+b
        return image(arr[:,:,:3]+light[:,:,None],arr[:,:,3])
    def font(filename,size):
        candidates=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/filename,
                    Path('/usr/share/fonts/truetype/dejavu')/'DejaVuSerif.ttf']
        for ff in candidates:
            if ff.exists():return ImageFont.truetype(str(ff),size)
        return ImageFont.load_default(size)
    def centered(draw,x,y,text,face,col,stroke=0):
        draw.text((x,y),text,font=face,anchor='mm',fill=col,stroke_width=stroke)
    def lettering(im,text,w,h,y,ink,face='georgiab.ttf',tr=0):
        layer=Image.new('L',(2200,210))
        d=ImageDraw.Draw(layer)
        f=font(face,131)
        cursor=2
        for c in text:
            d.text((cursor,144),c,font=f,anchor='ls',fill=255)
            cursor+=d.textlength(c,font=f)+tr
        if layer.getbbox() is None:return
        layer=layer.crop(layer.getbbox()).resize((w,h),Image.Resampling.LANCZOS)
        inkLayer=Image.new('RGB',(w,h),ink)
        im.paste(inkLayer,((n-w)//2,y-h//2),layer)
    def rect(d,x0,y0,x1,y1,w,fill,out):
        d.rectangle((x0,y0,x1,y1),fill=fill,outline=out,width=w)
    # Plaster and aggregate. Trace conventional hair cracks and small exposed stones.
    cracks=Image.new('L',(n,n))
    cr=ImageDraw.Draw(cracks)
    def fissure(x,y,k,a):
        for j in range(k):
            a+=u(-.56,.56)
            d=a+u(-.54,.56)
            v=(x+sin(d)*u(.75,5.32),y+cos(d)*u(1.5,7.7))
            cr.line((x,y,*v),fill=int(u(6,43)),width=1)
            if k>12 and u(0,1)<.116:fissure(x,y,rng.randint(3,10),d+.83)
            x,y=v
    for _ in range(9):fissure(u(12,364),u(22,350),rng.randint(5,28),u(-.8,.8))
    erosion=np.maximum(0,-cloud+field(6,3)*.65+grit*.37-.82)
    lime=.548*cloud*15+rough*8-field(28,9)*2.-erosion*26.-np.array(cracks,dtype=np.float32)
    put(PLASTER,normal([230,225,212],lime),True)
    vein=np.clip(1.-np.abs(field(4,8)+cloud*.31+grit*.121)*12,0,1)
    put(LIMESTONE,normal([225,220,205],cloud*8+grit*10+vein*13.4-erosion*17),True)
    put(IRON,normal([214,210,198],grit*8+rough*5+cloud*16.-erosion*52.),True)
    put(BRUSHED,normal([214,212,208],field(12,235)*7.+grit*6+rough*3+cloud*2.-erosion*13.),True)
    put(PLAIN,normal([251,251,251],grit*3+rough*3),True)
    put(GRAVEL,normal([168,160,142],cloud*17+rough*19+grit*28),True)
    # Tileable, irregular coursed masonry. Recess each joint by its height gradient.
    def masonry(slot,rows,cols,col,w,chaos,wear=.64):
        face=Image.new('RGB',(n,n),scale(col,.49))
        heights=Image.new('L',(n,n))
        d,h=lamp(face),lamp(heights)
        dy=n/rows;dx=n/cols
        z=np.arange(rows,dtype=float)*dy+rg.uniform(-1,1,rows)*dy*.158*chaos
        for i in range(rows):
            x=np.arange(cols)*dx+rg.uniform(-.292,.292,cols)*dx*chaos+dx*(i%2*.5)
            y1=z[i];y2=z[(i+1)%rows]+(n if i==rows-1 else 0)
            for k in range(cols):
                x1=x[k];x2=x[(k+1)%cols]+(n if k==cols-1 else 0)
                color=scale(col,u(.765,1.306))
                dim=round(u(165,247))
                radius=(y2-y1)*u(.04,.182)*chaos
                for a in range(-1,2):
                    for b in range(-1,2):
                        box=(x1+w+a*n,y1+w+b*n,x2-w+a*n,y2-w+b*n)
                        if box[2]<0 or box[3]<0 or box[0]>=n or box[1]>=n:continue
                        d.rounded_rectangle(box,radius=radius,fill=color)
                        h.rounded_rectangle(box,radius=radius,fill=dim)
        warp=np.array([Y*n+(cloud*2.7+grit)*chaos,X*n+(field(8)*1.13+cloud*1.94+rough*.31)*chaos])
        rise=gaussian_filter(map_coordinates(np.array(heights,dtype=float),warp,mode='grid-wrap'),.86,mode='wrap')
        arr=np.array(face,dtype=np.float32)
        rgb=np.stack([map_coordinates(arr[:,:,i],warp,mode='grid-wrap') for i in range(3)],-1)
        light=(rise-np.roll(rise,1,0))*.698+(rise-np.roll(rise,1,1))*.385
        shade=(light+(rough*13+cloud*18+grit*8)*wear-erosion*21)
        put(slot,image(rgb+shade[:,:,None]),True)
    masonry(STONE,9,5,(161,149,133),1.5,1.23,1.25)
    masonry(COBBLES,12,8,(188,173,149),.92,.293)
    masonry(SLATE,11,15,(148,154,158),.69,.2,.96)
    masonry(BRICK,11,6,(171,101,64),1.24,.47,1.021)
    masonry(BRICKS,7,5,(205,195,174),.85,.374,.88)
    masonry(PLATFORM,5,4,(200,193,174),1.36,.174,.67)
    # Half cylinders, all overlapped by the tile of the row above.
    a=X*7+.024*cloud; b=Y*6+field(7,3)*.037
    wave=(a%1-.5)
    arc=np.sqrt(np.clip(.25-wave*wave,0,1))
    row=b%1
    rand=rg.uniform(-1,1,(6,7))[np.floor(b).astype(int)%6,np.floor(a).astype(int)%7]
    h=-60+142*arc+wave*63.+rand*27+rough*9+cloud*11-erosion*31
    h+=np.where(row<.09,-61+row*271,0)+np.where(row>.94,20.,0)
    put(COPPI,normal([176,88,48],h),True)
    e=field(66,6)+field(160,11)*.65+field(42,8)*.39
    plank=field(9,1)*18
    wood=cloud*8+e*13.8+grit*9.41+plank-53*np.clip(1-abs((X*8)%1-.5)*53.,0,1)
    put(WOOD,normal([187,143,97],wood),True)
    put(PANEL,normal([188,182,163],wood),True)
    put(BRONZE,normal([162,131,84],cloud*16.1+grit*8),True)
    put(PATINA,normal([115,155,138],cloud*31+grit*10-42*erosion-71*np.clip(1-abs((X*6)%1-.5)*68.,0,1)),True)
    # Louvered shutters.
    m=normal([220,218,195],wood*.45+np.clip((Y*22%1+.3)**2*92-122,-123,91))
    d=lamp(m)
    for x in [0,n-34]:
        rect(d,x,0,x+34,n,2,(183,177,153),(89,86,71))
        d.line((x+3,1,x+3,n),fill=(234,223,205),width=3)
    for y in [0,n//2,n-16]:rect(d,0,y,n,y+16,2,(169,164,147),(72,69,55))
    for y in [44,307]:rect(d,1,y,29,y+14,2,(54,49,41),(94,83,60))
    put(LOUVER,splash(m,.34))
    put(ROLLER,normal([158,156,147],grit*7+cloud*15+(Y*29%1-.55)*63.-76*np.clip(1.-abs((Y*29)%1-.5)*15,0,1)),True)
    # Atlas opacity is a material mask. Only the glass receives reflections.
    def glass(index,bright=False,curtains=False,shop=False):
        m=normal([46,52,61],cloud*8.15+rough*3,102)
        d=lamp(m)
        if shop:
            for j in range(3):
                y=103+j*87
                for i in range(28):
                    x=i*14+u(-8.1,2.1)
                    h=u(13,44)
                    c=rng.choice([(106,85,54,149),(109,104,75,149),(46,63,51,149),(90,72,49,143),(124,94,58,139)])
                    rect(d,x,y-h,x+u(6,15),y,1,c,(45,41,38,151))
                rect(d,6,y,n-7,y+6,1,(101,85,63,159),(63,56,48,143))
            for x in [61,181,300]:d.ellipse((x-8,43,x+8,54),fill=(237,205,142,54))
            lettering(m,'•  APERTO  •',135,14,148,(205,196,151))
        if curtains:
            for left in (True,False):
                for i in range(64):
                    k=n*.35*i/64
                    p=[]
                    for j in range(17):
                        y=j*n/16
                        x=k*(.43+.71*abs(.54-j/16)**.6)+sin(k*.13+j*.75)*4.
                        p.append((x if left else n-x,y))
                    color=int(124+23*sin(k*.35)+u(-13,15))
                    d.line(p,fill=(color+5,color,color-11,111),width=4)
        if bright:
            d.polygon([(0,0),(n,0),(n,n*.28),(0,n*.69)],fill=(88,106,119,78))
        for x,y in [(0,0)]:rect(d,x,y,n-1,n-1,15,None,(32,31,26,255))
        frame=(126,99,68,255) if shop else (182,166,135,255)
        rect(d,12,12,n-12,n-12,7,None,frame)
        for x in ([119,252] if shop else [n/2]):
            rect(d,x-7,14,x+7,n-14,3,frame,(53,42,32,255))
        for y in ([87] if shop else [n*.32,n*.671]):
            rect(d,15,y-4,n-14,y+4,2,frame,(47,41,35,255))
        put(index,splash(m,.132))
    glass(GLASS,True);glass(DRAPES,False,True);glass(DISPLAY,False,False,True)
    m=normal([92,63,42],wood*.44)
    d=lamp(m)
    for x in (21,198):
        for y0,y1 in [(19,218),(238,350)]:
            rect(d,x,y0,x+150,y1,8,(63,42,29),(47,35,23))
            rect(d,x+14,y0+12,x+136,y1-12,5,(104,72,48),(124,95,63))
            rect(d,x+23,y0+22,x+127,y1-21,3,(82,56,36),(61,48,31))
        d.ellipse((x+66,174,x+90,189),fill=(174,138,77),outline=(39,30,17),width=4)
    rect(d,0,0,n-1,n-1,7,None,(45,37,29))
    put(OAK,splash(m,.38))
    # Linen awning striped with alternating pigment and a sun-bleached edge.
    stripe=np.where((X*6)%1<.52,.092,.962)
    h=cloud*8+rough*6+field(165,3)*3
    put(CANVAS,normal([236,228,204],h,np.uint8(stripe*255)),True)
    rose=normal([49,42,37],cloud*6)
    d=lamp(rose)
    for r in range(12):
        a=pi*r/6
        t=np.arange(18)/17*tau
        for j in range(2):
            col=rng.choice([(67,65,112),(102,44,23),(123,74,40),(63,94,109),(65,92,80)])
            m0,m1,m2=(125,38,22) if j==0 else (57,21,14)
            d.polygon([(n/2+cos(a)*(m0+sin(q)*m1)-sin(a)*cos(q)*m2,n/2+sin(a)*(m0+sin(q)*m1)+cos(a)*cos(q)*m2) for q in t],fill=col+(100,),outline=(179,146,101),width=3)
    for j in (3,17,90,168,181):d.ellipse((n/2-j,n/2-j,n/2+j,n/2+j),outline=(190,166,116),width=7)
    put(ROSETTE,splash(rose,.42))
    face=normal([223,207,168],grit*6+cloud*11)
    d=lamp(face)
    for radius,width in [(187,10),(172,2),(148,3),(105,2),(45,3)]:
        d.ellipse((188-radius,188-radius,188+radius,188+radius),outline=(52,42,30),width=width)
    for i in range(60):
        a=i*pi/30
        def hand(a,length):return (188+sin(a)*length,188-cos(a)*length)
        d.line([hand(a,155 if i%5==0 else 161),hand(a,168)],fill=(40,36,23),width=4 if i%5==0 else 2)
        if i%5==0:
            s=['XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI'][i//5]
            centered(d,*hand(a,126),s,font('georgiab.ttf',20),(63,49,31))
    for a,l,w in [(-1.04,83,9),(.981,130,6)]:
        d.line([hand(a,-16),hand(a,l)],fill=(21,21,19),width=w)
    d.ellipse((175,175,201,201),fill=(130,96,55),outline=(27,22,17),width=3)
    put(CLOCK,face)
    m=normal([57,65,79],cloud*31+grit*10,110)
    d=lamp(m)
    for k in range(-10,22):
        for sign in (-1,1):d.line([(k*62,0),(k*62+sign*495,n)],fill=(28,27,24,255),width=4)
    rect(d,0,0,n-1,n-1,16,None,(40,42,37,255))
    put(LEAD,m)
    put(RAIL,normal([97,93,80],cloud*17+rough*9),True)
    # Small overlapping cypress sprays. The multi-scale shading breaks up the
    # profiles of the hand-modelled branch clusters without transparent cards.
    tree=normal([38,48,29],cloud*17+grit*19+rough*7)
    d=lamp(tree)
    for i in range(675):
        x=u(-24,n+28);y=u(-40,n+49)
        angle=u(-.64,.64);length=u(21,64)
        xx=x+length*sin(angle);yy=y-length*cos(angle)
        d.line((x,y,xx,yy),fill=(43,42,19),width=2)
        tint0=rng.choice([(82,105,46),(97,110,48),(60,86,44),(87,101,56),(111,127,61)])
        value=u(.57,1.43)
        for k in range(13):
            f=k/13;px=x+(xx-x)*f;py=y+(yy-y)*f
            for sign in (-1,1):
                a=angle+u(.24,.91)*sign*(1-.5*f)
                size=length*u(.22,.44)*(1-f*.41)
                tx=px+sin(a)*size;ty=py-cos(a)*size
                c=scale(tint0,value*u(.721,1.28)*(.57+.69*f))
                d.line((px,py,tx,ty),fill=c,width=rng.randint(1,4))
                d.line((px,py,tx-1,ty-1),fill=scale(c,1.27),width=1)
    put(PLANT,splash(tree,.538),True)
    # Painted shop fascias. Glyphs are rasterized from the host's system fonts.
    for i,(category,name,base,ink) in enumerate(SIGNS):
        m=Image.new('RGB',(n,n),base)
        d=lamp(m)
        rect(d,3,14,n-4,n-14,3,None,ink)
        rect(d,7,20,n-8,n-20,1,None,ink)
        d.line((31,95,75,95),fill=ink,width=2)
        d.line((n-75,95,n-31,95),fill=ink,width=2)
        lettering(m,category,min(190,14*len(category)),39,95,ink,'arialbd.ttf',21)
        lettering(m,name,min(327,35*len(name)),111,219,ink,'georgiab.ttf' if i%3!=1 else 'pala.ttf',4)
        d.polygon([(186,299),(197,314),(186,329),(175,314)],fill=ink)
        d.line((92,314,162,314),fill=ink,width=3)
        d.line((212,314,282,314),fill=ink,width=3)
        put(SIGN+i,splash(m,.345))
    m=normal([32,72,78],grit*8+cloud*6)
    d=lamp(m)
    d.polygon([(64,61),(312,61),(294,237),(188,321),(82,237)],fill=(199,171,94))
    d.polygon([(81,80),(294,80),(274,224),(188,293),(98,224)],fill=(117,44,29))
    d.polygon([(99,213),(156,124),(179,170),(219,107),(273,217)],fill=(219,204,173))
    d.line([(134,224),(238,224)],fill=(239,201,123),width=7)
    put(CREST,splash(m,.44))
    chalk=normal([38,44,41],grit*9)
    d=lamp(chalk);white=(207,201,184)
    rect(d,7,7,n-8,n-8,3,None,white)
    centered(d,188,61,'del giorno',font('georgiai.ttf',47),white)
    for k,s in enumerate(['Pasta fresca','Pane caldo','Torta di mele','Caffè e tè']):
        centered(d,188,133+54*k,s,font('georgiai.ttf',26),white)
    put(CHALK,splash(chalk,.47))
    m=normal([202,188,162],cloud*21+grit*9)
    d=lamp(m)
    rect(d,9,14,366,363,9,None,(59,82,99))
    centered(d,188,184,'17',font('georgiab.ttf',178),(52,68,84))
    put(TILE,m)
    m=normal([205,196,169],wood*.33)
    d=lamp(m)
    for x in (2,188):
        rect(d,x,2,x+183,n-3,13,None,(94,83,65))
        for y in range(18,n-29,16):rect(d,x+14,y,x+170,y+12,1,(139,131,109),(83,71,58))
    put(SHUT,splash(m,.421))
    for slot,label,bg,fg in [(CIRCLE,'CAFFÈ','#2b423d','#f2dbc0'),(ORNAMENT,'SERA','#833b28','#f7dda4')]:
        m=Image.new('RGB',(n,n),bg)
        d=lamp(m)
        d.ellipse((5,5,n-6,n-6),outline=fg,width=9)
        d.ellipse((17,17,n-18,n-18),outline=fg,width=3)
        centered(d,188,187,label,font('georgiab.ttf',61),fg)
        d.polygon([(174,250),(188,235),(203,250),(188,266)],fill=fg)
        put(slot,splash(m,.4))
    put(MOSS,normal([112,113,47],cloud*26+grit*24),True)
    put(BRASS,normal([187,152,91],cloud*11+grit*8),True)
    for k,c in enumerate([(199,151,73),(97,117,54),(192,59,45),(185,67,71),(79,104,45),(136,100,161),(218,191,79)]):
        m=normal([44,68,32],cloud*21+rough*10)
        d=lamp(m)
        for a in range(652):
            x=u(0,n);y=u(0,n);radius=u(7,19)
            x0,y0=x-radius,y-radius;x1,y1=x+radius,y+radius
            col=c if u(0,1)<(.835 if k<=2 else .461) else (66,103,43)
            if k<=2:
                d.ellipse((x0,y0,x1,y1),fill=scale(col,u(.61,1.132)),outline=scale(col,.41),width=3)
                d.ellipse((x0+5,y0+3,x,y),fill=scale(col,1.34))
                d.arc((x0+3,y0+2,x1-4,y1-4),202,256,fill=scale(col,1.52),width=2)
            else:
                theta=u(0,tau)
                tip=lambda angle,length:(x+cos(angle)*length,y+sin(angle)*length)
                green=rng.choice([(56,88,41),(80,109,47),(111,144,61),(99,108,52)])
                d.polygon([tip(theta+pi,radius),tip(theta+pi*.43,radius*.594),tip(theta,radius*1.418),tip(theta-pi*.37,radius*.478)],fill=scale(green,u(.631,1.281)),outline=scale(green,.614))
                d.line((tip(theta+pi,.81*radius),tip(theta,radius*1.181)),fill=scale(green,1.331),width=1)
                if k!=4 and u(0,1)<.344:
                    shade=u(.663,1.287)
                    for j in range(5):
                        px,py=tip(theta+j*tau/5,radius*.482)
                        size=radius*.398
                        d.ellipse((px-size,py-size,px+size,py+size),fill=scale(c,shade*u(.832,1.134)),outline=scale(c,.56))
                    d.ellipse((x-2,y-2,x+2,y+2),fill=(207,168,75))
        put(SNACKS+k,splash(m,.771),True)
    m=normal([208,186,153],lime)
    d=lamp(m)
    for i in range(-6,7):
        a=i/6*pi/2
        c=(93,63,42)
        d.line([(188,97),(188+145*sin(a),97+145*cos(a))],fill=c,width=3)
        centered(d,188+168*sin(a),97+168*cos(a),str(12+i),font('georgiab.ttf',16),c)
    d.ellipse((160,69,216,125),fill=(170,104,40),outline=(91,66,34),width=4)
    centered(d,188,319,'SOL LUCET',font('georgiab.ttf',26),(101,71,54))
    put(SUNDIAL,m)
    m=normal([137,39,26],field(8,1)*26+rough*8)
    d=lamp(m)
    for x in (24,n-43):d.rectangle((x,0,x+16,n),fill=(221,170,72))
    centered(d,n//2,n//2,'S',font('georgiab.ttf',225),(237,187,86))
    put(BANNER,m)
    m=normal([215,202,166],lime*.72)
    d=lamp(m)
    for x in (3,312):
        rect(d,x,0,x+58,375,5,(41,60,54),(27,28,21))
        for y in range(9,364,11):d.line((x+5,y,x+52,y),fill=(29,42,34),width=3)
    rect(d,69,0,306,373,9,(56,60,57),(174,158,124))
    for x in (83,180,285):d.line((x,13,x,366),fill=(183,173,152),width=8)
    for y in (18,132,244,354):d.line((80,y,285,y),fill=(168,164,142),width=5)
    put(FACADE,m)
    put(BROOM,normal([178,133,81],field(177,4)*22+cloud*12+grit*12),True)
    table.save(SURFACE,quality=94,method=5,exact=True)
    (ROOT/'temp').mkdir(exist_ok=True)
    table.convert('RGB').resize((1152,1152)).save(ROOT/'temp'/'villages-atlas.png')
    print('Packed 64 materials',SURFACE.stat().st_size)

if '--atlas' in sys.argv:
    atlas()
    sys.exit(0)

import bpy
from contextlib import contextmanager
import zlib
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
scene.unit_settings.system='METRIC'

def previews():
    """Connect the same atlas in Blender's material preview. Pack it in the source file."""
    im=bpy.data.images.load(str(SURFACE))
    im.pack()
    im.alpha_mode='CHANNEL_PACKED'
    m=bpy.data.materials.new('Pawna Sarovar / stucco, stone, tile and wood')
    if m.node_tree is None:m.use_nodes=True
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    def node(typ,x,y):
        a=nodes.new(typ);a.location=(x,y);return a
    start=node('ShaderNodeTexCoord',-1300,400)
    wrap=node('ShaderNodeVectorMath',-1090,400);wrap.operation='FRACTION'
    link(start.outputs['UV'],wrap.inputs[0])
    size=node('ShaderNodeVectorMath',-875,400);size.operation='MULTIPLY'
    size.inputs[1].default_value=(SIZE/3072,SIZE/3072,1)
    link(wrap.outputs[0],size.inputs[0])
    tile=node('ShaderNodeAttribute',-856,140);tile.attribute_name='_origin'
    offset=node('ShaderNodeVectorMath',-650,400);offset.operation='ADD'
    link(size.outputs[0],offset.inputs[0]);link(tile.outputs['Vector'],offset.inputs[1])
    tex=node('ShaderNodeTexImage',-480,450);tex.image=im
    link(offset.outputs[0],tex.inputs['Vector'])
    tint=node('ShaderNodeAttribute',-462,35);tint.attribute_name='_tint'
    multiply=node('ShaderNodeMixRGB',-160,329);multiply.blend_type='MULTIPLY'
    multiply.inputs[0].default_value=1.
    fabric=node('ShaderNodeAttribute',-856,-255);fabric.attribute_name='_tile'
    stripe=node('ShaderNodeMath',-644,-255);stripe.operation='COMPARE'
    stripe.inputs[1].default_value=CANVAS;stripe.inputs[2].default_value=.25
    link(fabric.outputs['Fac'],stripe.inputs[0])
    mask=node('ShaderNodeMath',-417,-246);mask.operation='MULTIPLY'
    link(stripe.outputs[0],mask.inputs[0]);link(tex.outputs[1],mask.inputs[1])
    bleach=node('ShaderNodeMixRGB',-175,8)
    link(mask.outputs[0],bleach.inputs[0]);link(tint.outputs[0],bleach.inputs[1])
    bleach.inputs[2].default_value=(1,1,1,1)
    link(tex.outputs[0],multiply.inputs[1]);link(bleach.outputs[0],multiply.inputs[2])
    bs=nodes.get('Principled BSDF')
    link(multiply.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value=.67
    return m

material=previews()
collection={}
def group(name):
    if name not in collection:
        c=bpy.data.collections.new(name)
        scene.collection.children.link(c)
        collection[name]=c
    return collection[name]

WHITE=(1.,1.,1.)
PARCHMENT=(1.,.945,.851)
TEAK=(.58,.507,.488)
CINDER=(.277,.265,.252)
IRONWORK=(.174,.189,.189)
TAUPE=(.804,.771,.718)
OLIVE=(.284,.376,.283)
BOTTLE=(.183,.304,.278)
SHADOW=(.225,.211,.207)
OXIDE=(.619,.247,.185)
GOLD=(.961,.699,.358)
AO=(.71,.71,.71)
BACK=(.501,.499,.47)
TILE_SIZES={PLASTER:3.71,STONE:2.33,LIMESTONE:2.4,COBBLES:2.15,COPPI:1.04,SLATE:2.5,
            WOOD:1.42,PANEL:1.53,BRICK:1.23,PATINA:1.72,BRICKS:2.49,PLATFORM:1.79,IRON:1.61,
            BRACKEN:.85,LAVENDER:.8,TULIPS:.84,LYRE:.84}
FITTED=[LOUVER,GLASS,DRAPES,DISPLAY,OAK,ROSETTE,CLOCK,LEAD,*range(24,46),SUNDIAL,BANNER,FACADE]
def tint(c,h=1.):
    return tuple(x*h for x in c)
def duv(w,h,x=0.,y=0.):
    return [(x,y),(w+x,y),(w+x,h+y),(x,h+y)]
FIT=duv(.986,.986,.007,.007)
def uv(t,w,h,x=0,z=0):
    a=TILE_SIZES.get(t,1.67)
    return FIT if t in FITTED else duv(w/a,h/a,x/a,z/a)

class Kit:
    headers=[]
    lights=[]
    def __init__(self,id,location,near):
        self.id=id+('' if near else '.far');self.near=near
        self.pos=location
        self.vertices=[];self.faces=[];self.origins=[];self.uvs=[]
        self.pigment=[];self.tiles=[];self.warm=[]
        self.plane=0,0,1,0
    @contextmanager
    def at(self,x=0.,y=0.,a=0.):
        old=self.plane
        px,py,_=self.p((x,y,0.))
        c,s=old[2:]
        self.plane=px,py,c*cos(a)-s*sin(a),s*cos(a)+c*sin(a)
        try:yield
        finally:self.plane=old
    def p(self,v):
        x,y,c,s=self.plane
        return x+c*v[0]-s*v[1],y+s*v[0]+c*v[1],v[2]
    def face(self,points,t,c=WHITE,coords=FIT,ao=None):
        k=len(points);v=len(self.vertices)
        self.faces.append(range(v,v+k))
        self.vertices.extend(map(self.p,points))
        self.uvs.extend(coords[:k])
        self.tiles.extend((t,)*k)
        self.warm.extend((int(t in (DRAPES,GLASS) and sin(v*.117+sum(map(ord,self.id[:3])))>-.025),)*k)
        if ao is None:self.pigment.extend([c]*k)
        else:self.pigment.extend([tint(c,i) for i in ao[:k]])
        self.origins.extend([((t%8*384+4)/3072,((7-t//8)*384+4)/3072,0.)]*k)
    def front(self,x,y,z,w,h,t,c=WHITE,coords=None,ao=None):
        a,b=x-w*.5,x+w*.5
        self.face([(a,y,z),(b,y,z),(b,y,z+h),(a,y,z+h)],t,c,coords or uv(t,w,h,a,z),ao)
    def block(self,x,y,z,w,d,h,t,c=WHITE,f='frlbut',ao=None):
        a,b=x-w*.5,x+w*.5;p,q=y-d*.5,y+d*.5;r=z+h
        if 'f' in f:self.front(x,p,z,w,h,t,c,ao=ao)
        if 'r' in f:self.face([(b,p,z),(b,q,z),(b,q,r),(b,p,r)],t,c,uv(t,d,h,p,z),ao)
        if 'l' in f:self.face([(a,q,z),(a,p,z),(a,p,r),(a,q,r)],t,c,uv(t,d,h,-q,z),ao)
        if 'b' in f:self.face([(b,q,z),(a,q,z),(a,q,r),(b,q,r)],t,c,uv(t,w,h,-b,z),ao)
        if 't' in f:self.face([(a,p,r),(b,p,r),(b,q,r),(a,q,r)],t,c,uv(t,w,d,a,p))
        if 'u' in f:self.face([(a,q,z),(b,q,z),(b,p,z),(a,p,z)],t,tint(c,.73),uv(t,w,d,a,-q))
    def beam(self,p,q,r,t=IRON,c=IRONWORK,r2=None,k=4):
        a,b=Vector(p),Vector(q)
        e=(b-a).normalized()
        i=Vector((0,0,1)) if abs(e.z)<.947 else Vector((1,0,0))
        v=e.cross(i).normalized();w=e.cross(v)
        def ring(j):return v*cos((j+.5)/k*tau)+w*sin((j+.5)/k*tau)
        for j in range(k):
            l,g=ring(j),ring(j+1)
            self.face([a+l*r,a+g*r,b+g*(r2 or r),b+l*(r2 or r)],t,c,uv(t,r,(a-b).length))
    def lathe(self,x,y,z,profile,t=IRON,c=IRONWORK,k=8):
        for (z0,r0),(z1,r1) in zip(profile,profile[1:]):
            for j in range(k):
                a=(j+.5)/k*tau;b=(j+1.5)/k*tau
                tri=[(x+cos(a)*r0,y+sin(a)*r0,z+z0),(x+cos(b)*r0,y+sin(b)*r0,z+z0),
                     (x+cos(b)*r1,y+sin(b)*r1,z+z1),(x+cos(a)*r1,y+sin(a)*r1,z+z1)]
                if r1==0:tri.pop()
                if r0==0:tri.pop(0)
                self.face(tri,t,c,uv(t,r0*tau/k,hypot(z1-z0,r1-r0),j*r0*tau/k,z0))
    def disc(self,x,y,z,r,t,c=WHITE,k=16,start=0,end=tau,h=1.):
        for i in range(k):
            a=start+(end-start)*i/k;b=start+(end-start)*(i+1)/k
            self.face([(x,y,z),(x+r*cos(a),y,z+h*r*sin(a)),(x+r*cos(b),y,z+h*r*sin(b))],t,c,
                      [(.5,.5),(.5+.492*cos(a),.5+.492*sin(a)),(.5+.492*cos(b),.5+.492*sin(b))])
    def arch(self,x,y,z,r,thick,depth,t=LIMESTONE,c=PARCHMENT,k=12,end=pi,h=1.,outer=True):
        # Front voussoirs, inner barrel and raised rim
        def p(a,r,d=0):return (x+r*cos(a),y+d,z+h*r*sin(a))
        for i in range(k):
            a=i*end/k;b=(i+1)*end/k
            col=tint(c,1.-(i*7%5)*.021)
            box=uv(t,thick,(b-a)*r,a,r)
            self.face([p(a,r),p(a,r+thick),p(b,r+thick),p(b,r)],t,col,box)
            if depth:
                self.face([p(b,r),p(b,r,depth),p(a,r,depth),p(a,r)],t,tint(c,.696),box)
                if outer:self.face([p(a,r+thick),p(a,r+thick,depth),p(b,r+thick,depth),p(b,r+thick)],t,c,box)
    def save(self):
        mesh=bpy.data.meshes.new(self.id)
        mesh.from_pydata(self.vertices,[],self.faces);mesh.update()
        obj=bpy.data.objects.new(self.id,mesh)
        folder=group(('02  /  Street furniture' if self.pos[1]>=78 else '01  /  Architecture') if self.near else '03  /  Distance models')
        folder.objects.link(obj)
        obj.location=self.pos
        if not self.near:folder.hide_viewport=folder.hide_render=True
        mesh.materials.append(material)
        mesh.uv_layers.new(name='Surface UV').data.foreach_set('uv',np.asarray(self.uvs,np.float32).ravel())
        origin=mesh.attributes.new('_origin','FLOAT_VECTOR','POINT')
        origin.data.foreach_set('vector',np.asarray(self.origins,np.float32).ravel())
        tone=mesh.color_attributes.new(name='_tint',type='FLOAT_COLOR',domain='POINT')
        pigment=np.asarray(self.pigment,np.float32)
        colors=np.ones((len(pigment),4),np.float32)
        colors[:,:3]=np.power(pigment,2.2)
        tone.data.foreach_set('color',colors.ravel())
        solid_color(mesh,pigment*palette[self.tiles])
        mesh.attributes.new('_tile','INT','POINT').data.foreach_set('value',np.asarray(self.tiles,np.int32))
        mesh.calc_loop_triangles()
        n=len(mesh.vertices);m=len(mesh.loop_triangles)
        xyz=np.empty(n*3,np.float32);normal=np.empty(n*3,np.float32)
        mesh.vertices.foreach_get('co',xyz)
        mesh.vertices.foreach_get('normal',normal)
        inds=np.empty(m*3,np.int32)
        mesh.loop_triangles.foreach_get('vertices',inds)
        # 18 bytes per vertex. Positions at 1/512m and tile coordinates at 1/512 repeat.
        fmt=np.dtype([('p','<i2',3),('uv','<i2',2),('n','i1',3),('i','u1'),('rgb','u1',3),('reserve','u1')])
        buf=np.zeros(n,dtype=fmt)
        assert max(np.max(np.abs(xyz)),np.max(np.abs(self.uvs)))<63.99 and n<65536
        buf['p']=np.rint(xyz.reshape(n,3)*512)
        buf['uv']=np.rint(np.asarray(self.uvs)*512)
        buf['n']=np.rint(normal.reshape(n,3)*127)
        buf['i']=self.tiles
        buf['reserve']=self.warm
        buf['rgb']=np.clip(np.rint(pigment*220),0,255)
        self.headers.append(struct.pack('<32sII',self.id.encode('ascii'),n,m*3)+buf.tobytes()+inds.astype('<u2').tobytes())
        self.lights.append(bake_walls(self,xyz.reshape(n,3),normal.reshape(n,3),inds.reshape(m,3)))
        print(self.id,n,'vertices',m,'triangles')

def flowerbox(g,x,y,z,w,flowers=TULIPS):
    g.block(x,y,z,w,.223,.201,BRICK,(.81,.68,.59),'frlt')
    if g.near:
        g.block(x,y,z+.144,w+.035,.265,.059,LIMESTONE,OXIDE,'frlt')
        g.block(x,y-.025,z+.202,w+.152,.345,.184,flowers,WHITE,'frlt',(.62,.67,1.,.96))
        # Three tufts of trailing growth break the straight edge of the box
        for k in (-1,0,1):
            a=x+k*w*.341-.05+.074*sin(x+k)
            g.face([(a-.13,y-.216,z+.257),(a+.035,y-.22,z-.014-.083*sin(k*7+x)),
                    (a+.144,y-.221,z+.289),(a,y-.183,z+.446)],flowers,WHITE,FIT,(.81,.47,.77,1.))

def balcony(g,x,z,w,d=.862,timber=False,flowers=None):
    if not g.near:
        g.block(x,-d*.5,z-.138,w,d,.18,WOOD if timber else LIMESTONE,TEAK if timber else WHITE,'frltu')
        if timber:g.front(x,-d,z,w,.81,WOOD,TEAK)
        return
    g.block(x,-d*.5,z-.178,w,d,.18,WOOD if timber else LIMESTONE,TEAK if timber else TAUPE,'frltu')
    g.block(x,-d*.5,z-.061,w+.091,d+.071,.082,WOOD if timber else LIMESTONE,TEAK if timber else WHITE,'frltu')
    for s in (-1,1):
        a=x+s*(w*.5-.164)
        g.beam((a,-d*.88,z-.179),(a,0,z-.761),.108,WOOD if timber else LIMESTONE,TEAK if timber else TAUPE)
    material=WOOD if timber else IRON
    col=TEAK if timber else IRONWORK
    for px,py,span,theta in [(x,-d,w,0),(x-w*.5,-d*.5,d,-pi*.5),(x+w*.5,-d*.5,d,pi*.5)]:
        with g.at(px,py,theta):
            g.block(0,0,z+.87,span+.068,.073,.064,material,col,'frlbt')
            g.front(0,-.015,z+.097,span,.056,material,col)
            g.front(0,-.015,z+.757,span,.033,material,col)
            if timber:
                g.front(0,0,z+.151,span,.594,WOOD,tint(col,.717))
            count=max(1,round(span/(.22 if timber else .154)))
            for n in range(count+1):
                g.front((n/count-.5)*span,-.026,z, .167 if timber else (.05 if n%4==0 else .024),.882,material,col)
    if flowers:
        for i in range(-1,2) if w>5.4 else [0]:
            flowerbox(g,x+i*w*.305,-d-.091,z+.637,min(1.71,w*.29 if w>5.4 else 1.17),flowers)

def window(g,x,z,w,h,shutters,pattern,door=False,drapes=False):
    if not g.near:
        g.front(x,-.044,z,w*(1.71 if shutters else 1.),h,FACADE if shutters else GLASS)
        return
    glass=DRAPES if drapes else GLASS
    closed=shutters and pattern%13==3
    g.front(x,-.018,z-.076,w+.308,h+.218,LIMESTONE,TAUPE)
    g.block(x,-.063,z-.044,w+.132,.069,h+.086,WOOD,CINDER,'frlt')
    g.front(x,-.104,z,w,h,SHUT if closed else glass,shutters if closed else WHITE)
    if pattern%5<3:g.block(x,-.106,z+h+.077,w+.33,.243,.088,LIMESTONE,PARCHMENT,'frltu')
    g.block(x,-.145,z-.126,w+.31,.296,.116,LIMESTONE,WHITE,'frltu')
    if shutters and not closed:
        for s in (-1,1):
            with g.at(x+s*(w*.5+.079),-.102,s*(-.018-.56*(pattern%7==1 and s>0))):
                g.block(w*.225*s,0,z,w*.45,.072,h,PANEL,shutters,'rlut')
                g.front(w*.225*s,-.036,z,w*.45,h,LOUVER,shutters,
                    FIT if s<0 else [(1.-a,b) for a,b in FIT],(.838,.829,.991,.996))
    if pattern%7==2 and not door:flowerbox(g,x,-.277,z-.016,w*.91,TULIPS if pattern%2 else LAVENDER)

def portal(g,x,z,w,h,arch=True,t=OAK,c=WHITE):
    r=w*.5
    crown=min(r*.62,.562) if arch else 0
    dz=h-crown
    g.front(x,-.034,z,w+.112,dz+.072,WOOD,CINDER)
    g.front(x,-.046,z,w,dz,t,c)
    if arch:
        g.disc(x,-.067,z+dz,r,LEAD,k=10 if g.near else 5,end=pi,h=crown/r)
        g.arch(x,-.191,z+dz,r,.172,.214 if g.near else 0,k=10 if g.near else 5,h=crown/r)
    if not g.near:return
    g.block(x,-.118,z+dz-.047,w+.457,.25,.123,LIMESTONE,WHITE,'frltu')
    if arch:g.block(x,-.145,z+h-.034,.193,.279,.232,LIMESTONE,PARCHMENT,'frltu')
    for s in (-1,1):
        a=x+s*(w*.5+.085)
        g.block(a,-.087,z,.169,.207,dz,LIMESTONE,TAUPE,'frl',(.55,.55,1.,1.))
        g.block(a,-.114,z,.253,.251,.24,LIMESTONE,PARCHMENT,'frlt')
    if t==OAK:
        g.block(x,-.425,z-1.024,w+.579,.871,.903,STONE,TAUPE,'frlt',(.466,.463,.954,.966))
        g.block(x,-.304,z-.176,w+.463,.618,.186,LIMESTONE,TAUPE,'frlt')
        g.block(x,-.171,z-.067,w+.398,.431,.129,LIMESTONE,PARCHMENT,'frlt')
        for s in (-.123,.123):g.block(x+s,-.089,z+.99,.049,.112,.053,BRASS,WHITE,'frlt')

def awning(g,x,z,w,d,c):
    a=x-w*.5;b=x+w*.5
    span=max(1,round(w*.376))
    if g.near:
        for r in (a+.066,b-.066):
            g.beam((r,-.02,z-.927),(r,-d,z-.476),.033)
            g.beam((r,-.02,z-.208),(r,-d,z-.476),.031)
    g.face([(a,-d,z-.494),(b,-d,z-.494),(b,-.027,z),(a,-.027,z)],CANVAS,c,duv(span,1.))
    g.front(x,-d,z-.732,w,.239,CANVAS,c,duv(span,.343))
    if g.near:
        for i in range(span*6):
            a0=x-w*.5+w*i/(span*6)
            a1=x-w*.5+w*(i+1)/(span*6)
            g.face([(a0,-d,z-.732),(a0+.056,-d,z-.786),(a1-.056,-d,z-.786),(a1,-d,z-.731)],
                   CANVAS,c,[(i/6,.35),(i/6+.014,.32),((i+1)/6-.014,.32),((i+1)/6,.35)])
    g.face([(a,-.027,z),(b,-.027,z),(b,-d,z-.494),(a,-d,z-.494)],CANVAS,tint(c,.73),duv(span,1.))

def hanging(g,x,z,slot):
    if not g.near:return
    g.beam((x,0,z),(x,-1.37,z),.055)
    g.beam((x,0,z+.301),(x,-.657,z),.044)
    for y in (-.537,-1.042):g.beam((x,y,z),(x,y,z-.348),.027)
    with g.at(x,-.797,pi*.5):
        for s in (-1,1):
            with g.at(0,s*.044,0 if s<0 else pi):
                g.disc(0,0,z-.658,.456,slot)
                g.arch(0,-.012,z-.658,.455,.027,.059,BRASS,WHITE,16,tau)

def roof(g,w,d,z,rise,material,paint,style='hip',overhang=.439):
    # All slope UVs run vertically up the pitch. The ridge follows the long axis.
    W=w*.5+overhang;D=d*.5+overhang
    profile=TILE_SIZES.get(material,1.9)
    col=tint(WHITE,.907 if material==COPPI else .842)
    eave=g.near and .136 or .098
    if style=='gable':
        for s in (-1,1):
            with g.at(0,d*.5+s*d*.5,pi if s>0 else 0):
                g.face([(-w*.5,0,z),(w*.5,0,z),(0,0,z+rise)],PLASTER,paint,
                       [(0,0),(w/3,0),(w/6,rise/3)],(.809,.815,.537))
                if g.near:
                    for side in (-1,1):
                        g.beam((side*W,-overhang*.78,z-.017),(0,-overhang*.78,z+rise-.017),.176,WOOD,TEAK)
        for s in (-1,1):
            with g.at(0,d*.5,s*pi*.5):
                g.face([(-D,-W,z),(D,-W,z),(D,0,z+rise),(-D,0,z+rise)],material,col,uv(material,2*D,hypot(W,rise)))
                g.block(0,-W+.101,z-eave,D*2,.213,eave,WOOD,TEAK,'frlbu')
        if g.near:g.beam((0,-overhang,z+rise),(0,d+overhang,z+rise),.129,material)
    else:
        dx=max(0,W-D);dy=max(0,D-W)
        g.block(0,d*.5,z-eave,W*2,D*2,eave,WOOD,TEAK,'frlbu')
        for i,(base,depth,ridge) in enumerate(((W,D,dx),(D,W,dy),(W,D,dx),(D,W,dy))):
            with g.at(0,d*.5,i*pi*.5):
                h=hypot(depth-(dy if i%2==0 else dx),rise)
                p=[(-base,-depth,z),(base,-depth,z),(ridge,-depth+min(W,D),z+rise)]
                q=[(-base/profile,0),(base/profile,0),(ridge/profile,h/profile)]
                if ridge>.001:p.append((-ridge,-depth+min(W,D),z+rise));q.append((-ridge/profile,h/profile))
                g.face(p,material,col,q)
                if g.near:g.beam(p[1],p[2],.109,material)
        if g.near and (dx or dy):g.beam((-dx,d*.5-dy,z+rise),(dx,d*.5+dy,z+rise),.096,material)
    if g.near:
        for a,b,off in [(0,0,0),(0,d,pi)]:
            with g.at(a,b,off):
                if style!='gable':g.block(0,-overhang,z-.119,2*W,.134,.125,IRON,(.326,.296,.257),'frlu')
        count=max(3,round(w/.731))
        if style=='gable':return
        for i in range(count):
            x=w*((i+.5)/count-.5)
            g.block(x,-overhang*.357,z-.319,.132,overhang*.758,.174,WOOD,TEAK,'frlu')

def chimney(g,x,y,z,w,base=PLASTER):
    g.block(x,y,z-2.67,w,w*.891,2.77,base,TAUPE,'frlbt')
    g.block(x,y,z+.078,w+.18,w+.112,.114,COPPI,tint(WHITE,.823),'frlbt')
    if not g.near:return
    for j in (-1,1):
        for s in (-1,1):
            g.block(x+j*w*.396,y+s*w*.338,z+.176,.11,.11,.244,BRICK,WHITE,'frlb')
    g.block(x,y,z+.369,w+.177,w+.099,.094,LIMESTONE,PARCHMENT)
    g.block(x,y,z+.455,w+.237,w+.136,.073,COPPI,WHITE)

# Footprint, upper floor count, bays, ochre, joinery, roof, street use, shop number, fabric.
HOUSES=[
 ('Luna',12.15,8.74,2,4,(1.,.853,.625),BOTTLE,'hip','shop',8,OXIDE),
 ('Fiori',8.73,7.28,2,3,(1.,.632,.501),OLIVE,'gable','shop',4,OLIVE),
 ('Albergo',16.70,9.52,3,5,(.978,.883,.693),OXIDE,'hip','arcade',3,BOTTLE),
 ('Stella',11.15,8.46,2,3,(.917,.841,.724),TEAK,'gable','chalet',11,OXIDE),
 ('Belvedere',14.12,8.61,2,5,(.99,.807,.545),(.252,.362,.377),'hip','villa',7,BOTTLE),
 ('Cicli',9.38,7.35,1,3,(.824,.773,.647),OLIVE,'gable','workshop',15,OXIDE),
 ('Sole',11.35,8.16,2,4,(1.,.786,.563),(.382,.301,.252),'hip','home',None,OXIDE),
 ('Gelato',10.61,7.81,1,4,(.988,.933,.859),(.185,.389,.405),'hip','shop',1,(.193,.516,.491)),
 ('Pane',8.91,7.17,2,3,(1.,.739,.538),(.376,.235,.198),'hip','shop',0,(.786,.478,.183)),
 ('Castello',10.28,8.32,3,3,(.873,.746,.624),(.347,.384,.318),'hip','stone',None,OLIVE),
 ('Rocca',14.07,8.28,3,4,(.92,.769,.613),TEAK,'gable','chalet',13,(.281,.33,.238)),
 ('Libri',12.35,7.98,2,4,(.782,.834,.723),(.364,.224,.205),'hip','shop',10,OXIDE),
 ('Alba',13.49,8.91,2,5,(1.,.91,.735),OLIVE,'hip','arcade',9,OXIDE),
 ('Rosa',9.56,7.49,2,3,(.994,.694,.583),BOTTLE,'gable','home',None,OXIDE),
 ('Pineta',10.45,7.667,1,3,(.961,.844,.652),OLIVE,'gable','chalet',None,BOTTLE),
 ('SanLuca',9.50,7.55,2,3,(.935,.778,.562),BOTTLE,'hip','shop',14,OLIVE),
 ('Bottega',10.28,7.91,2,3,(.948,.903,.745),OXIDE,'gable','shop',12,OXIDE),
 ('DuePini',13.42,8.47,2,4,(.945,.684,.469),BOTTLE,'hip','shop',5,BOTTLE)
]

def house(g,row,id):
    name,w,d,levels,bays,paint,joinery,top,kind,sign,canvas=row
    stone=kind=='stone'
    arcade=kind=='arcade'
    chalet=kind=='chalet'
    villa=kind=='villa'
    garage=kind=='workshop'
    shop=kind=='shop'
    ground=3.92 if arcade else 3.64
    pitch=2.927 if chalet else 3.145
    z=levels*pitch+ground
    roofTile=SLATE if chalet or stone else COPPI
    rise=w*(.222 if top=='gable' else .147)
    # Continuous plinth follows the bank down to the deep left-hand foundations.
    g.block(0,d*.5,-7.41,w,d,7.91,STONE,TAUPE,'frlb',(.342,.312,.901,.931))
    wall=STONE if stone else PLASTER
    wallTint=WHITE if stone else paint
    atGround=PLATFORM if villa else BRICKS if arcade else STONE if stone or chalet else wall
    baseTint=(.958,.899,.838) if atGround!=PLASTER else paint
    g.block(0,d*.5,.485,w,d,ground-.485,atGround,baseTint,'frlb',(.686,.675,1.,1.))
    g.block(0,d*.5,ground,w,d,z-ground,wall,wallTint,'frlb',(1.,1.,.848,.827))
    if g.near:
        g.block(0,d*.5,.362,w+.134,d+.134,.169,LIMESTONE,TAUPE,'frlbt')
        g.block(0,d*.5,z-.354,w+.144,d+.144,.202,WOOD if chalet else LIMESTONE, TEAK if chalet else TAUPE,'frlbu')
        if villa or arcade:
            for j in (-1,1):
                a=j*(w*.5-.243)
                g.block(a,-.08,.472,.486,.19,z-.65,BRICKS,PARCHMENT,'frl')
                for i in range(levels):
                    g.block(a,-.096,ground+pitch*(i+1)-.53,.552,.211,.174,LIMESTONE,WHITE,'frltu')
        else:
            for j in ([-1,1] if id%2==0 else [1]):
                a=j*(w*.5-.155)
                g.beam((a,-.158,-.386),(a,-.158,z-.326),.083,IRON,(.35,.306,.267),k=6)
                g.beam((a,-.158,z-.326),(a,-.48,z-.123),.084,IRON,(.365,.3,.25),k=6)
                for k in range(levels+1):
                    g.block(a,-.106,1.34+k*pitch,.177,.167,.046,IRON,SHADOW,'frl')
        if chalet:
            g.block(0,-.015,ground+.061,w-.054,.041,z-ground-.237,WOOD,(.642,.543,.474),'f')
            for i in range(bays+1):
                a=w*.936*(i/bays-.5)
                g.block(a,-.068,ground,.178,.187,z-ground,WOOD,CINDER,'frl')
    g.block(0,d*.5,ground-.147,w+.273,d+.237,.171,WOOD if chalet else LIMESTONE,TEAK if chalet else PARCHMENT,'frlbtu' if g.near else 'frlb')
    if g.near and (arcade or villa or id%3==0):
        for i in range(1,levels):
            g.block(0,d*.5,ground+i*pitch-.103,w+.135,d+.119,.088,LIMESTONE,PARCHMENT,'frlbtu')
    roof(g,w,d,z,rise,roofTile,paint,top,.747 if chalet else .437)
    chimney(g,w*.267,d*.347,z+rise*.838,.458 if not chalet else .592,STONE if chalet else BRICK)
    if levels>2 or stone:chimney(g,-w*.184,d*.76,z+rise*.927,.564,PLASTER)
    if top=='gable':
        if chalet:
            g.disc(0,-.052,z+rise*.393,.461,ROSETTE,k=12 if g.near else 5)
            if g.near:g.arch(0,-.144,z+rise*.393,.445,.098,.161,WOOD,TEAK,12,tau)
        else:g.front(0,-.033,z+.081,1.18,.867,SUNDIAL)
    if g.near and id%3!=0:
        x=-w*.188;y=d*.363
        g.beam((x,y,z+.275),(x,y,z+rise+1.406),.038)
        g.beam((x-.643,y,z+rise+1.24),(x+.645,y,z+rise+1.24),.03)
        for k in range(5):g.beam((x-.512+k*.233,y-.236,z+rise+1.24),(x-.512+k*.233,y+.236,z+rise+1.24),.019)
    if g.near and id in (1,2,4,6,9,12,16,17):
        side=-1 if id%2==0 else 1
        with g.at(side*w*.5,d*.5,side*pi*.5):
            ivy(g,-side*d*.43,-.221,.341,3.54,.376,id+381)
        if not arcade:ivy(g,side*(w*.5-.423),-.186,.184,3.367,.323,id+72)
    for k in range(levels):
        floor=ground+k*pitch
        full=chalet or arcade and k==0 or shop and id%3==0 and k==0
        middle=(not full and (villa or id%3!=2) and k==(levels-1 if id%3==1 else 0))
        if full:balcony(g,0,floor+.116,w-1.024,1.095 if chalet else .862,chalet,TULIPS if (k+id)%2 else LAVENDER)
        elif middle:balcony(g,0,floor+.11,w/bays*(2 if bays%2==0 else .927),.779,False,TULIPS if id%2 else None)
        for i in range(bays):
            x=w*((i+.5)/bays-.5)
            tall=full or middle and abs(x)<w/bays*.611
            if (id==6 and i==1 and k==1):
                g.front(x,-.034,floor+.695,1.477,1.637,SUNDIAL);continue
            window(g,x,floor+(.183 if tall else .771),min(1.243,w/bays*.415),2.167 if tall else 1.611,joinery,id*71+i+11*k,tall,(k*3+i+id)%3==0)
            if g.near and villa and k==1:
                g.block(x,-.086,floor+2.599,1.572,.208,.122,LIMESTONE,PARCHMENT,'frltu')
    # Both gable walls are fully dressed, since they are often the first facade the driver sees.
    for s in (-1,1):
        with g.at(s*w*.5,d*.5,s*pi*.5):
            for k in range(levels+1):
                zz=ground+(k-1)*pitch+.787 if k else 1.082
                sideBays=3 if d>8.5 else 2
                for j in range(sideBays):
                    x=d*((j+.5)/sideBays-.5)
                    if k==levels and j==0 and sign is not None:
                        g.front(x,-.046,zz,1.67,1.583,SUNDIAL);continue
                    if g.near and (s==1 or j==0):
                        window(g,x,zz,1.033,1.468,joinery,id*29+k*5+j,False,k%2)
                    else:g.front(x,-.052,zz,1.873,1.493,FACADE)
            if sign is not None:
                g.block(0,-.095,2.973,3.396,.194,.77,WOOD,TEAK,'frlt')
                g.front(0,-.207,2.997,3.324,.721,SIGN+sign)
    for j in range(bays):
        for k in range(levels):
            with g.at(0,d,pi):
                g.front(w*((j+.5)/bays-.5),-.048,ground+k*pitch+.799,1.81,1.544,FACADE)
    if arcade:
        # A rhythm of shadowed loggia bays projects into the pavement.
        r=(w-1.21)/bays*.5
        for i in range(bays):
            x=r*(2*i+1-bays)
            portal(g,x,.404,r*1.633,2.569,True,DISPLAY if i!=bays//2 else OAK)
            g.arch(x,-1.207,2.352,r-.173,.234,1.198,LIMESTONE,PARCHMENT,10 if g.near else 5,h=.705,outer=False)
            if g.near:
                for j in range(10):
                    points=[]
                    for a in ((j+1)*pi/10,j*pi/10):
                        points.append((x+r*cos(a),-1.175,2.352+.705*r*sin(a)))
                    g.face([*points,(points[1][0],-1.175,ground-.113),(points[0][0],-1.175,ground-.113)],BRICKS,PARCHMENT,uv(BRICKS,points[1][0]-points[0][0],.73))
            for s in ([-1,1] if i==bays-1 else [-1]):
                col=x+r*s
                g.block(col,-1.011,-.691,.361,.369,3.065,LIMESTONE,PARCHMENT,'frlbt',(.5,.53,1.,1.))
                if g.near:
                    for high in (.308,2.104):
                        g.block(col,-1.011,high,.503,.506,.258,LIMESTONE,TAUPE,'frlbt')
        g.block(0,-.617,ground-.185,w-.436,1.32,.194,LIMESTONE,TAUPE,'frltu')
        g.front(0,-1.351,ground-.746,3.825,.571,SIGN+sign)
        g.block(0,-1.254,ground-.802,3.921,.168,.663,WOOD,CINDER,'frlt')
    elif garage:
        portal(g,-1.377,.342,4.248,2.379,False,ROLLER)
        portal(g,2.489,.484,1.353,2.284,False,GLASS)
        g.front(0,-.04,2.951,3.364,.534,SIGN+sign)
        hanging(g,3.855,3.137,ORNAMENT)
    elif shop:
        n=3 if w<11 else 4
        door=1 if id%2==0 else n-2
        span=w/n
        for i in range(n):
            x=span*((i+.5)-n*.5)
            if i==door:
                portal(g,x,.403,1.396,2.353,True,OAK)
                if g.near:
                    if id%3!=1:g.front(x-.978,-.084,1.897,.238,.179,TILE if id%3==0 else CREST)
                    sconce(g,x+1.061,-.026,2.211)
            else:
                portal(g,x,.52,span*.722,2.067,False,DISPLAY)
                awning(g,x,2.89,span*.872,1.223,canvas)
        g.block(0,-.089,2.936,min(4.127,w*.438),.202,.57,WOOD,TEAK,'frltu')
        g.front(0,-.197,2.962,min(4.03,w*.429),.525,SIGN+sign)
        hanging(g,span*((door+.5)-n*.5)+.527,3.198,CIRCLE if id in (0,7) else ORNAMENT)
    else:
        door=bays//2
        for i in range(bays):
            x=w*((i+.5)/bays-.5)
            if i==door:
                portal(g,x,.401,1.572 if villa else 1.365,2.731,not chalet)
                if g.near:sconce(g,x-1.113,-.035,2.291)
            else:window(g,x,1.024,1.171,1.571,joinery,i*7+id,False,True)
        if sign is not None:g.front(0,-.259,3.094,3.433,.375,SIGN+sign)

def cross(g,x,y,z,h,t=BRONZE):
    g.block(x,y,z,.075*h,.068*h,h,t)
    g.block(x,y,z+h*.601,.615*h,.072*h,.078*h,t)

def bell(g,x,y,z,r):
    g.lathe(x,y,z,[(0,r),(.092,r),(.315,r*.719),(.793,r*.522),(.936,r*.33),(.969,0)],BRONZE,TAUPE,12)
    g.beam((x,y,z-.087),(x,y,z+1.314),.089,IRON,CINDER,k=6)
    g.lathe(x,y,z-.14,[(0,0),(.129,.136),(.258,0)],BRONZE,TAUPE,8)

def campanile(g):
    w=4.315
    g.block(0,w*.5,-12.1,w,w,25.79,STONE,(1.,1.,.945),'frlb',(.27,.29,1.,1.))
    for height in (.326,7.208,12.822,13.454,17.453,17.933):
        g.block(0,w*.5,height,w+.395,w+.395,.189,LIMESTONE,PARCHMENT,'frlbtu')
    g.block(0,w*.5,13.515,w,w,.47,BRICK,WHITE,'frlbt')
    g.block(0,w*.5,17.412,w,w,.611,BRICK,WHITE)
    for i in range(4):
        with g.at(0,w*.5,i*pi*.5):
            with g.at(0,-w*.5):
                g.disc(0,-.071,10.227,1.412,CLOCK,k=24 if g.near else 10)
                if g.near:g.arch(0,-.166,10.227,1.412,.107,.194,LIMESTONE,WHITE,28,tau)
                for k in range(2):
                    g.front(0,-.044,2.077+2.882*k,.468,1.351,LEAD)
                    if g.near:
                        g.arch(0,-.104,3.41+2.882*k,.233,.123,.114)
                        g.disc(0,-.053,3.41+2.882*k,.234,LEAD,end=pi,k=6)
                g.arch(0,-.055,15.863,1.357,.335,.396,LIMESTONE,PARCHMENT,10 if g.near else 6)
                g.block(w*.5-.389,.389,13.821,.778,.778,3.634,BRICKS,WHITE,'frlb')
                for s in (-1,1):
                    a=(w*.5-.372)*s
                    g.block(a,-.045,.384,.507,.169,13.021,BRICKS,PARCHMENT,'frl')
                    g.block(a,.179,15.707,.991,.546,.156,LIMESTONE,WHITE,'frlbtu')
                    if g.near:
                        g.block(a,.288,13.85,1.056,.945,.296,LIMESTONE,TAUPE,'frlbt')
                        g.block(a,.186,17.017,.901,.65,.208,LIMESTONE,PARCHMENT,'frlbu')
                g.beam((-.968,.287,16.155),(.968,.287,16.155),.155,WOOD,TEAK)
                if g.near:bell(g,0,.313,14.74,.575)
                else:g.block(0,.325,14.811,.689,.461,1.154,BRONZE,CINDER,'frlb')
    g.lathe(0,w*.5,18.091,[(0,3.43),(.833,2.286),(1.051,2.229)],PATINA,TAUPE,4)
    g.lathe(0,w*.5,18.908,[(0,1.914),(.422,1.942),(.514,1.841),(1.998,1.842),(2.103,2.128)],BRICKS,PARCHMENT,8)
    g.lathe(0,w*.5,21.007,[(0,2.265),(.509,1.735),(4.616,.084),(4.964,0)],PATINA,TAUPE,8)
    if g.near:
        for i in range(8):
            with g.at(0,w*.5,i*pi*.25):
                g.front(0,-1.73,19.614,.572,1.019,LEAD)
                g.beam((.845,-2.085,21.037),(.032,-.082,25.634),.056,BRONZE,TAUPE)
    cross(g,0,w*.5,25.466,1.547)

def chapel(g):
    w=11.647;d=14.75;z=9.33;rise=3.046
    ochre=(1.,.813,.577)
    g.block(0,d*.5,-15.733,w,d,16.516,STONE,TAUPE,'frlb',(.41,.44,.933,.901))
    g.block(0,d*.5,.721,w,d,z-.721,PLASTER,ochre,'frlb',(.61,.63,1.,1.))
    for k in range(5):g.block(0,-.161*(5-k),-.812,6.124-.212*k,.332*(5-k),1.043+.132*k,LIMESTONE,TAUPE,'frlt')
    roof(g,w,d,z,rise,COPPI,ochre,'gable',.394)
    cross(g,0,-.16,z+rise-.174,1.457,BRONZE)
    for height in (.657,4.307,8.781,9.254):
        g.block(0,d*.5,height,w+.571,d+.542,.22,LIMESTONE,PARCHMENT,'frlbtu')
    for s in (-1,1):
        for a in (2.745,5.344):
            x=s*a
            g.block(x,-.187,.872,.701,.462,7.977,BRICKS,PARCHMENT,'frl')
            if g.near:
                g.lathe(x,-.422,.818,[(0,.443),(.376,.449),(.515,.307),(7.346,.27),(7.488,.421),(7.901,.461)],LIMESTONE,PARCHMENT,8)
                for height in (.888,8.474):g.block(x,-.355,height,.971,1.037,.315,LIMESTONE,TAUPE,'frltu')
        g.front(s*4.129,-.069,1.711,1.193,1.917,LEAD)
        g.arch(s*4.129,-.194,3.626,.596,.153,.245,h=.782)
        g.disc(s*4.129,-.079,3.626,.596,LEAD,k=8,end=pi,h=.782)
        g.beam((0,-.442,z+rise),(s*(w*.5+.35),-.442,z),.224,LIMESTONE,PARCHMENT)
        g.front(s*4.127,-.076,5.023,1.437,2.677,BANNER)
        if g.near:
            sconce(g,s*2.013,-.089,2.377)
            ivy(g,s*4.842,-.21,.647,4.417,.384,s*776)
        g.beam((s*4.127-.895,-.084,7.711),(s*4.127+.895,-.084,7.711),.075,BRONZE)
        with g.at(s*w*.5,d*.5,s*pi*.5):
            for j in range(4):
                x=d*((j+.5)/4-.5)
                g.front(x,-.033,4.757,1.526,2.522,LEAD)
                g.disc(x,-.043,7.277,.763,ROSETTE,k=8,end=pi)
                g.arch(x,-.131,7.277,.763,.201,.177,k=8)
                if g.near:
                    for side in (-1,1):g.block(x+side*.864,-.051,4.706,.206,.143,2.574,LIMESTONE,PARCHMENT,'frl')
                    g.block(x-d*.124,-.103,.864,.506,.258,7.991,BRICKS,PARCHMENT,'frl')
    portal(g,0,.85,2.453,3.353,True,OAK)
    for s in (-1,1):
        if g.near:g.lathe(s*1.63,-.423,.882,[(0,.271),(.421,.284),(.506,.193),(2.671,.193),(2.742,.267),(2.881,.267)],LIMESTONE,PARCHMENT,8)
    g.arch(0,-.483,3.403,1.495,.342,.515,LIMESTONE,PARCHMENT,16 if g.near else 8,h=.573)
    g.disc(0,-.056,6.711,1.631,ROSETTE,k=27 if g.near else 10)
    g.arch(0,-.273,6.711,1.632,.238,.286,LIMESTONE,PARCHMENT,25 if g.near else 10,tau)
    g.disc(0,-.122,10.615,.71,CREST,k=12)
    if g.near:g.arch(0,-.205,10.615,.706,.107,.218,BRONZE,PARCHMENT,18,tau)

def porta(g):
    # The barrel vault spans the complete carriageway with at least 5.3m overhead.
    r=5.661;y=1.664;z=3.758;rise=.648;h=8.581
    for s in (-1,1):
        a=(r+1.091)*s
        g.block(a,0,-2.14,2.182,y*2,h+2.14,STONE,WHITE,'frlbt',(.317,.317,1.,1.))
        g.block(a,0,z-.226,2.4,y*2+.387,.251,LIMESTONE,PARCHMENT,'frlbtu')
        g.block(a,0,.177,2.309,y*2+.32,.317,BRICKS,PARCHMENT,'frlbtu')
        for side in (-1,1):
            with g.at(a,side*y,0 if side<0 else pi):
                for k in (1,5):
                    g.front(0,-.036,k+.369,.335,1.465,LEAD)
                    if g.near:g.block(0,-.067,k+.251,.538,.156,.141,LIMESTONE,PARCHMENT,'frlt')
    n=21 if g.near else 11
    for i in range(2):
        with g.at(0,0,i*pi):
            g.arch(0,-y-.182,z,r-.112,.499,2*y+.362 if i==0 else .183,LIMESTONE,PARCHMENT,n,h=rise,outer=False)
            for k in range(n):
                b=k*pi/n;a=b+pi/n
                x0=cos(a)*r;x1=cos(b)*r
                z0=z+sin(a)*r*rise;z1=z+sin(b)*r*rise
                g.face([(x0,-y,z0),(x1,-y,z1),(x1,-y,h),(x0,-y,h)],STONE,WHITE,
                       [(x0/2.1,z0/2.1),(x1/2.1,z1/2.1),(x1/2.1,h/2.1),(x0/2.1,h/2.1)])
            g.block(0,-y-.152,7.148,1.373,.443,1.621,LIMESTONE,PARCHMENT,'frlut')
            g.front(0,-y-.393,7.227,1.154,1.438,CREST)
            if g.near:
                for s in (-1,1):
                    sconce(g,s*6.762,-y-.041,3.05)
                    ivy(g,s*7.348,-y-.208,.242,5.21,.611,s*137)
                    g.front(s*4.691,-y-.213,5.938,1.153,2.332,BANNER)
                    g.beam((s*4.691-.679,-y-.239,8.22),(s*4.691+.679,-y-.239,8.22),.083,BRONZE)
    g.block(0,0,h-.178,r*2+4.746,y*2+.456,.282,BRICKS,PARCHMENT)
    g.block(0,0,h+.075,r*2+4.37,y*2,.622,STONE,WHITE,'frlbt')
    for j in range(-5,6):
        for s in (-1,1):
            g.block(j*1.449,s*(y-.291),h+.631,1.016,.624,.679,STONE,PARCHMENT,'frlbt')
            if g.near:g.block(j*1.449,s*(y-.291),h+1.275,1.098,.691,.136,COPPI,WHITE,'frlbt')

def lamp(g):
    g.lathe(0,0,-.183,[(0,.184),(.732,.164),(.783,.104),(5.15,.049)],IRON,IRONWORK,8 if g.near else 5)
    if g.near:
        for i in (.055,.524,3.682,4.173,4.522):
            r=.179 if i<1 else .091
            g.lathe(0,0,i,[(0,r),(.063,r),(.124,r*.725)],BRONZE,TAUPE,8)
        g.beam((0,-.02,3.719),(0,-.644,4.327),.053)
        g.beam((0,0,4.5),(0,-.876,4.251),.057)
    g.beam((0,0,4.332),(0,-1.082,4.332),.071)
    g.lathe(0,-.864,3.396,[(0,0),(.114,.129),(.167,.136)],IRON,IRONWORK,6)
    g.lathe(0,-.864,3.554,[(0,.137),(.455,.226)],PLAIN,(1.,.817,.529),6)
    g.lathe(0,-.864,3.992,[(0,.292),(.074,.291),(.288,.056),(.382,.064),(.472,0)],IRON,IRONWORK,6)
    if g.near:
        for i in range(6):
            a=(i+.5)*pi/3
            g.beam((.14*cos(a),-.864+.14*sin(a),3.551),(.231*cos(a),-.864+.231*sin(a),4.013),.019)
        g.lathe(0,0,4.915,[(0,.079),(.102,.103),(.192,0)],BRONZE,WHITE,6)

def pole(g):
    g.lathe(0,0,-.445,[(0,.136),(7.463,.098),(7.531,0)],WOOD,(.369,.386,.402),7 if g.near else 4)
    for k in (6.012,6.536):
        g.block(0,0,k,.156,1.219,.086,IRON,SHADOW,'frlbt')
        for s in (-1,1):
            g.block(0,s*.413,k+.087,.124,.111,.156,LIMESTONE,TAUPE,'frlbt')
            if g.near:
                g.beam((0,s*.541,k),(0,0,k-.424),.035)
                g.lathe(0,s*.413,k+.139,[(0,.084),(.049,.084),(.061,.069)],IRON,(.355,.377,.311),6)
    if g.near:
        g.block(.036,.122,2.369,.379,.181,.537,BRUSHED,(.433,.452,.398))
        for i in (.034,.463,2.113,3.078):g.lathe(0,0,i,[(0,.142),(.067,.141)],IRON,SHADOW,7)

def bench(g):
    for x in (-.723,.723):
        for s in (-1,1):g.beam((x,s*.262,-.111),(x,s*.188,.422),.055)
        g.beam((x,-.316,.381),(x,.294,.381),.074)
        g.beam((x,.19,.38),(x,.331,.949),.05)
        if g.near:
            g.beam((x,-.217,.382),(x,-.217,.662),.037)
            g.beam((x,-.216,.638),(x,.245,.638),.039)
    count=5 if g.near else 1
    for i in range(count):
        g.block(0,(i+.5-count*.5)*.564/count,.411,1.959,.527/count,.053,WOOD,TEAK)
    for i in range(3 if g.near else 1):
        g.block(0,.239+i*.033,.554+i*.128,1.959,.047,.105 if g.near else .343,WOOD,TEAK)

def cypress(g):
    rng=Random(71232)
    g.beam((0,0,-.573),(0,0,3.386),.163,WOOD,CINDER,.102,6)
    colors=(.692,.768,.704)
    g.lathe(0,0,-.153,[(0,.563),(.211,.572),(.225,.649),(.309,.649),(.316,.527),(.224,.512)],STONE,TAUPE,9 if g.near else 5)
    g.lathe(0,0,.039,[(0,.533),(.019,0)],MOSS,CINDER,9)
    if not g.near:
        g.lathe(0,0,.727,[(0,.089),(.387,.418),(1.873,.643),(4.052,.517),(6.694,.157),(7.154,0)],PLANT,colors,7)
        return
    # Slightly wind-swept, twisted habit with small outward sprays at branch tips.
    def radius(z):
        return min(.17+.765*max(0,z-.652),.73-.077*abs(2.959-z)-.073*max(0,z-4.794))
    def point(a,z,r):
        return (cos(a)*r+.068*sin(z*1.632)+z*.014,sin(a)*r+.076*cos(z*1.421),z)
    prior=[]
    for j in range(15):
        z=.765+.493*j
        ring=[]
        for i in range(11):
            a=tau*i/11+.281*j
            r=radius(z)*rng.uniform(.816,1.157)
            q=point(a,z+rng.uniform(-.135,.174),r)
            ring.append(q)
        if j:
            for i in range(11):
                k=(i+1)%11
                tone=tint(colors,rng.uniform(.601,.884))
                g.face([prior[i],prior[k],ring[k],ring[i]],PLANT,tone,duv(.531,.812,i*.468,j*.374),(.712,.634,.986,1.124))
        prior=ring
    for i in range(178):
        a=i*2.399
        z=rng.uniform(.888,7.429)
        width=radius(z);r=width*rng.uniform(.993,1.294)
        side=rng.uniform(.222,.501)
        h=rng.uniform(.293,.721)
        col=tint(colors,rng.uniform(.613,1.158))
        x=point(a,z-.131,.839*width)
        y=point(a+side,z+.111,r)
        tip=point(a+.133,z+h,min(r+.031,max(.051,radius(z+h)+.151)))
        back=point(a-side,z+.064,r*.876)
        g.face([x,y,tip,back],PLANT,col,FIT,(.492,.843,1.143,.901))
    for j in range(11):
        g.face([prior[j],prior[(j+1)%11],point(j,7.99,.018)],PLANT,colors,FIT)

def basin(g):
    g.lathe(0,0,-.525,[(0,.918),(.661,.91),(.683,.845),(.913,.936),(.978,.916),(1.067,1.036),(1.127,1.03),(1.125,.845),(1.053,.794)],
            STONE,WHITE,9 if g.near else 6)
    g.lathe(0,0,.509,[(0,.806),(.116,.941),(.167,.943),(.182,.787)],LIMESTONE,PARCHMENT,10)
    g.lathe(0,0,.561,[(0,.792),(.017,0)],PATINA,(.624,.779,.884),10)
    g.lathe(0,0,.55,[(0,.209),(.197,.211),(.218,.113),(.917,.157),(1.016,.26),(1.105,0)],BRONZE,WHITE,8)
    if g.near:
        for i in range(4):
            with g.at(0,0,i*pi*.5):
                g.beam((0,-.105,1.214),(0,-.335,1.185),.055,BRASS,TAUPE,k=7)
                pts=[(0,-.334-.287*j/6,1.185-.617*(j/6)**1.85) for j in range(7)]
                for a,b in zip(pts,pts[1:]):g.beam(a,b,.016,BRUSHED,(.75,.932,1.14))
    g.lathe(0,0,1.623,[(0,.111),(.136,.161),(.26,.061),(.284,0)],BRONZE,WHITE,8)

def market(g):
    for k in range(3):
        x=.761*(k-1)
        g.block(x,.024,-.193,.722,.758,.992,WOOD,TEAK,'frlbt')
        g.block(x,0,.766,.74,.773,.172,WOOD,(.824,.765,.667),'frlbt')
        g.block(x,0,.896,.676,.687,.106,(SNACKS,OLIVES,BERRIES)[k],WHITE,'frlbt')
        if g.near:
            for j in range(5):g.front(x,-.374,.093+.136*j,.708,.07,WOOD,TAUPE)
            for s in (-1,1):g.block(x+s*.302,-.374,.033,.076,.044,.752,WOOD,WHITE,'frlt')
            g.block(x+.14,.097,1.024,.019,.019,.139,WOOD,TAUPE,'frl')
            g.block(x+.14,.097,1.134,.237,.029,.125,LIMESTONE,WHITE,'frlt')
            g.front(x+.14,.071,1.141,.212,.111,CHALK)

def menu(g):
    for s in (-1,1):
        with g.at(0,0,0 if s==1 else pi):
            g.face([(-.286,-.218,.241),(.286,-.218,.241),(.286,-.029,1.061),(-.286,-.029,1.061)],CHALK)
            for j in (-1,1):g.beam((.296*j,-.29,-.109),(.296*j,-.01,1.128),.05,WOOD,TEAK)
            for y,z in ((-.21,.202),(-.023,1.097)):g.beam((-.344,y,z),(.344,y,z),.061,WOOD,TEAK)

def cafe(g):
    g.lathe(0,0,-.021,[(0,.218),(.098,.167),(.127,.062),(.758,.051)],IRON,IRONWORK,7)
    g.lathe(0,0,.709,[(0,.428),(.046,.428),(.049,0)],LIMESTONE,PARCHMENT,12)
    if g.near:
        g.lathe(.075,-.094,.756,[(0,.036),(.095,.064),(.155,.026)],PATINA,WHITE,7)
        g.beam((.075,-.094,.911),(.042,-.13,1.022),.015,PLANT,WHITE)
        g.lathe(.042,-.13,1.018,[(0,.022),(.056,.076),(.089,0)],TULIPS,WHITE,6)
    for i in (-1,1):
        with g.at(i*.689,.116,i*1.791):
            g.block(0,0,.435,.428,.442,.041,WOOD,TAUPE,'frlbt')
            g.block(0,.208,.653,.421,.047,.176,WOOD,TAUPE,'frlbt')
            for s in (-1,1):
                g.beam((.19*s,.231,-.101),(.19*s,.158,.449),.031)
                g.beam((.19*s,-.218,-.101),(.19*s,-.165,.449),.031)
                g.beam((.19*s,.158,.439),(.19*s,.235,.841),.031)

def bicycle(g):
    frame=(.517,.255,.192)
    for s in (-1,1):
        x=.583*s
        for sign in (-1,1):
            with g.at(x,.017*sign,0 if sign<0 else pi):
                g.arch(0,0,.341,.308,.038,.019,IRON,IRONWORK,16 if g.near else 9,tau,outer=False)
        if g.near:
            for j in range(8):
                a=j*pi/8
                g.beam((x+.317*cos(a),0,.341+.317*sin(a)),(x-.317*cos(a),0,.341-.317*sin(a)),.0045,BRUSHED,TAUPE)
    a=(-.581,0,.341);b=(-.202,0,.811);c=(-.067,0,.347);d=(.392,0,.781);e=(.586,0,.341)
    f=(-.257,0,.986);h=(.307,0,.985)
    for p,q in ((a,b),(a,c),(c,d),(b,d),(c,f),(e,h)):
        g.beam(p,q,.021,IRON,frame)
    g.beam((-.124,0,.991),(-.365,0,.984),.054,WOOD,CINDER)
    g.beam(h,(.446,0,1.03),.023)
    g.beam((.446,-.269,1.03),(.446,.272,1.03),.025)
    g.beam((-.168,.062,.271),(.091,-.162,.42),.023)
    g.beam((.192,0,.324),(.108,.207,-.064),.019)

def planter(g):
    g.lathe(0,0,-.189,[(0,.248),(.302,.281),(.554,.354),(.646,.397),(.728,.397),(.751,.316)],BRICK,WHITE,8)
    g.lathe(0,0,.477,[(0,.356),(.163,.472),(.264,.375),(.423,0)],TULIPS,WHITE,8)

def build():
    for near in (True,False):
        for i,row in enumerate(HOUSES):
            g=Kit(row[0],((i%6-2.5)*21.,i//6*18.,0.),near)
            house(g,row,i);g.save()
        for name,x,fun in [('Cappella',-42,chapel),('Torre',-29,campanile),('Porta',1,porta)]:
            g=Kit(name,(x,57.,0.),near);fun(g);g.save()
        props=[lamp,pole,bench,cypress,basin,market,menu,cafe,bicycle,planter,kiosk,
               drain,leaves,lanterna,hortus,moor]
        for i,fun in enumerate(props):
            g=Kit(fun.__name__,((i-(len(props)-1)*.5)*6.13,81.,0.),near);fun(g);g.save()
    MODELS.parent.mkdir(exist_ok=True,parents=True)
    with MODELS.open('wb') as stream:
        stream.write(struct.pack('<4sI',b'SER1',len(Kit.headers)))
        for data in Kit.headers:stream.write(data)
        # Keep the optional light maps after the original v1 records.
        joined=b''.join(Kit.lights)+wall_light.tobytes()
        stream.write(struct.pack('<4sII',b'AOM1',*wall_light.shape))
        stream.write(zlib.compress(joined,6))
    gallery()
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.shading.type='SOLID'
            view.shading.color_type='VERTEX'
            view.shading.show_cavity=True
            view.shading.show_object_outline=False
            view.shading.show_shadows=True
            view.overlay.show_overlays=False
            view.region_3d.view_distance=126
            view.region_3d.view_location=(0,35,4.)
            view.region_3d.view_rotation=Vector((.456,1.,-.51)).to_track_quat('-Z','Y')
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/'Villages.blend'),compress=True)
    print('Packed',MODELS.stat().st_size/1e6,'MB')

# Orthographic horizon maps give recess shadows around actual modelled shutters,
# balconies and cornices. The small second UV is independent of the tiled stucco.
# Runtime contact shadows for lamps, benches and houses fit below this same map.
wall_light=np.full((2224,2048),255,np.uint8)
packing=[4,4,0]
wall_frames={}
def pack_rect(w,h):
    x,y,row=packing
    if x+w+4>wall_light.shape[1]:x=4;y+=row+4;row=0
    assert y+h+4<=wall_light.shape[0],(w,h,x,y)
    packing[:]=x+w+4,y,max(h,row)
    return x,y

def depthbuffer(projected,faces,width,height):
    depth=np.zeros((height,width),np.float32)
    tri=projected[faces]
    low=np.floor(np.min(tri,axis=1)).astype(int)
    high=np.ceil(np.max(tri,axis=1)).astype(int)
    mask=(high[:,2]>0)&(low[:,2]<2.)&(low[:,0]<width)&(low[:,1]<height)&(high[:,0]>0)&(high[:,1]>0)
    # Backfaces, side-on quads, and sub-pixel screws make no measurable horizon.
    u=tri[:,1]-tri[:,0];v=tri[:,2]-tri[:,0]
    areas=u[:,0]*v[:,1]-u[:,1]*v[:,0]
    mask&=(areas>.43)
    xv=np.arange(width,dtype=np.float32)[None,:]
    yv=np.arange(height,dtype=np.float32)[:,None]
    for j in np.nonzero(mask)[0]:
        x0=max(0,low[j,0]);x1=min(width,high[j,0]+1)
        y0=max(0,low[j,1]);y1=min(height,high[j,1]+1)
        a,b,c=tri[j]
        dx=xv[:,x0:x1]-a[0];dy=yv[y0:y1]-a[1]
        alpha=(dx*v[j,1]-dy*v[j,0])/areas[j]
        beta=(dy*u[j,0]-dx*u[j,1])/areas[j]
        hit=(alpha>=-.014)&(beta>=-.014)&(alpha+beta<=1.014)
        z=a[2]+alpha*u[j,2]+beta*v[j,2]
        crop=depth[y0:y1,x0:x1]
        np.maximum(crop,z,out=crop,where=hit)
    return depth

def occlusion(depth,scale):
    h,w=depth.shape
    amount=np.zeros_like(depth)
    edge=31
    pad=np.pad(depth,edge)
    # A finite-radius horizon scan. Give overhead and nearby shelter more weight.
    for i in range(12):
        a=(i+.13)*tau/12
        slope=np.zeros_like(depth)
        for radius in (1,2.1,3.8,6.6,10.7,17,28):
            x=edge+round(cos(a)*radius)
            y=edge+round(sin(a)*radius)
            sample=pad[y:y+h,x:x+w]
            change=(sample-depth-.013)*scale/radius
            np.maximum(slope,change,out=slope)
        amount+=slope/(.696+slope)*(1.+sin(a)*.481)
    amount=np.clip(amount/12*1.038,0,.643)
    return np.rint(255*(1.-amount)).astype(np.uint8)

def bake_walls(g,xyz,normal,inds):
    name=g.id.split('.')[0]
    dims={row[0]:(row[1],row[2],3.98+row[3]*3.16+.258*row[1]) for row in HOUSES}
    dims['Cappella']=11.647,14.75,12.747
    dims['Torre']=4.315,4.315,18.271
    coords=np.zeros((len(xyz),2),dtype='<u2')
    if name not in dims:return coords.tobytes()
    width,depth,height=dims[name]
    x,y,z=xyz.T;nx,ny,nz=normal.T
    scale=14
    sides=[(width,x,-y,-ny),(depth,y-depth*.5,x-width*.5,nx),(depth,depth*.5-y,-width*.5-x,-nx)]
    for i,(span,tx,ty,dot) in enumerate(sides):
        w=ceil((span+2.81)*scale);h=ceil((height+1.35)*scale)
        projection=np.stack(((tx+span*.5+1.4)*scale,(z+.525)*scale,ty),axis=1)
        if g.near:
            ox,oy=pack_rect(w,h)
            wall_frames[(name,i)]=ox,oy
            depth_image=depthbuffer(projection,inds,w,h)
            wall_light[oy:oy+h,ox:ox+w]=occlusion(depth_image,scale)
        else:ox,oy=wall_frames[(name,i)]
        mark=(dot>.81)&(ty>-.085)&(ty<1.53)
        coords[mark,0]=np.rint((np.clip(projection[mark,0],0,w-1)+ox+.5)*8)
        coords[mark,1]=np.rint((np.clip(projection[mark,1],0,h-1)+oy+.5)*8)
    return coords.tobytes()

def sconce(g,x,y,z):
    g.block(x,y,z-.086,.222,.103,.341,IRON,SHADOW,'frlbt')
    g.beam((x,y,z+.145),(x,y-.369,z+.34),.043)
    g.beam((x,y-.369,z+.34),(x,y-.369,z+.254),.037)
    g.lathe(x,y-.369,z-.227,[(0,.019),(.086,.114),(.141,.116)],IRON,SHADOW,5)
    g.lathe(x,y-.369,z-.098,[(0,.105),(.242,.148)],PLAIN,(1.,.823,.516),5)
    g.lathe(x,y-.369,z+.141,[(0,.191),(.053,.184),(.144,.022)],BRONZE,TAUPE,5)

def ivy(g,x,y,z,height,width,seed):
    # A winding stem with lighter flower clusters and the occasional trailing tip.
    rng=Random(seed)
    prev=(x,y,z)
    for j in range(12):
        h=(j+1)*height/12
        pos=(x+sin(h*2.366)*width*.295,y-.036,z+h)
        if j<9:g.beam(prev,pos,.031,WOOD,CINDER,k=3)
        prev=pos
        r=width*rng.uniform(.603,1.043)*(1.-max(0,(j-7)*.126))
        cx=pos[0]+rng.uniform(-.098,.097);cy=pos[1];cz=pos[2]-.164
        a1=(cx-r,cy+.031,cz+.194)
        a2=(cx+r,cy+.072,cz-.043)
        p0=(cx,cy-r*.313,cz-r)
        p1=(cx+.116,cy-r*.224,cz+r)
        top=(cx-.108,cy-.193,cz+.07)
        col=tint(WHITE,rng.uniform(.656,.992))
        mat=LAVENDER if j in (5,8,9) else BRACKEN
        g.face([p0,a2,top,a1],mat,col,FIT,(.433,.755,.89,.655))
        g.face([a1,top,a2,p1],mat,col,FIT,(.701,.994,.917,1.124))
        for i in range(5):
            sign=1 if i%2 else -1
            q=cx+r*sign*rng.uniform(.484,1.081)
            p=cz+r*rng.uniform(-1.046,1.163)
            tip=q+.147*sign
            g.face([(q-.079,cy-.141,p),(q+.072,cy-.14,p),(tip,cy-.194,p+.148)],mat,col,FIT)
        if j%3==0:
            s=rng.choice((-1,1))
            p=(cx+r*.71*s,cy-.114,cz-.096)
            q=(p[0]+.114*s,cy-.192,cz-.469)
            g.beam(p,q,.017,PLANT,OLIVE,k=3)
            g.face([(q[0]-.069,q[1],q[2]-.099),(q[0]+.083,q[1],q[2]-.14),
                    (p[0]+.104,p[1],p[2]),(p[0]-.088,p[1],p[2])],BRACKEN,col,FIT)

def kiosk(g):
    market(g)
    g.block(0,.01,.811,2.965,1.054,.077,WOOD,TAUPE,'frlbt')
    for s in (-1,1):
        for j in (-1,1):
            g.block(1.34*s,.392*j,-.193,.083,.086,2.706,WOOD,TEAK,'frlb')
            if g.near:g.beam((1.34*s,.392*j,1.802),(.751*s,.392*j,2.399),.054,WOOD,TEAK)
        for t in (0,1):
            with g.at(1.427*s,.159,pi*.5*s+t*pi):
                g.arch(0,-.027,.357,.301,.056,.054,WOOD,CINDER,12 if g.near else 7,tau)
                if g.near:
                    for k in range(5):
                        u=cos(k*pi/5)*.303;v=sin(k*pi/5)*.303
                        g.beam((u,0,.357+v),(-u,0,.357-v),.018,WOOD,TEAK)
        with g.at(0,0,pi if s<0 else 0):
            g.block(0,-.392,2.351,2.968,.158,.136,WOOD,TEAK,'frlbu')
            g.face([(-1.789,-1.027,2.298),(1.789,-1.027,2.298),(1.789,0,2.814),(-1.789,0,2.814)],CANVAS,BOTTLE,duv(2.,1.))
            g.face([(-1.789,0,2.814),(1.789,0,2.814),(1.789,-1.027,2.298),(-1.789,-1.027,2.298)],CANVAS,OLIVE,duv(2.,1.))
            g.front(0,-1.027,2.136,3.578,.167,CANVAS,BOTTLE,duv(2.,.251))
        with g.at(0,0,s*pi*.5):
            g.face([(-1.027,-1.787,2.298),(1.027,-1.787,2.298),(0,-1.787,2.814)],CANVAS,BOTTLE,[(0.,0.),(1.,0.),(.5,.41)])
    g.block(0,-.481,1.74,2.327,.074,.497,WOOD,TEAK,'frlbtu')
    g.front(0,-.523,1.764,2.298,.451,SIGN+12)
    if g.near:
        for i in range(5):
            g.block((i-2)*.451,.673,.085,.438,.364,.416,WOOD,TEAK,'frlbt')
            g.block((i-2)*.451,.679,.498,.417,.344,.133,SNACKS+i%3,WHITE,'frlbt')
        with g.at(-2.024,-.177,-.572):menu(g)

# A lightweight solid-mode preview keeps the complete source gallery usable
# on laptops. Material Preview switches to the packed tiled surfaces.
palette=np.array([
    (228,220,207),(156,145,131),(223,217,203),(182,169,152),
    (164,86,52),(127,133,141),(174,137,94),(208,205,193),
    (172,169,154),(57,70,83),(71,70,68),(70,62,54),(82,56,39),
    (138,138,130),(208,198,174),(93,87,68),
    (194,170,132),(46,53,64),(161,154,139),(164,99,66),
    (156,129,80),(100,146,131),(73,72,65),(77,99,51),
    *[(116,88,63) if j%2==0 else (193,161,108) for j in range(16)],
    (79,88,61),(41,47,45),(202,193,161),(133,123,110),
    (54,62,50),(114,68,46),(110,108,42),(185,153,95),
    (171,126,56),(99,111,56),(158,56,47),(152,63,59),
    (66,89,43),(119,89,135),(188,158,66),(189,164,132),
    (136,63,44),(198,187,172),(64,74,72),(201,185,168),
    (170,131,84),(154,144,122),(207,208,203),(250,248,244)
],np.float32)/255
def solid_color(mesh,tone):
    swatch=mesh.color_attributes.new(name='_studio',type='BYTE_COLOR',domain='POINT')
    data=np.ones((len(mesh.vertices),4),np.float32)
    data[:,:3]=np.power(np.clip(tone,0.,1.),2.2)
    swatch.data.foreach_set('color',data.ravel())
    mesh.color_attributes.active_color_index=len(mesh.color_attributes)-1

def gallery():
    scene.world=bpy.data.worlds.new('Alpine sky');scene.world.color=(.394,.459,.535)
    scene['Viewing the architecture']='Switch to Material Preview for the packed storefronts, shutters and roof tiles.'
    scene['Street scale']='All distances in metres. The browser places each model using its front entrance.'
    scene['Source']='art/villages.py'
    folder=group('04  /  Studio • Blender only')
    def item(data):
        obj=bpy.data.objects.new(data.name,data)
        folder.objects.link(obj)
        return obj
    floor=bpy.data.meshes.new('Studio pavement')
    floor.from_pydata([(-75,-11,.026),(75,-11,.026),(75,96,.026),(-75,96,.026)],[],[(0,1,2,3)])
    floor.update()
    ground=bpy.data.materials.new('Studio • grey limestone')
    ground.diffuse_color=(.264,.252,.214,1.)
    floor.materials.append(ground)
    solid_color(floor,np.array([[.566,.544,.508]]*4))
    item(floor)
    light=item(bpy.data.lights.new('Lake light','SUN'))
    light.data.energy=2.941;light.data.angle=.091
    light.location=(-32,-45,60)
    light.rotation_euler=Vector((.77,.6,-1.02)).to_track_quat('-Z','Y').to_euler()
    camera=item(bpy.data.cameras.new('Architectural survey'))
    view=Vector((.376,1.,-.656)).normalized()
    camera.location=Vector((0,35,4))-view*187
    camera.rotation_euler=view.to_track_quat('-Z','Y').to_euler()
    camera.data.type='ORTHO';camera.data.ortho_scale=153.
    scene.camera=camera
    scene.render.resolution_x=1920;scene.render.resolution_y=1180
    scene.render.resolution_percentage=100

def drain(g):
    g.block(0,0,-.053,.894,.392,.062,IRON,(.084,.089,.092),'frlbt')
    if not g.near:return
    iron=(.284,.278,.269)
    for s in (-1,1):
        g.block(0,s*.175,.009,.893,.047,.015,IRON,iron,'frlbt')
        g.block(s*.424,0,.009,.041,.354,.015,IRON,iron,'frlbt')
    for j in range(-7,8):g.block(j*.053,0,.009,.024,.313,.014,IRON,iron,'frlt')
    g.block(0,0,.009,.849,.023,.016,IRON,iron,'ft')

def leaves(g):
    rng=Random(23592)
    colors=[(.795,.492,.159),(.723,.321,.112),(.472,.371,.188),(.922,.601,.282),
            (.443,.464,.154),(.543,.318,.124)]
    for i in range(19 if g.near else 5):
        with g.at(rng.uniform(-1.272,1.272),rng.uniform(-.175,.175),rng.uniform(.01,tau)):
            l=rng.uniform(.046,.092);w=rng.uniform(.024,.051)
            y=rng.uniform(.009,.015)
            col=rng.choice(colors)
            a=(0,-l,y+.005);b=(0,l,y+.008)
            g.face([a,(w,-l*.24,y),(w*.642,l*.53,y+.002),b],PANEL,col,FIT,(.734,.841,.914,1.))
            g.face([a,b,(-w*.837,l*.319,y+.003),(-w,-l*.226,y)],PANEL,tint(col,.893),FIT)
            if i%3==0:
                g.face([(-.006,-l,y),(.002,-l-.061,y),(.006,-l,y+.005)],WOOD,TAUPE,FIT)

def lanterna(g):
    lamp(g)
    if not g.near:return
    g.beam((0,.026,2.967),(0,.539,2.967),.041)
    g.beam((0,.03,2.633),(0,.453,2.943),.033)
    for i in range(3):
        a=tau*i/3
        g.beam((0,.464,2.954),(.218*cos(a),.464+.218*sin(a),2.223),.012)
    g.lathe(0,.464,1.972,[(0,.091),(.087,.211),(.183,.273),(.243,.295)],BRONZE,TAUPE,7)
    g.lathe(0,.464,2.168,[(0,.247),(.086,.346),(.174,.278),(.283,0)],TULIPS,WHITE,7)
    for j in range(7):
        a=tau*j/7
        with g.at(0,.464,a):
            g.face([(-.124,-.328,2.254),(0,-.375,2.023-.137*sin(j*3.47)),(.135,-.337,2.284),(0,-.292,2.367)],TULIPS,WHITE,FIT,(.765,.682,.816,1.))

def hortus(g):
    g.block(0,0,-.766,4.489,.672,1.362,STONE,TAUPE,'frlbt',(.462,.483,.994,.977))
    g.block(0,0,.571,4.617,.789,.136,LIMESTONE,PARCHMENT,'frlbt')
    g.block(0,0,.698,4.403,.617,.084,MOSS,CINDER,'frlbt')
    if not g.near:
        g.block(0,0,.774,4.172,.679,.41,LAVENDER,WHITE,'frlbt')
        return
    rng=Random(1729)
    for j in range(15):
        x=(j-7)*.278
        y=rng.uniform(-.149,.147)
        h=rng.uniform(.303,.706)
        r=rng.uniform(.191,.392)
        t=rng.choice([BRACKEN,LAVENDER,BRACKEN,LYRE,TULIPS])
        g.lathe(x,y,.72,[(0,r*.527),(h*.52,r),(h*.872,r*.77),(h,0)],t,WHITE,5)
        if j%2==0:
            g.face([(x-.167,-.379,.891),(x-.041,-.426,.449),(x+.155,-.418,.791),(x+.113,-.292,1.037)],t,WHITE,FIT,(.723,.639,.847,1.))

def moor(g):
    outline=[(0,.221),(.213,.219),(.248,.161),(.66,.13),(.724,.172),(.804,.174),(.875,.089),(.914,0)]
    g.lathe(0,0,-.082,outline,LIMESTONE,TAUPE,8 if g.near else 5)
    if g.near:
        g.lathe(0,0,.515,[(0,.151),(.039,.162),(.08,.15)],BRONZE,TAUPE,8)
build()
