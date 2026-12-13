import fs from 'node:fs/promises';
import {synthesizeFish} from '../../studio/fish-voice.mjs';
import {fileURLToPath} from 'node:url';
const j=JSON.parse(await fs.readFile(new URL('cue.json',import.meta.url),'utf8'));
const dest=new URL('voice/continuous.wav',import.meta.url);
if(!await fs.stat(dest).then(x=>x.isFile()&&x.size>44,()=>false)){
 const text=j.voices.map(q=>q.text).join('\n\n');
 try{const a=await synthesizeFish({text,speed:.98,cacheDir:fileURLToPath(new URL('cache',import.meta.url)),timeoutMs:55000});
 await fs.writeFile(dest,a.buffer,{flag:'wx',mode:0o600});console.log(text.length,a.duration,a.sampleRate,a.model)}
 catch(e){console.error(e.code,e.status??'');process.exitCode=1}
}
