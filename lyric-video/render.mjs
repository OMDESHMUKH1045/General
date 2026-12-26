// usage: node render.mjs words.json song out.mp4 '{"title","artist","theme","cover","vertical"}' [--stills]
import { createRequire } from 'node:module';
import { execFileSync, spawn } from 'node:child_process';
import { once } from 'node:events';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const { chromium } = createRequire(import.meta.url)('playwright');

const [timing, song, out, metaJson, flag] = process.argv.slice(2);
const FPS = 30;
const data = { ...JSON.parse(fs.readFileSync(timing, 'utf8')), ...JSON.parse(metaJson) };
if (data.cover) {
  const ext = path.extname(data.cover).slice(1).toLowerCase().replace('jpg', 'jpeg');
  data.cover = `data:image/${ext};base64,${fs.readFileSync(data.cover, 'base64')}`;
}
const browser = await chromium.launch();
const open = async () => {
  const page = await browser.newPage({ viewport: data.vertical ? { width: 1080, height: 1920 } : { width: 1920, height: 1080 } });
  await page.goto('file://' + fileURLToPath(new URL('card.html', import.meta.url)));
  await page.evaluate(d => init(d), data);
  return page;
};
const frame = async (page, t) => {
  await page.evaluate(t => seek(t), t);
  return page.screenshot({ type: 'jpeg', quality: 95 });
};

if (flag === '--stills') {
  const page = await open();
  const words = data.lines.flat();
  for (const [i, q] of [0.08, 0.4, 0.75].entries()) {
    const w = words[Math.floor(q * words.length)];
    const file = out.replace(/\.mp4$/, `-still${i + 1}.jpg`);
    fs.writeFileSync(file, await frame(page, (w.start + w.end) / 2));
    console.log(file);
  }
} else {
  const total = Math.ceil(data.duration * FPS);
  const n = Math.min(Math.max(1, os.cpus().length), 6);
  const tmp = fs.mkdtempSync(path.join(path.dirname(out), '.parts-'));
  let done = 0;
  const parts = await Promise.all(Array.from({ length: n }, async (_, k) => {
    const from = Math.floor(total * k / n), to = Math.floor(total * (k + 1) / n);
    const file = path.join(tmp, `${k}.mp4`);
    const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', `${FPS}`, '-c:v', 'mjpeg', '-i', '-',
      '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p',
      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', file],
      { stdio: ['pipe', 'inherit', 'inherit'] });
    const closed = once(ff, 'close');
    const page = await open();
    for (let f = from; f < to; f++) {
      if (!ff.stdin.write(await frame(page, f / FPS))) await once(ff.stdin, 'drain');
      if (++done % 150 === 0) console.log(`${done}/${total} frames`);
    }
    ff.stdin.end();
    const [code] = await closed;
    if (code) throw new Error('ffmpeg failed');
    return file;
  }));
  const list = path.join(tmp, 'list.txt');
  fs.writeFileSync(list, parts.map(p => `file '${path.resolve(p)}'`).join('\n'));
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', list, '-i', song, '-map', '0:v', '-map', '1:a',
    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', out]);
  fs.rmSync(tmp, { recursive: true });
  console.log(out);
}
await browser.close();
