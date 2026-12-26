// ffgate.rs - the gate in front of ffmpeg and ffprobe (Windows). The same small program is ffmpeg.exe and ffprobe.exe of this folder.
//
// Put this folder first on PATH (scripts/bin/env.sh does it) and every "ffmpeg ..." of every shell and every Python script passes here. The gate
//   - finds the real program: the next one on PATH (or $VSR_REAL_FFMPEG / $VSR_REAL_FFPROBE);
//   - hands it the same arguments, pipes, folder and environment, and gives back its exit code. Nothing it says is changed;
//   - lets it start when the machine can carry it: some jobs always run (8 on a computer with 16 threads), more start as long as the processor is
//     under 90 %, 28 at most, 3 with little memory. Nothing is counted for a film camera: its load is seen like any other;
//   - knows three classes. first: one still, a stream copy, sound, two seconds of video, and what a waiting person ordered (cut, look). work: every
//     other job. back: background scans, two at once. A class starts only when nobody of a better class stands at the door (work waits 10 s for
//     that at most, back 20 s). ffprobe and an encoder that is fed through a pipe pass at once;
//   - lets the graphics card read the video of a long job (NVIDIA; "-hwaccel cuda" before each -i of a video file: the same pictures, a quarter of the
//     processor time) where the caller asked for nothing else, writes a file, and one of the 2 places of the card is free. Is none free, the
//     processor reads it. Did the card fail in the first seconds, or hang, the job runs again as it was asked;
//   - stops a job that is of no use any more, and says so: its caller is gone (VSR_GATE_ORPHANS=keep: goes on), it did not move for a minute (no
//     processor time, no byte; 5 minutes when somebody reads its pictures from a pipe), or it is over its limit (2 minutes for a first one that
//     is short, 30 for the others). Its place is free the same moment;
//   - adds "-threads N" where the caller gave none: many for a job that is alone, few when there are others. That is also what saves memory;
//   - runs every job without efficiency mode, at the caller's level. Not even scans below normal: beside a full processor such a job got a hundredth
//     of a core and held its place for minutes; two at once is the limit that counts;
//   - never lets a job wait for ever: after 60 s (15 s when somebody reads its output from a pipe) it runs anyway, a background scan after 10 min;
//   - ends the job when the gate itself is ended (a time limit of the caller, a closed shell). A job that waits is this program alone: 3 MB.
// Places are named mutexes: Windows frees them when their owner dies, so nothing can stay locked. There is no server and no file.
//
// $VSR_GATE=off           no places, no threads, just the real program
// $VSR_GATE_CLASS=first|work|back   the class of this job ("below" = back, and below normal)
// $VSR_GATE_PLACES=N      N jobs at once, whatever the processor does    $VSR_GATE_WAIT=S  longest wait    $VSR_GATE_LIMIT=S  longest run
// $VSR_GATE_CARD=N        jobs that the card reads at once (2: with more, and a camera beside them, everything on the card stands still)    $VSR_CARD=off  never use it
// $VSR_GATE_NAME=X        places of its own, for a test
// $VSR_GATE_LOG=FILE      one line per job: what it was, its place, threads, ms waited, ms run, exit code
//
// Build:  python scripts/lib/ffgate_build.py      (needs rustc; no packages)
#![allow(non_snake_case)]
use std::env;
use std::ffi::{c_void, OsString};
use std::io::Write;
use std::os::windows::ffi::{OsStrExt, OsStringExt};
use std::path::{Path, PathBuf};
use std::ptr::null;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Instant;

type H = *mut c_void;

#[repr(C)]
struct StartupInfo {
    cb: u32, reserved: *mut u16, desktop: *mut u16, title: *mut u16, x: u32, y: u32, xs: u32, ys: u32, xc: u32, yc: u32,
    fill: u32, flags: u32, show: u16, cb2: u16, p2: *mut u8, hin: H, hout: H, herr: H,
}
#[repr(C)]
struct ProcInfo { process: H, thread: H, pid: u32, tid: u32 }
#[repr(C)]
struct MemStatus { len: u32, load: u32, total: u64, avail: u64, total_page: u64, avail_page: u64, tv: u64, av: u64, ave: u64 }
#[repr(C)]
struct Throttle { version: u32, control: u32, state: u32 }

