"""Model-specific dash furniture. Uses the shared cockpit.py builder."""

def screw(x,y,z,r=.00276):
    # Flush captive fastener with a machined slot.
    button(x,y,z,r,.0021,BRUSHED,10,.00049)
    tube([(x+d,y-.00014,z-.38*d) for d in (-r*.64,r*.64)],.00052,BLACK,4)

def turbine(x,y,z,azimuth,decks=True):
    """Adjustable centre cone and curved vanes, set deep in a suede pod."""
    with transform(local((x,y,z),(-.272,0,azimuth))):
        # The trailing part of the cover blends the circular opening into
        # two folded planes. No tall exposed wall behind the crown.
        n=48
        if decks:
            rows=[]
            for depth,width,rise,back in [
                (.246,.109,.081,-.047),(.195,.109,.068,-.034),(.143,.098,.061,-.012),
                (.086,.088,.062,-.002),(.044,.075,.061,.001),(.016,.064,.06,.0006),
                (.003,.058,.058,0.),(-.002,.056,.055,0.),(-.002,.054,.053,0.),
                (.004,.051,.05,0.)]:
                row=[]
                for a in arc(n)[:-1]:
                    ax,up=cos(a),sin(a)
                    folded=smooth((depth-.003)/.065)
                    crease=max(0.,1.-abs(ax)*1.77)**3
                    height=up*rise+back+(.0047*crease-.0059*abs(ax))*folded*max(0.,up)
                    row.append((width*sp(ax,1.-.19*folded),depth,height))
                rows.append(row)
            grid(rows,lambda j,i:SUEDE if j<7 else BLACK_ICE if j==7 else CARBON,True)
        else:
            # Taper the outer wing into the door shoulder while the mouth
            # stays proud of the side rail at the edge of the driver's eye.
            rows=[]
            for depth,w,h,rise in ((.203,.082,.061,-.075),(.161,.078,.062,-.046),
                                   (.119,.073,.064,-.021),(.086,.069,.065,-.009),
                                   (.053,.066,.065,-.004),(.025,.062,.062,0.),
                                   (.009,.059,.059,0.),(.003,.056,.056,0.),
                                   (.001,.053,.053,0.)):
                rows.append([(w*sp(cos(t),.859+.14*smooth(1-depth/.058)),depth,
                              rise+h*sp(sin(t),.921)) for t in arc(n)[:-1]])
            grid(rows,lambda j,i:SUEDE if j<7 else BLACK,True)
        # Recessed anodised throat with a turned, satin-metal outer lip.
        turned(0,0,0,[(.0548,.062,CARBON),(.0548,.004,CARBON),
            (.0543,-.0017,BLACK_ICE),(.0531,-.0026,TITANIUM),
            (.0514,-.0039,BRUSHED),(.0504,-.0041,ALLOY),(.0494,-.00382,TITANIUM),
            (.0486,-.00324,BLACK_ICE),(.048,-.0015,BLACK),(.048,.004,DUCT),
            (.0466,.008,STEM),(.0462,.011,DUCT),(.042,.026,DUCT),
            (.036,.037,DUCT),(.026,.039,DUCT)],n,cap=True)
        # Each curved vane has an actual airfoil section. Chord and angle
        # vary from spindle to outer throat, rather than a radial wire grille.
        for t in arc(7)[:-1]:
            rows=[]
            profile=[(.0,.00191,STEM),(.0,.00081,TITANIUM),(.033,-.00039,GLINT),
                     (.092,-.00096,BRUSHED),(.201,-.00131,TITANIUM),(.408,-.00156,STEM),
                     (.772,-.00074,BLACK),(.991,.00018,BLACK),(1.,.00144,DUCT),
                     (.621,.00237,DUCT),(.234,.00283,BLACK)]
            for r in (.009,.015,.022,.031,.039,.045,.049):
                row=[]
                ratio=(r-.009)/.04
                for d,pad,k in profile:
                    swing=t+.234*ratio+.053*sin(pi*ratio)-d*(.396-.096*ratio)
                    depth=-.00123+.0026*(2.*ratio-1)**2+.020*d+.0019*sin(d*pi)
                    row.append((r*cos(swing)-pad*sin(swing),depth,r*sin(swing)+pad*cos(swing)))
                rows.append(row)
            grid(rows,lambda j,i:profile[i][2],True)
        turned(0,0,0,[(.0122,.029,BLACK),(.0122,.004,KNURL),(.012,.0006,STEM),
                (.0116,-.0024,BRUSHED),(.0107,-.00346,TITANIUM),(.01,-.0038,BLACK_ICE),
                (.0089,-.0041,STEM),(.0058,-.00467,STEM)],28,cap=True)
        # One intuitive, tiltable satin cross-key.
        turned(0,-.0044,0,[(.0071,.002,STEM),(.0071,-.001,BRUSHED),
               (.0066,-.0017,TITANIUM),(.0058,-.0019,TITANIUM)],12,.254,.49,True)

