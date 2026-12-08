#!/usr/bin/env node
// The skill's command line. A project is a HyperFrames project (index.html + shots.json + looks.js + sets/ + the
// engine in lib/ and vendor/); render it with `npx hyperframes`. This script does the rest:
//
//   node lpv.mjs new DIR [--title "My film"]     start a project from the template (copies the engine, runs npm i)
//   node lpv.mjs sync [DIR]                       after editing shots.json: durations and the narration clip in index.html
//   node lpv.mjs style [DIR]                      static style rules read from shots.json (instant, no browser)
//   node lpv.mjs check [DIR] [--only a,b] [--no-sweep] [--workers N]
//                                                 builds every shot in HyperFrames: clipping, floating props, measured
//                                                 framing, a per-frame clipping pass; saves one still per shot in qa/
//   node lpv.mjs still NAME@t[,t2...] [DIR]       stills of one shot at shot-local times -> qa/stills (1920x1080)
//   node lpv.mjs sheet who1,who2 [DIR]            the rig's character sheet of each look -> qa/sheet_WHO.png
//   node lpv.mjs engine [DIR]                     refresh the project's engine copy after updating the skill
//
// DIR defaults to the current folder. Render the film:  npx hyperframes render -o film.mp4 --workers 1   (in DIR)
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const SKILL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const TEMPLATE = path.join(SKILL, 'assets', 'template'), ENGINE = path.join(SKILL, 'assets', 'engine');
const FPS = 24, ANIMALS = new Set(['horse', 'deer', 'hen', 'cat', 'dog', 'owl', 'raven']);
const argv = process.argv.slice(2), cmd = argv[0];
const flag = (name, def = null) => { const i = argv.indexOf('--' + name); if (i < 0) return def; const v = argv[i + 1]; argv.splice(i, v !== undefined && !v.startsWith('--') ? 2 : 1); return v !== undefined && !v.startsWith('--') ? v : true; };
const die = (m) => { console.error(m); process.exit(1); };
const readSeq = (P) => JSON.parse(fs.readFileSync(path.join(P, 'shots.json'), 'utf8'));
const cp = (a, b) => fs.cpSync(a, b, { recursive: true, force: true });
const hf = (P, args, capture = false) => spawnSync('npx', ['--yes', 'hyperframes', ...args], { cwd: P, shell: true, encoding: 'utf8', stdio: capture ? ['ignore', 'pipe', 'pipe'] : 'inherit', maxBuffer: 1 << 28 });

function copyEngine(P) {
  for (const d of ['lib', 'vendor']) { fs.rmSync(path.join(P, d), { recursive: true, force: true }); cp(path.join(ENGINE, d), path.join(P, d)); }
  cp(path.join(TEMPLATE, 'lpv'), path.join(P, 'lpv'));
  for (const f of ['lpv-check.html', 'lpv-sheet.html']) fs.copyFileSync(path.join(TEMPLATE, f), path.join(P, f));
}

