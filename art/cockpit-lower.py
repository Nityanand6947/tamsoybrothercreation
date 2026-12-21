"""Lower cabin, door furniture and transmission tunnels in car coordinates.

Metric Blender geometry only. The driver and passenger look along +Y.
Runtime finish.z 11–14 rides on the geometry group for moving controls.
"""

def door_belt_y(y):
    # A shallow sweep up into the A-pillar and a lift toward the quarter.
    return .024*smooth((y-.214)/.363)+.031*smooth((.142-y)/.707)

def door_point(s,u,y,h):
    flank=.011*smooth((y-.30)/.208)+.021*smooth((-.16-y)/.52)
    # Recess the padded shoulder next to the instrument panel. Leave the
    # shut face and armrest alone so the door seal follows the window.
    flank+=.022*smooth((y-.206)/.214)*smooth((h-.665)/.101)*smooth((.778-u)/.081)
    crown=door_belt_y(y)*smooth((h-.245)/.42)
    return V((s*(u+flank),y,h+crown))

def door_skin(s):
    """Single longitudinal die from the leading weatherstrip to the heel."""
    cap=TANNED if vintage else SUEDE if track else DASH
    inner=HIDE if vintage else CARBON if track else SADDLE
    insert=VENEER if vintage else CARBON if track else BURL
    liner=TANNED if vintage else SUEDE if track else GRAIN
    shape=[
        (.864,.821,PAINT),(.823,.82,PAINT),(.815,.821,BLACK),
        (.81,.824,BLACKOUT),(.802,.824,BLACK),(.781,.808,BLACK),
        (.773,.805,cap),(.756,.809,cap),(.728,.811,cap),(.712,.809,cap),
        (.70,.806,cap),(.691,.801,cap),(.685,.791,cap),(.682,.781,cap),
        (.682,.771,cap),(.683,.767,WELT),(.686,.765,BLACK),
        (.69,.764,BLACK_ICE),(.692,.761,ALLOY if not track else TITANIUM),
        (.691,.758,TITANIUM),(.691,.757,BLACK_ICE),(.694,.754,BLACK_ICE if track else LIGHT_GUIDE),
        (.694,.7529,BLACK),(.695,.748,insert),(.695,.72,insert),
        (.694,.676,insert),(.692,.667,BLACK),(.689,.664,WELT),
        (.682,.663,inner),(.675,.658,inner),(.673,.65,inner),(.673,.642,inner),
        (.679,.63,inner),(.684,.627,WELT),(.689,.624,liner),
        (.692,.595,liner),(.695,.564,liner),(.699,.502,liner),
        (.699,.409,liner),(.692,.339,liner),(.684,.312,WELT),(.68,.306,STEM),
        (.678,.299,BLACK),(.673,.293,NUBUCK),(.661,.253,NUBUCK),
        (.633,.223,BLACK),(.606,.168,BLACK),(.602,.139,BLACK)]
    path=(-.741,-.61,-.51,-.387,-.26,-.127,.0,.151,.239,
          .321,.403,.499,.57,.642,.735)
    def edge(x,z):
        return [door_point(s,x,y,z) for y in path]
    rows=[[door_point(s,x,y,z) for x,z,_ in shape] for y in path]
    grid(rows,lambda j,i:shape[i][2],rev=s<0,chart=upholstery(rows,True))
    # Hairline shadow under the soft shoulder, flush metal lower return.
    tube(edge(.686,.765),.00082,BLACK,5,axis=(1,0,0))
    tube(edge(.69,.664),.00067,TITANIUM if track else BRASS,5,axis=(1,0,0))
    # Returned headliner rail behind the quarter light. This also covers
    # the edge of the roof when the passenger looks across the car.
    crown=[(.666,1.249,BLACK),(.634,1.274,BLACK),(.621,1.268,STEM),
           (.615,1.252,BLACK),(.609,1.247,WELT),(.602,1.243,HEADLINER),
           (.595,1.237,HEADLINER),(.574,1.232,HEADLINER),(.542,1.235,HEADLINER)]
    grid([[(s*x,y,h+.011*sin(4*y)) for x,h,k in crown]
         for y in (-.81,-.56,-.44,-.316,-.159,-.037,.018)],
         lambda j,i:crown[i][2],rev=s<0)
    # The window channel returns into the shoulder of a padded B-pillar.
    panel=[(.61,1.249),(.617,1.234),(.629,1.126),(.653,.979),(.696,.826),(.71,.797)]
    grid([[(s*(x+d),-.694+y+.22*(1.249-z),z) for d,y in
           ((-.024,-.175),(-.019,-.043),(-.012,-.012),(.007,.0),(.035,.0),(.058,-.011))]
          for x,z in panel],lambda j,i:(HEADLINER,HEADLINER,HIDE,BLACK,BLACKOUT)[i],rev=s>0)

