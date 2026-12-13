import fs from 'node:fs/promises';
const tau=2*Math.PI;
const rate=48000;
const smooth=(t,e)=>Math.max(0,Math.min(1,t/e));
const burst=(t,d,a=.025)=>t<0||t>=d?0:Math.min(1,t/a)*Math.max(0,1-t/d)**2;
function makeWav(n,fn){
 const b=Buffer.alloc(44+4*n);
 b.write('RIFF',0);b.writeUInt32LE(36+4*n,4);b.write('WAVEfmt ',8);
 b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(2,22);
 b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*4,28);b.writeUInt16LE(4,32);b.writeUInt16LE(16,34);
 b.write('data',36);b.writeUInt32LE(n*4,40);
 for(let i=0;i<n;i++){const [l,r]=fn(i/rate);b.writeInt16LE(Math.round(32767*Math.max(-1,Math.min(1,l))),44+i*4);b.writeInt16LE(Math.round(32767*Math.max(-1,Math.min(1,r))),46+i*4);}
 return b;
}
const seeded=()=>{let x=933271;return ()=>{x^=x<<13;x^=x>>>17;x^=x<<5;return ((x>>>0)/4294967296)*2-1;};};
// Procedural stereo Foley for the original Money Rain setup. All events are
// deterministic per selected shot. Keep each stem separate for later editing.
// A sparse F-minor motif, close paper passes, and two film-cut cues. Use real
// shot offsets rather than fixed timestamps, so a rehearsal also plays on its own.
function noirScore(n,total,seq,shots){
 const {sin,exp}=Math;
 const notes=[];
 const edges=[];
 for(const [i,at] of seq.entries()){
  const s=shots[i],hold=s.seconds;
  const detail=s.camera==='detail',close=s.camera==='portrait';
  edges.push({at,detail,close});
  // Pitch, amp, attack, decay. Never schedule a subsequent cue outside this shot.
  const strike=(dt,key,gain,attack,length)=>{if(dt<hold)notes.push({at:at+dt,key,gain,attack,length});};
  if(detail){
   strike(.058,523.251,.029,.005,1.52);
   strike(.40,415.305,.025,.014,1.33);
  }else if(close){
   strike(.083,261.626,.034,.019,2.52);
   strike(.91,207.652,.031,.023,2.47);
   strike(1.48,174.614,.025,.041,2.13);
  }else{
   strike(.29,349.228,.029,.017,2.27);
   strike(1.47,261.626,.025,.021,1.90);
  }
 }
 return makeWav(n,t=>{
  const fade=smooth(t,.16)*smooth(total-t,.85);
  const swell=.56+.24*sin(t*1.04-.67)+.10*sin(t*1.83);
  let impact=0,mute=1,keysL=0,keysR=0;
  for(const s of edges){
   const u=t-s.at;
   if(s.at>0&&u<0&&u>-.28)mute*=.28+.72*(1-smooth(u+.28,.28))**1.5;
   if(u<0||u>2.65)continue;
   const hit=s.detail?.075:.125;
   impact+=hit*burst(u,1.85,.052)*sin(tau*(43.6535*u+1.6*(1-exp(-6.8*u))));
   impact+=.055*burst(u,1.22,.025)*sin(tau*(87.307*u+.87*(1-exp(-10*u))));
   impact+=.029*burst(u,.74,.018)*sin(tau*130.813*u+.56);
  }
  for(const {at,key,gain,attack,length} of notes){
   const u=t-at;if(u<0||u>length)continue;
   const vel=gain*burst(u,length,attack);
   const p=tau*u*key;
   // Soft felt with mild inharmonicity, no bright digital bell at each edit.
   const air=.11*sin(p*2.013)*exp(-u*2.8)+.045*sin(p*4.098)*exp(-u*7.9);
   keysL+=vel*(sin(p)+air+.12*sin(p*.5004));
   keysR+=vel*(sin(p*1.00047+.073)+air+.12*sin(p*.5001+.16));
  }
  const beat=t%1.5,ghost=(t+.525)%1.5;
  const foot=.048*burst(beat,.92,.026)*sin(tau*65.406*t)+.023*burst(ghost,.68,.098)*sin(tau*98.0*t);
  const bass=.045*sin(tau*43.6535*t)+.036*sin(tau*87.3071*t)+.021*sin(tau*130.813*t);
  const pad=v=>.036*sin(tau*174.614*t+.26*sin(t*.614+v))+.023*sin(tau*207.652*t+.31*sin(.96*t+v))+.014*sin(tau*261.626*t+v*.49);
  const low=impact+mute*(bass*(.84+.16*swell)+foot);
  return [fade*(low+keysL+mute*pad(0)*swell),fade*(low+keysR+mute*pad(1.1)*swell)];
 });
}
async function cashBed(job,shots,total){
  const noir=shots.every(s=>s.cashStyle==='vault');
  const n=Math.round(total*rate), left=new Float32Array(n), right=new Float32Array(n);
  const cues=[];
  let start=0;
  const clip=(v,a,b)=>Math.max(a,Math.min(v,b));
  const sin=Math.sin;
  const seq=[];
  for(const s of shots){
    let st=s.seed|0;
    const random=()=>{st^=st<<13;st^=st>>>17;st^=st<<5;return (st>>>0)/4294967296};
    const portrait=s.camera==='portrait';
    const wind=s.wind??1, density=s.density??1;
    const add=(at,duration,pan,level,flutter)=>{
      let pole=0,soft=0,edge=0;
      const lead=random()*tau;
      const mean=11+random()*11;
      const shift=(random()-.5)*.8;
      const k0=Math.round(at*rate), count=Math.round(duration*rate);
      const cycles=flutter?1.3+random()*2.2:1;
      for(let j=0;j<count;j++){
        const w=j/count,t=j/rate;
        const v=2*random()-1;
        edge=.56*edge+.44*v;
        pole=.875*pole+.125*v;
        soft=.977*soft+.023*v;
        const i=k0+j;
        if(i<0||i>=n)continue;
        const bend=sin(tau*(cycles*w+.1*sin(t*mean))+lead);
        const rub=.44+.38*bend*bend+.18*sin(lead+tau*w*8.15)**2;
        const grain=flutter?.69*edge+.36*pole-.92*soft:1.55*(pole-soft);
        const a=level*grain*rub*sin(Math.PI*w)**(flutter?1.9:1.25);
        const sweep=clip(pan+shift*(w-.5),-.96,.96);
        left[i]+=a*Math.sqrt((1-sweep)*.5);
        right[i]+=a*Math.sqrt((1+sweep)*.5);
      }
    };
    const near=noir?(s.camera==='detail'?.117:.093):portrait?.152:.123;
    for(let i=0;i<Math.round(s.seconds*(noir?6.75:5)*density);i++){
      const at=start+random()*s.seconds;
      const pan=random()*1.90-.95;
      const length=(.14+.43*random())/(.68+.26*wind);
      add(at-length*.30,length,pan,near*(.25+.75*random())*(.80+.20*wind),true);
      add(at+length*.15,length*.19,pan,near*(.1+.43*random()),true);
    }
    const at=start+Math.min(s.seconds*.7,portrait?.91:1.26);
    add(at-.36,.82,portrait?.62:-.66,.19,false);
    add(at-.045,.25,portrait?.72:-.76,.165,true);
    add(at+.056,.084,portrait?.68:-.7,.117,true);
    cues.push({at:Number(at.toFixed(3)),kind:'paper brush',shotId:s.id});
    if(start&&noir){
      const pan=s.camera==='detail'?-.47:.42;
      add(start-.53,.69,pan,.185,false);
      add(start-.16,.23,-pan,.121,true);
      add(start+.057,.29,pan*.52,.158,false);
      add(start+.078,.078,-pan,.084,true);
      cues.push({at:start,kind:s.camera==='detail'?'noir / close paper pass':'noir / portrait resolve',shotId:s.id});
    }else if(start){
      add(start-.34,.54,-.055,.23,false);
      add(start-.075,.32,.14,.106,true);
      cues.push({at:start,kind:'paper cut / low pulse',shotId:s.id});
    }
    seq.push(start);
    start+=s.seconds;
  }
  const foley=makeWav(n,t=>{
    const i=Math.round(t*rate),f=smooth(t,.23)*smooth(total-t,.34);
    return [f*left[i],f*right[i]];
  });
  const score=noir?noirScore(n,total,seq,shots):makeWav(n,t=>{
    const fade=smooth(t,.13)*smooth(total-t,.67);
    const swell=(.46+.33*sin(t*1.6-.41)+.18*sin(t*3.18));
    let pulse=0, shimmer=0;
    for(const start of seq){
      const d=t-start;
      if(d<0||d>4.5)continue;
      pulse+=.156*burst(d,1.52,.053)*sin(tau*(51.91*d+.91*(1-Math.exp(-11*d))));
      pulse+=.057*burst(d,1.70,.049)*sin(tau*d*103.86);
      const dt=d-.13;
      if(dt>0)shimmer+=burst(dt,3.8,.18)*(.018*sin(tau*dt*311.08)+.012*sin(tau*dt*466.16+.2)+.004*sin(tau*dt*937.35));
    }
    const beat=t%1.5;
    const beat2=(t+.755)%1.5;
    const click=.065*burst(beat,.82,.025)*sin(tau*beat*77.78)+.035*burst(beat2,.58,.032)*sin(tau*beat2*103.83);
    const low=.056*sin(tau*51.915*t)+.035*sin(tau*103.82*t)+.015*sin(tau*155.563*t);
    const pad=(v)=>.042*sin(tau*t*155.56+.2*sin(t*.71+v))+.028*sin(tau*t*233.08+.36*sin(t*1.34+v));
    const base=low*(.67+.33*swell)+pulse+click;
    return [fade*(base+swell*pad(0)+shimmer),fade*(base+swell*pad(1.38)+.92*shimmer)];
  });
  await Promise.all([fs.writeFile(job+'/score.wav',score),fs.writeFile(job+'/foley.wav',foley)]);
  return [{at:0,kind:noir?'noir / felt and sub':'sub pulse / falling paper'},...cues.sort((a,b)=>a.at-b.at)];
}
export async function soundtrack(job,p){
 const starts=new Map();let total=0;for(const x of p.shots){if(!starts.has(x.kind))starts.set(x.kind,total);total+=x.seconds;}
 if(p.shots.length&&p.shots.every(x=>x.kind==='cash'))return cashBed(job,p.shots,total);
 if(p.shots.length&&p.shots.every(x=>x.kind==='wheat')){
  const onTouch=p.shots.findIndex(x=>x.camera==='touch'), touch=onTouch<0?2.45:p.shots.slice(0,onTouch).reduce((a,s)=>a+s.seconds,0);
  const onFace=p.shots.findIndex(x=>x.camera==='reaction'), face=onFace<0?4.7:p.shots.slice(0,onFace).reduce((a,s)=>a+s.seconds,0);
  const rnd=seeded();let air=0,low=0,slow=0,ripple=0;
  const wind=makeWav(Math.round(total*rate),t=>{
   const x=rnd();air=air*.902+x*.098;low=low*.986+x*.014;slow=slow*.998+x*.002;
   ripple=.71*ripple+.29*(x-air);
   const enter=smooth(t,.23)*smooth(total-t,.60);
   const wave=.44+.28*Math.sin(t*.94-.46)+.11*Math.sin(t*2.7+.23);
   const pass1=burst(t-1.08,2.2,.22),pass2=burst(t-touch+.29,2.25,.25),pass3=burst(t-face-.82,1.96,.29);
   const moving=(air-low)*(.21*wave+.15*pass1+.22*pass2+.14*pass3);
   const brushed=burst(t-touch-.30,.58,.04)+.72*burst(t-touch-.82,.89,.06)+.62*burst(t-touch-1.41,.63,.03);
   const straw=ripple*(.10*wave+.103*pass1+.16*pass2+.091*pass3+.18*brushed)*(.66+.34*Math.sin(t*6.8)**2);
   const y=(low-slow)*.29*wave+slow*.53;
   const pan=.28*Math.sin(t*.86-.26);
   return [enter*(y+moving*(1+pan)+straw*(1-pan)),enter*(y+moving*(1-pan)+straw*(1+pan))];
  });
  const score=makeWav(Math.round(total*rate),t=>{
   const f=smooth(t,.54)*smooth(total-t,.95);
   const p=(n,a,at,offset)=>t>at?a*burst(t-at,2.65,.035)*(Math.sin(tau*(t-at)*n+offset)+.17*Math.sin(tau*(t-at)*n*2.003)+.075*Math.sin(tau*(t-at)*n*3.017)*Math.exp(-(t-at)*5)):0;
   const seq=[[293.66,.046,.73],[440,.035,1.66],[523.25,.04,2.94],[659.25,.036,4.47],[587.33,.034,5.84],[440,.031,total-.97]];
   const notes=offset=>seq.reduce((v,[n,a,at])=>v+p(n,a,at,offset),0);
   const held=.019*(.63*Math.sin(tau*t*146.832)+.37*Math.sin(tau*t*220.002))*Math.sin(t*.62)**2;
   const warmth=held*(1-.82*burst(t-touch+.41,3.8,.44));
   const lift=p(523.25,.031,face+1.02,0)+p(659.25,.018,face+1.22,.10);
   const scoreDuck=1-.78*burst(t-touch+.42,3.6,.47);
   return [f*(notes(0)*scoreDuck+warmth+lift),f*(notes(.14)*.96*scoreDuck+warmth+lift*.91)];
  });
  await fs.writeFile(job+'/score.wav',score);await fs.writeFile(job+'/foley.wav',wind);
  return [{at:0,kind:'field-wind'},{at:touch-.19,kind:'pre-lap breeze'},{at:touch+.30,kind:'fingers brushing awns'},{at:face+1.02,kind:'theme returns'}];
 }
 const m=starts.get('macro'), h=starts.get('hero'), r=starts.get('paper'), t=starts.get('title');
 const notes=[36.71,43.65,32.7,36.71];
 const score=makeWav(Math.round(total*rate),x=>{
  const silence=r===undefined?1:1-.9*burst(x-r+.17,.52,.06);
  const a=smooth(x-.34,1.04)*smooth(total-x,.8)*silence;
  const n=notes[Math.floor(x/3.5)%4];
  const swell=(.55+.45*Math.sin(tau*x*.33));
  const pad=.047*Math.sin(tau*x*n)+.016*Math.sin(tau*x*n*2.002)+.019*Math.sin(tau*x*n*3.017)*swell;
  const tone=(theta)=>.028*Math.sin(tau*x*n*4.499+Math.sin(x*.48+theta)*.8)*swell;
  const pulse=.027*Math.sin(tau*x*n*1.5)*Math.exp(-((x+.1)%1.2)*6);
  return [a*(pad+pulse+tone(0)),a*(pad+pulse+tone(1.3))];
 });
 const n=seeded();let low=0;
 const cues=[...(m===undefined?[]:[{at:m+.06,kind:'printer'},{at:m+.91,kind:'printer'},{at:m+1.80,kind:'click'}]),...(h===undefined?[]:[{at:h+.25,kind:'hiss'}]),...(r===undefined?[]:[{at:Math.max(0,r-.11),kind:'paper'},{at:r+.39,kind:'click'}]),...(t===undefined?[]:[{at:t+.32,kind:'title'}])];
 const sfx=makeWav(Math.round(total*rate),x=>{
  const v=n();low=.974*low+.026*v;
  const high=v-low;
  let y=low*.027,z=high*.005;
  for(const cue of cues){
   const u=x-cue.at;if(u<0)continue;
   if(cue.kind==='printer')y+=burst(u,.77,.009)*(.19*Math.sin(tau*u*95+.51*Math.sin(u*840))*.54+.13*high*Math.abs(Math.sin(u*257)));
   if(cue.kind==='click')y+=burst(u,.17,.002)*(.31*high+.16*Math.sin(u*5400));
   if(cue.kind==='hiss')z+=burst(u,.85,.25)*.10*high;
   if(cue.kind==='paper')y+=burst(u,.78,.004)*(.37*high*(.3+.7*Math.abs(Math.sin(u*u*131)))+.14*Math.sin(u*810));
   if(cue.kind==='title')y+=burst(u,1.24,.006)*(.39*Math.sin(tau*(49*u+3.1*(1-Math.exp(-7*u))))+.091*high*Math.exp(-u*12))+.03*burst(u,1.7,.06)*Math.sin(tau*190*u);
  }
  return [y+z,y-z*.75];
 });
 await fs.writeFile(job+'/score.wav',score);
 await fs.writeFile(job+'/foley.wav',sfx);
 return cues;
}
