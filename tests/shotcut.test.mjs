// Run: node codecut-edit-11/shotcut.test.mjs. Uses only synthetic fixtures in
// a temporary workspace. No user media, network traffic, API keys or GUI.
import fs from 'node:fs/promises';
import {spawn,execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
import path from 'node:path';
import os from 'node:os';
import readline from 'node:readline';
import {fileURLToPath} from 'node:url';
import {setTimeout as wait} from 'node:timers/promises';
import {buildShotcut} from '../studio/shotcut.mjs';
const here=path.dirname(fileURLToPath(import.meta.url));
const root=await fs.mkdtemp(path.join(os.tmpdir(),'cc-edit-'));
const inbox=path.join(root,'Inbox');
const env={PATH:process.env.PATH};
for(const k of ['SystemRoot','WINDIR','TEMP','TMP'])if(process.env[k])env[k]=process.env[k];
const run=(exe,args,other={})=>execFileSync(exe,args,{env,timeout:60000,cwd:root,...other});
const ff=(...args)=>run('ffmpeg',['-hide_banner','-nostdin','-v','error','-threads','2',...args]);
const video={assetId:'v',file:'Media/тест A&B.mp4',durationMs:2000,video:{index:0,width:960,height:540}};
const audio={assetId:'a',file:'Media/narration.wav',durationMs:1000,audio:{index:0}};
const cuts=[{assetId:'v',inMs:150,outMs:563},{assetId:'v',inMs:333,outMs:746},{assetId:'v',inMs:1,outMs:414}];
let child;
try{
  for(const fps of [24,25,30,48,50,60]){
    const {manifest:m,xml}=buildShotcut({clips:cuts,music:{assetId:'a'},soundEffects:[{assetId:'a',atMs:100,durationMs:183}]},{media:[video,audio],fps});
    assert.equal(m.frames,Math.round(1239*fps/1000));
    assert.deepEqual(m.narrationIndices,[0]);
    assert.deepEqual(m.tracks.map(t=>t.role),['picture','narration','music']);
    const source=m.tracks[0].clips;
    assert.equal(source[0].inFrame,Math.round(.15*fps));
    assert.equal(source[1].atFrame,source[0].outFrame-source[0].inFrame+1);
    assert.equal(source[2].atFrame+source[2].frames,m.frames);
    assert.equal(m.tracks[2].clips[1].atFrame+m.tracks[2].clips[1].frames,m.frames);
    assert.match(xml,/тест A&amp;B\.mp4/);
    assert.doesNotMatch(xml,/transition\.rect/);
  }
  for(const file of ['../foo.mp4','http://foo.org/a.mp4','/tmp/file.mp4','Media/foo.mp4?x=1','.//x.mp4','X:\\x.mp4','foo.mlt','x%02d.mp4','NUL.mp4','x.mp4\n']){
    assert.throws(()=>buildShotcut({clips:cuts},{media:[{...video,file}]}),/filename/);
  }
  assert.throws(()=>buildShotcut({clips:cuts},{media:[video],motion:[{index:0,zoomFrom:200}]}),/zoomFrom/);
  await fs.mkdir(inbox);
  const fixture=path.join(here,'..','studio');
  const studio=path.join(root,'studio');
  await fs.cp(fixture,studio,{recursive:true});
  await fs.copyFile(path.join(here,'..','station.mjs'),path.join(root,'station.mjs'));
  await fs.copyFile(path.join(here,'..','studio','shotcut.mjs'),path.join(studio,'shotcut.mjs'));
  const v=path.join(inbox,'Клип A&B.mp4'),a=path.join(inbox,'fish-voice-fixture.wav'),e=path.join(inbox,'edge.mp4');
  ff('-f','lavfi','-i','color=c=red:s=320x180:r=30:d=0.5','-f','lavfi','-i','color=c=green:s=320x180:r=30:d=0.5',
    '-f','lavfi','-i','sine=frequency=550:duration=1:sample_rate=48000','-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0[v]',
    '-map','[v]','-map','2:a','-threads','2','-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-c:a','aac',v);
  ff('-f','lavfi','-i','sine=frequency=880:duration=1:sample_rate=48000','-c:a','pcm_s16le',a);
  ff('-f','lavfi','-i','color=c=black:s=960x540:r=30:d=2,drawbox=x=650:y=140:w=20:h=220:color=white:t=fill',
     '-threads','2','-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p',e);
  child=spawn(process.execPath,['station.mjs','stdio'],{cwd:root,env,stdio:['pipe','pipe','inherit']});
  let id=0;
  const lines=readline.createInterface({input:child.stdout})[Symbol.asyncIterator]();
  async function rpc(method,params){
    child.stdin.write(JSON.stringify({jsonrpc:'2.0',id:++id,method,params})+'\n');
    const line=await lines.next();
    assert(!line.done,'Server exited unexpectedly');
    const res=JSON.parse(line.value);assert.equal(res.id,id);assert(!res.error,res.error?.message);
    return res.result;
  }
  async function call(name,args={},failure){
    const res=await rpc('tools/call',{name,arguments:args});
    if(failure){assert(res.isError);assert.match(res.content[0].text,failure);return}
    assert(!res.isError,res.content[0]?.text);
    return JSON.parse(res.content[0].text);
  }
  async function render(exportId){
    const {jobId}=await call('shotcut_render',{exportId});
    let j;
    for(let i=0;i<420;i++){
      j=await call('render_status',{jobId});if(j.status!=='running')break;
      await wait(100);
    }
    assert.equal(j.status,'complete',JSON.stringify(j));assert(j.bytes>100);
    return j;
  }
  assert.equal((await rpc('initialize',{protocolVersion:'2025-03-26'})).serverInfo.version,'0.11.0');
  const {tools}=await rpc('tools/list',{});
  assert.equal(tools.filter(t=>/^shotcut_/.test(t.name)).length,3);
  const status=await call('shotcut_status');assert(status.canExport);
  const {media}=await call('list_media');
  const get=file=>media.find(m=>m.name===path.basename(file)).assetId;
  await call('shotcut_export',{expectedRevision:0},/empty/);
  await call('set_timeline',{expectedRevision:0,clips:[
    {assetId:get(v),inMs:500,outMs:1000,gain:0},{assetId:get(v),inMs:0,outMs:500,gain:0.45,grade:'noir',fadeInMs:100}],
    captions:[{startMs:150,endMs:720,text:'Тест & монтаж'}],
    soundEffects:[{assetId:get(a),atMs:100,durationMs:300,gain:.5},{assetId:get(a),atMs:600,durationMs:200,gain:.15},
       {assetId:get(a),atMs:700,durationMs:170,gain:.05}]});
  const args={expectedRevision:1,fps:30,narrationIndices:[0]};
  await call('shotcut_export',{expectedRevision:0},/changed/);
  await call('shotcut_export',{...args,name:'../bad'},/ASCII/);
  await call('shotcut_export',{...args,fps:29.97},/one of/);
  await call('shotcut_export',{...args,narrationIndices:[3]},/narration/);
  await call('shotcut_export',{...args,narrationIndices:[0,0]},/unique/);
  await call('shotcut_export',{...args,motion:[{index:0,filter:'bad'}]},/Unknown/);
  await call('shotcut_render',{exportId:'../bad.mlt'},/Unknown/);
  const out=await call('shotcut_export',args);
  assert.equal(out.frames,30);
  assert.deepEqual(out.tracks.map(t=>t.role),['picture','narration','fx','fx']);
  assert.match(out.warnings.join(' '),/grades.*fades.*SRT/);
  assert.match(await fs.readFile(out.srtPath,'utf8'),/00:00:00,150 --> 00:00:00,720\nТест & монтаж/);
  const proj=await fs.readFile(out.path,'utf8');
  assert.match(proj,/\.\.\/Inbox\/Клип A&amp;B\.mp4/);
  assert(!proj.includes(root));
  assert.equal(JSON.parse(await fs.readFile(out.manifestPath,'utf8')).tracks[0].clips[0].inFrame,15);
  assert.equal((await call('get_timeline')).revision,1);
  const mix=await call('set_timeline',{expectedRevision:1,clips:[{assetId:get(e)}],music:{assetId:get(a),gain:0.3}});
  const music=await call('shotcut_export',{expectedRevision:mix.revision,fps:60,aspect:'9:16'});
  assert.equal(music.tracks[1].clips,2);assert.equal(music.frames,120);assert.equal(music.srtPath,null);
  await call('set_timeline',{expectedRevision:2,clips:[{assetId:get(e),inMs:500,outMs:1500}]});
  const ease=await call('shotcut_export',{expectedRevision:3,motion:[{index:0,zoomFrom:1,zoomTo:1.75}]});
  assert.match(await fs.readFile(ease.path,'utf8'),/0c=0 0 1920 1080 1;29=-720 -405 3360 1890 1/);
  if(status.canRender){
    // Validate the actual user-facing GUI project, not just the snapshot.
    const decoded=run(status.renderer,['-silent','xml:'+out.path,'-consumer','null','real_time=-1','terminate_on_pause=1'],{timeout:30000});
    assert(decoded);
    // MLT's deep XML mode serializes the editable graph instead of a
    // top-level reference to the original .mlt. Check native keyframes,
    // trim boundaries, audio roles and gain survive deserialization.
    async function roundTrip(file,name){
      run(status.renderer,['-silent','xml:'+file,'-consumer','xml:'+name,'no_meta=1','store=shotcut'],{env:{...env,MLT_XML_DEEP:'1'}});
      return fs.readFile(path.join(root,name),'utf8');
    }
    const graph=await roundTrip(out.path,'multi.mlt');
    assert.match(graph,/name="shotcut:filter">audioGain</);assert.match(graph,/name="shotcut:audioRole">dialogue</);
    assert.match(graph,/name="shotcut:audioRole">sound-effects</);
    assert.match(graph,/producer="c0_0" in="15" out="29"/);
    assert.match(graph,/producer="c0_1" in="0" out="14"/);
    const native=await roundTrip(ease.path,'motion.mlt');
    assert.match(native,/name="shotcut:filter">affineSizePosition</);
    assert.match(native,/name="transition.rect">0c=0 0 1920 1080 1;29=-720 -405 3360 1890 1</);
    assert.match(native,/producer="c0_0" in="15" out="44"/);
    // User edits, even a malformed MLT, are NEVER sent as XML to the renderer.
    await fs.writeFile(out.path,'not XML');
    const job=await render(out.exportId);
    assert.equal(job.frames,30);assert.equal(job.engine,'MLT');
    assert.equal((await call('codecut_delivery_report',{jobId:job.jobId})).pass,true);
    assert.equal((await call('review_render',{jobId:job.jobId,timesMs:[120,730]})).jobId,job.jobId);
    const rgb=ff('-i',job.path,'-vf','scale=2:2','-pix_fmt','rgb24','-f','rawvideo','-');
    assert.equal(rgb.length,30*12);
    for(let i=0;i<30;i++)assert(i<15?rgb[i*12+1]>100&&rgb[i*12]<8:rgb[i*12]>180&&rgb[i*12+1]<8);
    const pcm=ff('-i',job.path,'-ac','1','-ar','48000','-f','f32le','-');
    const rms=(ms)=>{let sum=0;for(let s=0;s<1200;s++)sum+=pcm.readFloatLE((ms*48+s)*4)**2;return Math.sqrt(sum/1200)};
    assert(rms(40)<.001);assert(Math.abs(rms(180)-.0442)<.008);assert(rms(450)<.003);assert(Math.abs(rms(540)-.0398)<.009);assert(rms(725)>rms(540));
    const move=await render(ease.exportId);
    const edge=ff('-i',move.path,'-vf','crop=960:2:0:270','-pix_fmt','gray','-f','rawvideo','-');
    let err=0,last=0;
    for(let i=0;i<30;i++){
      let weight=0,moment=0;
      for(let x=0;x<960;x++){const s=edge[i*1920+x];weight+=s;moment+=s*(x+.5)}
      const center=moment/weight,expected=660+67.5*(1-Math.cos(i*Math.PI/29));
      assert(center>=last-.12);last=center;err=Math.max(err,Math.abs(center-expected));
    }
    assert(err<.8,'Motion curve error: '+err);
    console.log('MLT PASS: 30/30 exact reversed trims, 48 kHz stereo AAC, timed voice, gain, mute, overlapping FX, frame extraction + QC. Eased zoom max error:',err.toFixed(3),'px.');
    await fs.appendFile(e,Buffer.from([1]));
    await call('shotcut_render',{exportId:ease.exportId},/changed/i);
  }else console.log('No fixed MLT binary here: native render checks skipped.');
  if(process.platform!=='win32'){
    await fs.rename(path.join(root,'Export'),path.join(root,'Original'));
    await fs.symlink(path.join(root,'Original'),path.join(root,'Export'));
    await call('shotcut_export',{expectedRevision:3},/ordinary/);
  }
  console.log('PASS Shotcut station: MCP, safe local files, immutable snapshot IDs, stale media, all six frame grids, XML escaping, track roles, SRT, warnings, 60fps portrait export.');
}finally{
  child?.stdin.end();child?.kill();
  await fs.rm(root,{force:true,recursive:true});
}