def driver_duct():
    # The outer corner is tucked into the door shoulder. A narrow bright
    # edge catches the light between two deep matte-black returns.
    if track:
        turbine(-.633,.462,.777,.345,False)
        return
    with transform(local((-.625,.467,.772),(-.263,0,.281))):
        poly=([(-.054,-.034),(.054,-.034),(.054,.034),(-.054,.034)]
              if vintage else [(-.061,-.03),(.052,-.03),(.058,.031),(-.044,.031)])
        edge=radiused(poly,.007 if vintage else .015,6)
        profile=[(.115,.025,DASH),(.059,.021,DASH),(.011,.016,DASH),
            (-.001,.013,DASH),(-.004,.011,DASH),(-.005,.008,WELT),
            (-.0048,.0068,BLACK_ICE),(-.0047,.0049,TITANIUM),
            (-.0056,.0041,ALLOY),(-.006,.0025,GLINT),(-.005,.0015,BLACK),
            (-.001,.0,DUCT),(.029,-.0017,DUCT),(.035,-.004,DUCT)]
        rows=[[(p.x*(1+w/.056),d,p.y*(1+w/.031)) for p in edge] for d,w,m in profile]
        grid(rows,lambda j,i:profile[j][2],True)
        plate(0,.036,0,.108,.068,.005,.006,.001,DUCT,3)
        if vintage:
            for x in (-.033,-.011,.011,.033):
                plate(x,.015,0,.0026,.068,.017,.00094,.00045,BLACK,1)
        for j in range(5 if vintage else 3):
            z=(j-(2 if vintage else 1))*(.0128 if vintage else .016)
            left=-.055 if vintage else -.052+.241*z
            blade=[(.018,.0041),(.001,.002),(-.002,.0012),(-.0027,.0002),
                   (-.0022,-.0011),(-.001,-.0016),(.019,-.0027)]
            grid([[(x,y+.00165*(x/.055)**2,h+z) for y,h in blade]
                  for x in (left,-.024,.012,.034,.055)],
                 lambda j,i:(STEM,STEM,TITANIUM,BLACK_ICE,BLACK,DUCT)[i],rev=True)
        if not vintage:
            turned(.007,-.004,0,[(.012,.003,STEM),(.012,.0006,TITANIUM),
                   (.0116,-.001,BRUSHED),(.0104,-.00169,BLACK_ICE),
                   (.0086,-.00187,KNURL)],16,.419,.43,True)

def clock_ducts():
    # A pair of demister slots flow under the clock plinth.
    for sign in (-1,1):
        with transform(local((.09+sign*.114,.65-sign*.026,.817),(-1.348,0,-.238))):
            rib(0,.0,0,.101,.046,.006,.016,.0047,BLACK_ICE,4)
            plate(0,.002,0,.098,.04,.003,.015,.00067,DUCT,3)
            for j in (-1,0,1):
                w=.043 if j==0 else .04
                tube([(-w,-.00068,.011*j),(w,-.00068,.011*j)],.00158,STEM,7)
                tube([(-w,-.00172,.011*j),(w,-.00172,.011*j)],.00066,TITANIUM,5)

