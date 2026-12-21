"""Original driving glove lofts. This file runs in cockpit.py's builder namespace."""

def cushion(path,radii,k,ratio=1.,segments=11,sub=2):
    """Variable bone radii with a fleshy, elliptical pad over the fingertip."""
    points=cat(path,sub)
    rr=[p.x for p in cat([(r,0,0) for r in radii],sub)]
    # Finish the last phalanx with a dome. A loft to a point produces the
    # wrong silhouette, especially where a thumb wraps over a steering pad.
    length=len(points)
    tip=points[-1]
    normal=(tip-points[-2]).normalized()
    for a in (.37,.735,1.065,1.34,1.499):
        points.append(tip+normal*(radii[-1]*sin(a)*.924))
        rr.append(radii[-1]*cos(a))
    rows=[]
    for i,p in enumerate(points):
        tangent=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        axis=tangent.cross(V((0,0,1))).normalized()
        vertical=tangent.cross(axis)
        def surface(a):
            r=rr[i]
            return p+r*(axis*sp(cos(a),.959)+vertical*sp(sin(a),.958)*ratio)
        rows.append([surface(a) for a in arc(segments)[:-1]])
    grid(rows,k,close=True,caps=True)
    return rows,points,length

def mitt_sections(spec,s,gloved=False):
    # z level, centre x and y, half-width, depth, leather creasing
    # The parked hand drapes over the thumb swells on the inner rim.
    levels=[]
    for z,x,y,r,t,w in spec:
        def point(a,x=x,y=y,z=z,r=r,t=t,w=w):
            ridge=1+w*(cos(4*a+.24+z*28.)+.61*cos(7*a-.37-z*36.))
            # The four metacarpals make a soft wave in the dorsal outline.
            cushion=0.
            axial=0.
            web=0.
            if gloved:
                # The thenar pad continues into the leather between thumb and
                # index finger. Its broad base tapers before the rim contact.
                cushion=exp(-((a-3.833-.13*sin(z*55.))/.763)**2-((z+.004)/.028)**2)
                # The inside of the index follows the narrower Baan rim
                # forward, making room in the crotch for the opposing pad.
                web=(.0085 if vintage else .0033)*exp(-((a-2.8)/.639)**2-((z-.024)/.023)**2)
                # The knuckles fan out from the wrist into four flexed
                # fingers. Keep the index high at the paddle and bring the
                # two smaller knuckles around the outside of the grip.
                reach=smooth((z+.056)/.022)*smooth((.058-z)/.012)
                dorsal=max(0.,cos(a-5.523))**2.3
                wrist=max(0.,cos(a-4.82))**2
                roll=.0037*sin(a+.197)
                bones=((.042,.231,.0094),(.02,.235,.0091),(-.003,.211,.0087),(-.024,.174,.0084))
                tissue=sum(v*exp(-((z-h-roll)/spread)**2) for h,v,spread in bones)
                fold=exp(-((z+.032-.008*sin(a*2.43))/.0051)**2)
                fold+=.794*exp(-((z+.045+.004*cos(3*a))/.0047)**2)
                ridge+=dorsal*(tissue-.106)*reach-wrist*.074*fold
                # Broad flexor pad on the little-finger side. Return to the
                # original profile before reaching the sealed thumb web.
                ridge+=.067*max(0.,cos(a-5.966))**3*exp(-((z+.018)/.031)**2)
            else:
                # The cuff is a bias cut round the wrist. Its inboard edge
                # dips under the palm, leaving the raised wrist bone clear.
                axial=(.0094*cos(a-.46)-.0022*cos(3*a+.16))*smooth((z+.198)/.076)
            return V((s*(x+sp(cos(a),.917)*r*ridge-.0047*cushion-.216*axial+web),
                      y+sp(sin(a),.921)*t*ridge+.0027*cos(a)-.0037*cushion+.34*axial,
                      z+.0021*sin(2*a+.13)+.00183*cushion+axial))
        levels.append(point)
    return levels

