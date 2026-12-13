import fs from 'node:fs/promises';
import {spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {buildShotcut} from '../../studio/shotcut.mjs';
const root=path.dirname(fileURLToPath(import.meta.url));
const p=path.join(root,'editor'), media=path.join(p,'Media'),d=n=>path.join(root,'delivery',n);
await fs.mkdir(media,{recursive:true});
const run=(bin,args)=>{const a=spawnSync(bin,args,{encoding:'utf8'});assert.equal(a.status,0,bin+': '+a.stderr);return a.stdout};
const ff=['-nostdin','-v','error','-y'];
const sounds=['Narration','Music-ducked','Foley-ducked'];
for(const s of sounds){
 run('ffmpeg',[...ff,'-i',d(s+'.wav'),'-c:a','flac','-compression_level','5',path.join(media,s+'.flac')]);
}
const durations=[11500,13500,10000],starts=[0,11.5,25];
const names=['A-Phone','B-Tape','C-Return'];
const preview=new Map();
for(const [i,n] of names.entries()){
 const dest=path.join(media,n+'.mp4');
 run('ffmpeg',[...ff,'-ss',String(starts[i]),'-threads','2','-i',d('picture.mp4'),'-an','-frames:v',String(Math.round(durations[i]*30/1000)),'-c:v','libx264','-preset','veryfast','-threads','2','-b:v','2950k','-maxrate','3200k','-bufsize','3000k','-pix_fmt','yuv420p',dest]);
 const v=JSON.parse(run('ffprobe',['-v','error','-select_streams','v','-show_entries','stream=avg_frame_rate,nb_frames,width,height,index','-of','json','-i',dest])).streams[0];
 assert.equal(v.width,1080);assert.equal(v.height,1920);assert.equal(v.avg_frame_rate,'30/1');assert.equal(Number(v.nb_frames),Math.round(durations[i]*30/1000));
 preview.set(n,{assetId:n,file:'Media/'+n+'.mp4',durationMs:durations[i],video:{index:v.index,width:v.width,height:v.height}});
}
const assets=[...preview.values(),...sounds.map(s=>({assetId:s,file:'Media/'+s+'.flac',durationMs:35000,audio:{index:0}}))];
const t={revision:0,clips:names.map((n,i)=>({assetId:n,inMs:0,outMs:durations[i],gain:0,framing:'fit'})),captions:[],music:{assetId:'Music-ducked',gain:1},soundEffects:['Narration','Foley-ducked'].map(n=>({assetId:n,atMs:0,inMs:0,durationMs:35000,gain:1}))};
const out=buildShotcut(t,{fps:30,aspect:'9:16',narrationIndices:[0],media:assets});
assert.equal(out.manifest.frames,1050);assert.equal(out.manifest.tracks.length,4);
await fs.writeFile(path.join(p,'Line-17.mlt'),out.xml);
await fs.writeFile(path.join(p,'README.txt'),`ЛИНИЯ 17 — вымышленное дело.\nРаспакуйте ZIP и откройте Line-17.mlt в Shotcut 26.11.15. Папка Media должна остаться здесь.\nТри визуальных блока записаны с графикой и субтитрами. Голос, музыка и звуковые эффекты лежат на отдельных дорожках. 1080×1920, 30 fps, 35 сек.\nЭто редактируемый монтаж, не исходники 3D-сцен или текстовых эффектов. Оригинальный видеофайл содержит дополнительный мастеринг звука.\nНе публиковалось автоматически.\n`);
console.log('Portable Shotcut project verified:',out.manifest.frames,'frames,',out.manifest.tracks.length,'tracks');