def corsa_shelf():
    with part('Shakti | padded brow, bright return and vent ribbon'):
        # The leather shelf rolls under the lip and continues over the vent.
        # At the back it drops away under the chronograph plinth.
        def rail(x,d,h):
            taper=smooth((x-.248)/.38)
            recess=.019*exp(-((x-.09)/.096)**2)*smooth(d/.1)
            y=.52-.241*(x-.126)+.081*taper
            return V((x,y+d,.831+h-.044*taper-recess))
        sections=[(.21,-.093,DASH),(.171,-.061,DASH),(.132,-.037,DASH),
                  (.094,-.018,DASH),(.065,-.007,DASH),(.021,.0021,DASH),
                  (.006,.0028,HIDE),(-.003,0.,HIDE),(-.007,-.0031,WELT),
                  (-.007,-.0052,TITANIUM),(-.006,-.0076,BRUSHED),
                  (-.004,-.0092,BRIGHT),(.002,-.0103,BLACK_ICE),
                  (.011,-.01,BLACK),(.021,-.021,BLACK)]
        points=[mix(-.122,.731,j/21) for j in range(22)]
        rows=[[rail(x,d,h) for x in points] for d,h,k in sections]
        grid(rows,lambda j,i:sections[j][2],chart=upholstery(rows))
        # Long recessed rib under the passenger vent. The larger rectangular
        # slot suggests the air path behind its individually rolled blades.
        with transform(local((.416,.447,.753),(-.224,0,-.193))):
            plate(0,.044,-.008,.342,.102,.049,.016,.0052,BLACK_ICE,5)
            for i in (-1,1):
                tube([(x,.0112,i*.043-.004) for x in (-.162,-.073,.04,.16)],
                     .00108,BRASS if i<0 else TITANIUM,6)
            tube([(x,.012,-.054) for x in (-.162,-.073,.04,.16)],.00093,LIGHT_GUIDE,6)
        vent(.416,.444,.753,.313,.073,-.193,True)
    with part('Shakti | upholstered stopwatch hood'):
        with transform(local((.09,.639,.847),(-.328,0,-.238))):
            sweep=arc(24,-.393,pi+.393)
            profile=[(.0504,.093),(.0538,.067),(.0557,.033),(.0555,.003),
                     (.0549,-.002),(.0538,-.005),(.0518,-.0052),(.0508,-.0046),(.0502,.013)]
            rows=[[(r*cos(a),d+.0066*cos(a)**2,r*sin(a)) for a in sweep] for r,d in profile]
            grid(rows,lambda j,i:DASH if j<4 else (WELT,BRUSHED,BRASS,BLACK)[j-4])
            # A rolled pair of cheeks blend the drum back into the shelf.
            # The roll disappears under the pad before the demister slots.
            for s in (-1,1):
                path=[(.026,-.036),(.035,-.028),(.042,-.023),(.048,-.019),
                      (.051,-.018),(.053,-.019),(.055,-.023),(.056,-.03),
                      (.057,-.039),(.059,-.047),(.063,-.055),(.066,-.071)]
                rows=[]
                for x,z in path:
                    pts=[(s*x,d,z+h) for d,h in
                         ((-.009,-.029),(-.003,-.008),(.002,-.001),(.009,0.),
                          (.028,-.001),(.064,-.008),(.084,-.023),(.106,-.054))]
                    rows.append(pts)
                grid(rows,DASH,rev=s>0)

NAV_SHIFT=.079

