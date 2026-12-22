# TAMSOY

**[tamsoybrothercreation.tamsoy.workers.dev](https://tamsoybrothercreation.tamsoy.workers.dev)**

A driving game that builds its world out of a real road.

Type two places, or pick one of the drives listed, and the game asks a routing
server for the roads between them, offers you the choices, surveys the one you
pick -- its shape, its gradients, its bridges and tunnels, the buildings along
it -- and then you drive it. Under the sun where the sun actually is right now,
in the weather that is actually falling there, on the clock at that road rather
than the clock on your machine.

It runs in a browser. There is nothing to install and no account.

> ### A note on where this came from
>
> **TAMSOY is refined from [STRADA -- Passo Sera](https://github.com/Leonxlnx/Strada)
> by Leon Lin (`@LexnLin`), used under the MIT licence.** The renderer, the
> vehicle physics, the audio synthesis, the cockpit, the damage model and the
> build tooling are that project's work, and they are the reason this one
> exists at all. What has been done here is to take a world that was welded to
> one invented road and teach it to accept a real one.
>
> Fork point: `49c6e860c5370dbeac152e8b1a59f57cb88c219a`. The original MIT
> notice is kept verbatim in [LICENSE.txt](public/LICENSE.txt), the `upstream`
> remote still points at their repository, and
> [ATTRIBUTION.txt](public/ATTRIBUTION.txt) records the detail.

---

## What it does

**Any road.** Pick a country, then a state, then either one of the drives
listed there or any two place names you like. The route comes from OSRM over
OpenStreetMap geometry; you are shown the alternatives with the roads they
use, and you choose. The chosen line is resampled to one point per metre,
smoothed the way a carriageway is smoothed, and given real elevation.

Maharashtra and Jharkhand have drives picked for being worth the trip -- the
Bhor Ghat, Tamhini, Malshej, Amboli, the Konkan coast, Patratu Valley,
Netarhat. Those are a starting point, not a fence: the routing and geocoding
services do not know the list exists, so a typed place name reaches any road
on Earth.

**Real sky.** The sun's position comes from the NOAA solar algorithm, for the
road's own coordinate and the current instant -- no service involved, so it is
right whether or not the network is. Weather and the road's timezone come from
Open-Meteo. Until the weather arrives the road is dry and the clock runs on the
road's own longitude, because inventing rain would be a lie and borrowing your
machine's timezone would be a different one.

**Real buildings.** When a road is surveyed, the buildings beside it are
surveyed with it, from OpenStreetMap: real footprints, and real heights where
the data records them. Where a mirror will not answer, that stretch gets none
-- an empty roadside rather than an invented one.

**Two maps.** The dial in the corner shows the actual place, drawn from OSM
raster tiles and turned so the road ahead points up. `M` opens the full map,
which pans and zooms, with the route and your position on it.

## Driving it

| Key | Action |
| --- | --- |
| W / up | Accelerate |
| S / down | Brake and reverse |
| A D / left right | Steer |
| Space | Handbrake |
| Z / X | Shift down / up with Paddles selected |
| C | Cycle chase, wide, hood, bumper and driver views |
| Q / E / B | Look left, right or behind |
| R | Recover and repair |
| V | Engage or disengage cruise in free drive |
| M | Open or close the map |
| K / N | Toggle sound / change music |
| H / F | Toggle instruments / fullscreen |
| P | Open or close Photo mode |
| Esc | Pause or go back |

## Running it

```bash
npm install
npm run dev
```

`npm run build` writes `dist/`, and `npx wrangler deploy` puts it on
Cloudflare. Needs a browser with WebGL 2 and graphics acceleration. The first
launch loads the landscape and compiles shaders.

## How it is put together

The road is a set of arc-length tables sampled once per metre -- position,
heading, grade, curvature, bank. Only **heading and altitude** are authored;
everything else is derived from those two. That narrow seam is what makes a
real road possible at all: survey a route into those two tables, and the rest
of the world follows it.

| | |
|---|---|
| `src/road-baker.js` | route, elevation and buildings into tables, in the browser |
| `src/road-source.js` | which road is loaded -- the shipped one or a surveyed one |
| `src/route.js` | the tables, and the terrain that hangs off them |
| `src/buildings-live.js` | the building survey |
| `src/live-map.js`, `src/map-tiles.js` | the two maps and the tiles they share |
| `src/real-sky.js`, `src/solar.js` | sun, weather and local time |
| `src/start-screen.js`, `src/regions.js` | choosing where to drive |
| `tools/` | the bakers for the shipped road |

## What is still the original's, and what is not real

The art, mostly. The trees are European species, the distant skyline is a
photograph of the Alps -- folded down to rock when you are not on the shipped
road, which stops it reading as the Himalaya but does not make it right -- and
the roadside architecture, guardrails and signage are Italian. Replacing them
means new Blender work, and this README would rather say so than imply
otherwise.

The terrain either side of a surveyed road is procedural. Only the road itself
is surveyed, so the ground beside it is inferred from the road's own altitude:
plausible, and not the real hillside.

The shipped Bhor Ghat road keeps its hand-built set pieces -- the lighthouse,
the fort, the harbour, the cable car. Each is modelled to an exact metre on
that road, so they stay off everywhere else.

## Licence

MIT, as upstream. Road geometry, buildings and map tiles are (c) OpenStreetMap
contributors, [ODbL](https://www.openstreetmap.org/copyright). Weather by
[Open-Meteo](https://open-meteo.com), routing by
[OSRM](https://project-osrm.org), geocoding by
[Nominatim](https://nominatim.openstreetmap.org).

---

## The rest of the controls, and everything else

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
