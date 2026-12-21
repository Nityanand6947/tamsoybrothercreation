"""GHAT original music: render the two in-car instrumental cues.
Usage: python art/score.py [1|2]. Needs scipy and ffmpeg on PATH."""
import sys,math,subprocess
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile
from math import pi,tau
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'public'/'sound'
SR=44100
rng=np.random.default_rng(3291)
def noise(n):return rng.standard_normal(n,dtype=np.float32)
def cut(x,hz,kind='lowpass',order=2):
    return signal.sosfilt(signal.butter(order,hz,kind,fs=SR,output='sos'),x,axis=0).astype(np.float32)
def sample(t):return int(round(SR*t))
def length(seconds):return np.arange(sample(seconds),dtype=np.float32)/SR
def hz(note):return 440.*2**((note-69)/12)
def wave(p):return np.sin(tau*p)
def saw(p):return 2.*(p-np.floor(p+.5))
def env(t,atk,release,hold):return np.clip(t/max(.001,atk),0,1)*np.exp(-np.maximum(t-hold,0)/release)
def sCurve(t):return t*t*(3-2*t)
def master(data,name):
    x=cut(data,29,'highpass',2)
    x=cut(x,16600,'lowpass',2)
    x=np.tanh(x*1.14)
    x*=.94/np.max(abs(x))
    f=ROOT/'temp'/(name+'.wav')
    wavfile.write(f,SR,np.int16(x*32767))
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(f),'-codec:a','libmp3lame','-b:a','160k','-metadata','artist=Ghat','-metadata','title='+name,str(OUT/(name+'.mp3'))],check=True)
    f.unlink()
    print(name,'peak',abs(x).max(),'dB RMS',20*np.log10(np.sqrt(np.mean(x*x))),flush=True)
