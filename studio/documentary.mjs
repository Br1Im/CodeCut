import fs from 'node:fs/promises';
import path from 'node:path';
import {randomBytes} from 'node:crypto';
import {fishStatus,synthesizeFish} from './fish-voice.mjs';
const types=['reconstruction','map','evidence','archive','diagram','title'];
const str=(description)=>({type:'string',description});
const int=(description)=>({type:'integer',description});
const bool=(description)=>({type:'boolean',description});
const array=(items,maxItems)=>({type:'array',items,maxItems});
const o=(properties={},required=[])=>({type:'object',properties,required,additionalProperties:false});
const kind={type:'string',enum:types};
const safeId=(v)=>typeof v==='string'&&/^[a-z][a-z0-9-]{0,39}$/.test(v);
const fail=(s)=>{throw new Error(s)};
const tidy=(x,min,max,label)=>{
 if(typeof x!=='string')fail(label+' must be text.');
 const v=x.trim();
 if(v.length<min||v.length>max||/[\u0000-\u0008\u000b-\u001f]/u.test(v))fail(label+' has an invalid length or control characters.');
 return v;
};
const shot=o({
 id:str('Unique lowercase ID'),kind,durationMs:int('Planned shot duration 1–30 s'),narration:str('Exact voiceover, plain text'),
 visual:str('Visual direction: composition, motion and source/reconstruction'),sound:str('Music/foley/room tone cue'),
 sourceIds:array(str('Citation ID already in sources'),8),reconstruction:bool('True if staged, rendered or an illustrative reconstruction'),caption:str('Optional short title or label')
},['id','kind','durationMs','narration','visual','sound','sourceIds','reconstruction']);
const citation=o({id:str('Unique lowercase citation ID'),label:str('Human-readable name of source'),url:str('Public HTTPS source URL; stored as attribution, never fetched')},['id','label','url']);
const plan=o({title:str('Project title'),sources:array(citation,48),scenes:array(shot,24)},['title','sources','scenes']);
const selection=o({
 id:str('Storyboard shot ID'),videoAssetId:str('Inbox video assetId from list_media'),videoInMs:int('Optional start in the video asset, default 0'),
 voiceAssetId:str('Optional voice WAV/MP3 assetId from list_media')
},['id','videoAssetId']);
export function editorialPlan(brief){
 const title=tidy(brief.title,1,100,'Title');const lookup=new Map();
 for(const x of brief.sources){
  if(!safeId(x.id)||lookup.has(x.id))fail('Duplicate or invalid source ID: '+x.id);
  let u;try{u=new URL(tidy(x.url,12,1000,'Source URL'))}catch{fail('Source URL must be a public HTTPS link.')};
  if(u.protocol!=='https:'||u.username||u.password||!u.hostname.includes('.')||/^(\d+\.|\[)/.test(u.hostname)||u.hostname.endsWith('.local'))fail('Source URL must be a public HTTPS link.');
  lookup.set(x.id,{id:x.id,label:tidy(x.label,1,140,'Source name'),url:u.href});
 }
 if(!brief.scenes.length)fail('Add at least one scene.');
 const seen=new Set(),alerts=[];let cursor=0;
 const scenes=brief.scenes.map(x=>{
  if(!safeId(x.id)||seen.has(x.id))fail('Duplicate or invalid shot ID: '+x.id);
  seen.add(x.id);if(!types.includes(x.kind))fail(x.id+': unknown visual kind.');
  if(!Number.isSafeInteger(x.durationMs)||x.durationMs<1000||x.durationMs>30000)fail(x.id+': duration must be from 1000 to 30000 ms.');
  const narration=tidy(x.narration,0,500,x.id+' narration'),visual=tidy(x.visual,5,1200,x.id+' visual'),sound=tidy(x.sound,0,400,x.id+' sound');
  const sourceIds=[...new Set(x.sourceIds)];
  for(const id of sourceIds)if(!lookup.has(id))fail(x.id+': unknown source '+id);
  if(x.kind==='archive'&&x.reconstruction)fail(x.id+': reconstruction cannot be labelled archival.');
  if((x.kind==='archive'||narration)&&!sourceIds.length)fail(x.id+': add a reference for the narration or archive insert.');
  if(x.kind==='reconstruction'&&!x.reconstruction)fail(x.id+': mark reconstruction as true.');
  const words=narration.split(/\s+/u).filter(Boolean).length;
  if(words&&60000*words/x.durationMs>180)alerts.push(x.id+': fast narration; generate voice and check the measured duration.');
  if(x.kind==='archive')alerts.push(x.id+': verify the footage licence separately.');
  const item={id:x.id,kind:x.kind,atMs:cursor,endMs:cursor+x.durationMs,durationMs:x.durationMs,narration,visual,sound,sourceIds,reconstruction:x.reconstruction,caption:x.caption===undefined?'':tidy(x.caption,0,90,x.id+' caption')};cursor=item.endMs;return item;
 });
 return {title,plannedMs:cursor,sources:[...lookup.values()],scenes,alerts};
}
function textCues(words,from,to){
 const queue=words.split(/\s+/u).filter(Boolean),chunks=[];let buf='';
 for(const word of queue){
   if(buf&&(buf+' '+word).length>76){chunks.push(buf);buf='';}buf+=(buf?' ':'')+word;
 }
 if(buf)chunks.push(buf);
 const weight=chunks.reduce((a,x)=>a+x.length,0);let consumed=0;
 return chunks.map((text)=>{
  const startMs=from+Math.floor((to-from)*consumed/weight);consumed+=text.length;
  return {startMs,endMs:from+Math.floor((to-from)*consumed/weight),text};
 });
}
export async function assembleDocumentary(a,{source}){
 const p=editorialPlan(a.plan),used=new Map(),clips=[],captions=[],narration=[],timings=[];
 for(const x of a.assets){
  if(used.has(x.id)||!p.scenes.some(s=>s.id===x.id))fail('Unknown or repeated shot in assets: '+x.id);
  used.set(x.id,x);
 }
 let at=0;
 for(const s of p.scenes){
  const u=used.get(s.id); if(!u)fail(s.id+': missing video asset.');
  const v=await source(u.videoAssetId);if(!v.video)fail(s.id+': video required.');
  const start=u.videoInMs??0;
  if(!Number.isSafeInteger(start)||start<0||start>=v.durationMs)fail(s.id+': invalid video trim start.');
  const pause=s.narration?240:0;let voiceMs=0;
  if(s.narration&&u.voiceAssetId===undefined&&!a.allowSilentPreview)fail(s.id+': add narration audio or set allowSilentPreview.');
  if(u.voiceAssetId!==undefined){
   if(!s.narration)fail(s.id+': audio has no matching narration text.');
   const v=await source(u.voiceAssetId);if(!v.audio||v.video)fail(s.id+': use an audio-only narration asset.');
   voiceMs=v.durationMs;if(voiceMs>15000)fail(s.id+': voice clip longer than 15 s. Split into separate storyboard scenes.');
  }
  const exact=Math.max(s.durationMs,voiceMs+pause+210);
  if(exact>30000)fail(s.id+': split the shot or the narration (maximum 30 seconds).');
  if(start+exact>v.durationMs)fail(s.id+': video is too short for the chosen timing. Need '+exact+' ms, available '+(v.durationMs-start)+'.');
  clips.push({assetId:u.videoAssetId,inMs:start,outMs:start+exact,gain:0,grade:'natural',framing:'fill'});
  if(voiceMs)narration.push({assetId:u.voiceAssetId,atMs:at+pause,inMs:0,durationMs:voiceMs,gain:1});
  if(s.narration){
   const cues=textCues(s.narration,at+pause,at+Math.min(exact,Math.max(1000,pause+(voiceMs||exact-250))));
   if(s.reconstruction&&cues.length){
    cues[0].startMs=at;cues.at(-1).endMs=at+exact;
    for(const c of cues)c.text='РЕКОНСТРУКЦИЯ · '+c.text;
   }
   captions.push(...cues);
  } else if(s.caption||s.reconstruction)captions.push({startMs:at,endMs:at+exact,text:[s.reconstruction?'РЕКОНСТРУКЦИЯ':'',s.caption].filter(Boolean).join(' · ')});
  timings.push({id:s.id,atMs:at,endMs:at+exact,narrationMs:voiceMs});
  at+=exact;
 }
 return {project:p.title,plannedMs:p.plannedMs,durationMs:at,timings,sourceLedger:p.sources,alerts:p.alerts,clips,captions,narration};
}
export function attachDocumentary(ctx){
 const {tool,source,project,mutate,validate,inbox,keyPath,digest,scratch,app,music,soundEffect}=ctx;
 tool('doc_prompts','Read the production prompt pack for research, directing, 2D and Blender prompts, narration and final QA.',o(),async()=>{
  const text=await fs.readFile(path.join(app,'Documentary','PROMPTS.md'),'utf8');if(text.length>65000)fail('Prompt pack is too large');
  return {format:'markdown',text};
 },{read:true});
 tool('doc_shotlist','Validate a sourced documentary storyboard. Returns timed shots and pacing warnings, without calling any API or editing.',plan,async a=>editorialPlan(a),{read:true});
 tool('doc_assemble','Build a real timeline from sourced storyboard, Inbox shots and voice clips. Preview first. Applying replaces the current timeline in one undoable edit and requires current revision.',o({plan,assets:array(selection,24),allowSilentPreview:bool('Allow a silent timeline if narration is still missing'),music:{anyOf:[music,{type:'null'}]},soundEffects:array(soundEffect,12),apply:bool('Default false. True replaces timeline revision (undo supported).'),expectedRevision:int('Revision from get_timeline; required when apply=true')},['plan','assets']),async a=>{
  const compiled=await assembleDocumentary(a,{source}), p=await project();
  const {clips,captions,narration}=compiled;
  const soundEffects=[...narration,...(a.soundEffects??[])];
  if(soundEffects.length>12)fail('Voice and effects together have a 12-item limit. Render in chapters or provide pre-mixed footage.');
  const draft={clips,captions,music:a.music??null,soundEffects};
  const checked=await validate(draft);
  const result={...compiled,music:checked.music,soundEffects:checked.soundEffects,revision:p.revision,applied:false};
  if(!a.apply)return result;
  if(!Number.isSafeInteger(a.expectedRevision))fail('Supply expectedRevision from get_timeline.');
  const timeline=await mutate(a.expectedRevision,()=>draft);
  return {...result,applied:true,timeline};
 });
 tool('fish_voice_status','Check whether the Fish Audio free provider is configured, without making a network request or returning any key.',o(),async()=>fishStatus(),{read:true});
 tool('fish_voiceover','Generate a single Russian or multilingual narration segment with Fish Audio using only its free model. Sends only the supplied text and optional voice ID to Fish Audio. Writes a new WAV to Inbox. Never upgrades to a paid model.',o({text:str('Final narration text, up to 500 characters'),referenceId:str('Optional Fish voice ID the user is allowed to use'),confirmExternal:bool('Set true only when the user has authorized sending this text to Fish Audio')},['text','confirmExternal']),async a=>{
  if(a.confirmExternal!==true)fail('Sending text to Fish Audio needs explicit approval.');
  const text=tidy(a.text,1,500,'Voice text');
  const subs=await ctx.fixedDir(scratch,'fish-cache');
  const result=await synthesizeFish({text,referenceId:a.referenceId,cacheDir:subs});
  const name='fish-voice-'+randomBytes(8).toString('hex')+'.wav';
  await fs.writeFile(path.join(inbox,name),result.buffer,{flag:'wx',mode:0o600});
  return {assetId:digest(keyPath(name)),name,durationMs:Math.round(result.duration*1000),cached:result.cached,model:result.model,provider:result.provider};
 },{openWorld:true});
}