def hoop_station(z,contour=False):
    """Measure the neutral wheel local to the glove's runtime reference."""
    lo,hi=-.66,.66
    for _ in range(15):
        a=(lo+hi)*.5
        if rim_center(a).z<z:lo=a
        else:hi=a
    point=rim_center(a)
    span=point.x-rim_center(0).x+.171,point.y,grip(a)
    if not contour:return span
    axis=(rim_center(a+.0001)-rim_center(a-.0001)).normalized()
    return (*span,1/max(.85,axis.z),.00187*exp(-((sin(a)-.281)/.239)**2))

def press_pad(p):
    """Conform the glove's inner pad to the rim's softened cross section."""
    if p.z<.028 or p.y<-.024 or p.x<.138:return p
    x,y,r,slope,relief=hoop_station(p.z,True)
    profile=.949 if vintage else .873
    v=abs(p.y-y)/((r-.00125)*1.045)
    if v>=1.:return p
    u=(1.-v**(2./profile))**(.5*profile)
    surface=x-slope*u*(r-relief*u**3)
    # Leave a soft overlap of about a millimetre where the pad compresses.
    # Ease the return to avoid a hard join across the pad and welt.
    intrusion=p.x-surface-.00104
    compression=.5*(intrusion+sqrt(intrusion**2+.00073**2))
    p.x-=min(.00461,compression)*smooth((p.z-.028)/.009)*smooth((p.y+.024)/.008)
    return p

