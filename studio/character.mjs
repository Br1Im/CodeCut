// Native turnarounds are separate jobs. Never add this module to the film cache key.
import fs from 'node:fs/promises';
import path from 'node:path';
export const framings=['bust','portrait','figure'];
export const lightModes=['studio','artwork','sunset'];
const artLabels={bust:'ПО ПОЯС',portrait:'ПОРТРЕТ',figure:'СИЛУЭТ',studio:'СТУДИЯ',artwork:'ОРИГИНАЛ',sunset:'ЗАКАТ'};
const angles=[0,45,90,180];
const viewNames=['Анфас','Три четверти','Профиль','Со спины'];
const viewFiles=angles.map(a=>'view-0'+a/45+'.png');
const wide=2132,high=860,w=512,h=672;
const bg='0x101D2D';
const text=(x,y,n,s,style='')=>'Dialogue: 0,0:00:00.00,0:00:05.00,Face,,0,0,0,,{\\pos('+x+','+y+')\\fs'+n+style+'}'+s;
function labels(j){
 const a=['[Script Info]','ScriptType: v4.00+','PlayResX: '+wide,'PlayResY: '+high,
 '[V4+ Styles]',
 'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
 'Style: Face,Arial,29,&H00DBF1FA,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,4,0,0,0,1',
 '[Events]','Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text'];
 const gold='\\1c&H86BBF8&',ice='\\1c&HDFC69D&';
 a.push(text(24,46,38,'MIDAS','\\b1\\fsp4'+gold),
        text(210,47,26,'CHARACTER    /    3D'+(j.sourceFrame?'     /     F'+String(j.sourceFrame).padStart(3,'0'):''),'\\fsp3'),
        text(wide-24,47,26,artLabels[j.framing]+'   •   '+artLabels[j.lighting]+'   /   ORTHO','\\an6\\fsp2'+ice));
 for(let i=0;i<4;i++){
  const x=24+i*524;
  a.push(text(x,808,25,'0'+(i+1),'\\b1'+gold),
         text(x+65,808,33,viewNames[i],'\\b1'),
         text(x+w-30,808,26,angles[i]+'°','\\an6'+ice));
 }
 return a.join('\n')+'\n';
}
async function composeSheet(j,stage,ffmpeg){
 const labelFile=path.join(stage,'sheet.ass');
 await fs.writeFile(labelFile,labels(j),{flag:'wx'});
 try{
  const filters=angles.map((_,i)=>'['+i+':v]pad=524:672:0:0:'+bg+'[p'+i+']');
  filters.push('[p0][p1][p2][p3]hstack=inputs=4,pad='+wide+':'+high+':24:92:'+bg+',ass=sheet.ass[out]');
  await ffmpeg([...viewFiles.flatMap(f=>['-i',f]),'-filter_complex',filters.join(';'),'-map','[out]','-frames:v','1','-threads','2','-q:v','2','-update','1','character.jpg']);
 }finally{await fs.unlink(labelFile).catch(()=>{});}
 const bytes=(await fs.stat(path.join(stage,'character.jpg'))).size;
 if(!bytes||bytes>1700000)throw Error('Unexpected character sheet size');
 if(j.turntable){
  // Five distinct views, then the three inner ones in reverse. This is a
  // turntable proof, not a claim that five stills are a finished animation.
  const graph='[0:v]scale=320:420:flags=lanczos,split[a][b];[b]trim=start_frame=1:end_frame=4,reverse,setpts=PTS-STARTPTS[back];[a][back]concat=n=2:v=1:a=0,split[c][d];[c]palettegen=stats_mode=full[p];[d][p]paletteuse=dither=bayer:bayer_scale=3[out]';
  await ffmpeg(['-framerate','3','-start_number','0','-i','view-%02d.png','-filter_complex',graph,'-map','[out]','-threads','2','-loop','0','turntable.gif']);
 }
}
function page(j,model){
 const caption=artLabels[j.framing]+' / '+artLabels[j.lighting];
 const views=model.views.map(s=>'<a href="'+s.file+'"><img src="'+s.file+'" alt="'+s.angle+'°">'+s.angle+'° · PNG</a>').join('');
 const gif=j.turntable?'<figure><img src="turntable.gif" alt="Пять ракурсов"><figcaption>Проверка силуэта · пять ракурсов</figcaption></figure>':'';
 return `<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MIDAS · Модель</title>
<style>body{background:#101d2d;color:#faf1db;margin:auto;max-width:1450px;padding:24px;font:16px/1.5 system-ui}a{color:#f8bb86}small{color:#9dc6df;letter-spacing:2px}h1{font-size:clamp(28px,5vw,55px);margin:8px 0}img{width:100%;display:block}nav{display:flex;flex-wrap:wrap;gap:20px;margin:12px 0 24px}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}figure{max-width:320px;margin:2em auto}figcaption{text-align:center}</style>
<small>MIDAS / CHARACTER LAB</small><h1>${caption}</h1>
<nav><a href="character.blend">Модель Blender</a><a href="character.jpg">Лист ракурсов</a><a href="render.json">Параметры</a>${j.turntable?'<a href="turntable.gif">Поворот · GIF</a>':''}</nav>
<a href="character.jpg"><img src="character.jpg" alt="Четыре ортографических ракурса"></a>
<p>Коллекция ${model.collection==='MASCOT'?'MASCOT':'HEROINE'} · ${model.meshes} мешей · ${model.views.length} камер. ${model.relitMaterials?'Чтобы вернуть исходные цвета, установите фактор Studio light в 0.':'Исходные материалы сохранены.'}</p>
<section>${views}</section>${gif}</html>`;
}