function sync(P, quiet = false) {
  const seq = readSeq(P), shots = seq.shots || [];
  if (!shots.length) die('shots.json has no shots');
  const dur = +(shots[shots.length - 1].end - shots[0].start).toFixed(3);
  const setDur = (file, d) => { const f = path.join(P, file); if (!fs.existsSync(f)) return;
    let s = fs.readFileSync(f, 'utf8'); s = s.replace(/(<[^>]*\bdata-lpv\b[^>]*\bdata-duration=")[^"]*(")/g, `$1${d}$2`); fs.writeFileSync(f, s); };
  setDur('index.html', dur); setDur('lpv-check.html', +(shots.length / FPS).toFixed(4));
  const f = path.join(P, 'index.html'); let s = fs.readFileSync(f, 'utf8');
  const has = seq.audio && fs.existsSync(path.join(P, seq.audio));
  const clip = has ? `<audio id="voice" src="${seq.audio.replace(/\\/g, '/')}" data-start="0" data-duration="${dur}" data-track-index="2"></audio>` : '';
  s = s.replace(/<!-- lpv:audio -->[\s\S]*?<!-- \/lpv:audio -->/, `<!-- lpv:audio -->${clip}<!-- /lpv:audio -->`); fs.writeFileSync(f, s);
  if (seq.audio && !has) console.log(`  note: shots.json names the narration "${seq.audio}" but the file is not there: the film has no sound yet`);
  if (!quiet) console.log(`  synced: ${shots.length} shots, ${dur} s` + (has ? `, narration ${seq.audio}` : ', no narration'));
  return { seq, dur };
}

// ------------------------------------------------------------ static style rules
// the names in the project's looks.js ITEMS (null when looks.js cannot be loaded here)
async function projectItems(P) {
  const f = path.join(P, 'looks.js'); if (!fs.existsSync(f)) return new Set();
  try { const m = await import(pathToFileURL(f).href + '?t=' + Date.now()); return new Set(Object.keys(m.ITEMS || {})); } catch (e) { return null; }
}
async function style(P) {
  const seq = readSeq(P), shots = seq.shots || [], fails = [], warns = [], own = await projectItems(P), stock = new Map(); let holding = 0;
  const F = (s, m) => fails.push(`FAIL ${s.scene || '?'}: ${m}`), Wn = (s, m) => warns.push(`WARN ${s.scene || '?'}: ${m}`);
  const names = shots.map((s) => s.scene);
  for (const n of new Set(names.filter((n, i) => names.indexOf(n) !== i))) fails.push(`FAIL duplicate scene name ${n}`);
  const est = (shot, c) => { const cam = shot.camera || {}, lens = cam.lens ?? 35, width = cam.width ?? 6, cy = (cam.center || [0, 0])[1];
    const d = c.at[1] - (cy - width * lens / 36); return d <= 0.05 ? null : (c.h ?? 1.6) / (d * (36 / lens) * (9 / 16)); };
  const labelled = {}; let prevEnd = null;
  for (const s of [...shots].sort((a, b) => (a.start || 0) - (b.start || 0))) {
    const dur = (s.end || 0) - (s.start || 0);
    if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(s.scene || '')) F(s, 'scene name must be letters / digits');
    if (!fs.existsSync(path.join(P, 'sets', `${s.set}.js`))) F(s, `set '${s.set}' has no sets/${s.set}.js`);
    if (prevEnd !== null && Math.abs(s.start - prevEnd) > 1e-3) F(s, `starts at ${s.start} but the previous shot ends at ${prevEnd} (gap or overlap)`);
    prevEnd = s.end;
    if (dur <= 0) { F(s, 'end is not after start'); continue; }
    if (dur < 1.2) Wn(s, `only ${dur.toFixed(2)} s long (a beat needs 1.5-3 s)`);
    if (dur > 6) Wn(s, `${dur.toFixed(2)} s long: split it into beats of 2-3 s`);
    if (!s.beat) Wn(s, 'no "beat" line (what the shot must say)');
    const cam = s.camera;
    if (!cam) { F(s, 'no camera'); continue; }
    if (Math.abs(cam.tilt || 0) > 2.5) F(s, `camera tilt ${cam.tilt} deg: the camera stays level (frontal stage)`);
    if (Math.abs(cam.facing || 0) > 12) F(s, `camera facing ${cam.facing} deg: the camera faces the set`);
    else if (Math.abs(cam.facing || 0) > 3) Wn(s, `camera facing ${cam.facing} deg: keep it frontal`);
    const lens = cam.lens ?? 35;
    if (!(lens >= 28 && lens <= 50)) F(s, `lens ${lens}: use 35 (groups) to 50 (close-ups)`);
    const mv = cam.move;
    if (!mv) F(s, 'no camera move: every shot moves slowly and constantly');
    else if (mv.type === 'truck') { const px = mv.pxPerSec || 0; if (!(px >= 5 && px <= 40)) Wn(s, `truck ${px} px/s (house speed 8-25)`); }
    else if (mv.type === 'push') { const r = mv.rate || 0; if (!(r >= 0.004 && r <= 0.03)) Wn(s, `push rate ${r} (house speed 0.0125)`); }
    else F(s, `camera move type '${mv.type}' (truck or push)`);
    const cast = s.cast || [], facing = cast.filter((c) => !ANIMALS.has(c.who) && !c.back && !c.pen);
    const center = cam.center || [0, 0], inFrame = [];
    for (const c of facing.filter((c) => c.at).map((c) => [est(s, c) || 0, c]).sort((a, b) => b[0] - a[0])) {
      const d = c[1].at[1] - (center[1] - (cam.width ?? 6) * lens / 36), half = d > 0 ? d * (36 / lens) / 2 : 0;
      if (d > 0 && Math.abs(c[1].at[0] - center[0]) < half + 0.2) inFrame.push([c[0], c[1].who]);
    }
    if (inFrame.length) {
      const big = inFrame[0][0], pc = (v) => (v * 100).toFixed(0);
      if (big < 0.33) F(s, `largest facing figure ${inFrame[0][1]} at about ${pc(big)} % of frame height (main characters 35-50 %, no wide shots)`);
      if (inFrame.length >= 2 && inFrame[1][0] < 0.25 && big > 1.5 * inFrame[1][0] && big < 0.9) F(s, `group shot: ${inFrame[1][1]} at ${pc(inFrame[1][0])} % behind ${inFrame[0][1]} at ${pc(big)} %`);
      if (inFrame.length >= 2 && lens <= 40 && big > 0.6) Wn(s, `group shot with ${inFrame[0][1]} at ${pc(big)} %: tight for a 35 mm group shot, check the still`);
    }
    const held = new Set();
    for (const c of cast) for (const h of [(c.o || {}).holds, ...(c.timed || []).map((k) => k.holds)]) for (const v of Object.values(h || {})) if (typeof v === 'string') held.add(v);
    if (held.size) holding++;
    if (own) for (const v of held) if (!own.has(v)) stock.set(v, [...(stock.get(v) || []), s.scene]);
    for (const c of cast) {
      const o = c.o || {}, who = c.who;
      if (ANIMALS.has(who) || c.back || c.pen) continue;
      if (!o.noBlink) F(s, `${who}: noBlink: true missing (automatic blinks double up and fall on cuts)`);
      const b = o.blinkAt;
      if (b === undefined || b === null) Wn(s, `${who}: no blinkAt (one controlled blink per shot)`);
      else if (Array.isArray(b)) F(s, `${who}: blinkAt is a list (exactly one blink per shot)`);
      else if (!(b >= 0 && b <= dur - 0.3)) F(s, `${who}: blinkAt ${b} outside [0, ${(dur - 0.3).toFixed(2)}] (never in the last 0.3 s)`);
      const ts = [o.turn || 0, ...(o.act || []).filter((k) => 'turn' in k).map((k) => k.turn)];
      if (ts.some((x, i) => i && ts[i - 1] * x < 0 && Math.min(Math.abs(ts[i - 1]), Math.abs(x)) > 0.02)) F(s, `${who}: head turn crosses front-on (${ts}): the ears pop`);
      const tilts = new Set((o.act || []).filter((k) => 'tilt' in k).map((k) => k.tilt));
      if (tilts.size > 2) Wn(s, `${who}: ${tilts.size} head tilt changes (head movements are rare)`);
      if (o.talk && !o.act) Wn(s, `${who}: talks with no act keys (automatic gestures ignore the words)`);
      const late = (o.act || []).map((k) => k.t || 0).filter((t) => t > dur - 0.3 && t > 0);
      if (late.length) Wn(s, `${who}: act key(s) at ${late} in the last 0.3 s (cuts land on holds)`);
      if ((c.h ?? 1.6) > 2.1) Wn(s, `${who}: h ${c.h} m (an adult is 1.5-1.75)`);
    }
    const lab = s.label;
    if (lab) {
      const lines = lab.lines || [];
      if (!(lines.length >= 1 && lines.length <= 2)) F(s, `label has ${lines.length} lines (a first name, a family name)`);
      if (lines.some((l) => l !== l.toLowerCase())) F(s, 'label is not lowercase');
      if (lines.some((l) => /\d/.test(l))) F(s, 'label has digits (a date belongs on a prop)');
      if (lines.some((l) => l.length > 16)) F(s, 'label line over 16 letters (a name, not a caption)');
      if (!lab.who) F(s, 'label has no "who"');
      else if (!cast.some((c) => c.who === lab.who)) F(s, `label introduces '${lab.who}', who is not in the shot`);
      else if (labelled[lab.who]) F(s, `label introduces '${lab.who}' again (already in ${labelled[lab.who]})`);
      else labelled[lab.who] = s.scene;
      for (const k of ['text', 'title', 'caption', 'date', 'place']) if (k in lab) F(s, `label has '${k}': on-screen text is only a name label`);
    }
    for (const k of ['title', 'caption', 'text', 'subtitle']) if (k in s) F(s, `shot has '${k}': no floating text (put it on a prop)`);
  }
  // variety: the share of the running time per place (a set, with its "place" option when it has one)
  const total = shots.reduce((t, x) => t + Math.max(0, (x.end || 0) - (x.start || 0)), 0), per = new Map();
  for (const x of shots) { const k = x.set + (x.place ? ':' + x.place : ''); per.set(k, (per.get(k) || 0) + Math.max(0, (x.end || 0) - (x.start || 0))); }
  const places = [...per].sort((p1, p2) => p2[1] - p1[1]);
  if (total > 45) for (const [k, t] of places) if (t > 0.25 * total) warns.push(`WARN place '${k}' holds ${(100 * t / total).toFixed(0)} % of the film: add places or zones (no place over about a quarter; SKILL.md rule 18)`);
  if (total > 120 && places.length < 6) warns.push(`WARN only ${places.length} places in a ${Math.round(total)} s film: list the places the script names and build them`);
  for (const [v, sc] of stock) warns.push(`WARN stock item '${v}' in ${sc.length} shot(s) (${sc.slice(0, 4).join(', ')}${sc.length > 4 ? ', ...' : ''}): draw this film's own in looks.js ITEMS (characters.md, held items)`);
  if (shots.length >= 8 && holding > 0.35 * shots.length) warns.push(`WARN ${holding} of ${shots.length} shots have a held item: empty hands are the default, an object appears when the beat is about it`);
  for (const l of [...fails, ...warns]) console.log(l);
  console.log('places: ' + places.map(([k, t]) => `${k} ${(100 * t / Math.max(total, 1e-6)).toFixed(0)}%`).join(', '));
  console.log(`style: ${shots.length} shots, ${fails.length} FAIL, ${warns.length} WARN`);
  return fails.length;
}

// ------------------------------------------------------------ the browser checks, through HyperFrames
function pngs(dir) { return fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => /\.png$/i.test(f)).sort() : []; }
function ready(P) {
  if (!fs.existsSync(path.join(P, 'node_modules', 'three', 'build', 'three.module.js'))) die(`three.js is not installed in ${P}: run  npm i  there`);
  if (!fs.existsSync(path.join(P, 'lib', 'shot.js'))) die(`${P} has no engine (lib/): run  node lpv.mjs engine "${P}"`);
}
function check(P) {
  ready(P);
  const only = flag('only'), noSweep = flag('no-sweep', false), workers = flag('workers', '1');
  const { seq } = sync(P, true), list = seq.shots.filter((s) => !only || String(only).split(',').includes(s.scene));
  if (!list.length) die('no shot matches --only');
  const qa = path.join(P, 'qa'), frames = path.join(qa, '_frames'); fs.mkdirSync(qa, { recursive: true }); fs.rmSync(frames, { recursive: true, force: true });
  const vf = path.join(qa, '_vars.json'); fs.writeFileSync(vf, JSON.stringify({ only: only || '', sweep: !noSweep }));
  console.log(`  checking ${list.length} shot(s) in HyperFrames (a few seconds per shot)...`);
  const r = hf(P, ['render', '-c', 'lpv-check.html', '--format', 'png-sequence', '-o', '"' + frames + '"', '--workers', String(workers), '--variables-file', '"' + vf + '"', '--end', (list.length / FPS).toFixed(4)], true);
  const out = (r.stdout || '') + (r.stderr || ''), lines = [...new Set(out.split(/\r?\n/).map((l) => (l.match(/LPV (.*)$/) || [])[1]).filter(Boolean))];
  const errs = lines.filter((l) => l.startsWith('ERROR')), seen = new Map();
  for (const l of lines) { const m = l.match(/^SHOT (\S+) (\S+)/); if (m) seen.set(m[1], m[2]); }
  const report = [];
  for (const s of list) {
    const st = seen.get(s.scene);
    report.push(`${st === 'ok' ? 'ok  ' : st ? 'WARN' : 'MISSING'} ${s.scene}`);
    for (const l of lines) if (l.startsWith(`  ${s.scene} `) && (st !== 'ok' || / LAYOUT /.test(l))) report.push('     ' + l.trim().slice(s.scene.length + 1));
  }
  for (const e of errs) report.push(e);
  // one still per shot, named by its place in the film and its scene
  const got = pngs(frames); let saved = 0;
  list.forEach((s, i) => { if (got[i]) { fs.copyFileSync(path.join(frames, got[i]), path.join(qa, `${String(seq.shots.indexOf(s)).padStart(3, '0')}_${s.scene}.png`)); saved++; } });
  fs.rmSync(frames, { recursive: true, force: true }); fs.rmSync(vf, { force: true });
  const bad = list.filter((s) => seen.get(s.scene) !== 'ok').map((s) => s.scene);
  report.push(bad.length || errs.length ? `CHECK: ${bad.length} shot(s) to look at: ${bad.join(', ')}` : `CHECK: all ${list.length} shots clean`);
  fs.writeFileSync(path.join(qa, 'report.txt'), report.join('\n') + '\n');
  const quiet = report.filter((l) => !/^     LAYOUT/.test(l) && !/^ok /.test(l));
  console.log(quiet.join('\n')); console.log(`  full report (with the framing of every shot): ${path.join(qa, 'report.txt')}; ${saved} stills in ${qa}`);
  if (r.status !== 0 && !seen.size) { console.log(out.split(/\r?\n/).slice(-25).join('\n')); die('hyperframes render failed'); }
  return bad.length + errs.length;
}
function still(P) {
  ready(P);
  const job = argv[1] || '', [name, times] = job.split('@'), seq = sync(P, true).seq, s = seq.shots.find((x) => x.scene === name);
  if (!s) die(`no shot named ${name} (usage: still NAME@1.5,2.0)`);
  const at = (times || String((s.end - s.start) / 2)).split(',').map((t) => (s.start - seq.shots[0].start + Math.min(+t, s.end - s.start - 1 / FPS)).toFixed(3)).join(',');
  const dir = path.join(P, 'qa', 'stills');
  const r = hf(P, ['snapshot', '--at', at, '--no-end', '--keep', '-o', '"' + dir + '"']);
  if (r.status !== 0) die('hyperframes snapshot failed');
}
function sheet(P) {
  ready(P);
  const who = (argv[1] || '').split(',').filter(Boolean); if (!who.length) die('usage: sheet who1,who2 [DIR]');
  const qa = path.join(P, 'qa'), frames = path.join(qa, '_sheet'); fs.mkdirSync(qa, { recursive: true }); fs.rmSync(frames, { recursive: true, force: true });
  const vf = path.join(qa, '_vars.json'); fs.writeFileSync(vf, JSON.stringify({ who: who.join(',') }));
  const r = hf(P, ['render', '-c', 'lpv-sheet.html', '--format', 'png-sequence', '-o', '"' + frames + '"', '--workers', '1', '--variables-file', '"' + vf + '"', '--end', (who.length / FPS).toFixed(4)], true);
  const got = pngs(frames);
  who.forEach((w, i) => { if (got[i]) { fs.copyFileSync(path.join(frames, got[i]), path.join(qa, `sheet_${w}.png`)); console.log('  ' + path.join(qa, `sheet_${w}.png`)); } });
  fs.rmSync(frames, { recursive: true, force: true }); fs.rmSync(vf, { force: true });
  if (!got.length) { console.log(((r.stdout || '') + (r.stderr || '')).split(/\r?\n/).slice(-25).join('\n')); die('hyperframes render failed'); }
}

// ------------------------------------------------------------ commands
const dirArg = (i) => path.resolve(argv[i] && !argv[i].startsWith('--') ? argv[i] : '.');
if (cmd === 'new') {
  const title = flag('title', ''), P = argv[1] ? path.resolve(argv[1]) : die('usage: new DIR [--title "My film"]');
  if (fs.existsSync(P) && fs.readdirSync(P).length && !flag('force', false)) die(`${P} exists and is not empty (add --force to copy into it)`);
  fs.mkdirSync(P, { recursive: true }); cp(TEMPLATE, P); copyEngine(P); fs.mkdirSync(path.join(P, 'audio'), { recursive: true });
  if (title) { const f = path.join(P, 'shots.json'), seq = readSeq(P); seq.title = title; seq.name = title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'film'; fs.writeFileSync(f, JSON.stringify(seq, null, 2)); }
  console.log('  npm i (three.js) ...'); const r = spawnSync('npm', ['i', '--no-audit', '--no-fund'], { cwd: P, shell: true, stdio: 'inherit' });
  if (r.status !== 0) console.log('  npm i failed: install Node.js 18+, then run  npm i  in the project');
  sync(P);
  console.log(`project created: ${P}\nnext (in that folder):\n  node "${path.join(SKILL, 'scripts', 'lpv.mjs')}" check\n  npx hyperframes render -o film.mp4 --workers 1`);
} else if (cmd === 'sync') sync(dirArg(1));
else if (cmd === 'engine') { const P = dirArg(1); copyEngine(P); console.log(`  engine refreshed in ${P}`); }
else if (cmd === 'style') process.exit((await style(dirArg(1))) ? 1 : 0);
else if (cmd === 'check') { const P = dirArg(1); const f = await style(P); const b = f ? 0 : check(P); if (f) console.log('fix the FAIL lines first: the browser checks did not run'); process.exit(f || b ? 1 : 0); }
else if (cmd === 'still') still(dirArg(2));
else if (cmd === 'sheet') sheet(dirArg(2));
else { console.log(fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\n').filter((l) => l.startsWith('//')).map((l) => l.slice(3)).join('\n')); process.exit(cmd ? 1 : 0); }