#[link(name = "kernel32")]
extern "system" {
    fn GetCommandLineW() -> *const u16;
    fn GetStartupInfoW(s: *mut StartupInfo);
    fn CreateProcessW(app: *const u16, cmd: *mut u16, pa: *const c_void, ta: *const c_void, inherit: i32, flags: u32, env: *const c_void,
                      dir: *const u16, si: *const StartupInfo, pi: *mut ProcInfo) -> i32;
    fn WaitForSingleObject(h: H, ms: u32) -> u32;
    fn WaitForMultipleObjects(n: u32, h: *const H, all: i32, ms: u32) -> u32;
    fn GetExitCodeProcess(h: H, code: *mut u32) -> i32;
    fn ExitProcess(code: u32) -> !;
    fn CreateMutexW(a: *const c_void, own: i32, name: *const u16) -> H;
    fn ReleaseMutex(h: H) -> i32;
    fn GlobalMemoryStatusEx(m: *mut MemStatus) -> i32;
    fn CreateJobObjectW(a: *const c_void, name: *const u16) -> H;
    fn SetInformationJobObject(j: H, class: i32, info: *const c_void, len: u32) -> i32;
    fn AssignProcessToJobObject(j: H, p: H) -> i32;
    fn ResumeThread(t: H) -> u32;
    fn SetProcessInformation(p: H, class: i32, info: *const c_void, len: u32) -> i32;
    fn GetPriorityClass(p: H) -> u32;
    fn GetCurrentProcess() -> H;
    fn GetConsoleCP() -> u32;
    fn SetConsoleCtrlHandler(f: Option<unsafe extern "system" fn(u32) -> i32>, add: i32) -> i32;
    fn GetLastError() -> u32;
    fn GetSystemTimes(idle: *mut u64, kernel: *mut u64, user: *mut u64) -> i32;
    fn GetProcessTimes(p: H, born: *mut u64, gone: *mut u64, kernel: *mut u64, user: *mut u64) -> i32;
    fn GetProcessIoCounters(p: H, c: *mut [u64; 6]) -> i32;
    fn OpenProcess(access: u32, inherit: i32, pid: u32) -> H;
    fn TerminateProcess(p: H, code: u32) -> i32;
    fn Sleep(ms: u32);
}
#[link(name = "ntdll")]
extern "system" { fn NtQueryInformationProcess(p: H, class: i32, info: *mut [usize; 6], len: u32, back: *mut u32) -> i32; }

static RUNNING: AtomicBool = AtomicBool::new(false);

/// Ctrl+C reaches the real program too (same console): it ends by itself, the gate stays to give back its exit code
unsafe extern "system" fn on_ctrl(kind: u32) -> i32 { (kind <= 1 && RUNNING.load(Ordering::SeqCst)) as i32 }

fn wide(s: &str) -> Vec<u16> { s.encode_utf16().chain(Some(0)).collect() }
fn var(k: &str) -> Option<String> { env::var(k).ok().map(|v| v.trim().to_string()).filter(|v| !v.is_empty()) }
fn num(k: &str) -> Option<usize> { var(k)?.parse().ok() }

