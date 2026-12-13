import fs from 'node:fs/promises';
const palette={amber:['17262C','FDCA89','DD7F42','F7E5CB'],ice:['152231','87DDFF','5297DD','E4F0EA'],lime:['202819','CEE887','8FA73C','F3ECD1']};
function safe(s){return String(s).replace(/[{}\\\r\n]/g,' ').replace(/, /g,', ').trim();}
const range=(t)=>{let c=Math.round(t*100),s=Math.floor(c/100),m=Math.floor(s/60),h=Math.floor(m/60);return h+':'+String(m%60).padStart(2,'0')+':'+String(s%60).padStart(2,'0')+'.'+String(c%100).padStart(2,'0');};
function rgb(s){return s.slice(4,6)+s.slice(2,4)+s.slice(0,2);}
export async function cards(cfg,dir){
 const {width:w,height:h}=cfg, end=cfg.seconds,[dark,hilite,edge,paper]=palette[cfg.palette];
 const S=w/432,x=v=>Math.round(v*S),y=v=>Math.round(v*h/768);
 const header=`[Script Info]
ScriptType: v4.00+
PlayResX: ${w}
PlayResY: ${h}
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,Arial,${x(26)},&H00EFE7D9,&H000000FF,&H00182120,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
`;
 const q=(layer,start,finish,t)=>'Dialogue: '+layer+','+range(start)+','+range(finish)+',Base,,0,0,0,,'+t;
 const draw=(pts,color,opt='')=>'{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H'+rgb(color)+'&'+opt+'\\p1}m '+pts.map(([a,b])=>x(a)+' '+y(b)).join(' l ')+'{\\p0}';
 const box=(a,b,c,d,color,opt='')=>draw([[a,b],[c,b],[c,d],[a,d]],color,opt);
 const tx=(a,b,n,col,val,opt='')=>'{\\an7\\pos('+x(a)+','+y(b)+')\\fs'+x(n)+'\\1c&H'+rgb(col)+'&'+opt+'}'+safe(val);
 const lines=[q(0,0,end,box(0,0,432,768,dark))];
 if(cfg.kind==='paper'){
    const points=[[37,87],[386,87],[388,644],[375,635],[361,654],[349,639],[337,658],[322,641],[309,660],[290,642],[271,657],[257,647],[238,663],[227,645],[208,665],[191,650],[173,660],[160,645],[149,661],[133,648],[121,665],[102,647],[88,664],[73,648],[58,657],[41,647]];
    lines.push(q(1,0,end,draw(points,paper,'\\fad(160,0)')),q(4,.05,end,box(64,235,365,237,edge)),q(4,.05,end,box(64,497,365,499,edge)));
    lines.push(q(5,.16,end,tx(64,125,19,dark,'M I D A S  /  L O G','\\b1\\fad(170,0)')),q(5,.30,end,tx(64,178,11,dark,'FIELD ENTRY    /    COPY 01','\\fsp1\\fad(150,0)')));
    lines.push(q(5,.38,end,tx(60,283,cfg.text.length>11?39:65,dark,cfg.text,'\\b1\\fsp-1\\fad(200,0)')),q(5,.55,end,tx(64,397,19,dark,'ЗАПИСЬ ИЗ ЗАВТРА','\\b1\\fad(190,0)')));
    for(let i=0;i<42;i++){let p=64+i*6.8;lines.push(q(4,.47,end,box(p,534,p+(i%3===0?4:2),584,dark,'\\fad(180,0)')));}
    lines.push(q(5,Math.min(.6,end-.07),end,tx(66,603,11,dark,'03   /   17   /   M I D A S')));
 }else{
    const fly=Math.min(295,Math.floor(end*550));
    lines.push(q(1,0,end,box(0,0,432,768,dark)));
    lines.push(q(2,0,end,box(29,34,403,36,edge)),q(2,0,end,box(29,724,403,726,edge)));
    lines.push(q(3,0,end,box(29,34,31,105,edge)),q(3,0,end,box(401,653,403,726,edge)));
    lines.push(q(3,0,end,box(46,497,386,500,edge)));
    lines.push(q(4,0,end,tx(49,56,12,hilite,'MIDAS     /     STUDIO','\\fsp1')));
    lines.push(q(4,.20,end,tx(49,674,12,hilite,'TRANSMISSION      /      03:17','\\fsp0.7\\fad(180,0)')));
    const title=cfg.text.toUpperCase();
    const font=Math.min(105,Math.floor(565/title.length));
    lines.push(q(5,0,end,'{\\an5\\move('+x(215)+','+y(469)+','+x(215)+','+y(368)+',0,'+fly+')\\fs'+x(font)+'\\1c&H'+rgb(paper)+'&\\fad(210,0)\\b1\\fsp-2}'+safe(title)));
    lines.push(q(5,.39,end,'{\\an8\\pos('+x(216)+','+y(448)+')\\fs'+x(17)+'\\1c&H'+rgb(hilite)+'&\\fad(230,0)\\fsp1.8}'+safe(cfg.secondary||'ЧЕК ИЗ ЗАВТРА')));
 }
 await fs.writeFile(dir+'/graphic.ass',header+lines.join('\n')+'\n');
 return {background:dark};
}
