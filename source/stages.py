# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Original CS07–13 cubic-loft station controls in an enlarged teaching frame."""

from math import atan2,cos,exp,pi,sin,sqrt,tanh

STAGES = (
    "cs07-trilaminar-gastrulation-disc","cs08-neural-plate-disc","cs09-head-fold-and-first-somites",
    "cs10-folded-embryo-open-neuropores","cs11-folded-embryo-rostral-closure",
    "cs12-folded-embryo-caudal-closure","cs13-folded-embryo-closed-neurocoel",
)
STAGE_LABELS = (
    "CS07 trilaminar gastrulation disc","CS08 presomitic neural plate",
    "CS09 head fold and first paired somites","CS10 folded embryo with both neuropores open",
    "CS11 folded embryo after rostral neuropore closure","CS12 folded embryo after caudal neuropore closure",
    "CS13 closed-neurocoel embryo with S-looped cardiac tube",
)
SOMITES=(0,0,2,8,16,24,32)
NEUROPORES=("open-plate","open-plate","open-groove","both-open","rostral-closed",
            "both-closed-late-CS12","both-closed")
POSTFERTILIZATION=("15–17","17–19","19–21","21–23","23–25","25–27","27–32")
ROSTER=("coronal-somites-neural-groove","axial-cardiac-jelly-myocardium","midsagittal-neurulation-heart-loop")
PLANES=(
    (ROSTER[0],(0,0,1,.012),0,"Coronal dorsal somite and closed neurocoel section"),
    (ROSTER[1],(0,1,0,-.0002),1,"Axial local myocardium, jelly and primitive heart lumen"),
    ("parasagittal-neurulation-pericardial-isolation",(1,0,0,.0083),2,
     "Parasagittal pericardial isolation beside the neurulation and heart-loop frame"),
)
EXACT_SAG=(1,0,0,0)
EXACT_AXIAL=PLANES[1][1]
SOURCES=(
    ("https://embryology.med.unsw.edu.au/embryology/index.php/Book_-_Developmental_Stages_In_Human_Embryos",1987,
     "O’Rahilly and Müller reference specimens, morphological Carnegie stages and somite ranges."),
    ("https://embryology.med.unsw.edu.au/embryology/index.php/1987_Developmental_Stages_In_Human_Embryos_-_Stage_11",1987,
     "Rostral neuropore closure within CS11 and the relation of neural structures to adjacent anatomy."),
    ("https://drawingonanatomy.com.au/newsD/1987%20Mu%CC%88ller%20and%20ORahilly%20re%20secondary%20neurulation.pdf",1987,
     "Müller and O’Rahilly caudal neuropore closure during CS12 and beginning of secondary neurulation."),
    ("https://pmc.ncbi.nlm.nih.gov/articles/PMC11424819/",2024,
     "Hikspoors et al., early human cardiac loop, atrioventricular and outflow progression, and cardiac jelly."),
    ("https://www.science.org/doi/10.1126/science.aag0053",2016,
     "De Bakker et al., three-dimensional atlas of human development from serial sections."),
)

def mm(x,y,z):
    return [x*.001,y*.001,z*.001]

def g(v,w):
    return exp(-.5*(v/w)**2)

def ang(a,b):
    return atan2(sin(a-b),cos(a-b))

def radial_angles(n):
    return [2*pi*i/n for i in range(n)]

def tube_samples(route, radius, count, n):
    rings=[]
    for i in range(count):
        u=i/(count-1)
        x,y,z=route(u)
        a=route(max(0,u-.0004))
        b=route(min(1,u+.0004))
        t=[b[k]-a[k] for k in range(3)]
        length=sqrt(sum(v*v for v in t))
        tx,ty,tz=(v/length for v in t)
        use=sqrt(ty*ty+tz*tz)
        vx,vy,vz=0,-tz/use,ty/use
        ux,uy,uz=ty*vz-tz*vy,tz*vx-tx*vz,tx*vy-ty*vx
        ru,rv=radius(u)
        rings.append([mm(x+ru*cos(a)*ux+rv*sin(a)*vx,
                         y+ru*cos(a)*uy+rv*sin(a)*vy,
                         z+ru*cos(a)*uz+rv*sin(a)*vz) for a in radial_angles(n)])
    return rings

def flat_disc(stage, shift=0, thickness=1):
    n=80
    rings=[]
    for i in range(37):
        u=i/36
        p=-.985*cos(pi*u)
        y=(24+1.6*(stage-7))*p
        half=sqrt(1-p*p)
        rx=(16.8-.9*(stage-7))*half*(1+.13*g(p-.38,.25))
        rz=(1.65+.20*(stage-7))*half*thickness
        ring=[]
        for a in radial_angles(n):
            x=rx*cos(a)
            z=rz*sin(a)
            dorsality=max(0,-sin(a))**1.3
            upper_relief=0
            if stage==7:
                upper_relief=(-.56*g(x,2.1)*g(p+.31,.47)+.43*g(x,2.6)*g(p-.20,.11))
            else:
                separation=2.8+.6*(stage-8)
                groove=(g(x-separation,1.2)+g(x+separation,1.2))
                upper_relief=(-1.45-.7*(stage-8))*groove*g(p,.63)
                if stage==9:
                    upper_relief-=.89*(g(x-6.4,1.30)+g(x+6.4,1.30))*(
                        g(p+.15,.052)+g(p+.36,.052))
            z+=upper_relief*dorsality*half
            if stage==9:
                z+=4.8*g(p-.78,.20)-3.6*g(p+.86,.22)
            ring.append(mm(x,y,z+shift))
        rings.append(ring)
    return rings

