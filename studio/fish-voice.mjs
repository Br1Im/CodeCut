// CodeCut — Fish Audio developer/free tier. Node 18+, no third-party packages.
// https://docs.fish.audio/api-reference/endpoint/openapi-v1/text-to-speech
// https://docs.fish.audio/developer-guide/models-pricing/pricing-and-rate-limits
// Model is a HEADER. Omitting it risks using a paid model. Never retry under a different model.
import { createHmac, randomUUID } from 'node:crypto';
import { lstat, mkdir, readFile, rename, unlink, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

const provider = 'fish';
const model = 's3-pro-free';
const endpoint = 'https://api.fish.audio/v1/tts';
const MAX_BYTES = 16 * 1024 * 1024;
const MAX_CHARS = 500; // Local per-shot safety limit, not a claim about Fish's quota.
const apiKey = () => (process.env.FISH_API_KEY || '').trim();
const keyValid = key => /^[\x21-\x7e]{1,2048}$/.test(key);
const failure = (code, message, details = {}) => Object.assign(new Error(message), { code, ...details });

export function fishStatus() {
  return {
    provider, model, configured: keyValid(apiKey()), maxChars: MAX_CHARS,
    format: 'wav', paidFallback: false, keyVariable: 'FISH_API_KEY',
    usage: 'Free developer model: testing and prototyping, subject to fair use. No API connection is tested by this check.'
  };
}

// A streaming encoder may leave unknown lengths in the RIFF and data headers.
// Resolve them only after a fully received response, not for truncated cache files.
function inspectWav(buffer, cached = false) {
  const invalid = () => { throw failure('FISH_AUDIO', 'Expected a complete, audible 16-bit mono PCM WAV from Fish Audio.'); };
  const id = pos => buffer.toString('latin1', pos, pos + 4);
  const u32 = pos => buffer.readUInt32LE(pos);
  const u16 = pos => buffer.readUInt16LE(pos);
  const n = buffer.length;
  if (n < 44 || n > MAX_BYTES || id(0) !== 'RIFF' || id(8) !== 'WAVE') invalid();
  // Fish S3 streams 24 kHz voice with this exact pair of nonstandard placeholders.
  // Never treat arbitrary oversized lengths, partial pairs or cached files as streamed.
  const fishStreaming = !cached && u32(4) === 0xffffff24 && id(36) === 'data' && u32(40) === 0xffffff00;
  const unknown = size => !cached && (size === 0xffffffff || size === 0);
  if (fishStreaming || unknown(u32(4))) buffer.writeUInt32LE(n - 8, 4);
  if (u32(4) !== n - 8) invalid();
  let sampleRate, frames, pos = 12;
  while (pos + 8 <= n) {
    const tag = id(pos);
    let length = u32(pos + 4);
    pos += 8;
    if (tag === 'data' && (unknown(length) || (fishStreaming && pos === 44))) {
      length = n - pos;
      buffer.writeUInt32LE(length, pos - 4);
    }
    if (length > n - pos) invalid();
    if (tag === 'fmt ') {
      if (sampleRate || length < 16 || u16(pos) !== 1 || u16(pos+2) !== 1 ||
          u16(pos+12) !== 2 || u16(pos+14) !== 16) invalid();
      sampleRate = u32(pos+4);
      if (![8000,16000,24000,32000,44100].includes(sampleRate) || u32(pos+8) !== sampleRate * 2) invalid();
    } else if (tag === 'data') {
      if (frames || !sampleRate || length % 2 || length < sampleRate * 0.1) invalid();
      frames = length / 2;
      let min = 32767, max = -32768;
      for (let i = pos; i < pos + length && max - min < 32; i += 2) {
        const sample = buffer.readInt16LE(i);
        min = Math.min(min, sample); max = Math.max(max, sample);
      }
      if (max - min < 32) invalid();
    }
    pos += length + (length % 2);
  }
  if (pos !== n || !frames) invalid();
  return { provider, model, buffer, bytes: n, format: 'wav', channels: 1, sampleRate, duration: frames / sampleRate, cached };
}

async function readAudio(response) {
  const tooLarge = () => { throw failure('FISH_SIZE', 'Fish Audio response exceeded the per-shot size limit. Split the narration.'); };
  if (Number(response.headers.get('content-length')) > MAX_BYTES) tooLarge();
  if (!response.body) throw failure('FISH_AUDIO', 'Fish Audio returned no audio.');
  let size = 0;
  const chunks = [];
  for await (const chunk of response.body) {
    size += chunk.length;
    if (size > MAX_BYTES) tooLarge();
    chunks.push(chunk);
  }
  return inspectWav(Buffer.concat(chunks, size));
}

const httpMessages = {
  400: 'Check the voice ID and narration text.', 401: 'Check FISH_API_KEY.',
  402: 'Free synthesis unavailable for this account. No paid fallback was attempted.',
  403: 'Check key permissions, voice permissions and model availability.',
  422: 'Check the voice ID and synthesis parameters.',
  429: 'Fair-use or concurrency limit reached. Try later.'
};
let resumeAt = 0;
const rateLimit = ms => failure('FISH_RATE_LIMIT', 'Fish Audio: ' + httpMessages[429], { status: 429, retryAfterMs: ms });

async function requestVoice(key, body, timeoutMs) {
  const controller = new AbortController();
  const { signal } = controller;
  const deadline = Date.now() + timeoutMs;
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    for (let attempt = 0; ; attempt++) {
      const remaining = resumeAt - Date.now();
      if (remaining > 0) {
        if (remaining > 8000 || Date.now() + remaining >= deadline) throw rateLimit(remaining);
        await sleep(remaining, undefined, { signal });
      }
      const result = await fetch(endpoint, {
        method: 'POST', redirect: 'error', signal,
        headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json', model },
        body
      });
      if (result.status === 200) return await readAudio(result);
      // Never reproduce a service's response, request text, keys, or network error details.
      await result.body?.cancel().catch(() => {});
      const status = result.status;
      if (status !== 429) throw failure('FISH_HTTP', 'Fish Audio HTTP ' + status + '. ' +
        (httpMessages[status] || 'No audio was generated. Try later.'), { status });
      const value = result.headers.get('retry-after');
      const retryMs = value && /^\d+$/.test(value) ? Number(value) * 1000 : Date.parse(value) - Date.now();
      const wait = Math.max(1000 * (2 ** attempt) + Math.floor(Math.random() * 250), retryMs || 0);
      resumeAt = Date.now() + wait;
      if (attempt >= 2) throw rateLimit(wait);
    }
  } catch (error) {
    if (signal.aborted) throw failure('FISH_TIMEOUT', 'Fish Audio took too long. Retry this shot or shorten the narration.');
    if (error?.code?.startsWith?.('FISH_')) throw error;
    throw failure('FISH_NETWORK', 'Could not receive audio from Fish Audio. Check the connection.');
  } finally {
    clearTimeout(timer);
    controller.abort();
  }
}

