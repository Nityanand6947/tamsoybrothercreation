# TAMSOY · Bhor Sandhya

Drive the Western Ghats — Lonavala at the top, down past Kune falls and
Khandala, through the Bhor Ghat to Khopoli and out onto the Konkan plain.
23.92 km of real road, under the real sun and the real weather.

> ### Attribution
>
> **This is a fork of [STRADA — Passo Sera](https://github.com/Leonxlnx/Strada)
> by Leon Lin (`@LexnLin`), used under the MIT licence.** The renderer,
> physics, audio synthesis, cockpit and build tooling are theirs. We have
> renamed the world to the Western Ghats and are replacing its invented road,
> sky and weather with real ones.
>
> Upstream fork point: `49c6e860c5370dbeac152e8b1a59f57cb88c219a`.
> The original MIT notice is kept verbatim in [LICENSE](LICENSE), and
> `git remote` keeps `upstream` pointed at their repository so fixes can be
> pulled in.
>
> **What is NOT yet ours:** the art. The village architecture, guardrails,
> signage and lighthouse are still the original Italian alpine-to-coast set,
> and the car still wears a European plate. Renaming changes the words, not
> the models.

## What this fork is for

Upstream built one beautiful fictional road, by hand. The point of this fork
is to drive **real** roads instead:

| Goal | Upstream had | This fork has now |
|---|---|---|
| The road | A seeded procedural spline | ✅ OpenStreetMap geometry, Lonavala down Bhor Ghat, 23.92 km |
| Elevation | 55 hand-placed control points | ✅ AWS Terrain Tiles, 627 m to 46 m |
| The sun | Three fixed skies, azimuth a constant | ✅ NOAA solar position for this coordinate and instant |
| Weather | Four scripted presets | ✅ Live Open-Meteo observations |
| Time | None at all | ✅ The wall clock at the road, via its own IANA timezone |
| Bridges and tunnels | Hand-placed on the invented road | ◐ Real spans from OSM tags; the viaduct models are still upstream's |
| Terrain and shore | Surveyed to the invented road | ✅ Regenerated with upstream's own tools |
| Set pieces | Lighthouse, fort, harbour, cable car | ❌ Off: each is modelled for an exact metre on the old road |
| The art | Italian alpine to coast | ❌ Unchanged. Renaming moved the words, not the models |

The road is seven tables sampled every metre — heading, altitude, position,
curvature, grade and bank — so substituting real geometry for the generated
kind is a bounded change. The sky is not: upstream has no solar model at all,
and that is the larger part of the work.

## First drive

Open the link above or double-click `play/Ghat.html` in the offline edition. A current desktop browser with WebGL 2, graphics acceleration and gzip decompression is recommended. The first launch loads the landscape and compiles shaders. The gallery of nine in-game photographs closes as soon as the first frame is ready.

Press **W** to set off. Browser audio starts with an input. Press **Esc** for **Change car**, **Route**, **Photo mode**, **Controls**, **Settings**, **Road race** and **Time trial**. Race and trial rules limit some actions after launch.

| Key | Action |
| --- | --- |
| W / ↑ | Accelerate |
| S / ↓ | Brake and reverse |
| A D / ← → | Steer |
| Space | Handbrake |
| Z / X | Shift down / up with Paddles selected |
| C | Cycle chase, wide, hood, bumper and driver views |
| Q / E / B | Look left, right or behind |
| R | Recover and repair |
| V | Engage or disengage cruise in free drive |
| M / N | Toggle sound / change music |
| H / F | Toggle instruments / fullscreen |
| P | Open or close Photo mode |
| Esc | Pause or go back |

A standard gamepad uses the left stick for steering, triggers for braking and acceleration, the right stick for looking around, the bottom face button for the handbrake and the top face button for the camera. The two bumpers shift gears with Paddles enabled. On a touch screen, drag the steering wheel horizontally while pressing the accelerator with the other thumb. You can slide from the accelerator onto the brake without lifting. **Settings → Touch** switches between thumb steering and two buttons, swaps the pedal side and adjusts steering travel, size and visibility. Landscape orientation leaves more room for the road.

**Photo mode** freezes the simulation. Use C for the chase, three-quarter, nose, driver, passenger, steering-wheel and centre-console cameras. Drag to reframe. Use the wheel or plus and minus to zoom. F changes aperture and G sets the focus target. Press Enter or choose **Save photo** to export a PNG.

### Private drive

The public site is open for solo driving. A private host pass unlocks one invitation at a time. Anyone with the pass can act as the host, so keep the original file and its QR code private.

1. The host opens the pass on their own computer or scans its QR code with their phone. Choose a car and a starting region, then select **Create invitation**.
2. Share only the new invitation link or 12-character code with the other driver. That driver can open the link, scan the new QR code, or choose **Pause → Private drive** and enter the code. Select a car and **Request to join**.
3. Compare the four digits shown on both devices. The host selects **Start together** when they match. If someone unexpected requests the seat, cancel the invitation and make another.
4. **Regroup** moves your car behind the other driver. Pausing your car leaves your partner free to drive. **End private drive** closes the session for both drivers.

The two cars share the weather, lighting and road. Each driver chooses their own camera, controls, graphics and units. AI traffic and crash slow motion are off for this mode. The game uses a direct WebRTC connection when available, with Cloudflare STUN for connection discovery. Connection setup can reveal network addresses to the other driver. There is no voice chat. On networks that block the direct connection, the game switches to a slower same-origin relay.

The invitation lasts 15 minutes. A session expires after two hours from creation or two minutes without a heartbeat from either active seat. Refreshing the same tab can restore that seat while it is valid. When the page is hidden, the tab saves the last car snapshot in session storage. After a reload, the car restarts parked at the latest valid position from the tab or server. **Remember this device** saves the host pass in this browser. **Forget host pass** removes the saved copy from the current browser and tab.

The service stores one room record with hashed credentials, connection times, the four-digit check, encrypted connection offers and each car’s latest snapshot. It keeps no driving history. Leaving removes the record. An expired record is inaccessible and is overwritten by the next room.

### Garage

| Tejas | Engine | Character |
| --- | --- | --- |
| Shakti 6S | Twin-turbo flat six | Broad torque and a traditional analogue cluster |
| Garud R | Naturally aspirated V10 | Fast shifts, high revs and a digital race instrument |
| Baan 82 | Turbocharged V6 | Light, rear-led handling and mechanical instruments |

Paint, wheels and trim are saved per car. New profiles start in mph. Use **Settings → View → Speed & distance** for km/h. The game stores preferences, previous times and a free-drive bookmark in the current browser profile. The public site and the local file can have different saves.

### Route

| Distance | Region | Look for |
| --- | --- | --- |
| 0 km | Pawna Sarovar | Lake road, long viaducts and the island fortress |
| 4 km | Kune Van | Waterfall, woodland creek and rock shelters |
| 8 km | Khopoli | Harbour, footbridge and villages |
| 12 km | Rajmachi Khind | Upper valley, tunnels and the high bridge |
| 16 km | Bhor Ghat | Cable cars and the observatory |
| 20 km | Konkan Tat | Clifftop villages and the sunset run to Korlai Dipstambh |

The route menu lets you revisit locations. A clean time trial starts at the beginning. Hits and recovery cost time. In free drive, press **R** or tap the repair warning to recover. Each tyre has its own pressure, tread heat, abrasion and fatigue. A wheel-arch strike can rupture a tyre immediately. A smaller cut can start a leak and eventually tear the sidewall under load. A damaged tyre changes rolling resistance, grip and steering. The warning shows which wheel failed. Body panels, lights, glass and barriers react to contact. Damage is an approximation for real-time play.

### Performance

Start with **Settings → Video → Graphics** and enable **Adaptive resolution**. Low and a 30 FPS limit can help on phones. Auto is the default for new players. Adaptive changes the internal shading resolution, shadow resolution and reflection workload during driving. The chosen road and forest distances stay in place. The display is reconstructed across frames. Parked views and photos return to the preset’s full budget. Disabling adaptive resolution holds that preset’s pixel budget while moving and can be much slower.

On smaller touchscreens, Auto and Low cap the main render at 1.28 and 0.96 megapixels respectively. Supported browsers also load smaller versions of sky, building and distant landscape textures into graphics memory at these two settings. Road markings, signs, dashboard instruments and car textures keep their original detail. The download size stays the same. Switching to Medium or higher restores the larger textures progressively.

The frame rate display measures presented game frames during motion. It can show a dash when stopped. Leave the frame limit at 60 or above to test 60 Hz. Other GPU applications, the weather, the camera and power settings affect the result. The films use a fixed simulation step. Measure performance in the game on your own device.

## Development

The source archive includes the runtime files, original editable Blender projects, procedural geometry and sound scripts, tests and film tools. It omits generated builds, dependencies, temporary captures and external music files. The game already includes its own two playable tracks.

Use Node.js 22.22 or a compatible recent Node.js release. Run these commands from the extracted project root. On Windows PowerShell, `npm.cmd` also works.

```sh
npm ci
npm run dev
```

Open the local address printed by Vite. Run `npm run build` to create the static website in `dist/`. Run `npm run portable` to build the standalone HTML file in `play/`. That file embeds all geometry, surfaces, music, gallery images and executable code. It can be copied to another computer as a single file.

```sh
npm test
npm run verify:route
npm run verify:portable
node tools/check-canopy.mjs
node tools/check-signs.mjs long
node tools/check-audio.mjs --quick
```

`npm run verify:shaders` requires the Khronos `glslangValidator` executable on PATH or in `GLSLANG_VALIDATOR`. The optional browser checks use the installed Google Chrome and Playwright. `node tools/drive-check.mjs` tests the offline version silently. Set `WEBSITE` to a game URL to check a hosted build instead.

### Running a private server

The portable file and a plain static host support solo play. To exercise multiplayer on one development machine, run the following after `npm ci`.

```sh
npm run build
node tools/drive-preview.mjs
```

Open the temporary host URL printed in your terminal, then use a second browser profile for the invitation. The preview listens on the loopback interface and uses an in-memory SQLite database. Closing it clears test credentials. The checks below each start an isolated preview with disposable credentials. Run them one at a time after the build with Chrome installed. The interface and two-driver checks use hardware-accelerated WebGL.

```sh
# Seat admission, third-player rejection, network interruption and recovery
node tools/check-link.mjs
# Phone and desktop menus, audio sliders, touch layout and QR code size
node tools/check-interface.mjs
# Manual invitation entry, same-model cars, high-DPI phone, collision and repair
node tools/check-duo.mjs --same --code --retina --reload-host --impact
# Server relay without WebRTC, reload during play, impact and tyre damage
node tools/check-duo.mjs --relay --reload --impact
```

For a separate deployment, serve `dist/` and the Worker in `server/index.js` from the same HTTPS origin. Bind the asset service as `ASSETS` and a D1 database as `DB`. Apply `server/drizzle/0000_private_drive.sql` once. Generate your own private launcher with `node tools/host-access.mjs https://your-site.example`. The command creates `TAMSOY-Privat.html` in your home directory and prints the digest for the server secret `TAMSOY_HOST_SHA256`. Keep the launcher outside the repository and deployment. Changing that secret invalidates the old host pass. Existing sessions keep their own seat credentials until closed or expired.

The shipped Sites deployment uses the same content with an additional lossless geometry packing step. `tools/site-static.mjs` expects a separately initialized Sites checkout. `tools/check-site.mjs` verifies unpacked model and asset hashes against `dist/`. A standard static web server can use the regular `dist/` output directly.

### Editing the world

- `art/Tejas.blend` contains the three player cars. `art/Lampglass.blend` holds the lamp optics. `art/Cockpits.blend` contains the three interiors. The corresponding Python scripts construct meshes in metres. Blender 5.2 was used to generate them.
- `src/route.js` defines the road and terrain. A landscape worker streams 80 m packets. `src/renderer.js` coordinates light, road reflections, cabin mirrors and camera views. `src/fidelity.js` defines the six presets.
- `src/drive.js` advances the simulation. `src/damage-core.js` computes panel deformation. `src/contact-trails.js` follows tyre contact positions. `src/engine.js` connects the real-time synthesizers to the AudioWorklet.
- `src/instrument-type.js` holds the original vector legends. `src/cockpit-dials.js` draws the working instruments. `public/plates/` contains the owner’s nine Photo mode pictures.
- Regenerate affected terrain tables with `node tools/crinale.mjs`, `node tools/riva.mjs` and `node tools/relief.mjs` after changing the route. Recheck pre-positioned props and bridges.
- Scripts in `art/` include tool requirements. Some surface and music generators use a separate Python environment with NumPy, Pillow, SciPy, Numba, ModernGL or FFmpeg. They are unnecessary for playing or building from the included assets.

To regenerate the cabins, run the following in a working copy. These commands recreate the editable scene and runtime export from the scripts, replacing manual edits to those outputs.

```sh
node tools/cockpit-layout.mjs
blender -b --factory-startup --threads 1 --python-exit-code 1 --python art/cockpit.py --
```

## Films

The 40-second trailer uses all three cars, race cameras, a staged guardrail impact driven by the collision solver, the mountain pass and the final coastal road. The revised 30-second Garud cut has its own soundtrack. See [Film workflow](FILMS.md) for reproduction and credits. Include the relevant music credit and links when posting either film.

## License

The game code, original assets, procedural generators and Blender scenes are released under the [MIT license](LICENSE). The two separately licensed film tracks are not bundled. See [FILMS.md](FILMS.md) for the corresponding credits and links.

Three.js and other libraries retain their own licences. The source kit includes [Three.js](THREE-LICENSE.txt) and [QR Code Generator](QR-LICENSE.txt) licence notices. The offline HTML and hosted edition include both notices.
