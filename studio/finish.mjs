import fs from 'node:fs/promises';
// Decorative finish applied to the tracked render, not painted into the editable 3D source.
export const finishes=['natural','indigo-print'];
export const defaultWheatFinish={finish:'indigo-print',texture:35};
const curve="curves=all='0/0.002 0.12/0.092 0.36/0.339 0.68/0.704 0.91/0.911 1/0.99'";
const tone="colorbalance=rs=-0.08:gs=0.012:bs=0.11:rm=-0.015:gm=0:bm=0.018:rh=0.018:gh=0.008:bh=-0.026:pl=0";
function pam(w,h,amount){
 const header=Buffer.from('P7\nWIDTH '+w+'\nHEIGHT '+h+'\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n');
 const body=Buffer.alloc(w*h*4);
 const pitch=5.1*w/720,warm=amount/100,rot=.37;
 const fract=x=>x-Math.floor(x);
 const cs=Math.cos(rot),sn=Math.sin(rot);
 const ss=.82*w/720;
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const u=(fract((x*cs-y*sn)/pitch+.25)-.5)*pitch;
  const v=(fract((x*sn+y*cs)/pitch)-.5)*pitch;
  const edge=Math.max(0,Math.min(1,(ss+.52-Math.hypot(u,v))/.86));
  const rough=.88+.16*Math.sin(x*11.83+y*4.89);
  const a=Math.round((edge*91*rough+2)*warm);
  const i=(y*w+x)*4;body[i]=12;body[i+1]=20;body[i+2]=52;body[i+3]=a;
 }
 return Buffer.concat([header,body]);
}
export async function makeFinish(work,{width,height,finish,texture},inFilters='null'){
 if(finish!=='indigo-print')return {inputs:[],filters:['-vf',inFilters]};
 const strength=Number.isInteger(texture)?texture:35;
 const grade='[0:v]'+inFilters+','+tone+','+curve+',format=yuv420p';
 if(strength===0)return {inputs:[],filters:['-vf',grade.split(']')[1]]};
 await fs.writeFile(work+'/print.pam',pam(width,height,strength));
 return {inputs:['-i','print.pam'],filters:['-filter_complex_threads','2','-filter_complex',grade+'[paint];[paint][1:v]overlay=eof_action=repeat:shortest=0,format=yuv420p[finished]','-map','[finished]']};
}
