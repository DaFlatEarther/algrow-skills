# Requirements

Everything this skill needs on the machine. There is no setup step: a project is a HyperFrames project,
run with `npx hyperframes` and one Node script (`scripts/lpv.mjs`).

| what | version | why | install |
|---|---|---|---|
| Node.js (with `npm` and `npx`) | 18 or newer | runs `scripts/lpv.mjs` and HyperFrames | nodejs.org, `winget install OpenJS.NodeJS.LTS`, `brew install node` |
| HyperFrames | 0.9.102 tested | renders the film, the stills and the checks | nothing to install: `npx hyperframes` downloads it on first use |
| Chromium | bundled with HyperFrames (Puppeteer) | draws the frames (WebGL) | downloaded by HyperFrames |
| ffmpeg (on PATH) | any recent | HyperFrames' local rendering uses the system ffmpeg (its docs: "Local rendering requires FFmpeg") | `winget install Gyan.FFmpeg`, `brew install ffmpeg`, `apt install ffmpeg` |
| three.js | 0.187.0 | the 3D sets | `npm i` in the project, run by `lpv.mjs new` |
| network | first use | `npx` and `npm` downloads; the pages load GSAP from a CDN | - |

Hardware: a desktop or laptop GPU (integrated is enough). HyperFrames probes WebGL on first launch and falls back to
software rendering when no GPU is reachable, which is much slower for 3D sets. The full render uses `--workers 1`:
each extra worker is another Chrome process drawing the same 3D set (several GB of RAM each on a long film) and does
not make it faster. The fast render (`--variables '{"fast":true}'`) is lighter and gains from `--workers 3`.

Disk: a project is about the size of three.js in `node_modules` plus your audio; a render writes one mp4 (and
temporary frames while it runs), the check writes one small PNG per shot in `qa/`.

Tested on Windows 11 with hyperframes 0.9.102: a 3-shot, 8-second template film checks clean and renders to a
1920x1080 mp4; the check takes a few seconds per shot. macOS and Linux use the same commands (Node.js and
HyperFrames are the same on every system, the script uses no Windows-only feature) but have not been run by the
authors yet: see the install steps below and report what differs.

## Install on macOS

With Homebrew (https://brew.sh):

```
brew install node ffmpeg
node --version            # 18 or newer
ffmpeg -version
npx hyperframes --version # downloads HyperFrames on first use
```

Then, from anywhere:

```
node <skill>/scripts/lpv.mjs new ~/Movies/my-film --title "My film"
cd ~/Movies/my-film
node <skill>/scripts/lpv.mjs check
npx hyperframes render -o film.mp4 --workers 1
```

Notes for macOS: Homebrew has builds for Apple Silicon and Intel; the first `npx hyperframes` run downloads its own
Chromium. Without Homebrew, install Node.js from nodejs.org (the .pkg installer) and put an ffmpeg binary on the PATH.
If HyperFrames reports software rendering (its first lines say which WebGL renderer it found), add `--browser-gpu`
to the render.

## Install on Windows

```
winget install OpenJS.NodeJS.LTS
winget install Gyan.FFmpeg
```

Open a new terminal, then the same four commands as above (`node ...lpv.mjs new`, `check`, `npx hyperframes render`).

## Install on Linux (Debian / Ubuntu)

```
sudo apt install ffmpeg
# Node.js 18+ from nodesource.com or nvm (the distribution's own package is often too old)
```

A desktop session or a GPU-enabled container renders with the GPU; a headless server falls back to software
rendering, which is slow for 3D sets.

## Check the machine

```
node --version          # 18 or newer
ffmpeg -version
npx hyperframes --version
```

## Not included (bring your own)

- **The narration** (`audio/voice.mp3` in the project): record it or use any text-to-speech service.
- **Word timings** to cut shots on the words (optional): any transcription tool that gives word timestamps.
- **Music and sound effects**: add them as HyperFrames audio clips on other tracks of `index.html`, mix them into
  the narration file first, or add them in an editor after the render.

No API key, account or paid service is needed to render.