def somite_factor(y,count):
    if count==0:
        return 0
    lower,upper=-25,12
    step=(upper-lower)/count
    k=round((y-lower)/step-.5)
    if not 0<=k<count:
        return 0
    return g(y-(lower+(k+.5)*step),step*.235)

def folded_body(stage):
    t=(stage-9)/4
    sections=[]
    length=38+4*t
    count=SOMITES[stage-7]
    step=37/count
    ys={round(-.988*cos(pi*i/42)*length,6) for i in range(43)}
    for k in range(count):
        ys.update(round(-25+(k+f)*step,6) for f in (0,.25,.5,.75))
    ys.add(12.0)
    for y in sorted(ys):
        s=y/length
        curve=(11*g(y-36,11)+8*g(y+38,9)-1.8*g(y,17))*t
        slope=t*(-11*(y-36)/121*g(y-36,11)-8*(y+38)/81*g(y+38,9)+1.8*y/289*g(y,17))
        mag=sqrt(1+slope*slope)
        cy,cz=-slope/mag,1/mag
        envelope=sqrt(1-s*s)
        rx=(14+18*t)*envelope*(1+.12*g(y-23,7)-.12*g(y+21,11))
        rz=(11+17*t)*envelope*(1+.15*g(y-27,8)-.14*g(y+23,10))
        x0=-1.4*t*g(y-30,6)
        pair=somite_factor(y,SOMITES[stage-7])
        cranial=(1 if stage==10 else 0)*g(y-32,6)
        caudal=(1 if stage in (10,11) else 0)*g(y+32,5)
        sections.append([])
        for a in radial_angles(64):
            dorsal_pair=g(ang(a,-.96),.13)+g(ang(a,-2.18),.13)
            median=g(ang(a,-pi/2),.12)
            side=(g(ang(a,.17),.17)+g(ang(a,pi-.17),.17))*g(y-18,7)
            r=1+.092*pair*dorsal_pair+.09*t*side-(.35*cranial+.32*caudal)*median
            r+=.039*cos(5*a+.28)*g(y-28,7)
            r+=.24*max(0,sin(a))**.55*g(y,19)*(1+.17*cos(a))*t
            x=x0+rx*cos(a)*r
            transverse=rz*sin(a)*r
            sections[-1].append(mm(x,y+transverse*cy,curve+transverse*cz))
    return sections

def polar_oval(rx,ry,rz,x=0,y=0,z=0,n=64,count=29):
    rings=[]
    for i in range(count):
        p=-.987*cos(pi*i/(count-1))
        q=sqrt(1-p*p)
        rings.append([mm(x+rx*q*cos(a),y+ry*p,z+rz*q*sin(a)) for a in radial_angles(n)])
    return rings

def neural_route(u):
    y=-29+59*u
    z=-12.5+3*g(y+24,7)+8*g(y-28,8)
    return (-.72*g(y-25,7),y,z)

def neural_radius(u):
    return (4.8+2.15*g(u-.86,.12)-1.1*g(u-.02,.12),3.85+1.5*g(u-.87,.10))

def cardiac_route(u):
    return (7.8+4.3*sin(2*pi*u-.22),-16.8+33.6*u,
            9.7+2.65*sin(pi*u)+1.0*sin(2*pi*u-.55))

def cardiac_radius(u):
    return 4.75+.90*g(u-.47,.19)+.54*g(u-.29,.105)

def heart_outer():
    return tube_samples(cardiac_route,lambda u:(cardiac_radius(u),cardiac_radius(u)*.92),31,52)

def heart_internal(factor):
    # Preserve teaching truncation clearance at the inflow/outflow ends.
    def route(u):
        return cardiac_route(.074+u*.852)
    return tube_samples(route,lambda u:(cardiac_radius(.074+u*.852)*factor,
                                        cardiac_radius(.074+u*.852)*factor*.90),29,50)

def stage_controls(lumen_factor=.56):
    return {"disc07":flat_disc(7),"disc08":flat_disc(8),"disc09":flat_disc(9),
            "body10":folded_body(10),"body11":folded_body(11),"body12":folded_body(12),"body13":folded_body(13),
            "neural_cutter":tube_samples(neural_route,neural_radius,37,48),
            "coelom_cutter":polar_oval(18.9,23.5,11.3,x=4.5,y=.15,z=9.5,n=72),
            "heart_solid":heart_outer(),"heart_cutter":heart_internal(lumen_factor),
            "jelly_envelope":heart_internal(.79)}