def joined_palm(palm,s):
    """Right thumb sections mirrored at the column centre.

    Each station follows the centre of a bone or the saddle in the glove.
    Width is transverse to the bone and depth lies over the nail. Separate
    bearings and slopes keep the fabric from corkscrewing when the pad
    bends over the rim. Distances are in metres, angles in radians.
    """
    shape=[
        #      x       y      z    half width/depth    bearing   slope
        (.1900,-.0381,-.0120, .0105,.0094,            .661,    -.114),
        (.1841,-.0411,-.0048, .0194,.0149,            .727,    -.022),
        (.1760,-.0441, .0047, .0227,.0176,            .838,     .104),
        (.1661,-.0446, .0132, .0212,.0186,            .907,     .257),
        (.1561,-.0412, .0196, .0184,.0157,            .866,     .455),
        (.1481,-.0365, .0243, .0155,.0141,            .746,     .635),
        (.1431,-.0291, .0299, .0156,.0145,            .598,     .748),
        (.1394,-.0232, .0357, .0141,.0129,            .391,     .791),
        (.1386,-.0168, .0411, .0127,.0117,            .177,     .83),
        (.1397,-.0103, .0467, .0121,.0108,           -.015,     .898)]
    centers=[]
    for x,y,z,*_ in shape:
        x0,y0,r0=hoop_station(z)
        u=smooth((z+.006)/.047)
        # Match the relief cut into each hoop and the deeper track moulding.
        correction=x0-.171*sqrt(1-(z/.178)**2)+.8*(.022-r0)-(.0 if vintage else .0012)
        centers.append((x+u*correction,y+u*(y0+.53*(.022-r0)),z))
    path=cat(centers,3)
    widths=cat([(a,b,0) for _,_,_,a,b,_,_ in shape],3)
    angles=cat([(t,h,0) for _,_,_,_,_,t,h in shape],3)
    end=len(path)-1
    t,h,_=angles[-1]
    normal_tip=V((-sin(t)*cos(h),sin(h),cos(t)*cos(h)))
    for a in (.37,.735,1.035,1.245,1.427):
        path.append(path[end]+normal_tip*(widths[end].x*sin(a)*.926))
        widths.append(widths[end]*cos(a))
        angles.append(angles[end])
    def mirror(v):return V((s*v.x,v.y,v.z))
    def point(j,a,loft=0.):
        t,h,_=angles[j]
        across=V((-cos(t),0,-sin(t)))
        back=V((-sin(t)*sin(h),-cos(h),cos(t)*sin(h)))
        q,w=cos(a),sin(a)
        # Oblique pressure folds, with a shallower return on the far lip.
        # The leather stays smooth on the contacting side of the pad.
        f=j+1.09*q+.51*sin(2*a)+.26*cos(.71*j+a)
        g=j-.86*q+.4*sin(2*a-.11*j)
        fold=.00146*exp(-((f-9.16)/.77)**2)+.00098*exp(-((f-11.47)/.81)**2)
        fold+=.00134*exp(-((g-17.76)/.72)**2)+.00087*exp(-((g-19.71)/.68)**2)
        fold-=.00057*exp(-((f-10.43)/.94)**2)+.00051*exp(-((g-18.86)/.73)**2)
        fold*=max(0.,w+.158)**1.39
        # A rounded finger pad beneath a flatter nail and a fuller heel.
        arc_w=.93-.041*smooth((j-20)/6)
        rx,ry,_=widths[j]
        heel=exp(-((j-8)/4.3)**2)
        width=(rx+loft-.541*fold)*(1.+.129*heel*q)
        depth=ry*(1.-.096*w*smooth((j-18)/6))+loft-fold
        p=path[j]+across*(sp(q,arc_w)*width)+back*(sp(w,.872)*depth)
        p.x-=(.0037 if vintage else .0021)*max(0.,-w)**1.39*exp(-((j-16)/5.7)**2)
        return mirror(press_pad(p))
    # Cut a rounded opening in the palm and use its actual vertices for the
    # first metacarpal. This is one surface, including the web at the index.
    # An ellipsoid sitting on top of the dorsal panel can read as a second
    # thumb as soon as the driver reaches across the top of the wheel.
    segments=28
    ilo,ihi=12,19
    jlo,jhi=8,19
    edge=([(jlo,i) for i in range(ilo,ihi)]
          +[(j,ihi) for j in range(jlo,jhi)]
          +[(jhi,i) for i in range(ihi,ilo,-1)]
          +[(j,ilo) for j in range(jhi,jlo,-1)])
    n=len(edge)
    theta=[tau*(i-.5*(ihi-ilo))/n for i in range(n)]
    shell=[[p(a) for a in arc(segments)[:-1]] for p in palm]
    for j in (jlo,jhi):
        for i in (ilo,ihi):
            dk=1 if i==ilo else -1
            dl=1 if j==jlo else -1
            shell[j][i]=mix(shell[j][i],.5*(shell[j][i+dk]+shell[j+dl][i]),.658)
    def create(j,i):
        if jlo<j<jhi and ilo<i<ihi:return None
        return holder.point(shell[j][i],(i/segments,j/(len(palm)-1)))
    ids=[[create(j,i) for i in range(segments)] for j in range(len(palm))]
    for j in range(len(ids)-1):
        for i in range(segments):
            if jlo<=j<jhi and ilo<=i<ihi:continue
            k=(i+1)%segments
            mat=GLOVE if i<15 or i>=25 else GAUNTLET
            holder.face((ids[j][i],ids[j][k],ids[j+1][k],ids[j+1][i]),mat,s<0)
    holder.face(ids[0],GLOVE,s>0,cap=True)
    holder.face(ids[-1],GLOVE,s<0,cap=True)

    # Blend from the palm tangent plane into the thumb through a broad,
    # soft heel. The small saddle under the index comes up on the far side.
    first=14
    steps=8
    rings=[[shell[j][i] for j,i in edge]]
    for k in range(1,steps):
        t=k/steps
        row=[]
        for a,(j,i) in zip(theta,edge):
            p0,p1=shell[j][i],point(first,a)
            u=shell[j][i+1]-shell[j][i-1]
            v=shell[j+1][i]-shell[j-1][i]
            normal=u.cross(v).normalized()
            chord=p1-p0
            depart=chord-normal*chord.dot(normal)
            approach=(point(first+1,a)-point(first-1,a)).normalized()
            depart=depart.normalized()*chord.length*1.12
            approach*=chord.length*.87
            h=t*(1.-t)
            pos=mix(p0,p1,smooth(t))+h*((1.-t)*depart-t*approach)
            # Controlled fullness between the heel and index web.
            falloff=max(0.,sin(a+.18))**1.25
            pos+=V((-s*.00174,-.00278,.00059))*(16*h*h*falloff)
            row.append(pos)
        rings.append(row)
    for j in range(first,len(path)):
        rings.append([point(j,a) for a in theta])
    # Ease the turn on the inside of the web without softening the two
    # folds over the thumb joint or changing the shape at rim contact.
    for _ in range(3):
        source=[list(row) for row in rings]
        for j in range(1,steps+3):
            for i,a in enumerate(theta):
                bias=.72*smooth((a-2.1)/.8)*smooth((5.64-a)/.76)
                axial=(source[j-1][i]+source[j+1][i])*.32
                lateral=(source[j][i-1]+source[j][(i+1)%n])*.18
                rings[j][i]=mix(source[j][i],axial+lateral,bias)
    base=[ids[j][i] for j,i in edge]
    bad=[]
    for j,row in enumerate(rings[1:],1):
        above=[holder.point(p,(i/n,j/(len(rings)-1))) for i,p in enumerate(row)]
        for i,a in enumerate(theta):
            k=(i+1)%n
            mat=GAUNTLET if -.11<a<2.86 and j<steps-1 else GLOVE
            if j>=steps-1 and 2.90<a<5.31 and j<steps+end-first-2:mat=GAUNTLET
            holder.face((base[i],base[k],above[k],above[i]),mat,s<0)
            if AUDIT and s>0:
                u,v,w,q=rings[j-1][i],rings[j-1][k],row[k],row[i]
                n1=(v-u).cross(w-v).normalized()
                n2=(w-q).cross(q-u).normalized()
                if n1.dot(n2)<.05:bad.append((j,i))
        base=above
    # A fan to a shared pole keeps a smooth tip and avoids triangles
    # collapsing into a line when the game packer rounds to 1/12000 m.
    tip=holder.point(mirror(press_pad(path[end]+normal_tip*(widths[end].x*.926))))
    for i in range(n):
        holder.face((base[i],base[(i+1)%n],tip),GLOVE,s<0)
    if AUDIT and s>0:
        print('Thenar patch',variant,'inverted faces',len(bad),bad[:14])
    # Close-cut gussets follow the sides of the thumb. Keep the two
    # pressure folds of the top joint free of raised patches or piping.
    for i in (5,20):
        tube([r[i] for r in rings[1:-4]],.00039,GLOVES_WELT,4)