/// the words of the command line with their places in it (Windows rules), so that it can be handed on letter by letter
fn words(c: &[u16]) -> Vec<(usize, usize, String)> {
    const Q: u16 = 34; const B: u16 = 92;
    let sp = |x: u16| x == 32 || x == 9;
    let (mut out, mut i, n) = (Vec::new(), 0, c.len());
    if n > 0 {                                             // the program's own name: no escapes in it
        let (mut q, a) = (false, i);
        while i < n && (q || !sp(c[i])) { if c[i] == Q { q = !q } i += 1 }
        out.push((a, i, String::from_utf16_lossy(&c[a..i]).replace('"', "")));
    }
    loop {
        while i < n && sp(c[i]) { i += 1 }
        if i >= n { return out }
        let (a, mut q, mut w) = (i, false, Vec::new());
        while i < n && (q || !sp(c[i])) {
            let b = c[i..].iter().take_while(|x| **x == B).count();
            i += b;
            if i < n && c[i] == Q {
                w.extend(std::iter::repeat(B).take(b / 2));
                if b % 2 == 1 { w.push(Q) } else if q && i + 1 < n && c[i + 1] == Q { w.push(Q); i += 1 } else { q = !q }
                i += 1;
            } else {
                w.extend(std::iter::repeat(B).take(b));
                if b == 0 { w.push(c[i]); i += 1 }
            }
        }
        out.push((a, i, String::from_utf16_lossy(&w)));
    }
}

