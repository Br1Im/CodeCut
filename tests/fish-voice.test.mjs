// Run from the station studio directory with: node --test fish-voice.test.mjs
// All requests intercepted; test uses a mock token and a synthesized sine wave, no account.
import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fishStatus, synthesizeFish } from '../studio/fish-voice.mjs';
import { attachDocumentary } from '../studio/documentary.mjs';

const text = 'В шесть утра приборы замолчали.';
const key = 'fixture-token-not-a-real-key';
const cache = async t => {
  const temp = await mkdtemp(join(tmpdir(), 'codecut-fish-'));
  t.after(() => rm(temp, { recursive: true, force: true }));
  return temp;
};

function wave(streaming = false, rate = 44100) {
  const bytes = 2 * rate / 5;
  const b = Buffer.alloc(44 + bytes);
  b.write('RIFF', 0); b.writeUInt32LE(streaming ? 0xffffffff : b.length - 8, 4);
  b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(rate, 24); b.writeUInt32LE(rate * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34);
  b.write('data', 36); b.writeUInt32LE(streaming ? 0xffffffff : bytes, 40);
  for (let i=0; i < bytes/2; i++) b.writeInt16LE(Math.round(6000 * Math.sin(i*2*Math.PI*440/rate)), 44+i*2);
  return b;
}

test.beforeEach(() => {
  process.env.FISH_API_KEY = key;
  globalThis.fetch = () => { throw Error('Unexpected request'); };
});
test.afterEach(() => { delete process.env.FISH_API_KEY; });

test('status and preflight: no secrets, key optional until explicit synthesis', async () => {
  assert.equal(fishStatus().configured, true);
  assert(!JSON.stringify(fishStatus()).includes(key));
  for (const payload of [{text:'  '}, {text:'я'.repeat(501)}, {text,referenceId:'https://example.com'}, {text,speed:5}])
    await assert.rejects(synthesizeFish(payload), {code:'FISH_INPUT'});
  delete process.env.FISH_API_KEY;
  assert.equal(fishStatus().configured, false);
  await assert.rejects(synthesizeFish({text}), {code:'FISH_KEY'});
});

test('direct API contract, fixed free model, streamed WAV and no caller override', async () => {
  let request;
  globalThis.fetch = async (url, opts) => { request = {url,...opts}; return new Response(wave(true)); };
  const out = await synthesizeFish({text, speed:0.93, referenceId:'voice_id', model:'paid', apiKey:'ignored', endpoint:'https://evil.invalid'});
  assert.equal(request.url,'https://api.fish.audio/v1/tts');
  assert.equal(request.method,'POST');
  assert.equal(request.redirect,'error');
  assert.deepEqual(request.headers, {Authorization:'Bearer '+key,'Content-Type':'application/json',model:'s3-pro-free'});
  assert.deepEqual(JSON.parse(request.body),{text,reference_id:'voice_id',format:'wav',sample_rate:44100,latency:'normal',normalize:true,prosody:{speed:0.93}});
  assert.equal(out.duration,0.2); assert.equal(out.sampleRate,44100);
  assert.equal(out.channels,1); assert.equal(out.bytes, wave().length);
  assert.deepEqual(out.buffer,wave());
});

test('S3 streaming header at 24 kHz: repair exact pair only on a complete API response', async t => {
  const cacheDir = await cache(t);
  const fixture = wave(false,24000);
  fixture.writeUInt32LE(0xffffff24,4); fixture.writeUInt32LE(0xffffff00,40);
  assert.equal(fixture.subarray(0,44).toString('hex'),'5249464624ffffff57415645666d74201000000001000100c05d000080bb0000020010006461746100ffffff');
  let calls = 0;
  globalThis.fetch = async () => { calls++; return new Response(fixture); };
  const out = await synthesizeFish({text,cacheDir});
  assert.equal(out.sampleRate,24000); assert.equal(out.duration,0.2);
  assert.deepEqual(out.buffer,wave(false,24000));
  const [file] = await readdir(cacheDir);
  await writeFile(join(cacheDir,file),fixture);
  assert.equal((await synthesizeFish({text,cacheDir})).cached,false);
  assert.equal(calls,2);
  for (const pos of [4,40]) {
    const bad = Buffer.from(fixture); bad.writeUInt32LE(0xfffffe00,pos);
    globalThis.fetch = async () => new Response(bad);
    await assert.rejects(synthesizeFish({text}), {code:'FISH_AUDIO'});
  }
});