def door_handhold(s):
    """Ergonomic pull, with a metal or carbon spine under a rolled wrap."""
    wrap=TANNED if vintage else SUEDE if track else GRAIN
    metal=BRASS if vintage else TITANIUM if track else ALLOY
    # The front of the elbow rest runs up into the handle plinth.
    liner=HIDE if vintage else STEM
    section=[(.706,.514,BLACK),(.676,.502,WELT),(.639,.495,liner),
             (.621,.495,liner),(.607,.499,liner),(.601,.503,BLACK_ICE),
             (.595,.51,metal),(.594,.513,WELT),(.594,.52,wrap),
             (.595,.535,wrap),(.6,.548,wrap),(.609,.554,wrap),
             (.624,.557,wrap),(.663,.557,wrap),(.683,.553,wrap),(.712,.55,wrap)]
    def fold(x,y,z):
        taper=smooth((y-.136)/.166)*.918+.963*smooth((-.352-y)/.241)
        lift=.019*smooth((-.185-y)/.186)-.009*smooth((y-.177)/.106)
        return door_point(s,mix(x,.701,taper),y,z+lift)
    rows=[[fold(x,y,z) for x,z,k in section] for y in
          (-.608,-.524,-.467,-.421,-.378,-.308,-.17,-.017,.087,.134,.172,.208,.242,.266,.295,.316)]
    grid(rows,lambda j,i:section[i][2],rev=s>0,chart=upholstery(rows,True))
    # A soft curved hand opening. Width grows toward both captive sockets.
    if vintage:
        near=[(.65,.069,.551),(.621,.078,.561),(.612,.093,.575),(.613,.13,.61),
              (.621,.159,.629),(.637,.175,.64),(.668,.188,.647),(.687,.191,.649)]
    elif track:
        near=[(.651,.057,.551),(.621,.074,.561),(.606,.091,.578),(.602,.132,.608),
              (.611,.176,.634),(.623,.191,.642),(.662,.201,.645),(.684,.208,.649)]
    else:
        near=[(.646,.073,.549),(.617,.082,.565),(.61,.118,.592),(.609,.173,.622),
              (.62,.209,.642),(.635,.223,.65),(.662,.233,.651),(.686,.239,.651)]
    # Terminate below the armrest, inside a captured ferrule. Without
    # a return the edge of the hollow sweep is visible from the near seat.
    near.insert(0,(.666,near[0][1]-.005,.531))
    route=cat(near,2)
    loft=[]
    for i,p in enumerate(route):
        t=i/(len(route)-1)
        tangent=(route[min(i+1,len(route)-1)]-route[max(i-1,0)]).normalized()
        cross=tangent.cross(V((1,0,0))).normalized()
        toward=cross.cross(tangent).normalized()
        swell=.957+.435*abs(2*t-1)**3
        curve=[]
        # Sculpt the inward face around the knuckles and taper the heel.
        for a in arc(16)[:-1]:
            pad_relief=.00154*sin(pi*t)**2*max(0.,-cos(a))**4
            d=(.015 if track else .0134)*sp(cos(a),.73)+pad_relief
            h=(.0147 if vintage else .0165)*sp(sin(a),.76)
            x,y,z=p+swell*(toward*d+cross*h)
            curve.append((s*x,y,z))
        loft.append(curve)
    web=VENEER if vintage else CARBON if track else BLACK_ICE
    length=along(route)
    section=loft[len(loft)//2]
    around=along(section+[section[0]])
    grid(loft,lambda j,i:metal if i in (3,12) else web if i<3 or i>12 else wrap,
         True,rev=s<0,chart=lambda i,j:(length[j],around[i]))
    with transform(local((s*.641,.071,.556),(-pi/2,0,0))):
        plate(.0,.001,.0,.074,.053,.011,.014,.0038,BLACK_ICE,2)
        rib(.0,-.0046,.0,.07,.049,.004,.012,.00168,metal,2)
    # Paired rocker switches sit inside the horizontal arm pad.
    with transform(local((s*.643,-.008,.561),(-pi/2,0,0))):
        plate(0,.001,0,.069,.087,.011,.012,.0027,BLACK_ICE,3)
        rib(0,-.0048,0,.065,.083,.005,.009,.00148,metal,3)
        for k in (-1,1):
            x=k*.0135
            plate(x,-.0041,.004,.023,.049,.004,.004,.0013,BLACK,2)
            with transform(local((x,-.0079,.004),(.149,0,0))):
                cap=[(-.0096,-.017),(.0096,-.017),(.0096,.017),(-.0096,.017)]
                mould(radiused(cap,.004,3),[(.924,.005,BLACK),(1.,-.0017,STEM),
                      (.93,-.0037,STEM),(.765,-.0044,STEM)])
                plate(0,-.0042,-.015,.019,.0047,.004,.001,.0008,metal,1)
                # Recessed switch pictogram with a dash of backlighting.
                outline=[(-.0058,.005),(.0058,.005),(.0058,.011),(-.001,.011),
                         (-.0058,.008),(-.0058,.005)]
                tube([(u,-.00458,v) for u,v in outline],.00047,PORCELAIN,4)
        tube([(-.012,-.0056,-.029),(.012,-.0056,-.029)],.00058,LIGHT_GUIDE,4)

def door_details(s):
    # A recessed woofer and a short, padded map pocket.
    with transform(local((.679*s,.316,.422),(.0,0,-s*pi*.5))):
        collar=BRASS if vintage else TITANIUM if track else ALLOY
        q=.672 if track else .859
        turned(0,0,0,[(.091,.034,HIDE),(.09,.003,HIDE),(.086,-.005,WELT),
              (.082,-.0069,collar),(.079,-.0074,GLINT),(.077,-.0071,TITANIUM),
              (.076,-.0054,BLACK)],28,.903,q)
        uvface(0,-.0053,0,.157,.141,SPEAKER,.045 if track else .061,6)
    detail=TANNED if vintage else CARBON if track else HIDE
    bag=[(.691,.432,BLACK),(.654,.43,BLACK),(.642,.431,WELT),(.635,.425,detail),
         (.638,.366,detail),(.642,.325,detail),(.65,.306,WELT),(.672,.299,STEM),(.697,.297,STEM)]
    rows=[]
    for y in (-.566,-.504,-.392,-.23,-.09,.046,.09,.124,.151,.174,.196,.218):
        close=smooth((y-.091)/.12)+smooth((-.366-y)/.19)
        rows.append([door_point(s,mix(x,.701,close),y,z+.018*cos((y+.14)*7.4))
                     for x,z,k in bag])
    grid(rows,lambda j,i:bag[i][2],rev=s<0)

def door_cards():
    for s,side in ((-1,'Left'),(1,'Right')):
        with part(side+' door | one-piece shoulder and sill'):
            door_skin(s)
        with part(side+' door | pull, release and window switchgear'):
            door_handhold(s)
            door_release(s)
        with part(side+' door | woofer grille and map pocket'):
            door_details(s)

def column_mount():
    # The stalks and paddles remain fixed to the input shaft. Behind them
    # a two-piece column cowl telescopes into the dash through a rubber boot.
    with part('Column | telescopic shroud, tilt lever and gaiter'):
        with transform(local(PIVOTS[variant][:3],(-PIVOTS[variant][3],0,0))):
            lathe(0,0,0,[(.039,.091),(.049,.072),(.05,.069),(.05,.064),
                    (.049,.062),(.048,.061),(.047,.054),(.047,.05),(.046,.048)],
                  lambda j,i:(STEM,STEM,BLACK_ICE,TITANIUM,BLACK,STEM,BLACK,ALLOY)[j],18)
            rounds=[
                (.062,.046,.039,-.005,STEM),(.076,.056,.043,-.008,STEM),
                (.094,.061,.047,-.012,GRAIN),(.118,.063,.049,-.016,GRAIN),
                (.138,.067,.05,-.021,GRAIN),(.15,.066,.049,-.024,WELT),
                (.154,.066,.049,-.025,BLACK),(.156,.068,.05,-.025,HIDE),
                (.169,.072,.054,-.032,HIDE),(.184,.076,.056,-.037,WELT),
                (.187,.076,.055,-.038,BLACK),(.19,.084,.059,-.042,GRAIN),
                (.202,.093,.07,-.052,GRAIN),(.22,.103,.08,-.064,GRAIN),
                (.263,.118,.089,-.081,GRAIN),(.306,.118,.093,-.092,BLACK)]
            rows=[[(w*sp(cos(t),.714),d,z+h*sp(sin(t),.697))
                    for t in arc(18)[:-1]] for d,w,h,z,k in rounds]
            grid(rows,lambda j,i:rounds[j][4],True)
            for s in (-1,1):
                tube([(s*(w+.00058),d,z) for d,w,h,z,k in rounds[1:10]],.00134,BLACK,5,axis=(1,0,0))
                # Boot pleats fall away under the lower face of the gauges.
                for i in (0,1):
                    tube([(s*(w-.0041),d,z+.011+i*.007) for d,w,h,z,k in rounds[11:]],
                         .0016,BROGUE,5,axis=(1,0,0))
            lever=[(-.034,.137,-.047),(-.046,.134,-.058),(-.051,.116,-.068),(-.054,.103,-.074)]
            tube(cat(lever,2),.0062,TITANIUM,7,axis=(1,0,0))
            with transform(local((-.054,.097,-.077),(.57,0,-.24))):
                plate(0,0,0,.031,.029,.012,.007,.0022,BLACK_ICE,3)
                for z in (-.006,.0,.006):
                    tube([(-.011,-.006,z),(.011,-.006,z)],.001,STEM,5)

def lower_fascia():
    """Rolled knee pad, inset passenger lid and driver switch panel."""
    tone=TANNED if vintage else SUEDE if track else GRAIN
    lid=HIDE if vintage else SUEDE if track else SADDLE
    with part('Fascia | knee shield and ignition'):
        section=[(.106,.574,.546,HIDE),(.09,.56,.517,HIDE),(.079,.539,.478,WELT),
                 (.072,.536,.464,BLACK),(.058,.54,.457,BLACK_ICE),
                 (.038,.544,.451,tone),(.013,.543,.448,tone)]
        grid([ring(-.364,y,z,.551+.4*r,.136+r,.025+.31*r,4) for r,z,y,_ in section],
             lambda j,i:section[j][3],True)
        plate(-.364,.468,.542,.558,.154,.043,.027,.009,tone,4)
        # Recessed drive-light selector left of the column and the
        # key or start switch on the inner end. Garud has a single starter
        # at the tunnel, so its knee shield gets a louvred duct here.
        for s in (-1,1):
            x=-.367+s*.202
            if track and s>0:
                with transform(local((x,.447,.551),(-.08,0,-.038))):
                    plate(.0,.002,0,.106,.049,.016,.009,.0023,STEM,2)
                    plate(.0,-.0048,.0,.091,.039,.005,.006,.0017,DUCT,2)
                    for z in (-.011,.0,.011):
                        tube([(-.043,-.008,z),(.043,-.008,z)],.00161,TITANIUM,5,factor=1.97)
                    continue
            with transform(local((x,.441,.555),(-.135,0,s*-.131))):
                turned(0,.0,0,[(.038,.021,GRAIN),(.037,-.004,WELT),
                    (.034,-.006,BLACK_ICE),(.03,-.007,GLINT),(.027,-.007,BLACK),
                    (.0253,-.004,STEM)],22,cap=True)
                if s<0:
                    turned(0,0,0,[(.021,-.006,KNURL),(.022,-.019,ALLOY),
                        (.02,-.021,TITANIUM),(.0188,-.021,BLACK_ICE)],18,cap=True)
                    tube([(-.006,-.0218,.009),(-.01,-.0218,.015)],.00136,PORCELAIN,5)
                    for a in arc(4,.59,2.52):
                        tube([(.027*cos(a),-.0073,.027*sin(a)),(.03*cos(a),-.0073,.03*sin(a))],.00095,GLINT,4)
                elif vintage:
                    button(0,-.012,0,.017,.0078,BRASS,16,.00085)
                    plate(.0,-.0128,.0,.0036,.019,.0016,.001,.00052,BLACK,1)
                else:
                    button(0,-.009,0,.023,.005,PIANO,18,.0012)
                    stamp(0,-.00932,0,.019,.019,47)
        # The shaded footwell has a continuous, recessed lower return and
        # a short light source, set behind the forward edge of the knee pad.
        for side in (-1,1):
            x=.413*side
            plate(x,.543,.412,.402,.021,.036,.007,.0024,BLACK,2)
            tube([(x-.102,.53,.406),(x+.102,.53,.406)],.00234,LIGHT_GUIDE,6)
    with part('Fascia | passenger glovebox, release and trim inlay'):
        # The passenger side is angled in plan toward the console. The panel
        # returns behind the glovebox seal on all four sides.
        x=.485 if not track else .519
        w=.367 if not track else .312
        with transform(local((x,.428,.534),(-.163,0,-.095))):
            bands=[(.012,.049,.072,STEM),(.014,.021,.036,tone),
                   (.01,.011,.018,tone),(.0,.0,.006,WELT),(-.006,-.002,.004,BLACK),
                   (-.011,-.012,.006,BLACK),(-.016,-.016,.005,ALLOY if vintage else BLACK_ICE),
                   (-.022,-.021,.0011,lid),(-.033,-.027,-.0028,lid)]
            grid([ring(0,y,0,w+dw,.15+dh,.017+max(dw,0),4) for dw,dh,y,_ in bands],
                 lambda j,i:bands[j][3],True)
            plate(0,.0055,0,w-.032,.124,.017,.012,.0026,lid,3)
            # The paddle-style glovebox release is tucked into the upper
            # half of a recessed finger cup; its underside is kept dark.
            turned(0,.0,.011,[(.065,.016,STEM),(.064,-.0034,BLACK_ICE),
                   (.061,-.0056,BLACK),(.058,-.0059,TITANIUM),(.055,-.0054,BLACK),
                   (.053,-.00394,DUCT)],24,.284,.483,True)
            cap=BRASS if vintage else TITANIUM if track else ALLOY
            turned(0,-.004,.016,[(.049,.002,STEM),(.048,-.003,cap),(.046,-.0058,cap),
                   (.043,-.0067,BRUSHED),(.039,-.00694,STEM)],20,.121,.46,True)
            button(.072,-.0065,.012,.0071,.006,STEM,12)
            tube([(.071,-.0067,.008),(.073,-.0067,.016)],.00076,BLACK,4)
            # Integrate the upper door trim into the fascia without a
            # stand-alone logo carrier or abruptly terminated plate.
            panel=VENEER if vintage else CARBON if track else BURL
            course=[(.067,.141,STEM),(.018,.142,HIDE),(.004,.139,BLACK),
                    (-.002,.137,TITANIUM),(-.004,.135,panel),(-.006,.129,panel),
                    (-.006,.106,panel),(-.004,.098,panel),(.002,.094,BLACK),
                    (.013,.092,STEM),(.034,.091,STEM)]
            points=[(-1.07,.043),(-1.038,.017),(-1.016,.005),(-.982,.0005),
                    (-.86,.0),(-.22,.0),(.36,.0),(.806,.0),(.963,.001),(1.003,.009),
                    (1.041,.023),(1.064,.052)]
            grid([[(u*w*.5,y+d,z-.0028*u*u) for y,z,k in course] for u,d in points],
                 lambda j,i:course[i][2])

def pedal_box():
    """Pedal pivots share a transverse axis. Positive X rotation moves a
    pedal away from the driver. The kick panel clears the full clutch arc."""
    with part('Footwell | firewall, floor, sill and heel mats'):
        # The carpet runs continuously under both seats and the tunnel.
        section=[(-.869,.527),(-.635,.19),(-.605,.159),(-.561,.143),(-.501,.137),
                 (-.272,.136),(.078,.136),(.336,.137),(.478,.139),(.554,.146),
                 (.592,.158),(.636,.202),(.673,.259),(.703,.317),(.733,.399),(.74,.477)]
        grid([[(x,y,h+.011*(abs(x)/.723)**8) for x in (-.736,-.653,-.497,-.274,0,.274,.497,.653,.736)]
             for y,h in section],NUBUCK)
        for s in (-1,1):
            grid([[(s*x,y,h) for x,h in ((.725,.54),(.728,.329),(.706,.284),(.692,.202),(.659,.167),(.61,.144))]
                 for y in (-.741,-.483,-.194,.127,.493,.72)],STEM,rev=s>0)
            for x1 in (.263,.451):
                grid([[(s*(x1+u),y,h) for u,h in ((-.014,.141),(-.012,.161),(.012,.161),(.014,.141))]
                     for y in (-.536,.142)],TITANIUM)
            with transform(local((s*.378,.284,.149),(-pi/2,0,0))):
                # Sleeve finish 50 is skinned by the steering animation.
                # Static carpet must stay in the cabin's fixed coordinate frame.
                plate(0,.002,0,.423,.498,.009,.026,.0033,NUBUCK,3)
                rib(0,-.0034,0,.416,.489,.006,.026,.0044,BROGUE,3)
                for signum in (-1,1):
                    button(.174*signum,-.0049,-.185,.0092,.007,STEM,10)
                if s<0:
                    plate(.052,-.004,.148,.253,.123,.007,.012,.00172,BLACK_ICE,3)
                    for j in range(10):
                        x=-.052+.023*j
                        tube([(x-.012,-.008,.102),(x+.012,-.008,.193)],.00184,STEM,5)
        with transform(local((-.572,.553,.263),(-.744,0,.113))):
            plate(0,.018,.01,.095,.235,.047,.015,.006,BLACK,3)
            plate(0,-.005,0,.08,.2,.009,.009,.0018,BRUSHED if not vintage else TITANIUM,3)
            for x in (-.021,0,.021):
                plate(x,-.01,0,.011,.169,.004,.003,.00115,BLACK,1)
        tube([(-.53,.611,.475),(-.164,.611,.475)],.013,BLACK,10,axis=(0,0,1))
    with part('Footwell | sprung brake, accelerator and clutch'):
        for role in ([11,12,13] if vintage else [11,12]):
            accel=role==11
            x=(-.222,-.336,-.452)[role-11]
            y=.569 if accel else .548
            z=.267 if accel else .281
            width=.047 if accel else .068 if vintage else .106
            height=.143 if accel else .072
            with control(role):
                # Folded support and the pad are a single moving assembly.
                stem=cat([(x,.611,.476),(x,.615,.406),(x,y+.052,.352),(x,y+.034,z+.036),(x,y+.016,z)],2)
                tube(stem,.0095,TITANIUM,6,axis=(1,0,0),factor=.849)
                with transform(local((x,y,z),(-.418,0,0))):
                    plate(0,.006,0,width+.004,height+.003,.013,.009,.0023,BLACK,2)
                    plate(0,-.0017,0,width,height,.0056,.008,.00162,BRUSHED if not vintage else TITANIUM,3)
                    for j in range(6 if accel else 3):
                        h=(j-(2.5 if accel else 1.))*.019
                        if vintage:
                            tube([(-.39*width,-.005,h),(.39*width,-.005,h)],.00273,BLACK,6)
                        else:
                            for u in (-1,1):
                                tube([(u*width*.064,-.0052,h-.002),(u*width*.363,-.0052,h+.002)],
                                     .00365,BLACK,6)
                    for j in (-1,1):
                        button(j*width*.36,-.0057,j*(height*.5-.008),.0029,.0024,TITANIUM,6,.00039)

def tunnel_bridge():
    """A swept saddle carries the shifter rise into the dashboard.

    Cross sections progressively yaw toward the driving seat, terminating
    flush under each instrument stack. The outer rolls continue down to
    the carpet, so the passenger never sees through the centre stack.
    """
    cap=TANNED if vintage else SUEDE if track else GRAIN
    trim=VENEER if vintage else CARBON if track else BURL
    case=HIDE if vintage else BLACK_ICE
    line=BRASS if vintage else BRUSHED
    flank=TANNED if vintage else NUBUCK if track else SADDLE
    # station = X centre, Y centre, top, radius, yaw tangent
    path=[(.0,-.718,.413,.085,0.),(.0,-.617,.43,.089,0.),
          (.0,-.27,.438,.095,0.),(.0,-.003,.445,.096,0.),
          (.0,.128,.447,.096,0.),(.0,.164,.447,.096,0.),(.0,.195,.447,.096,0.),
          (.0,.236,.447,.096,0.),(.0,.288,.447,.096,0.),(.003,.319,.448,.097,.022)]
    if track:
        path.extend([(.012,.335,.455,.101,.063),(.033,.351,.472,.106,.114),
                     (.069,.367,.494,.115,.152),(.107,.388,.519,.124,.184),
                     (.146,.41,.543,.133,.20),(.172,.429,.564,.14,.204),
                     (.182,.449,.585,.145,.204),(.182,.456,.609,.142,.204),
                     (.182,.465,.642,.139,.204)])
    elif vintage:
        path.extend([(.011,.341,.455,.102,.056),(.024,.37,.467,.112,.105),
                     (.043,.394,.488,.123,.14),(.058,.414,.511,.13,.163),
                     (.066,.433,.533,.137,.182),(.069,.455,.556,.14,.186),
                     (.069,.474,.574,.142,.186),(.069,.497,.601,.142,.186)])
    else:
        path.extend([(.012,.344,.453,.103,.071),(.035,.369,.466,.111,.125),
                     (.064,.39,.489,.119,.172),(.096,.409,.517,.128,.213),
                     (.116,.426,.545,.134,.234),(.125,.441,.575,.138,.246),
                     (.126,.451,.599,.139,.246),(.126,.465,.626,.139,.246),
                     (.126,.48,.653,.139,.246)])
    # Centre insert, reveal, machined lip, warm edge light, padded grab roll.
    # Roll section turns toward the driver as it climbs the centre stack.
    half=[(.0,0.,trim),(.244,0.,trim),(.509,0.,trim),(.672,0.,trim),
          (.786,.0,trim),(.848,.0,BLACK),(.867,.0032,BLACK),
          (.89,.0032,line),(.898,-.00054,GLINT),(.915,-.00076,TITANIUM),
          (.927,.0003,case),(.952,.002,BLACK_ICE if track else LIGHT_GUIDE),(.956,-.0003,BLACK),
          (.973,-.0012,cap),(.997,-.0046,cap),(1.044,-.0079,cap),
          (1.092,-.0089,cap),(1.144,-.0067,cap),(1.18,-.002,cap),
          (1.198,.0044,WELT),(1.202,.0084,BLACK),(1.211,.0112,flank),
          (1.222,.018,flank),(1.217,.036,flank)]
    right=[]
    for j,(x,y,z,w,alpha) in enumerate(path):
        c=V(path[max(0,j-1)][1:3])
        d=V(path[min(len(path)-1,j+1)][1:3])
        vy,vz=(d-c).normalized()
        curve=[(x+u*w,y-u*w*alpha+v*vz,z-v*vy) for u,v,m in half]
        right.append(curve)
    length=along([p[:3] for p in path])
    for s in (-1,1):
        def reflect(index,p):
            x,y,z,w,alpha=path[index]
            delta=p[0]-x
            return V((x+delta*s,p[1]+(1-s)*delta*alpha,p[2]))
        rows=[]
        for j,points in enumerate(right):
            x,y,z,w,alpha=path[j]
            a=smooth((z-.447)/.167)
            # Relax back toward a narrower transmission tunnel below the
            # inclined ramp to preserve room for the driver's accelerator.
            bottom=V((x*.342+s*(.129+.002*a),y+.081*a-s*alpha*w*.43,.136))
            row=[reflect(j,p) for p in points]
            row.extend([row[-1].lerp(bottom,t)+V((s*q,0,0))
                        for t,q in ((.126,.001),(.171,-.002),(.184,-.003),
                                    (.211,-.00048),(.397,.001),(.712,.003),(.967,.004),(1.,.008))])
            rows.append(row)
        materials=[m for u,v,m in half]+[flank,BLACK,flank,flank,flank,STEM,NUBUCK]
        cross=[along(row) for row in rows]
        grid(rows,lambda j,i:materials[i],rev=s<0,
             chart=lambda i,j:(s*cross[j][i],length[j]))
    # The forward face is buried behind the dash and folds back around the
    # heater unit. Bridge the space at ankle height as well.
    grid([[(x,y,h) for x,y in ((-.137,.448),(-.143,.555),(-.137,.714),
          (.173,.714),(.183,.539),(.145,.461))]
          for h in (.137,.291,.415,.491)],NUBUCK)
    # Padded armrest, folded around both shoulders.
    profile=[(.0,.495,cap),(.061,.495,cap),(.077,.493,cap),(.089,.49,cap),
             (.099,.482,cap),(.103,.469,cap),(.103,.46,WELT),(.101,.455,BLACK),
             (.098,.452,line),(.098,.45,BLACK),(.097,.444,case),(.093,.413,case)]
    for s in (-1,1):
        rows=[]
        for y in (-.569,-.526,-.486,-.347,-.203,-.093,-.035,.004,.02,.031,.038,.045,.049):
            front=smooth((y-.008)/.043)
            tail=smooth((-.471-y)/.098)
            roll=(max(0.,(y-.004)/.045)**3+.42*tail)
            rows.append([V((s*x*(1.-.065*front-.17*tail),y,z+(.012-.059*roll)*smooth((z-.427)/.04)))
                         for x,z,m in profile])
        grid(rows,lambda j,i:profile[i][2],rev=s>0)
    with transform(local((0,.047,.459),(-.278,0,pi))):
        plate(0,.001,0,.069,.021,.023,.006,.0033,BLACK_ICE,2)
        plate(0,-.011,.002,.055,.008,.007,.003,.00172,line,2)

def ramp_insert():
    # The source surface is a fan of yawed cross-sections. Align the bezel
    # with a tangent plane through the centre of its travel and use a soft
    # skirt to close the taper between the bezel and the surrounding deck.
    if track:
        # Recessed power toggles with nickel shoulders and insulated tips.
        with transform(local((.111,.388,.523),(-.855,0,-.183))):
            turned(0,.0,0,[(.068,.022,CARBON),(.068,.0003,BLACK),
                   (.067,-.0041,TITANIUM),(.066,-.006,BRUSHED),
                   (.0646,-.0068,TITANIUM),(.0633,-.0069,BLACK_ICE),
                   (.062,-.0069,STEM)],28,.533,.317,True)
            for x in (-.0555,-.0185,.0185,.0555):
                route=[(x,-.007,-.021),(x,-.023,-.017),
                       (x,-.027,-.011),(x,-.027,.011),
                       (x,-.023,.017),(x,-.007,.021)]
                tube(cat(route,2),.00211,TITANIUM,7,axis=(1,0,0))
            for i in (-1,0,1):
                x=.037*i
                turned(x,-.007,-.002,[(.012,.003,STEM),(.011,-.0017,BRUSHED),
                       (.009,-.0028,TITANIUM),(.007,-.0029,BLACK)],12,cap=True)
                with transform(local((x,-.009,-.002),(.415 if i!=0 else -.42,0,0))):
                    tip=OXBLOOD if i==0 else BRUSHED
                    turned(0,0,0,[(.004,.003,TITANIUM),(.0032,-.01,ALLOY),
                           (.0036,-.012,GLINT),(.0048,-.014,tip),(.0048,-.019,tip),
                           (.0038,-.021,tip)],12,cap=True)
                stamp(x,-.00732,.0199,.0197,.0088,(9,10,6)[i+1])
        return
    if vintage:
        # Period cassette fascia, spring-loaded flap and five piano key
        # presets. A separate pair of radio knobs sits below the trip deck.
        with transform(local((.044,.393,.491),(-.901,0,-.143))):
            plate(0,.007,0,.179,.077,.027,.006,.003,HIDE,2)
            rib(0,-.0067,0,.175,.073,.005,.006,.0023,BRASS,2)
            plate(0,-.006,0,.167,.064,.006,.003,.00114,BLACK_ICE,2)
            plate(0,-.0086,.012,.102,.018,.004,.002,.001,STEM,1)
            plate(0,-.0113,.012,.097,.012,.003,.0015,.00081,BLACK,1)
            tube([(-.046,-.0133,.017),(.046,-.0133,.017)],.00094,BRUSHED,5)
            for j in range(-2,3):
                x=j*.018
                plate(x,-.0121,-.013,.0165,.014,.011,.002,.0012,STEM,1)
                selector_glyph(str(j+3),x,-.0181,-.013,.0077,.00054)
            for signum in (-1,1):
                x=.065*signum
                turned(x,-.009,0,[(.015,.002,BRASS),(.014,-.002,BLACK),
                       (.012,-.003,KNURL),(.012,-.014,TITANIUM),
                       (.011,-.015,BRUSHED),(.009,-.015,STEM)],16,cap=True)
                tube([(x+.002*signum,-.0245,.005),(x+.004*signum,-.0245,.009)],
                     .00077,PORCELAIN,4)
                for a in arc(6,.27,2.88):
                    tube([(x+.016*cos(a),-.0095,.016*sin(a)),
                          (x+.019*cos(a),-.0095,.019*sin(a))],.00052,BRASS,4)
        return
    # A roll-top piano-black compartment with its own machined finger catch
    # and contrasting edge guides. Two compact sockets sit in the lower lip.
    with transform(local((.093,.407,.519),(-.726,0,-.208))):
        plate(0,.005,.0,.162,.102,.024,.012,.0033,BLACK_ICE,3)
        rib(0,-.0074,.0,.157,.098,.007,.01,.0026,ALLOY,3)
        plate(0,-.007,.011,.14,.065,.006,.006,.00155,STEM,2)
        for i in range(-4,5):
            z=.011+i*.0066
            section=[(-.0088,-.0033),(-.0107,-.0021),(-.0109,.0019),(-.0096,.0032)]
            grid([[(x,y,z+v) for y,v in section] for x in (-.066,.066)],
                 lambda j,i:(BLACK,PIANO,TITANIUM)[i])
        plate(0,-.013,-.009,.053,.008,.009,.003,.00174,BRUSHED,2)
        for x in (-.068,.068):
            tube([(x,-.0103,-.018),(x,-.0103,.04)],.00102,TITANIUM,5)
        for x in (-.018,.018):
            plate(x,-.008,-.032,.023,.011,.006,.004,.00167,TITANIUM,2)
            plate(x,-.0112,-.032,.018,.007,.002,.003,.00054,BLACK,2)
            tube([(x-.0056,-.0125,-.032),(x+.0056,-.0125,-.032)],.00072,BRUSHED,4)
        tube([(-.022,-.0075,-.043),(.022,-.0075,-.043)],.00094,LIGHT_GUIDE,4)

def selector_glyph(char,x,y,z,height=.009,r=.00054,m=PORCELAIN):
    """Small inlaid strokes in deck coordinates. XZ outlines, Y depth."""
    glyph={
       '1':(((-.264,.271),(.063,.474),(.063,-.5)),),
       '2':(((-.32,.292),(-.169,.475),(.178,.475),(.309,.312),
             (.291,.129),(-.298,-.435),(.323,-.435)),),
       '3':(((-.332,.461),(.308,.461),(-.045,.078),(.189,.078),
             (.327,-.068),(.327,-.325),(.142,-.466),(-.231,-.466),(-.331,-.342)),),
       '4':(((.174,-.471),(.174,.463),(-.371,-.181),(.36,-.181)),),
       '5':(((.29,.463),(-.304,.463),(-.304,.071),(.163,.071),(.313,-.068),
             (.313,-.311),(.139,-.461),(-.211,-.461),(-.333,-.338)),),
       'R':(((-.307,-.457),(-.307,.46),(.153,.46),(.307,.343),
             (.307,.134),(.147,.017),(-.307,.017)),((.05,.017),(.315,-.46))),
       'N':(((-.318,-.465),(-.318,.463),(.318,-.459),(.318,.463)),),
       'D':(((-.307,-.466),(-.307,.463),(.091,.463),(.325,.246),
             (.325,-.246),(.109,-.466),(-.307,-.466)),),
       'P':(((-.307,-.459),(-.307,.46),(.153,.46),(.309,.343),
             (.309,.076),(.175,-.051),(-.307,-.051)),)}
    for poly in glyph[char]:
        tube([(x+u*height,y,z+v*height) for u,v in poly],r,m,4)

def strale_selector():
    # Open metal gate. The straight shaft clears the teeth at all six
    # detents and passes through the transverse neutral corridor.
    plate(0,-.001,0,.155,.145,.009,.012,.0026,BLACK_ICE,3)
    rib(0,-.0079,0,.151,.14,.008,.01,.004,BRASS,3)
    plate(0,-.0056,0,.139,.129,.006,.008,.0022,BRUSHED,2)
    plate(.0,-.0084,0,.082,.08,.0009,.006,.00032,BLACK,2)
    for s in (-1,1):
        plate(.0479*s,-.0109,0,.0288,.096,.006,.0033,.0012,ALLOY,2)
        plate(0,-.0109,.0434*s,.071,.011,.006,.0012,.00093,ALLOY,1)
        for signum in (-1,1):
            plate(.01255*signum,-.0109,.024*s,.0098,.032,.006,.0028,.001,ALLOY,2)
            screw(.054*signum,-.0141,.038*s,.0033)
        for j,ch in enumerate('135' if s>0 else '24R'):
            selector_glyph(ch,(j-1)*.0251,-.00893,.0562*s,.0104,.00068,
                           OXBLOOD if ch=='R' else BLACK_ICE)
    with control(14):
        # The polished pushrod continues through the gate into a leather
        # gland below the deck, then up into the lock collar and knob.
        turned(0,0,0,[(.0056,.074,BRUSHED),(.0056,-.108,ALLOY),
                      (.0076,-.111,TITANIUM),(.009,-.112,GLINT),(.009,-.115,ALLOY),
                      (.0086,-.117,BRASS),(.008,-.119,TITANIUM),(.008,-.133,BLACK)],
               16)
        turned(0,0,0,[(.01,-.124,BLACK),(.014,-.127,ALLOY),(.0164,-.131,BURL),
               (.022,-.137,VENEER),(.0254,-.143,VENEER),(.0274,-.15,VENEER),
               (.0279,-.156,BRASS),(.0278,-.1578,VENEER),(.0273,-.163,VENEER),
               (.0248,-.169,VENEER),(.0206,-.174,VENEER),(.017,-.1763,ALLOY),
               (.014,-.1779,BRASS),(.013,-.1786,BLACK_ICE)],48,cap=True)
        crest(0,-.17881,0,.0092)

def auto_selector():
    # Isolated moving assemblies let the shifter rock in its boot without
    # shearing the stationary letters or the surrounding carbon fibre.
    power=.45 if track else .58
    w=.069 if track else .067
    turned(0,0,0,[(w+.005,.008,GRAIN),(w+.005,-.001,BLACK_ICE),
            (w+.003,-.0037,BRUSHED),(w,-.004,GLINT),(w-.0016,-.0039,TITANIUM),
            (w-.005,-.0031,BLACK),(w-.008,-.0037,CARBON if track else BLACK_ICE)],
           32,.935,power,True)
    plate(0,-.004,0,.049,.091,.005,.021,.0014,BLACK,3)
    rib(0,-.0068,0,.046,.088,.004,.02,.002,TITANIUM,3)
    # The driver's eye looks across the left impact guard on the racer.
    # Move its legends inside that sight line and closer to the detents.
    legend=-.033 if track else -.043
    for i,letter in enumerate('RND'):
        z=(1-i)*.024
        selector_glyph(letter,legend,-.00423,z,.0096,.00071)
        tick=legend+(.006 if track else .009)
        tube([(tick,-.00445,z),(tick+(.0027 if track else .005),-.00445,z)],.00092,GLINT,4)
    if track:
        # A twin-prong trigger carries the carbon and suede selector.
        for s in (-1,1):
            # Two titanium anti-knock webbing loops guard the lever.
            path=[(.052*s,-.002,-.038),(.054*s,-.018,-.033),(.056*s,-.034,-.015),
                  (.056*s,-.037,.0),(.056*s,-.034,.018),(.054*s,-.021,.034),
                  (.052*s,-.003,.038)]
            tube(cat(path,2),.00261,TITANIUM,7,axis=(1,0,0),factor=.719)
            for z in (-.039,.039):
                screw(.05*s,-.00446,z,.00332)
        with control(14):
            for s in (-1,1):
                shape=[(.0073,.0,.029),(.009,-.042,.016),(.013,-.063,.014),
                       (.018,-.081,.013),(.023,-.091,.011),(.026,-.099,.01)]
                rows=[]
                for x,y,w in shape:
                    rows.append([(x*s+.0049*sp(cos(a),.562),y,
                             w*sp(sin(a),.57)+.162*y) for a in arc(10)[:-1]])
                grid(rows,lambda j,i:ALLOY if i in (0,4,5,9) else TITANIUM,True)
            turned(0,-.117,-.016,[(.024,.031,BLACK_ICE),(.032,.024,STEM),
                  (.034,.017,CARBON),(.035,.011,CARBON),(.036,.004,CARBON),
                  (.0356,.001,TITANIUM),(.0347,-.0017,BRUSHED),(.034,-.0026,STEM),
                  (.033,-.0038,SUEDE),(.0316,-.0068,SUEDE),(.029,-.0093,SUEDE),
                  (.024,-.0103,SUEDE),(.017,-.01081,SUEDE)],36,.577,.53,True)
            tube([(-.012,-.12812,-.016),(.012,-.12812,-.016)],.00093,OXBLOOD,6)
    else:
        # The selector has a cast satin surround, rolled grip and glazed
        # top. The forward face is narrower below the release.
        with control(14):
            turned(0,0,0,[(.013,.018,BLACK),(.014,-.034,TITANIUM),
                   (.016,-.048,GLINT),(.018,-.051,BRUSHED)],16,1.56,.634)
            specs=[(.015,-.046,.003,.026,BRUSHED),(.018,-.051,.003,.029,ALLOY),
                   (.021,-.074,.001,.031,GRAIN),(.028,-.103,-.002,.035,GRAIN),
                   (.0289,-.114,-.003,.0356,GRAIN),(.029,-.119,-.003,.035,ALLOY),
                   (.0278,-.122,-.003,.0337,GLINT),(.0259,-.123,-.003,.0322,BLACK_ICE),
                   (.024,-.1229,-.003,.0306,PIANO)]
            # Front slope raises the far edge of the handle.
            rows=[[(w*sp(cos(a),.741),y-.305*h*sp(sin(a),.746),z+h*sp(sin(a),.746))
                   for a in arc(36)[:-1]] for w,y,z,h,k in specs]
            grid(rows,lambda j,i:specs[j][4] if j!=2 or i not in (0,17,18,35)
                 else BRUSHED,True,caps=True)
            with transform(local((0,-.1234,-.003),(.296,0,0))):
                crest(0,-.0003,0,.0098)
            plate(-.028,-.103,-.004,.008,.033,.019,.004,.0015,TITANIUM,2)
        # Manual override keys sit flush within three separate dark wells.
        for z,tile in ((-.031,14),(0,11),(.031,13)):
            plate(.041,-.0042,z,.0178,.0234,.0032,.004,.00105,BLACK,2)
            plate(.041,-.0056,z,.014,.0189,.004,.003,.001,TITANIUM,2)
            plate(.041,-.0072,z,.0133,.0176,.0023,.003,.00074,STEM,2)
            stamp(.041,-.00864,z,.0104,.0106,tile)

def centre_controls():
    # A hand falls naturally onto this bank just ahead of the arm pad.
    # Flat switches flank a rotary control on the GT. The racer uses a
    # guarded starter. The coupe has a mechanical park lever and window key.
    metal=BRASS if vintage else ALLOY
    plate(0,-.001,-.127,.151,.084,.013,.012,.0026,BLACK_ICE,3)
    rib(0,-.0076,-.127,.148,.081,.006,.011,.00264,metal,3)
    if vintage:
        for i in (-1,1):
            x=i*.025
            plate(x,-.009,-.127,.041,.046,.009,.005,.0027,BLACK,2)
            with transform(local((x,-.011,-.127),(-i*.209,0,0))):
                plate(.0,.0,.0,.035,.041,.015,.004,.0024,STEM,2)
                for z in (-.013,-.01,-.007,.007,.01,.013):
                    tube([(-.011,-.0077,z),(.011,-.0077,z)],.00082,TITANIUM,4)
        for s in (-1,1):
            screw(.059*s,-.0079,-.127,.0031)
        # Leather-wrapped fly-off parking brake, with a bright release cap.
        with transform(local((-.098,-.018,-.21),(.215,0,-.066))):
            tube([(0,.005,-.052),(0,0,-.024),(0,0,.175)],.00834,TITANIUM,12,axis=(1,0,0))
            profile=[(.009,.051,BLACK),(.014,.064,HIDE),(.016,.076,HIDE),
                     (.015,.144,HIDE),(.0154,.163,BRASS),(.014,.166,TITANIUM),
                     (.014,.168,BLACK),(.011,.17,ALLOY),(.008,.181,GLINT)]
            grid([[(r*cos(a),r*sin(a),d) for a in arc(14)[:-1]] for r,d,k in profile],
                 lambda j,i:profile[j][2],True,caps=True)
            plate(0,.008,-.03,.033,.084,.038,.012,.0042,BLACK,2)
        return
    if track:
        turned(0,0,-.127,[(.028,-.006,TITANIUM),(.0274,-.01,BRUSHED),
                (.026,-.0117,BLACK),(.023,-.0121,OXBLOOD),(.0219,-.0129,BLACK_ICE),
                (.0203,-.0154,STEM),(.0187,-.01695,STEM),(.0147,-.0174,BLACK_ICE)],28,cap=True)
        stamp(0,-.01771,-.127,.0158,.0158,47)
        # Molded lid with a thin locator edge above the starter.
        tube([(-.026,-.018,-.094),(.026,-.018,-.094)],.0037,TITANIUM,8)
        with transform(local((0,-.018,-.094),(2.003,0,0))):
            mould(radiused([(-.024,.0),(.024,.0),(.026,.043),(.022,.056),
                  (.014,.059),(-.014,.059),(-.022,.056),(-.026,.043)],.0078,3),
                  [(.965,.0035,STEM),(1.,.0016,CARBON),(1.,-.0017,CARBON),
                   (.953,-.00332,TITANIUM),(.899,-.00387,CARBON),(.763,-.0048,CARBON)])
            tube([(-.012,-.0051,.046),(.012,-.0051,.046)],.00095,OXBLOOD,5)
    else:
        turned(0,0,-.127,[(.031,-.006,TITANIUM),(.031,-.012,BRUSHED),
               (.029,-.013,BLACK),(.0274,-.013,KNURL),(.0274,-.03,BRUSHED),
               (.0268,-.0316,GLINT),(.0253,-.0328,TITANIUM),(.024,-.033,PIANO),
               (.0211,-.0334,PIANO)],32,cap=True)
        tube([(.0,-.03381,-.110),(.0,-.03381,-.103)],.00097,LIGHT_GUIDE,5)
    for s in (-1,1):
        x=s*.05
        plate(x,-.0087,-.127,.027,.049,.012,.005,.0024,STEM,2)
        plate(x,-.0151,-.145,.026,.004,.005,.002,.00087,BRUSHED,1)
        if s<0:
            selector_glyph('P',x,-.01505,-.119,.011,.00074)
        else:
            tube([(x+.008,-.0152,-.125),(x,-.0152,-.12),
                  (x-.008,-.0152,-.125)],.00081,PORCELAIN,4)

def transmission_tunnel():
    with part('Tunnel | centre bridge, twin knee rolls and armrest'):
        tunnel_bridge()
    with part('Tunnel | cassette radio' if vintage else
              'Tunnel | guarded auxiliary switches' if track else 'Tunnel | roll-top tray and sockets'):
        ramp_insert()
    with part('Tunnel | gated five-speed' if vintage else
              'Tunnel | twin-fork speed selector' if track else 'Tunnel | short-travel selector'):
        with transform(local((0,.236,.447),(-pi/2,0,0))):
            if vintage:strale_selector()
            else:auto_selector()
    with part('Tunnel | brake, auxiliary and drive controls'):
        with transform(local((0,.236,.447),(-pi/2,0,0))):
            centre_controls()

def seat_front(s):
    """Continuous cushion, outboard thigh supports, lumbar and shoulder
    bolsters. The exposed front edge is rolled back under the thigh pad.
    """
    cap=TANNED if vintage else SUEDE if track else GRAIN
    pad=HIDE if vintage else NUBUCK if track else SADDLE
    shell=BLACK if vintage else CARBON if track else HIDE
    panel=GRAIN if vintage else SUEDE if track else SADDLE
    # (Y, Z, width, side pad extension, normal Y, normal Z, tucked seam)
    path=[(.169,.171,.189,.003,.48,-.88,0.),(.203,.19,.201,.01,.825,-.56,.0),
          (.224,.236,.209,.017,.992,-.126,.0),(.226,.269,.213,.019,1.,.049,.0),
          (.217,.294,.215,.024,.794,.601,.0),(.201,.311,.216,.026,.495,.869,.0),
          (.175,.322,.216,.037,.198,.979,.0),
          (.139,.324,.216,.052,-.014,1.,.0),(.13,.323,.216,.056,-.056,1.,.002),
          (.125,.323,.216,.059,-.079,1.,.007),(.119,.324,.217,.062,-.074,1.,.002),
          (.074,.322,.218,.077,-.093,.995,.0),
          (.021,.315,.218,.089,-.121,.993,.0),(.009,.313,.218,.091,-.127,.992,.005),
          (.002,.313,.218,.092,-.132,.991,.0),
          (-.126,.299,.218,.092,-.029,1.,.006),(-.174,.3,.217,.086,.04,1.,.0),
          (-.235,.314,.215,.085,.276,.961,.0),(-.274,.339,.206,.083,.619,.786,.0),
          (-.309,.381,.21,.091,.87,.49,.004),
          (-.344,.559,.221,.103,.974,.228,.0),(-.383,.658,.218,.108,.976,.218,.005),
          (-.407,.778,.218,.101,.979,.204,.0),(-.434,.868,.216,.089,.982,.189,.005),
          (-.455,.925,.203,.056,.989,.15,.0),(-.464,.967,.161,.032,.987,.16,.0),
          (-.489,1.037,.122,.021,.989,.15,.0),
          (-.514,1.124,.113,.015,.962,.274,.0),(-.544,1.161,.099,.009,.52,.85,.0),
          (-.581,1.163,.086,.0,.117,.993,.0),(-.618,1.135,.083,.0,-.714,.693,.0)]
    # Build the side bolster into the cushion as a continuous, rolled
    # shell. Tuck both surfaces into their real shadow groove above the
    # welt instead of covering the transition with decorative piping.
    section=[(0.,.0,panel),(.239,.026,panel),(.391,.004,panel),(.471,-.021,panel),
             (.519,-.067,panel),(.535,-.119,WELT),(.548,-.161,pad),(.562,-.122,pad),
             (.589,-.019,cap),(.632,.191,cap),(.711,.595,cap),(.811,.921,cap),
             (.874,1.,cap),(.937,.907,cap),(.974,.61,cap),(.994,.296,shell),
             (1.,.12,shell),(1.,-.246,shell),(.95,-.624,shell)]
    for signum in (-1,1):
        rows=[]
        for j,(y,z,w,h,ny,nz,tuck) in enumerate(path):
            row=[]
            for u,level,m in section:
                cut=1.-smooth((u-.425)/.195)
                # Upholstery compression is strongest at the hips and tails
                # off as the foam rises to the shoulder supports.
                hip=exp(-((y+.146)/.147)**2)*smooth((.479-z)/.138)
                pleat=0.
                if vintage:
                    pleat=.0016*sin(37*y+.37)*smooth((.514-z)/.138)*cut
                ramp=level*h-(tuck+.0093*hip)*cut+pleat
                ramp-=.0038*smooth((u-.857)/.1)+.042*smooth((u-.973)/.027)*(1.-smooth((level+.12)/.5))
                roll=.0037*math.sin(1.73*u)*math.sin(j*.39)*cut
                row.append(V((.355*s+signum*u*w,y+ny*ramp+nz*roll,z+nz*ramp-ny*roll)))
            rows.append(row)
        # Both halves meet at the cushion centre. Follow the actual arc
        # over the thigh bolster, including the deep groove at its foot.
        height=along([row[0] for row in rows])
        cross=[along(row) for row in rows]
        grid(rows,lambda j,i:section[i][2],rev=signum>0,
             chart=lambda i,j:(signum*cross[j][i],height[j]))
    # Seat pan sweeps upward around the outer corners.
    plate(.355*s,-.109,.194,.392,.074,.609,.026,.011,STEM,2)
    # Recessed red release key in the inboard belt receiver.
    with transform(local((s*.139,-.161,.41),(-1.39,.17*s,-.087*s))):
        plate(.0,.052,.0,.036,.062,.141,.007,.0031,BLACK,2)
        plate(.0,-.017,.0,.034,.058,.013,.007,.0033,STEM,2)
        plate(.0,-.024,-.009,.029,.03,.007,.004,.0015,OXBLOOD,2)
        plate(.0,-.024,.012,.024,.007,.004,.002,.0012,BLACK,1)

def seats():
    for s,side in ((-1,'Left'),(1,'Right')):
        with part(side+' seat | cushion, bolsters and belt buckle'):
            seat_front(s)

def lower_cabin():
    column_mount()
    lower_fascia()
    pedal_box()
    transmission_tunnel()
    seats()
    door_cards()
