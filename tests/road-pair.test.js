import test from 'node:test'
import assert from 'node:assert/strict'
import {Drive,TICK} from '../src/drive.js'
import {RoadPair,readFrame} from '../src/road-pair.js'
import {restorePosition} from '../src/duo.js'
import {lineup} from '../src/motor.js'
import {arrival,newRoom,newTicket,normalizeCode,roomText,validTicket} from '../src/private-link.js'

const settings={paints:[6,1,3],designs:[[1,2,2],[3,0,3],[0,0,0]]}
function player(seat,id){
  const events=[]
  const s=new Drive((type,data)=>events.push({type,data}))
  s.select(id)
  s.pair=new RoadPair(seat)
  s.reset(5147,'pair')
  s.l=seat?1.67:-1.67
  s.events=events
  return s
}
const send=(s,t,paused=false)=>s.pair.frame(s,settings,t,paused)
test('A tab can resume at a fresher position between heartbeats only for the same authenticated seat',()=>{
  const s=player(1,1),identity={key:newTicket(),code:newRoom(),seat:1}
  const link={...identity,start:5000,clock:14750}
  const recent=send(s,10000)
  s.d+=92
  const tab={...identity,parked:send(s,13000,true)}
  assert.equal(restorePosition(recent,tab,link).d,s.d)
  assert.equal(restorePosition(null,tab,link).d,s.d)
  for(const delta of [{key:newTicket()},{code:newRoom()},{seat:0},{parked:'bad'},{parked:send(s,14000)}]){
    assert.equal(restorePosition(recent,{...tab,...delta},link).d,s.d-92)
  }
  assert.equal(restorePosition(recent,tab,{...link,clock:8500}).d,s.d-92)
  assert.equal(restorePosition(recent,tab,{...link,start:20000}).d,s.d-92)
  s.d++
  assert.equal(restorePosition(send(s,14200),tab,link).d,s.d)
})
test('Invite parsing validates the entire fragment and keeps host and seat keys distinct',()=>{
  for(let n=0;n<100;n++){
    const c=newRoom(),h=newTicket()
    assert.equal(normalizeCode(roomText(c).toLowerCase()),c)
    assert.equal(normalizeCode('https://ghat.example/#join='+c),c)
    assert.ok(validTicket(h))
    assert.deepEqual(arrival('#host='+h),{host:h,code:''})
    assert.deepEqual(arrival('#join='+c),{host:'',code:c})
    assert.equal(normalizeCode(h),'')
    assert.equal(normalizeCode(c+' &'), '')
  }
  assert.equal(normalizeCode('OOO01111IIOO'),'')
})
test('Paired road suppresses local traffic and replicates paint, geometry, lamp state, order and units',()=>{
  const a=player(0,0),b=player(1,1)
  b.vel=19;b.brakeLight=.79;b.reverseLight=1
  const p=send(b,17400)
  assert.ok(a.pair.receive(p,17440))
  assert.equal(a.pair.receive(p,17450),false)
  a.tick({})
  assert.equal(a.traffic.length,1)
  const t=a.nearby[0]
  assert.ok(t.remote)
  assert.deepEqual([t.tint,t.id,t.design,t.reverseLight,t.brakeLight],[1,1,[3,0,3],1,.79])
  assert.ok(t.d>b.d&&t.d<b.d+1.6)
  assert.equal(a.pair.receive(send(b,18700),27600),false)
  a.tick({},1.7)
  assert.deepEqual(a.nearby,[])
  a.reset(0,'drive'); assert.equal(a.pair,null)
  assert.ok(a.traffic.length>1&&a.traffic.every(t=>!t.remote))
})
test('The moving target follows a fast car between delayed relay snapshots without a staircase',()=>{
  const a=player(0,0),b=player(1,2)
  b.vel=51
  let pos=b.d
  for(let i=0;i<580;i++){
    if(i%22===0)assert.ok(a.pair.receive(send(b,10000+i*1000*TICK),10089+i*1000*TICK))
    a.tick({})
    const t=a.pair.peer
    assert.ok(Math.abs((b.d+51*(.089+TICK))-t.d)<.8)
    if(i>2)assert.ok(Math.abs(t.d-pos-51*TICK)<.065)
    pos=t.d
    b.d+=51*TICK
  }
})
test('A two-car impulse is solved once, delivered despite a missed frame and acknowledged without reapplication',()=>{
  const a=player(0,1),b=player(1,2)
  a.l=b.l=1.5
  a.vel=31;b.vel=13;b.d+=4.68
  const ma=lineup[a.carId].weight,mb=lineup[b.carId].weight
  const before=a.vel*ma+b.vel*mb
  a.pair.receive(send(b,50000),50000);b.pair.receive(send(a,50000),50000)
  for(let i=0;i<12&&!a.pair.pending.length;i++){
    a.tick({});b.tick({})
  }
  assert.ok(a.pair.pending.length>=1)
  assert.equal(b.events.filter(e=>e.type==='impact').length,0)
  assert.ok(b.pair.receive(send(a,50155),50155))
  b.tick({})
  assert.ok(b.vel>17&&a.vel<27)
  assert.ok(Math.abs(a.vel*ma+b.vel*mb-before)<800)
  b.pair.receive(send(a,50190),50196)
  b.tick({})
  assert.equal(b.events.filter(e=>e.type==='impact').length,1)
  a.pair.receive(send(b,50250),50262)
  assert.equal(a.pair.pending.length,0)
  assert.equal(a.events.filter(e=>e.type==='impact').length,1)
  assert.equal(b.contact.other,b.pair.peer)
  assert.ok(b.bodyWear>0&&a.bodyWear>0)
})
test('A paused or recently repaired second car cannot cause a phantom impact',()=>{
  const a=player(0,0),b=player(1,2)
  b.l=a.l
  assert.ok(a.pair.receive(send(b,50000,true),50000))
  assert.equal(a.pair.solid,false)
  b.recover()
  assert.ok(a.pair.receive(send(b,51000),51000))
  assert.equal(a.pair.solid,false)
})
test('Malformed and out of bounds motion inputs never reach the dynamics solver',()=>{
  const good=send(player(0,0),100000)
  assert.ok(readFrame(good))
  for(const sample of [null,'','{}','[]','"<svg>"','A'.repeat(9999),'[Infinity]'])assert.equal(readFrame(sample),null)
  for(const [i,v] of [[2,13],[3,-1],[7,25000],[8,60],[9,880],[9,null],[10,'bad'],[11,7],[20,1.3],[25,[[1]]]]){
    const row=JSON.parse(good)
    row[i]=v
    assert.equal(readFrame(JSON.stringify(row)),null)
  }
})