/// the next program of this name on PATH that is not a gate (a gate's folder holds ffgate.rs)
fn real(name: &str, me: &Path) -> Option<PathBuf> {
    if let Some(p) = var(&format!("VSR_REAL_{}", name.to_uppercase())).map(PathBuf::from) {
        if p.is_file() && p != me { return Some(p) }
    }
    let own = me.parent()?.to_path_buf();
    env::split_paths(&env::var_os("PATH")?).filter(|d| d.is_absolute() && *d != own)
        .find(|d| d.join(format!("{name}.exe")).is_file() && !d.join("ffgate.rs").is_file()).map(|d| d.join(format!("{name}.exe")))
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Kind { Pass, Fed, Light, Card, Heavy }

const PIC: [&str; 7] = [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"];

fn seconds(s: &str) -> Option<f64> { s.split(':').try_fold(0.0, |a, p| Some(a * 60.0 + p.trim_end_matches('s').parse::<f64>().ok()?)) }
fn ext_in(s: &str, list: &[&str]) -> bool { let s = s.to_lowercase(); list.iter().any(|e| s.ends_with(e)) }

fn sort_of(a: &[&str]) -> Kind {
    const SND: [&str; 8] = [".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".aiff"];
    let val = |keys: &[&str]| -> Vec<&str> { a.windows(2).filter(|w| keys.contains(&w[0])).map(|w| w[1]).collect() };
    let ins = val(&["-i"]);
    let last = match a.last() { Some(l) => *l, None => return Kind::Pass };
    if ins.is_empty() || (a.len() >= 2 && a[a.len() - 2] == "-i") { return Kind::Pass }        // -version, -filters, "what is this file"
    if ins.iter().any(|i| *i == "-" || i.starts_with("pipe:") || i.starts_with("\\\\.\\pipe")) { return Kind::Fed }
    let filters = val(&["-vf", "-filter:v", "-filter_complex", "-lavfi", "-filter_complex_script", "-/filter_complex"]).join(";");
    if filters.is_empty() && val(&["-c", "-codec", "-c:v", "-codec:v", "-vcodec"]).contains(&"copy") { return Kind::Light }
    if a.contains(&"-vn") || ext_in(last, &SND) || ins.iter().all(|i| ext_in(i, &SND)) { return Kind::Light }
    let one = val(&["-frames:v", "-vframes", "-frames"]).iter().any(|n| *n == "1");
    let pics = ins.iter().all(|i| ext_in(i, &PIC));
    let many = ["tile", "select", "thumbnail", "fps=", "scdet", "reverse"].iter().any(|f| filters.contains(f));
    if one && (pics || !many) { return Kind::Light }
    if pics && ext_in(last, &PIC) && !last.contains('%') { return Kind::Light }
    let t: Vec<f64> = val(&["-t"]).iter().filter_map(|s| seconds(s)).collect();
    if !t.is_empty() && t.iter().sum::<f64>() <= 2.0 { return Kind::Light }
    Kind::Heavy
}

/// what the processor still has to do when the card reads the pictures: writing with a program (x264 ...) or filters that touch every point many times
fn busy_without_reading(a: &[&str]) -> bool {
    const OWN: [&str; 14] = ["minterpolate", "blur", "unsharp", "overlay", "nlmeans", "hqdn3d", "xfade", "zoompan", "stack", "blend", "geq", "deshake", "vidstab", "perspective"];
    let val = |keys: &[&str]| -> Vec<&str> { a.windows(2).filter(|w| keys.contains(&w[0])).map(|w| w[1]).collect() };
    let filters = val(&["-vf", "-filter:v", "-filter_complex", "-lavfi"]).join(";");
    let after = a.iter().rposition(|x| *x == "-i").map(|i| &a[i..]).unwrap_or(a);
    let enc: Vec<&str> = after.windows(2).filter(|w| ["-c", "-codec", "-c:v", "-codec:v", "-vcodec"].contains(&w[0])).map(|w| w[1]).collect();
    let soft = if enc.is_empty() { a.last().map(|l| ext_in(l, &VID) || ext_in(l, &[".gif"])).unwrap_or(false) } else { enc.iter().any(|e| !e.contains("nvenc") && !["png", "mjpeg", "rawvideo"].contains(e)) };
    soft || OWN.iter().any(|f| filters.contains(f)) || !val(&["-filter_complex_script", "-/filter_complex"]).is_empty()
}

const VID: [&str; 5] = [".mp4", ".mov", ".mkv", ".webm", ".m4v"];

/// the "-i" words before which "-hwaccel cuda" can go: video files whose reading the caller left open. None at all when the exact form of the pictures
/// is the result (raw pictures, sums), when somebody reads from a pipe, or when a second try could ask whether to write over the first
fn for_the_card(w: &[(usize, usize, String)], piped: bool) -> Vec<usize> {
    let a: Vec<&str> = w.iter().map(|x| x.2.as_str()).collect();
    if piped || !a.contains(&"-y") && a.last() != Some(&"-") { return Vec::new() }
    if a.iter().any(|x| x.starts_with("-hwaccel") || ["rawvideo", "framemd5", "md5", "hash", "framehash", "-init_hw_device"].contains(x)) { return Vec::new() }
    let (mut from, mut out) = (1, Vec::new());
    for i in (1..a.len().saturating_sub(1)).filter(|i| a[*i] == "-i") {
        let own = a[from.min(i)..i].iter().any(|x| ["-c", "-c:v", "-codec:v", "-vcodec", "-f"].contains(x));
        if !own && ext_in(a[i + 1], &VID) { out.push(i) }
        from = i + 2;
    }
    if out.len() > 4 { Vec::new() } else { out }                                              // each input takes memory of the card
}

fn has_card() -> bool {
    !matches!(var("VSR_CARD").as_deref(), Some("off" | "0" | "no")) && env::var_os("SystemRoot").map(|r| Path::new(&r).join("System32").join("nvcuvid.dll").is_file()).unwrap_or(false)
}

/// where "-threads N" goes: before each input and after the last one (for the first output), only where the caller gave none. Not for a
/// picture or a contact sheet: its encoder keeps one whole picture per thread (200 MB became 1.1 GB for one sheet)
fn spots(w: &[(usize, usize, String)]) -> Vec<usize> {
    let ins: Vec<usize> = (1..w.len().saturating_sub(1)).filter(|i| w[*i].2 == "-i").collect();
    let (mut from, mut out) = (1, Vec::new());
    let has = |a: usize, b: usize| w[a.min(b)..b].iter().any(|x| x.2.starts_with("-threads"));
    for i in &ins {
        if !has(from, *i) { out.push(w[*i].0) }
        from = i + 2;
    }
    let picture = w.last().map(|x| ext_in(&x.2, &PIC)).unwrap_or(false) || w.iter().any(|x| ["image2pipe", "image2", "mjpeg", "png"].contains(&x.2.as_str()));
    if !ins.is_empty() && from < w.len() && !picture && !has(from, w.len()) { out.push(w[from].0) }
    out
}

fn low_memory() -> bool {
    let mut m: MemStatus = unsafe { std::mem::zeroed() };
    m.len = std::mem::size_of::<MemStatus>() as u32;
    unsafe { GlobalMemoryStatusEx(&mut m) != 0 && (m.avail < 4 << 30 || m.avail_page < 3 << 30) }
}

/// (idle, all) time of the processor so far
fn clock() -> (u64, u64) {
    let (mut i, mut k, mut u) = (0, 0, 0);
    unsafe { GetSystemTimes(&mut i, &mut k, &mut u); }
    (i, k + u)
}

/// the program that started this one, to see when it ends; None when it is gone already or cannot be asked
fn caller() -> Option<H> {
    unsafe {
        let mut i = [0usize; 6];
        if NtQueryInformationProcess(GetCurrentProcess(), 0, &mut i, std::mem::size_of_val(&i) as u32, &mut 0) != 0 { return None }
        let h = OpenProcess(0x0010_1000, 0, i[5] as u32);
        if h.is_null() { return None }
        let (mut a, mut b, mut x) = (0, 0, 0);
        GetProcessTimes(h, &mut a, &mut x, &mut 0, &mut 0);
        GetProcessTimes(GetCurrentProcess(), &mut b, &mut x, &mut 0, &mut 0);
        if a > b { None } else { Some(h) }                                                     // younger than this program: its number was given away again
    }
}

const FREE: u32 = 0; const LEFT: u32 = 0x80; const LATE: u32 = 0x102;

/// is it mine now? (also when its owner was killed)
fn take(h: H) -> bool { let r = unsafe { WaitForSingleObject(h, 0) }; r == FREE || r == LEFT }
fn take_one(h: &[H]) -> Option<usize> {
    let r = unsafe { WaitForMultipleObjects(h.len() as u32, h.as_ptr(), 0, 0) } as usize;
    if r < h.len() { Some(r) } else if r >= 0x80 && r < 0x80 + h.len() { Some(r - 0x80) } else { None }
}

struct Door { all: Vec<H>, back: Vec<H>, card: Vec<H>, line: Vec<H>, always: usize, fixed: bool }
struct Got { place: i32, hold: Vec<H>, card: bool }
enum Gone { Late, Orphan }

impl Door {
    fn new(cores: usize, cards: usize) -> Option<Door> {
        let name = var("VSR_GATE_NAME").unwrap_or("vsr3".into());
        let row = |k: &str, n: usize| -> Vec<H> { (0..n).map(|i| unsafe { CreateMutexW(null(), 0, wide(&format!("Local\\{name}_{k}{i}")).as_ptr()) }).collect() };
        let fixed = num("VSR_GATE_PLACES").map(|n| n.clamp(1, 60));
        let half = if var("VSR_POWER").as_deref() == Some("light") { 2 } else { 1 };
        let d = Door { all: row("p", fixed.unwrap_or((cores * 7 / 4 / half).clamp(3, 60))), back: row("b", 2), card: row("c", cards.clamp(1, 30)), line: row("q", 3),
                       always: fixed.unwrap_or((cores / 2 / half).max(2)), fixed: fixed.is_some() };
        if [&d.all, &d.back, &d.card, &d.line].iter().any(|r| r.iter().any(|h| h.is_null())) { None } else { Some(d) }
    }

    /// stand in the line of the class (0 first, 1 work, 2 back) and go in when the machine can carry one more
    fn enter(&self, class: usize, wants_card: bool, limit_ms: u128, parent: Option<H>) -> Result<Got, Gone> {
        let t0 = Instant::now();
        let left = || limit_ms.saturating_sub(t0.elapsed().as_millis()).min(1 << 30) as u32;
        let wait = |h: &[H]| -> Result<usize, Gone> {                                           // one of them, or the caller ends
            let mut v = h.to_vec();
            v.extend(parent);
            let r = unsafe { WaitForMultipleObjects(v.len() as u32, v.as_ptr(), 0, left()) };
            let i = if r >= LEFT && r != LATE { (r - LEFT) as usize } else { r as usize };
            if r == LATE || i >= v.len() { Err(Gone::Late) } else if i >= h.len() { Err(Gone::Orphan) } else { Ok(i) }
        };
        let mut hold = Vec::new();
        let give = |v: &[H]| for h in v { unsafe { ReleaseMutex(*h); } };
        if class == 2 { hold.push(self.back[wait(&self.back)?]) }
        if let Err(e) = wait(&self.line[class..class + 1]) { give(&hold); return Err(e) }
        let (front, mut was) = (Instant::now(), clock());
        let out = loop {
            let ms = front.elapsed().as_millis();
            let better = ms < [0, 10_000, 20_000][class] && self.line[..class].iter().any(|h| if take(*h) { give(&[*h]); false } else { true });
            let (now, mut load) = (clock(), 1.0);
            if now.1 - was.1 > 0 { load = 1.0 - (now.0 - was.0) as f64 / (now.1 - was.1) as f64 }
            let seen = ms >= 90;                                                               // a look at the processor that is long enough to mean something
            if !better {
                if let Some(r) = take_one(if low_memory() { &self.all[..self.all.len().min(3)] } else { &self.all }) {
                    let card = if wants_card { take_one(&self.card) } else { None };
                    if self.fixed || (class < 2 || ms > 20_000) && r < self.always || class < 2 && card.is_some() || seen && load < [0.92, 0.90, 0.80][class] {
                        hold.push(self.all[r]);
                        if let Some(c) = card { hold.push(self.card[c]) }
                        break Ok(Got { place: r as i32, hold, card: card.is_some() });
                    }
                    if let Some(c) = card { give(&[self.card[c]]) }
                    give(&[self.all[r]]);
                }
            }
            if left() == 0 { give(&hold); break Err(Gone::Late) }
            if parent.map(|p| unsafe { WaitForSingleObject(p, 0) } == FREE).unwrap_or(false) { give(&hold); break Err(Gone::Orphan) }
            if ms % 400 >= 350 { was = now }                                                   // the load of the last moments, not of the whole wait
            unsafe { Sleep(30) }
        };
        give(&self.line[class..class + 1]);
        out
    }
}

/// what the job has done so far: processor time and bytes. The same number for a minute = it hangs
fn done(p: H) -> u64 {
    unsafe {
        let (mut a, mut b, mut k, mut u, mut io) = (0, 0, 0, 0, [0u64; 6]);
        GetProcessTimes(p, &mut a, &mut b, &mut k, &mut u);
        GetProcessIoCounters(p, &mut io);
        (k + u) / 1_000_000 + io[3] + io[4]
    }
}

fn main() {
    let t0 = Instant::now();
    let raw: Vec<u16> = unsafe { let p = GetCommandLineW(); let mut n = 0; while *p.add(n) != 0 { n += 1 } std::slice::from_raw_parts(p, n).to_vec() };
    let w = words(&raw);
    let me = env::current_exe().unwrap_or_default();
    let name = me.file_stem().map(|s| s.to_string_lossy().to_lowercase()).unwrap_or_default();
    let exe = match real(&name, &me) {
        Some(p) => p,
        None => { eprintln!("{name}: not installed (only the gate {} is on PATH)", me.display()); unsafe { ExitProcess(127) } }
    };
    let args: Vec<&str> = w.iter().skip(1).map(|x| x.2.as_str()).collect();
    let on = name == "ffmpeg" && !matches!(var("VSR_GATE").as_deref(), Some("off" | "0" | "no"));
    let piped = matches!(args.last(), Some(l) if *l == "-" || l.starts_with("pipe:")) && !args.windows(2).any(|w| w == ["-f", "null"]);
    let mut kind = if on { sort_of(&args) } else { Kind::Pass };
    let mut by_card: Vec<usize> = Vec::new();                                                  // the "-i" words that get the card
    if kind == Kind::Heavy {
        let asked = args.windows(2).any(|w| w[0] == "-hwaccel" && w[1] == "cuda");
        if !asked && has_card() { by_card = for_the_card(&w, piped) }
        if (asked || !by_card.is_empty()) && !busy_without_reading(&args) { kind = Kind::Card }
    }
    let cores = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(4);
    let asked = kind == Kind::Card && by_card.is_empty();                                       // the caller named the card himself
    let class = match var("VSR_GATE_CLASS").as_deref() { Some("first") => 0, Some("work") => 1, Some("back" | "below") => 2, _ => if kind == Kind::Light { 0 } else { 1 } };
    let wait = num("VSR_GATE_WAIT").map(|s| s as u128 * 1000).unwrap_or(if class == 2 { 600_000 } else if piped { 15_000 } else { 60_000 });
    let longest = num("VSR_GATE_LIMIT").map(|s| s as u128 * 1000).unwrap_or(match kind { Kind::Light => 120_000, Kind::Card | Kind::Heavy => 1_800_000, _ => u128::MAX });
    let still = match kind { Kind::Fed | Kind::Pass => u128::MAX, _ if piped => 300_000, _ if args.iter().any(|x| x.starts_with("http")) => 150_000, _ => 60_000 };
    let parent = if kind == Kind::Fed || var("VSR_GATE_ORPHANS").as_deref() == Some("keep") { None } else { caller() };
    unsafe { SetConsoleCtrlHandler(Some(on_ctrl), 1); }
    let mut got = Got { place: -1, hold: Vec::new(), card: false };
    if matches!(kind, Kind::Light | Kind::Card | Kind::Heavy) {
        if let Some(d) = Door::new(cores, num("VSR_GATE_CARD").unwrap_or(2)) {
            match d.enter(class, asked || !by_card.is_empty(), wait, parent) {
                Ok(g) => got = g,
                Err(Gone::Orphan) => unsafe { ExitProcess(1) },                                // nobody waits for it any more: it never starts
                Err(Gone::Late) => {}
            }
        }
        if !got.card { by_card.clear(); }                                                      // no place at the card: the processor reads it
        if !got.card && !asked && kind == Kind::Card { kind = Kind::Heavy }
    }
    let waited = t0.elapsed().as_millis();
    let threads = match (kind, got.place) {
        (Kind::Pass, _) => 0,
        (Kind::Light, _) if args.contains(&"copy") => 0,
        (Kind::Light, _) | (Kind::Card, _) => 2,
        (Kind::Heavy, 0) => (cores / 2).max(2),                      // alone, or nearly
        (Kind::Heavy, 1) => (cores * 3 / 8).max(2),
        (Kind::Heavy, p) if p >= cores as i32 / 2 => 2,
        _ => (cores / 4).max(2),
    };

    // the words this gate adds, each at its place in the line of the caller
    let with = |cards: &[usize]| -> Vec<u16> {
        let mut add: Vec<(usize, String)> = Vec::new();
        if threads > 0 {
            for s in spots(&w) {
                let read_there = cards.iter().any(|i| w[*i].0 == s);
                add.push((s, format!("-threads {} ", if read_there { 1 } else { threads })));
            }
            if matches!(kind, Kind::Heavy | Kind::Card) && w.len() > 1 && !args.iter().any(|x| x.contains("filter_threads") || x.contains("filter_complex_threads")) {
                add.push((w[1].0, format!("-filter_threads {threads} -filter_complex_threads {threads} ")));
            }
        }
        for i in cards { add.push((w[*i].0, "-hwaccel cuda ".to_string())) }
        add.sort_by_key(|x| x.0);
        let mut line: Vec<u16> = Vec::with_capacity(raw.len() + 200);
        let mut at = 0;
        if raw.len() + 400 < 32_000 {
            for (p, s) in add { line.extend(&raw[at..p]); line.extend(s.encode_utf16()); at = p }
        }
        line.extend(&raw[at..]);
        line.push(0);
        line
    };
    let mut line = with(&by_card);

    let app: Vec<u16> = exe.as_os_str().encode_wide().chain(Some(0)).collect();
    let mut code: u32 = 1;
    let mut ran = 0;
    let mut stopped = "";
    unsafe {
        let mut si: StartupInfo = std::mem::zeroed();
        GetStartupInfoW(&mut si);                           // the same start data the caller gave: its pipes, its window rule
        let mut pi: ProcInfo = std::mem::zeroed();
        let level = GetPriorityClass(GetCurrentProcess());
        let prio = if on && var("VSR_GATE_CLASS").as_deref() == Some("below") && level != 0x40 { 0x4000 } else { level };           // Windows would drop only some levels to the child: say it
        let hidden = if GetConsoleCP() == 0 { 0x0800_0000 } else { 0 };                       // a caller without a console: no window for the child
        let job = CreateJobObjectW(null(), null());
        let mut limits = [0u8; 144];                        // JOBOBJECT_EXTENDED_LIMIT_INFORMATION; LimitFlags at 16: end with the gate
        limits[16..20].copy_from_slice(&0x2000u32.to_le_bytes());
        SetInformationJobObject(job, 9, limits.as_ptr() as *const c_void, 144);
        // the gate goes into the job itself, so the real program is in it from its first moment. It used to be put there after it was made: a gate that was
        // stopped in between (a virus scanner makes that long) left a program that never began, never ended and held the pipe of its caller for ever
        let inside = AssignProcessToJobObject(job, GetCurrentProcess()) != 0;
        loop {
        let mut ok = CreateProcessW(app.as_ptr(), line.as_mut_ptr(), null(), null(), 1, prio | hidden | 4, null(), null(), &si, &mut pi);
        if ok == 0 {                                        // once more, exactly as it was asked
            let mut plain = raw.clone(); plain.push(0);
            ok = CreateProcessW(app.as_ptr(), plain.as_mut_ptr(), null(), null(), 1, hidden | 4, null(), null(), &si, &mut pi);
        }
        if ok == 0 {
            eprintln!("{name}: could not start {} (Windows error {})", exe.display(), GetLastError());
            ExitProcess(126);
        }
        RUNNING.store(true, Ordering::SeqCst);
        if !inside { AssignProcessToJobObject(job, pi.process); }
        let t = Throttle { version: 1, control: 1, state: 0 };
        SetProcessInformation(pi.process, 4, &t as *const Throttle as *const c_void, 12);
        let t1 = Instant::now();
        ResumeThread(pi.thread);
        let (mut seen, mut moved, mut end) = (0, Instant::now(), "");
        while WaitForSingleObject(pi.process, if t1.elapsed().as_millis() < 2000 { 500 } else { 1500 }) == LATE {
            let d = done(pi.process);
            if d != seen { seen = d; moved = Instant::now() }
            if t1.elapsed().as_millis() > longest { end = "it was over its time limit" }
            else if moved.elapsed().as_millis() > still { end = "it did not move any more" }
            else if parent.map(|p| WaitForSingleObject(p, 0) == FREE).unwrap_or(false) { end = "the program that ordered it is gone" }
            if !end.is_empty() { TerminateProcess(pi.process, 1); WaitForSingleObject(pi.process, 5000); break }
        }
        GetExitCodeProcess(pi.process, &mut code);
        ran += t1.elapsed().as_millis();
        if !end.is_empty() { stopped = end; code = 1; eprintln!("{name}: stopped after {} s, {end}", t1.elapsed().as_secs()); }
        if code != 0 && !by_card.is_empty() && (end.is_empty() && t1.elapsed().as_millis() < 6000 || end == "it did not move any more") {
            by_card.clear();                                // the card could not (full, a file it cannot read, asleep): without it
            line = with(&[]);
            continue;
        }
        break;
        }
        for h in &got.hold { ReleaseMutex(*h); }
    }
    if let Some(p) = var("VSR_GATE_LOG") {
        if let Ok(mut f) = std::fs::OpenOptions::new().append(true).create(true).open(p) {
            let tail: String = OsString::from_wide(&raw).to_string_lossy().chars().take(160).filter(|c| *c >= ' ').collect();
            let _ = f.write_all(format!("{name}\t{kind:?}\tplace {}\tthreads {threads}\twait {waited}\trun {ran}\texit {code}\tclass {class}{}\t{tail}\n",
                                        got.place, if stopped.is_empty() { String::new() } else { format!(" stopped: {stopped}") }).as_bytes());
        }
    }
    unsafe { ExitProcess(code) }
}