def gloves():
    for side in (-1,1):
        s=side
        tag='Left' if side<0 else 'Right'
        # Dorsal shell tapers from the gauntlet to the first knuckle. The
        # index starts inside this volume, not on the visible outer surface.
        sections=[
            (-.081,.218,-.082,.0278,.0247,.013),
            (-.068,.211,-.074,.0282,.0247,.012),
            (-.06,.208,-.069,.0292,.026,.011),
            (-.051,.204,-.064,.0302,.0267,.013),
            (-.044,.201,-.059,.0311,.0276,.009),
            (-.038,.199,-.055,.0316,.0278,.007),
            (-.028,.196,-.051,.0323,.0271,.004),
            (-.021,.194,-.047,.0327,.0261,.005),
            (-.017,.193,-.045,.0328,.0254,.005),
            (-.011,.192,-.0424,.0325,.0242,.005),
            (-.005,.191,-.04,.0323,.0234,.006),
            ( .005,.189,-.036,.0322,.0224,.005),
            ( .009,.1889,-.0341,.0321,.0215,.005),
            ( .015,.189,-.032,.0314,.0203,.005),
            ( .019,.1886,-.0308,.0312,.0192,.005),
            ( .024,.188,-.029,.0302,.0182,.005),
            ( .028,.1875,-.0268,.0297,.0182,.004),
            ( .033,.187,-.024,.0283,.0177,.004),
            ( .0375,.187,-.021,.0266,.0172,.004),
            ( .042,.187,-.018,.0243,.0165,.002),
            ( .049,.186,-.014,.0219,.0144,.002),
            ( .055,.185,-.011,.017,.0117,0.),
            ( .058,.184,-.011,.0114,.0084,0.),
            ( .0597,.184,-.011,.003,.0022,0.)]
        # The thinner classic rim needs a tighter wrap. The broad upper
        # corners of the Garud need a little more room across the knuckle.
        palm_shape=[]
        for z,x,y,r,t,w in sections:
            x0,y0,r0=hoop_station(z)
            u=smooth((z+.049)/.083)
            arc_offset=x0-.171*sqrt(1-(z/.178)**2)
            palm_shape.append((z,x+u*(arc_offset+(r0-.022)*.61),
                                y+u*(y0+.62*(.022-r0)),r,t,w))
        palm=mitt_sections(palm_shape,s,True)
        with part(tag+' | palm, underlay, thumb gusset',group=3):
            joined_palm(palm,s)
            # A flexible knuckle shield wraps from the dorsal panel around
            # the outer edge. Bury its returns in the hide so the silhouette
            # stays closed as the raised wrist turns away from the driver.
            rows=[]
            width=8
            for j,p in enumerate(palm[5:-2]):
                t=j/(len(palm)-8)
                ends=smooth(t/.215)*smooth((1.-t)/.171)
                centre=5.091+.187*t+.104*sin(pi*t)
                half=.174+.368*ends
                row=[]
                for i,u in enumerate((0.,.042,.135,.316,.5,.658,.862,.956,1.)):
                    a=centre+half*(2*u-1.)
                    lift=-.000312+smooth(min(t,1.-t)/.062)*smooth(min(u,1.-u)/.067)*.00145
                    lift+=.00059*sin(pi*t)**2*sin(pi*u)**2
                    row.append(p(a)+V((s*cos(a),sin(a),.067))*lift)
                rows.append(row)
            cross=[along(row) for row in rows]
            length=along([row[width//2] for row in rows])
            grid(rows,GLOVE_PAD,rev=s<0,uv=lambda i,j:(cross[j][i],length[j]))
            # The gusset sits between the padded back and curled fingers.
            tube([p(6.018)+V((s*.00015,-.00008,0)) for p in palm[4:-4]],
                 .00041,GLOVES_WELT,n=4)
        with part(tag+' | four curled fingers, knuckle guards',group=3):
            for i,(z,radius) in enumerate(((.042,.01175),(.0196,.0117),(-.0038,.0112),(-.025,.0099))):
                x0,y0,stock=hoop_station(z)
                scale=(stock+radius*.85)/.032
                finger=i<2 and not vintage
                # A concealed first ring joins the palm without a visible cap.
                first=[(.187,-.021,.0315),(.192,-.027,.013),
                       (.195,-.031,-.005),(.197,-.041,-.0205)][i]
                seq=[(.028,-.016,-.002),(.031,-.004,0),(.03,.011,.0015),
                     (.023,.023,.002),(.01,.031,.001),(-.007,.032,.001),
                     (-.022,.025,0),(-.028,.016,-.002)]
                if finger:
                    # The index rests high on the paddle. The middle finger
                    # takes over as the wheel turns past the fixed column.
                    seq[-2:]=[(-.021,.030,.0004),(-.029,.027,-.0018),
                              (-.034,.024-.0008*i,-.004)]
                pts=[(s*first[0],first[1],first[2])]
                pts.extend((s*(x0+x*scale),y0+y*scale,z+dz) for x,y,dz in seq)
                rr=[r*radius for r in (.71,1.,1.048,1.031,1.017,.99,.95,.915,.885,.814)[:len(pts)]]
                with control((7 if s<0 else 8) if finger else 0):
                    rows,_,end=cushion(pts,rr,GLOVE,.963,12,2)
                    outer=2 if s>0 else 10
                    tube([row[outer] for row in rows[3:end-2]],.00037,GLOVES_WELT,n=4)
        with part(tag+' | suit, rib-knit seal and gauntlet strap',group=3):
            sleeve=mitt_sections([
                (-.338,.265,-.179,.053,.045,.04),
                (-.276,.256,-.154,.052,.044,.038),
                (-.236,.25,-.139,.0496,.043,.045),
                (-.196,.244,-.125,.049,.043,.064),
                (-.182,.241,-.119,.043,.039,.096),
                (-.172,.24,-.115,.046,.041,.061),
                (-.166,.239,-.113,.048,.045,.042),
                (-.158,.237,-.109,.045,.042,.083),
                (-.153,.236,-.108,.042,.039,.087),
                (-.146,.235,-.105,.043,.043,.055),
                (-.141,.234,-.104,.041,.039,.066),
                (-.135,.233,-.103,.04,.038,.023),
                (-.128,.232,-.102,.039,.036,.014),
                (-.123,.232,-.101,.039,.036,.008),
                (-.121,.231,-.101,.0398,.037,.006),
                (-.116,.23,-.098,.0398,.0368,.006),
                (-.108,.227,-.096,.036,.033,.007),
                (-.104,.226,-.093,.0353,.0328,.007),
                (-.099,.224,-.091,.0356,.0329,.006),
                (-.091,.221,-.087,.034,.032,.006),
                (-.082,.218,-.083,.0335,.0317,.006),
                (-.079,.217,-.082,.0332,.0315,.006),
                (-.071,.214,-.077,.0328,.0307,.007),
                (-.063,.21,-.073,.0326,.0303,.008),
                (-.059,.208,-.07,.0327,.03,.008),
                (-.057,.207,-.069,.0328,.03,.009),
                (-.054,.205,-.067,.0331,.0294,.01),
                (-.052,.204,-.066,.0328,.0289,.011),
                (-.051,.204,-.065,.0318,.0277,.011),
                (-.052,.204,-.064,.0296,.0247,.012),
            ],s)
            def cuff(j,i):
                if j<12:return FABRIC
                if j in (12,16,17,25,28):return GLOVE_DARK
                if j in (13,14,15,20,21,22,23,24):return GAUNTLET
                return GLOVE
            grid([[p(a) for a in arc(22)[:-1]] for p in sleeve],cuff,close=True,caps=True,rev=s<0)
            # Fold the closure back over the gathered part of the cuff.
            # Its U coordinates are negative to identify the strap in the
            # material shared with the knuckle shield above.
            band=[]
            for j,p in enumerate(sleeve[19:26]):
                t=j/6
                roll=sin(pi*t)
                scale=(-.00035,.00102,.00162,.00208,.00177,.00093,-.00039)[j]
                row=[]
                for u in (0.,.026,.082,.14,.21,.29,.37,.45,.53,.61,.69,.77,.85,.928,.976,1.):
                    a=mix(3.834-.146*roll,5.889+.114*roll,u)
                    height=mix(-.00029,scale,smooth(min(u,1.-u)/.046))
                    row.append(p(a)+V((s*cos(a),sin(a),.109))*height)
                band.append(row)
            cross=[along(row) for row in band]
            length=along([row[8] for row in band])
            grid(band,GLOVE_PAD,rev=s<0,uv=lambda i,j:(-.001-cross[j][i],length[j]))