def falco_spine():
    with part('Garud | twin carbon buttresses and recessed centre spine'):
        # A continuous faceted surround joins the nav deck, vent and telltales.
        # Cross-section runs from the cabin-facing edge up the rail's crown.
        points=[(.083,.688,.796),(.098,.644,.818),(.106,.617,.833),
                (.118,.592,.843),(.128,.581,.845),(.136,.574,.843),
                (.143,.568,.838),(.151,.553,.824),
                (.154,.532,.792),(.149,.521,.78),(.132,.502,.766),
                (.134,.481,.737),(.136,.463,.677),(.138,.451,.645),
                (.145,.447,.583)]
        shape=[(.027,.11),(.025,.062),(.022,.031),(.013,.006),(.009,-.002),
               (.006,-.005),(.002,-.006),(-.001,-.005),(-.002,-.001),
               (-.004,.003),(-.008,.008),(-.013,.028)]
        def shoulder(s,x,y,z,dx,dy):
            # The upholstered return turns down behind the pod to meet
            # the dash pad. A horizontal return exposes its rear corner
            # above the short carbon rail when viewed from the left seat.
            depth=max(0.,dy-.004)
            drop=smooth((z-.733)/.109)*(.006+1.08*depth*smooth(depth/.044))
            return (.103+NAV_SHIFT+s*(x+dx),y-.204*s*(x+dx)+dy,z-drop)
        for s in (-1,1):
            rows=[[shoulder(s,x,y,z,dx,dy) for dx,dy in shape] for x,y,z in cat(points,2)]
            grid(rows,lambda j,i:(SUEDE,SUEDE,SUEDE,CARBON,CARBON,TITANIUM,TITANIUM,
                 BLACK_ICE,BLACK,BLACK,BLACK)[i],rev=s>0,chart=upholstery(rows))
        # The dark rear shell closes the gap between the centre outlet,
        # navigation carrier and the top of the instrument deck.
        with transform(local((.102+NAV_SHIFT,.593,.814),(-.224,0,-.204))):
            plate(0,.046,-.057,.302,.126,.071,.016,.0049,SUEDE)
            tube([(x,-.011,.019) for x in (-.13,-.04,.04,.13)],.00082,TITANIUM,6)
        # Inset horizontal blades in the outboard vents.
        vent(.381+NAV_SHIFT,.484,.733,.191,.064,-.21,True)

STRALE_DECK=(.084,.48,.752)

def switchgear(z):
    """The legends and rocker caps share the driver's actual line of sight."""
    for i in range(5):
        x=.033*(i-2)
        with transform(local((x,-.011,z),(.0,0,.0))):
            if track:
                # A shallow cheek on each side supports the pivot.
                k=TITANIUM
                outline=[(-.001,-.017),(-.012,-.014),(-.014,-.006),
                         (-.006,.015),(-.002,.017),(.007,.017),(.007,-.017)]
                for s in (-1,1):
                    with transform(local((s*.0144,0,0),(0,0,s*pi*.5))):
                        extrude([(p.x*s,p.y) for p in radiused(outline,.0037,3)],
                               -.0012,.0027,.00053,k)
                plate(0,-.001,.001,.025,.032,.006,.003,.0014,BLACK,2)
                with transform(local((0,-.009,-.007),(.26,0,0))):
                    cap=OXBLOOD if i==2 else BRUSHED
                    turned(0,0,0,[(.011,.004,BLACK),(.011,-.0038,KNURL),
                        (.0107,-.0052,GLINT),(.00983,-.00644,cap),
                        (.00831,-.00697,cap),(.0074,-.00716,cap)],16,.617,.38,True)
                    tube([(-.004,-.00732,0),(.004,-.00732,0)],.00043,BLACK_ICE,5)
                stamp(0,-.00421,.008,.0162,.00975,33+i)
            else:
                # Soft radius on the upper edge gives a narrow line of
                # reflected light, even when the lower switch body is dark.
                outline=[(.007,.016),(-.003,.016),(-.008,.013),(-.011,.008),
                         (-.012,.003),(-.012,-.008),(-.01,-.013),(-.005,-.015),(.005,-.015)]
                row=[(-.0156,.002),(-.0145,.0006),(-.012,.0001),(-.0115,.0),
                     (.0115,.0),(.012,.0001),(.0145,.0006),(.0156,.002)]
                grid([[(w,d+depth,h) for w,depth in row] for d,h in outline],
                     lambda j,i:((GLINT if j<4 else TITANIUM) if i in (0,6) else
                                 ALLOY if i in (1,5) else BLACK_ICE if i in (2,4) else
                                 STEM if j in (3,4,5) else TITANIUM))
                stamp(0,-.0124,-.002,.0174,.00965,33+i)
                tube([(-.008,-.0113,.008),(.008,-.0113,.008)],.00055,GLINT,5)
                if i==2:
                    tube([(-.005,-.0115,.0068),(.005,-.0115,.0068)],.00081,OXBLOOD,5)