test('one request per take; isolated voice cache; partial writes and different keys miss', async t => {
  const cacheDir = await cache(t);
  let count = 0;
  globalThis.fetch = async () => { count++; return new Response(wave()); };
  await Promise.all([1,2,3].map(() => synthesizeFish({text,cacheDir})));
  assert.equal(count,1);
  const names = await readdir(cacheDir);
  assert.equal(names.length,1); assert.match(names[0],/^[0-9a-f]{64}\.wav$/);
  assert.equal((await synthesizeFish({text,cacheDir})).cached,true);
  await writeFile(join(cacheDir,names[0]),wave().subarray(0,200));
  assert.equal((await synthesizeFish({text,cacheDir})).cached,false);
  await synthesizeFish({text,cacheDir,referenceId:'another'});
  await synthesizeFish({text,cacheDir,speed:0.8});
  process.env.FISH_API_KEY = 'another-test-key';
  await synthesizeFish({text,cacheDir});
  assert.equal(count,5);
});

test('reject silent, unsupported, truncated, too large or non-audio data, never cache', async t => {
  const cacheDir = await cache(t);
  const silence = wave(); silence.fill(0,44);
  const invalid = wave(); invalid.writeUInt16LE(8,34);
  for (const bad of [silence, invalid, wave().subarray(0,400), '{"error":"oops"}']) {
    globalThis.fetch = async () => new Response(bad);
    await assert.rejects(synthesizeFish({text,cacheDir}),{code:'FISH_AUDIO'});
  }
  globalThis.fetch = async () => new Response('body',{headers:{'content-length':'160000000'}});
  await assert.rejects(synthesizeFish({text,cacheDir}),{code:'FISH_SIZE'});
  assert.deepEqual(await readdir(cacheDir),[]);
});

test('no paid fallback, no body leakage or implicit retry for other HTTP errors', async () => {
  for (const status of [301,400,401,402,403,422,503]) {
    let count = 0;
    globalThis.fetch = async () => { count++; return new Response(key+' '+text,{status}); };
    await assert.rejects(synthesizeFish({text}),e=>e.code==='FISH_HTTP' && e.status===status && !e.message.includes(key) && !e.message.includes(text));
    assert.equal(count,1);
  }
  globalThis.fetch = async () => { throw new Error(key); };
  await assert.rejects(synthesizeFish({text}),e=>e.code==='FISH_NETWORK' && !e.message.includes(key));
});

test('request deadline cancels a hanging response', async () => {
  globalThis.fetch = async (_, {signal}) => new Promise((_,reject) => signal.addEventListener('abort', () => reject(signal.reason)));
  await assert.rejects(synthesizeFish({text,timeoutMs:30}), {code:'FISH_TIMEOUT'});
});

test('MCP documentary handlers: consent required, new playable WAV in Inbox, repeat from cache', async t => {
  const root = await cache(t), tools = {};
  attachDocumentary({
    tool:(name,description,schema,fn)=>{tools[name]=fn;}, inbox:root, scratch:root, fixedDir:join,
    keyPath:name=>name, digest:()=> 'fixture-asset'
  });
  let calls = 0, body;
  globalThis.fetch = async (_,options) => { calls++; body = JSON.parse(options.body); return new Response(wave()); };
  assert.equal((await tools.fish_voice_status()).configured,true);
  await assert.rejects(tools.fish_voiceover({text,confirmExternal:false}),/approval|confirm|consent/i);
  assert.equal(calls,0);
  const first = await tools.fish_voiceover({text,confirmExternal:true});
  assert.equal(first.durationMs,200); assert.equal(first.assetId,'fixture-asset');
  assert.equal(body.reference_id,undefined);
  assert.deepEqual(await readFile(join(root,first.name)),wave());
  const second = await tools.fish_voiceover({text,confirmExternal:true});
  assert.equal(second.cached,true); assert.notEqual(first.name,second.name);
  assert.equal(calls,1);
});

test('429 only: delayed retry on same model; respect long Retry-After without resending', async () => {
  const seen = [];
  globalThis.fetch = async (_,req) => {
    seen.push(req.headers.model);
    return seen.length === 1 ? new Response('',{status:429}) : new Response(wave());
  };
  const before = Date.now();
  await synthesizeFish({text});
  assert(Date.now()-before >= 980);
  assert.deepEqual(seen,['s3-pro-free','s3-pro-free']);
  let calls = 0;
  globalThis.fetch = async () => { calls++; return new Response('',{status:429,headers:{'Retry-After':'60'}}); };
  await assert.rejects(synthesizeFish({text}),e=>e.code==='FISH_RATE_LIMIT' && e.retryAfterMs>59000);
  await assert.rejects(synthesizeFish({text}),{code:'FISH_RATE_LIMIT'});
  assert.equal(calls,1);
});