export async function makeCharacter({app,stage,tmp,j,source,lib,ff,bl,exec,ffBase,signal,read,put,update}){
 const options={cwd:stage,signal};
 const run=(script,config,onText)=>exec(bl,['-b','--factory-startup','--disable-autoexec','-t','4','--python-exit-code','1','--python',path.join(lib,script),'--',path.join(tmp,config)],{...options,onText});
 const spec=j.snapshot.shots[0],frames=source?.frames??24*spec.seconds,fps=source?.fps??24;
 if(!source&&spec.kind!=='cash'){
  await update({progress:4,currentShot:'character-build'});
  await put(path.join(tmp,'source.json'),{dir:tmp,width:720,height:1280,frames,fps:24,kind:spec.kind,palette:spec.palette,
   camera:'lookdev',lookdev:true,viewAngle:0,still:true,saveOnly:true,fastEngine:false});
  await run('heroine.py','source.json');
  source={file:path.join(tmp,'scene.blend')};
 }
 await update({progress:20,currentShot:'character-rig'});
 await put(path.join(tmp,'rig.json'),{dir:stage,source:source?.file,mascot:spec.kind==='cash',cashStyle:spec.cashStyle,sourceFrame:j.sourceFrame??1,frames,fps,width:w,height:h,framing:j.framing,lighting:j.lighting,turntable:j.turntable});
 await run('character.py','rig.json',line=>{
  const n=Number(line.match(/MIDAS_VIEW: (\d+)/)?.[1]);
  if(n)void update({progress:Math.round(22+(n-1)*65/(j.turntable?5:4)),currentShot:'character-view-'+n}).catch(()=>{});
 });
 const model=await read(path.join(tmp,'model.json'));
 const expected=j.turntable?[0,45,90,135,180]:angles;
 if(model.views?.length!==expected.length||model.views.some((v,i)=>v.angle!==expected[i]||v.file!=='view-0'+v.angle/45+'.png'))throw Error('Unexpected character views');
 const blend=path.join(stage,'character.blend');
 if(!(await fs.stat(blend)).size)throw Error('Missing isolated Blender model');
 await update({progress:90,currentShot:'character-sheet'});
 await composeSheet(j,stage,args=>exec(ff,[...ffBase,'-filter_complex_threads','2',...args],options));
 const review={sheet:'character.jpg',width:wide,height:high,sourceWidth:w,sourceHeight:h,angles,proof:j.turntable?'turntable.gif':undefined};
 const manifest={project:j.slug,revision:j.revision,jobId:j.jobId,kind:'character',shotId:j.shotId,sourceJobId:j.sourceJobId,
  sourceFrame:j.sourceFrame,cashStyle:spec.cashStyle,sourceFps:fps,source:j.sourceJobId?'cached-shot':'studio-model',asset:'character.blend',review,model};
 await put(path.join(stage,'render.json'),manifest);
 await fs.writeFile(path.join(stage,'index.html'),page(j,model),{flag:'wx'});
 for(const file of ['source.json','rig.json','scene.blend','model.json','preview.png'])await fs.unlink(path.join(tmp,file)).catch(()=>{});
 const sheet=path.join(stage,review.sheet);
 return {file:sheet,contactSheet:sheet,blend,board:path.join(stage,'index.html'),manifest:path.join(stage,'render.json'),
  resolution:wide+'x'+high,angles:expected,turntableFile:j.turntable?path.join(stage,'turntable.gif'):undefined};
}