class Mix:
    def __init__(self,name,bpm,bars):
        self.name=name;self.b=60/bpm
        self.n=sample(self.b*bars*4)
        self.ch=[np.zeros((self.n,2),np.float32) for i in range(4)]
        self.side=np.ones(self.n,np.float32)
        self.drum_samples()
    def send(self,start,sound,amt,pan=0,c=0):
        i=sample(start*self.b)
        if i>=self.n:return
        j=min(self.n-i,len(sound))
        if i<0:
            sound=sound[-i:];j+=i;i=0
        if j<=0:return
        segment=self.ch[c][i:i+j]
        if len(sound.shape)==1:
            segment[:,0]+=sound[:j]*(amt*math.sqrt(1-pan))
            segment[:,1]+=sound[:j]*(amt*math.sqrt(1+pan))
        else:segment+=sound[:j]*amt
    def drum_samples(self):
        t=length(.67)
        sub=wave(46.3*t-4.1*np.exp(-t*28)-.26*np.exp(-t*152))
        a=np.exp(-t*8.2)*env(t,.001,.16,.135)
        self.k= np.tanh(sub*a*1.57)+.177*cut(noise(len(t)),1650,'highpass')*np.exp(-t*692)
        t=length(.58)
        n=noise(len(t))
        snap=wave(183*t-.74*np.exp(-t*129))*.74+.31*wave(336*t)
        b=np.exp(-t*12.7)
        clap=.73*cut(n,[1140,9020],'bandpass',2)*(b+.37*np.exp(-abs(t-.021)*318)+.3*np.exp(-abs(t-.035)*218))
        self.s=np.tanh((snap*np.exp(-t*22.6)+clap)*1.12)
        bell=0
        for f in [5688,6291,7013,8734,9344,13079,11396]:
            bell+=wave(t*f+wave(t*.738)*.022)*.149
        self.hh=cut(n,7400,'highpass')*.81+bell
        self.hh*=env(t,.0009,.03,0)
        self.oh=(cut(noise(len(t)),8700,'highpass')+bell*.55)*env(t,.005,.111,0)
        t=length(3.2)
        self.crash=cut(noise(len(t)),6775,'highpass')*env(t,.002,.595,0)*(.9+.12*wave(t*10))
    def kick(self,start,vel=1.):
        self.send(start,self.k,.63*vel,0,1)
        p=sample(start*self.b)
        t=length(self.b*.95)
        end=min(self.n-p,len(t))
        if end>0:
            duck=(1.-.53*vel*np.exp(-t*8.1)).astype(np.float32)
            self.side[p:p+end]=np.minimum(self.side[p:p+end],duck[:end])
    def snare(self,start,vel=1.):
        self.send(start,self.s,.338*vel,0,1)
        self.send(start+.017,self.s,.083*vel,.4,3)
        self.send(start+.082,self.s,.06*vel,-.45,3)
    def hat(self,start,vel=1.,op=False):
        self.send(start,self.oh if op else self.hh,.104*vel,rng.uniform(-.48,.48),1)
    def bass(self,start,note,dur,vel=1.):
        t=length(self.b*dur+.183)
        a=env(t,.009,.036,self.b*dur-.038)
        p=t*hz(note)
        sub=wave(p)+.34*wave(2*p+.22)+.149*wave(3*p)
        mid=cut(.479*saw(p*.997)+.293*saw(p*2.005),399)
        signal=np.tanh(.94*(sub+mid*(.44+.4*np.exp(-t*8.1))))*a
        self.send(start,signal,.411*vel)
    def strings(self,start,notes,dur,vel=.5):
        h=self.b*dur;t=length(h+1.93)
        a=env(t,.23,.49,h-.187)
        for k,note in enumerate(notes):
            f=hz(note)
            pitch=t*f+.026*wave(t*4.86+.44*k)+.018*wave(t*.41)
            wide=(.59*saw(pitch*1.006)+.45*saw(pitch*.994+.389)+.32*wave(pitch*2.004))
            warm=(.53*wave(pitch)+.33*wave(pitch*.5)+.37*saw(pitch+.3211))
            pan=.62*math.sin(1.34+k*2.26)
            motion=.88+.16*wave(t*.246+k*.35)
            x=a*cut(warm+.68*wide,1020+235*k)*motion
            self.send(start,x,vel*.081,pan)
            self.send(start+.029,x,vel*.061,-pan,3)
    def keys(self,start,note,dur,vel=1.,pan=0.,lead=False):
        h=self.b*dur;t=length(h+1.32)
        f=hz(note)
        p=f*t+.0312*wave(5.15*t+.7)*sCurve(np.clip(t*4.,0,1))
        if not lead:
            core=wave(p+.094*wave(p*2.003)*np.exp(-t*4.06))
            glass=.44*wave(2.005*p+.098*wave(p*4.014))*np.exp(-t*3.84)+.29*wave(3.017*p)*np.exp(-t*6.92)
            x=(core+glass)*env(t,.006,.34,h*.69)*np.exp(-t*1.29)
            x+=.26*cut(saw(1.002*p),2030)*env(t,.009,.133,h*.5)
        else:
            x=(wave(p)*.49+.32*wave(.998*p)+.337*saw(1.003*p+.012)+.23*saw(.994*p+.368))
            x=cut(x,2891)*env(t,.031,.18,h-.09)*(.98+.182*wave(4.44*t))
        self.send(start,x,vel*.107,pan)
        self.send(start,x,vel*.086,-pan,2)
    def swell(self,start,dur,vel):
        t=length(self.b*dur)
        f=t/t[-1]
        x=cut(noise(len(t)),[569,6926],'bandpass')*f**2.67*vel
        self.send(start,x,.176,.46,3)
        self.send(start+.011,x,.12,-.46,3)
    def finish(self):
        print('mixing',self.name,flush=True)
        music,drums,delay,space=self.ch
        for k in range(1,7):
            j=sample(self.b*.748*k)
            music[j:]+=delay[:-j,::(-1 if k%2 else 1)]*(.581**k)
        # Decorrelated diffuse returns, alternating small-room and long pad tails.
        for ch in range(2):
            t=length(2.61)
            impulse=cut(noise(len(t)),[635,8319],'bandpass')*np.exp(-t*2.22)
            impulse[:sample(.043)]=0
            impulse*=.284/np.sqrt(np.dot(impulse,impulse))
            dry=space[:,ch]+.39*music[:,ch]+.125*drums[:,ch]
            rev=signal.oaconvolve(dry,impulse)[:len(dry)]
            music[:,ch]+=rev+.334*space[:,ch]
        music*=self.side[:,None]
        music+=drums
        music[:sample(.38)]*=np.linspace(0,1,sample(.38))[:,None]
        music[-sample(3.35):]*=np.linspace(1,0,sample(3.35))[:,None]
        master(music,self.name)