def pull_switches():
    """Period panel with separate pilot lenses, collars and ball-ended pulls."""
    plate(0,.002,-.081,.292,.052,.021,.006,.0021,VENEER,3)
    for i in range(5):
        x=.017+(i-2)*.043
        with transform(local((x,-.009,-.079))):
            turned(0,.0,.011,[(.0074,.003,BLACK),(.0074,-.0018,ALLOY),(.0061,-.0027,
                   GLINT),(.0053,-.0024,BLACK_ICE),(.0045,-.0017,BLACK)],16)
            uvface(0,-.0028,.011,.009,.0088,(ABS_LAMP,TC_LAMP,BRAKE_LAMP,RAIN_LAMP,LIGHT_GUIDE)[i],.0042,3)
            # Screen-printed enamel sits directly on the veneer, next to
            # its own telltale, clear of the throw of the lever below.
            stamp(-.0208,-.00003,.011,(.016,.013,.022,.018,.012)[i],.0096,(39,40,41,42,6)[i])
            z=-.0078
            turned(0,0,z,[(.009,.004,BLACK_ICE),(.009,-.001,ALLOY),(.0081,-.0021,GLINT),
                   (.006,-.0025,BRASS),(.005,-.0022,BLACK)],8,cap=True)
            a=.294 if i%2 else -.369
            with transform(local((0,-.0027,z),(a,0,0))):
                turned(0,0,0,[(.0045,.001,GLINT),(.0038,-.0031,BRASS),(.0023,-.008,ALLOY),
                     (.0028,-.0142,ALLOY),(.0047,-.0155,TITANIUM),
                     (.0051,-.017,ALLOY),(.0049,-.021,BRUSHED),(.0036,-.022,GLINT)],12,cap=True)
    for s in (-1,1):
        screw(.136*s,-.0098,-.081)