test('A rail crease and shredded casing cross the link without jolting the other driver',()=>{
  for(const seat of [0,1]){
    const a=player(seat,0),b=player(1-seat,2)
    a.d=100; b.d=90
    b.pair.receive(send(a,1000),1002)
    a.vel=42;a.l=3.79;a.sideVel=14;a.yaw=.28
    a.tick({},.055)
    const raw=send(a,1055),parsed=readFrame(raw)
    assert.ok(parsed?.scar?.deltaV>2)
    assert.equal(parsed.hits.length,0)
    assert.ok(b.pair.receive(raw,1083))
    b.tick()
    const t=b.pair.peer,first=t.lastImpact
    assert.ok(first&&first.side===1)
    assert.ok(t.tyres>0&&t.tyreDamage.some(x=>x===1))
    assert.ok(!t.tyreDamage[0]&&!t.tyreDamage[2])
    assert.equal(b.bodyWear,0)
    assert.equal(b.pair.ack,0)
    b.pair.receive(send(a,1110),1150);b.tick()
    assert.equal(t.lastImpact,first)
    assert.equal(b.pair.incoming.length,0)
    for(const [i,v] of [[6,0],[8,0],[9,.3],[10,-1],[11,-.5]]){
      const row=JSON.parse(raw);row[25][0][i]=v
      assert.equal(readFrame(JSON.stringify(row)),null)
    }
    a.recover()
    assert.ok(b.pair.receive(send(a,1430),1440))
    assert.equal(t.tyres,0)
    assert.equal(t.lastImpact,null)
    assert.deepEqual(t.tyreDamage,[0,0,0,0])
  }
})
test('Paired impact acknowledgements survive a simultaneous cosmetic rail strike',()=>{
  const a=player(0,0),b=player(1,2)
  a.impact(2.4,-1)
  a.vel=29;b.vel=13;b.l=a.l;b.d+=4.68
  a.pair.receive(send(b,3000),3010)
  for(let i=0;i<20&&!a.pair.pending.length;i++)a.tick()
  const message=send(a,3112)
  assert.ok(readFrame(message).scar)
  assert.ok(readFrame(message).hits.length>0)
  assert.ok(b.pair.receive(message,3122))
  b.tick()
  assert.equal(b.events.filter(e=>e.type==='impact').length,1)
  assert.equal(b.pair.peer.lastImpact.side,-1)
  a.pair.receive(send(b,3150),3160)
  assert.equal(a.pair.pending.length,0)
})


