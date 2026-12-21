# Camera and edit notes

The films come from the playable WebGL scene. A muted local browser advances the car simulation at fixed times and samples the exposure at 1920 × 1080. The game’s cameras, movable parts, sun, glass, droplets and mirrors are evaluated for each shot. The export can take hours even when the interactive game is running smoothly.

The owner’s loading photographs do not appear in the films. No stock footage is used. Logo lettering comes from `brand/wordmark.svg` and `src/instrument-type.js`.

## Music credits for posting

Copy the four lines for the film you are sharing into its description. Both tracks are licensed under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). The original music files are separate from the game.

### Tre motori · 40 seconds

```text
“A Dangerous Gravity” by Nihilore – CC BY 4.0
https://www.nihilore.com/synthwave
https://creativecommons.org/licenses/by/4.0/
A 40-second excerpt was edited, filtered, faded and mixed with driving and impact sounds.
```

[Artist’s licence information](https://www.nihilore.com/license) · [Track on the artist’s site](https://www.nihilore.com/synthwave)

### Tejas Garud R · 30 seconds

```text
'Race The Sun' by Scott Buckley - released under CC-BY 4.0. www.scottbuckley.com.au
https://www.scottbuckley.com.au/library/race-the-sun/
https://creativecommons.org/licenses/by/4.0/
A 30-second excerpt was edited, faded and mixed with the engine and road sounds from Ghat.
```

[Artist’s track page](https://www.scottbuckley.com.au/library/race-the-sun/)

## Rebuilding the 40-second cut

Install the Node dependencies, Chrome, FFmpeg and ffprobe. The FFmpeg build must support libx264, libx264rgb and AAC. Put the original Nihilore MP3 at `temp/music/A-Dangerous-Gravity.mp3` or set `GHAT_TRAILER_MUSIC`. The mix checks the download’s SHA-256 to avoid an incorrect musical cue.

The camera script has its own fixed timing. Use the same game build and script versions for a whole reel. Do not have the same script writing a reel from a second process. Reserve at least 18 GB of free disk space for lossless RGB captures and the encodes. The capture guard checks available memory and disk during work.

PowerShell commands for a fresh reel follow. Browser capture is GPU intensive. Setting `FRAME_REST` to a larger number increases the pause between frames.

```powershell
npm.cmd ci
npm.cmd run portable
node tools/trailer-plan.mjs
node tools/trailer-mix.mjs ensemblePreview
$env:REEL = 'treMotori'
$env:FILM_SAMPLES = '24'
$env:FRAME_REST = '0.404'
node tools/trailer.mjs render
node tools/trailer-title.mjs treMotori
node tools/film-qc.mjs treMotori --trailer
node tools/trailer-mix.mjs treMotori
node tools/trailer-finish.mjs treMotori
node tools/trailer-finish.mjs treMotori --share
```

- `tools/trailer-plan.mjs` fixes 2,400 picture times across 21 takes. Three more camera changes occur within the collision. Contact is at frame 1260. The car strikes the rail in simulation and the actual contact data drives the continuing body deformation and sound.
- `tools/film-browser.mjs` sets the shot-specific lens and camera offsets and accumulates the exposure. With `boards` in place of `render`, it saves still previews. Use a separate reel name for those.
- `tools/trailer-sfx.mjs` renders a 48 kHz stereo stem from the motion track and the engine DSP. `tools/trailer-mix.mjs` aligns the music from 152.325 seconds in the source file with ignition, shifts, the impact and the tail. It measures loudness on the mixed signal.
- `tools/trailer-finish.mjs` encodes directly from the RGB takes. `--share` produces the smaller export. `--clean` removes the end title. The verification stage decodes every picture and checks frame timing, cut keyframes, colour tags, stereo audio, start time, duration and embedded credits.
- The optional Windows helper `tools/capture-quiet.ps1` uses `temp/candidate/Ghat.html`, waits for graphics headroom between shots and retains completed takes. Build its candidate with `$env:CANDIDATE='1'` before running `npm.cmd run portable`. Clear the variable for a normal offline build.

## Rebuilding the 30-second edit

Use the same tools with `temp/music/sb_racethesun.mp3` or `GHAT_MUSIC` pointing at the original MP3. The shot list uses a 238.30-second music offset. A fresh capture from the current source will include the current car interiors and current scenery.

```powershell
$env:REEL = 'take1'
$env:FILM_SAMPLES = '16'
node tools/film.mjs render
node tools/film-mix.mjs take1
node tools/film-finish.mjs take1 --revised
```

For the delivered revision, the 175 pictures from frame 527 through frame 701 were replaced with a new cockpit take. The other cameras use the original lossless files. `tools/film-pickup.mjs take1 take2` validates the new shot in `take2` and links the remaining original camera files. It can reuse the mix when the vehicle telemetry matches. If telemetry changes, run `node tools/film-mix.mjs take2` before `node tools/film-finish.mjs take2 --revised`.

The supplied films record the game at capture time. The later pier and fortress alignment repairs and the website download packaging are independent of these cameras.