def strale_furniture():
    with part('Baan | leather instrument plinth and black sunshade'):
        with transform(local((.093,.64,.828),(-.328,0,-.16))):
            # Twin curvatures join over the two gauge barrels. A single
            # folded tongue rolls forward from the main upper crash pad.
            shape=[(-.099,-.044),(-.099,-.009),(-.096,.015),(-.088,.032),
                   (-.077,.042),(-.063,.049),(-.048,.051),(-.032,.0497),(-.018,.046),
                   (0.,.0449),(.018,.046),(.032,.0497),(.048,.051),(.063,.049),
                   (.077,.042),(.088,.032),(.096,.015),(.099,-.009),(.099,-.044)]
            profile=[(.165,-.078,.92),(.137,-.048,.98),(.088,-.013,1.01),
                     (.046,.001,1.024),(.011,.0024,1.021),(-.004,.0021,1.015),
                     (-.007,.0011,1.008),(-.0083,-.00061,1.),(-.0081,-.0026,.982),
                     (-.0057,-.0038,.975),(.014,-.0045,.968),(.034,-.006,.95)]
            rows=[[(x*w,y-.0053*max(0,z/.05),z+pad) for x,z in shape] for y,pad,w in profile]
            grid(rows,lambda j,i:(TANNED if j<6 else [HIDE,BLACK,BRUSHED,BLACK,STEM][j-6]))
            plate(0,.032,-.008,.188,.095,.049,.026,.0041,BLACK)
            plate(0,-.005,-.05,.207,.012,.02,.004,.0019,BLACK)
            tube([(-.097,-.0158,-.049),(.097,-.0158,-.049)],.00104,BRUSHED,6)
        with transform(local(STRALE_DECK,(-.245,0,-.188))):
            # Book-matched veneer flows out to the passenger door. Finish
            # the ends with an actual wrap behind the visible panel, and
            # taper the instrument carrier as it reaches the corner bolster.
            cross=[(.116,.018,HIDE),(.104,.061,HIDE),(.061,.076,HIDE),
                   (.026,.079,TANNED),(.008,.077,TANNED),(-.002,.074,TANNED),
                   (-.005,.071,HIDE),(-.004,.068,BLACK),(-.003,.067,BRASS),
                   (-.003,.066,VENEER),(-.002,.063,VENEER),(-.002,.019,VENEER),
                   (-.002,-.038,VENEER),(-.001,-.062,VENEER),(.0,-.065,BRASS),
                   (.001,-.066,BLACK),(.001,-.068,HIDE),(.004,-.07,TANNED),
                   (.011,-.074,TANNED),(.027,-.077,TANNED),(.051,-.074,HIDE),
                   (.096,-.068,HIDE),(.116,-.036,HIDE)]
            samples=[(-.189,.068,.72),(-.185,.036,.87),(-.181,.011,.963),
                     (-.178,.002,.993),(-.173,0.,1.),(-.158,0.,1.),(-.117,0.,1.),
                     (0.,0.,1.),(.148,0.,1.),(.167,0.,1.),(.197,.002,.98),
                     (.232,.007,.94),(.285,.016,.865),(.338,.027,.774),
                     (.417,.043,.663),(.486,.056,.576),(.546,.066,.512),
                     (.589,.074,.481),(.61,.084,.463),(.62,.096,.426),
                     (.625,.115,.39),(.628,.136,.328)]
            rows=[]
            for x,depth,scale in samples:
                t=smooth((x-.15)/.395)
                rows.append([(x,y+depth+.005*t*(z/.075)**2,z*scale+.003*t) for y,z,k in cross])
            length=along([row[11] for row in rows])
            # The veneer tapers across the glove box. Keep its grain level
            # with the lower edge of the switch box through the full bend.
            grid(rows,lambda j,i:cross[i][2],True,caps=True,
                 chart=lambda i,j:(length[j],rows[j][i%len(cross)][2]))
            for s in (-1,1):
                screw(.144*s,-.0032,.047)
                screw(.144*s,-.0032,-.047)
            pull_switches()

def pillar_audio():
    # Caller provides the local frame at the base of either A-pillar.
    if vintage:
        plate(0,.012,0,.086,.055,.022,.008,.0031,HIDE)
        plate(0,-.0013,0,.076,.044,.006,.005,.0015,BLACK)
        uvface(0,-.00446,0,.066,.034,SPEAKER,.004,3)
        for i in range(-2,3):
            tube([(-.034,-.0054,i*.0064),(.034,-.0054,i*.0064)],.0013,STEM,5)
        return
    if track:
        # Recessed rounded hexagon, with a folded dark bezel.
        points=radiused([(.042*cos(a),.039*sin(a)) for a in arc(6)[:-1]],.0079,5)
        rows=[[(p.x*w,d,p.y*w) for p in points] for w,d in
              ((1.109,.021),(1.05,.004),(1.,-.001),(.973,-.0026),(.949,-.00358),
               (.911,-.00387),(.891,-.00367),(.847,-.0024),(.816,.0))]
        grid(rows,lambda j,i:(SUEDE,SUEDE,CARBON,CARBON,TITANIUM,BLACK_ICE,BLACK,BLACK)[j],True)
        uvface(0,-.0019,0,.0669,.0611,SPEAKER,.03,7)
        return
    # The rear of the pod rolls down into the shoulder of the upper pad.
    # This keeps the mesh clear of the separate exterior mirror socket.
    sweep=[(.062,-.064,.031),(.054,-.032,.04),(.042,-.011,.043),
           (.031,0.,.043)]
    grid([[(r*cos(a),d,z+r*sin(a)) for a in arc(40)[:-1]]
          for d,z,r in sweep],HEADLINER,True)
    turned(0,0,0,[(.043,.031,HEADLINER),(.041,.009,HIDE),(.039,.001,BLACK_ICE),
        (.037,-.002,BRUSHED),(.0359,-.0028,BRASS),(.034,-.0033,TITANIUM),
        (.0331,-.0033,BRIGHT),(.0322,-.003,HIDE)],40)
    uvface(0,-.00321,0,.0651,.0651,MESH_INLAY,.0324,8)
    turned(0,0,0,[(.012,.001,BLACK),(.011,-.004,BRASS),(.01,-.005,BRUSHED),
        (.0096,-.006,TITANIUM),(.0071,-.0065,BRUSHED),(.004,-.007,BRASS)],22,cap=True)
    for s in (-1,1):
        tube([(s*.0054,-.0076,.0029),(s*.0001,-.0078,-.0039)],.00096,BLACK_ICE,4)