test('The partner can hear real RPM and see each wheel compress, leak and burst independently',()=>{
  const a=player(0,0),b=player(1,1)
  a.pair.motion=2
  a.rpm=6510;a.driveLoad=.892;a.hand=.42;a.slip=.713
  a.tyreDamage[0]=.647
  Object.assign(a.ride.wheels[0],{pressure:.705,travel:.012,rotorGlow:.33})
  Object.assign(a.ride.wheels[3],{pressure:0,burst:true,fold:.031,burstAngle:-2.467})
  a.ride.burstMask=8
  const raw=send(a,1000),p=readFrame(raw)
  assert.ok(p)
  assert.equal(p.running.visualRide.wheels[0].travel,.012)
  assert.equal(p.running.visualRide.wheels[3].burstAngle,-2.467)
  assert.equal(p.running.visualRide.burstMask,8)
  assert.ok(b.pair.receive(raw,1040))
  const t=b.pair.peer
  assert.deepEqual(t.tyreDamage,[.647,0,0,1])
  assert.equal(t.rpm,6510)
  assert.equal(t.driveLoad,.892)
  assert.equal(t.hand,.42)
  assert.equal(t.visualRide.wheels[0].pressure,.705)
  assert.equal(t.visualRide.wheels[3].fold,.031)
  assert.equal(t.ride,undefined)
  for(const [i,v] of [[0,999999],[1,.1e2],[9,-1],[10,15],[11,1.2],[32,{}],[34,.2],[35,null]]){
    const row=JSON.parse(raw);row[26][i]=v
    assert.equal(readFrame(JSON.stringify(row)),null)
  }
  for(const v of [[],null,{},'no']){
    const row=JSON.parse(raw);row[26]=v
    assert.equal(readFrame(JSON.stringify(row)),null)
  }
})
test('Motion frames remain bounded through a full paired drive and maximum impulse backlog',()=>{
  const a=player(0,1)
  a.pair.motion=2
  a.pair.pending=Array.from({length:5},(_,i)=>[i+1,23156,59.321,-50.375,-1.277,-2.453,.912,.243,.421,-1.211,-.598,.726,158927.834,-52903.471,134.896,142.357,1210124.893])
  a.vel=31
  for(let i=0;i<1280;i++){
    a.tick({throttle:i<980?1:0,turn:.041*Math.sin(i/50)})
    const raw=send(a,1400+9*i)
    assert.ok(raw.length<1500&&readFrame(raw))
  }
})