async function perform(key, body, file, timeoutMs) {
  if (file) {
    try {
      const info = await lstat(file);
      if (info.isFile() && info.size <= MAX_BYTES) return inspectWav(await readFile(file), true);
    } catch { /* Missing, partial or invalid entries are cache misses. */ }
  }
  const audio = await requestVoice(key, body, timeoutMs);
  if (file) {
    const tmp = file + '.' + randomUUID() + '.tmp';
    try {
      await writeFile(tmp, audio.buffer, { flag: 'wx', mode: 0o600 });
      await rename(tmp, file);
    } catch {
      await unlink(tmp).catch(() => {});
      audio.cacheWarning = 'Could not persist the local audio cache.';
    }
  }
  return audio;
}

// Serialize different shots; coalesce simultaneous requests for the same take.
// The caller owns user consent, the trusted cache path and the final Inbox file.
const pending = new Map();
let queue = Promise.resolve();
export async function synthesizeFish({ text, referenceId, cacheDir, timeoutMs = 90000, speed = 1 } = {}) {
  const key = apiKey();
  if (!keyValid(key)) throw failure('FISH_KEY', 'Set FISH_API_KEY in the CodeCut process environment and restart CodeCut.');
  if (typeof text !== 'string' || !(text = text.trim()) || text.length > MAX_CHARS ||
      /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/u.test(text)) throw failure('FISH_INPUT', 'Supply 1–500 characters of narration.');
  if (referenceId != null && (typeof referenceId !== 'string' || !/^[a-zA-Z0-9_-]{1,128}$/.test(referenceId)))
    throw failure('FISH_INPUT', 'Use a Fish voice ID, not a URL.');
  if (!Number.isFinite(speed) || speed < 0.5 || speed > 2) throw failure('FISH_INPUT', 'Speed must be between 0.5 and 2.');
  if (!Number.isInteger(timeoutMs) || timeoutMs < 10 || timeoutMs > 300000)
    throw failure('FISH_INPUT', 'Use a timeout from 10 to 300000 milliseconds.');
  const body = JSON.stringify({ text, reference_id: referenceId ?? undefined, format: 'wav', sample_rate: 44100,
    latency: 'normal', normalize: true, prosody: { speed } });
  // Namespace private voice caches per key without storing the key or plaintext script.
  const hash = createHmac('sha256', key).update(model + '\n' + body).digest('hex');
  let file;
  if (cacheDir) {
    try {
      await mkdir(cacheDir, { recursive: true, mode: 0o700 });
      if (!(await lstat(cacheDir)).isDirectory()) throw new Error();
      file = join(cacheDir, hash + '.wav');
    } catch { throw failure('FISH_CACHE', 'The Fish cache directory is not available.'); }
  }
  const id = file || hash;
  if (pending.has(id)) {
    const audio = await pending.get(id);
    return { ...audio, buffer: Buffer.from(audio.buffer) };
  }
  if (pending.size >= 24) throw failure('FISH_QUEUE', 'Narration queue full. Finish the current batch before adding shots.');
  const task = queue.then(() => perform(key, body, file, timeoutMs));
  queue = task.then(() => {}, () => {});
  pending.set(id, task);
  try { return await task; } finally { pending.delete(id); }
}