def door_release(s):
    # Raised release ahead of the elbow rest. A narrow taper follows the
    # inside door shoulder, rather than a second plane at the window sill.
    with transform(local((.692*s,.247,.707),(.0,0,-s*pi*.5))):
        if vintage:
            turned(0,.0,0,[(.099,.019,HIDE),(.099,.002,HIDE),(.097,-.002,BLACK),
                   (.095,-.0047,BRUSHED),(.092,-.0054,TITANIUM),(.09,-.0054,BLACK),
                   (.085,.001,BLACK),(.079,.004,BLACK)],28,.276,.327,True)
            handle=[(-.071,-.001),(-.056,-.008),(-.031,-.009),(.039,-.006),
                    (.057,-.003),(.065,.003),(.062,.009),(.012,.008),(-.054,.01)]
            rows=[]
            for y,k in ((.002,1.),(-.006,1.),(-.008,.918),(-.009,.774),(-.0095,.671)):
                rows.append([(x*k,y-.011*max(0.,1.-(x/.071)**2),z*k)
                             for x,z in radiused(handle,.0047,3)])
            grid(rows,lambda j,i:(STEM,TITANIUM,BRUSHED,ALLOY)[j],True,caps=True)
            turned(.072,0,.002,[(.008,.001,BLACK),(.008,-.006,BRASS),
                    (.0067,-.007,BRUSHED),(.0054,-.0074,BLACK_ICE)],16,cap=True)
            return
        plate(0,.008,0,.222,.059,.033,.014,.0036,BLACK,4)
        rib(0,-.009,0,.212,.049,.005,.012,.0032,CARBON if track else BRUSHED,3)
        if track:
            # Woven release loop and its paired anchors.
            path=cat([(-.048,-.011),(-.043,-.021),(-.021,-.035),(-.003,-.04),
                     (.023,-.037),(.048,-.022),(.056,-.011)],2)
            profile=[(.00066,-.009,BLACK),(0.,-.008,STEM),(-.00026,-.006,SUEDE),
                     (-.00086,0.,SUEDE),(-.00026,.006,STEM),(0.,.008,BLACK),
                     (.00066,.009,BLACK),(.002,.008,GRAIN),(.002,-.008,BLACK)]
            grid([[(x,y+pad,z) for pad,z,k in profile] for x,y in path],
                 lambda j,i:profile[i][2],True)
            for x in (-.064,.074):screw(x,-.0117,0,.0036)
            return
        shape=[(-.076,.007),(-.054,-.007),(-.024,-.009),(.043,-.007),(.072,.001),
               (.082,.013),(.044,.012),(-.026,.009)]
        rows=[]
        for d,k in ((-.009,1.04),(-.013,1.),(-.015,.973),(-.016,.87),(-.0164,.839)):
            rows.append([(x*k,d-.012*max(0,1-(x/.078)**2),z*k) for x,z in shape])
        grid(rows,lambda j,i:(STEM,BRUSHED,BRIGHT,TITANIUM)[j],True,caps=True)
        for x in (-.087,.089):
            button(x,-.0127,0,.0073,.005,BLACK_ICE,12)
            tube([(x-.0037,-.0131,.0011),(x+.0037,-.0131,.0011)],.00086,BRASS,4)