def afterglow():
    # F# minor. Four-bar broken voicings move into a suspended chorus.
    m=Mix('Afterglow',112,80)
    verse=[(30,[49,54,57,61,68]),(26,[45,49,54,61,64]),(33,[49,52,57,59,64]),(28,[47,52,56,59,66])]
    lift=[(26,[45,50,54,57,64]),(28,[44,47,52,59,66]),(30,[45,49,54,61,69]),(37,[49,52,56,61,68])]
    melody=[[73,76,80,81,80,76],[73,69,68,66,64,61],[69,73,76,80,76,73],[71,68,66,64,68,71]]
    for bar in range(80):
        a=bar*4
        chord=(bar//2)%4
        root,notes=(lift if bar in range(32,40) or bar in range(56,64) else verse)[chord]
        energy=bar in range(16,32) or bar in range(40,72)
        drums=8<=bar<72 and bar not in range(32,36)
        if bar%2==0:m.strings(a,notes,8,.95 if energy else .785)
        if bar<76:
            for j,t in enumerate([0,.75,1.5,2.25,2.75,3.5]):
                v=notes[[1,2,4,3,2,4][j]]
                if bar%2:v=notes[[0,2,3,4,3,1][j]]
                m.keys(a+t,v+(12 if j==2 and energy else 0),.7,.641 if drums else .827,math.sin(j*2.1)*.52)
        if drums:
            pattern=[0,1,2,3] if energy else [0,1.49,2.73]
            for t in pattern:m.kick(a+t,.871 if t>0 else 1.)
            for t in [1.01,3.012]:m.snare(a+t,.93)
            if bar%4==3:
                for t in [2.77,3.455,3.73]:m.snare(a+t,.26)
            for i in range(8):
                m.hat(a+i*.5+(.012 if i%2 else 0.),.934 if i%2 else .461,i%4==3)
                if i%4==1:m.hat(a+i*.5+.25,.336)
        if bar>=4 and bar<76:
            for t,v,d in ([(0,0,.72),(.793,12,.162),(1.,0,.647),(1.739,7,.205),(2,0,.681),(2.75,12,.212),(3.,0,.571),(3.727,7,.205)] if energy else [(0,0,1.422),(1.5,7,.44),(2,0,1.21),(3.33,12,.523)]):
                m.bass(a+t,root+v,d,.93 if v==0 else .65)
        if energy and bar%2==0 and bar%8!=6:
            for f,t in enumerate([.03,1.5,2.993,4.506,5.25,6.]):
                m.keys(a+t,melody[chord][f],1.22 if f not in [3,4] else .55,1.04,-.174,True)
        if energy and bar%2 and bar%4==3:
            for t,n in zip([1.252,1.77,2.487,3.25],[0,2,3,4]):m.keys(a+t,notes[n]+12,.431,.712,.442)
        if bar in [8,16,24,32,40,56,64,72]:m.send(a,m.crash,.128,.062,1)
        if bar in [7,15,31,39,55,63,71]:m.swell(a,4,.731)
    m.finish()
def traverse():
    # A half-time opening, then syncopated breakbeat and resonant electric piano.
    m=Mix('Highline',156,112)
    changes=[(31,[46,50,57,62,65]),(27,[46,51,55,62,65]),(34,[46,50,53,60,65]),(29,[45,48,53,60,63])]
    for bar in range(112):
        a=bar*4;j=(bar//2)%4
        root,notes=changes[j]
        if bar%2==0:m.strings(a,notes,8,.862)
        beat=8<=bar<104 and not 48<=bar<56
        high=16<=bar<48 or 64<=bar<96
        if bar>=4 and bar<104:
            m.bass(a,root,2.39,.96)
            m.bass(a+2.55,root+(12 if bar%4==1 else 0),.69,.815)
            m.bass(a+3.33,root+(7 if bar%2 else 12),.42,.621)
        if beat:
            for t in [0,2.5] if high else [0,1.745,3.5]:m.kick(a+t,.93)
            for t in [1,3] if high else [2]:m.snare(a+t,1.)
            if high:
                m.snare(a+1.759,.26)
                m.snare(a+2.243,.205)
                if bar%4==3:
                    m.snare(a+3.49,.493);m.snare(a+3.75,.71)
            for i in range(8):
                m.hat(a+.5*i+(.013 if i%2 else 0.),.52 if i%2==0 else .816,i%4==3)
                if high and i%2==0:m.hat(a+.5*i+.245,.308)
        for k in (range(8) if high else [0,3,5]):
            v=[2,3,0,4,3,2,1,3][(k+(3 if bar%2 else 0))%8]
            m.keys(a+.5*k,notes[v]+(12 if v==2 else 0),.431 if high else 1.49,.72 if high else .862,math.sin(k*2.1)*.533)
        if bar%2==0 and (bar<16 or bar>=32) and bar<104:
            mel=[[74,77,81,79,74],[70,72,74,72,70],[77,74,72,70,69],[72,69,67,65,67]][j]
            for t,note in zip([.03,1.764,3.25,4.753,6.51],mel):m.keys(a+t,note,1.184,1.07,.162,True)
        if bar in [8,16,32,48,64,80,96,104]:m.send(a,m.crash,.102,-.12,1)
        if bar in [7,15,47,63,79,95]:m.swell(a,4,.691)
    m.finish()
if __name__=='__main__':
    if len(sys.argv)<2 or '1' in sys.argv:afterglow()
    if len(sys.argv)<2 or '2' in sys.argv:traverse()
