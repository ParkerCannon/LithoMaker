# LithoOrb

**Lithophane ornaments from your photos — spheres, domes, and standing plaques. Free, local, and printable on a 0.4 mm nozzle.**

LithoOrb is a small web app that runs on your own computer. Pick one or more photos, choose a body, arrange the photos on a shared map, watch the relief update in 3D, and export a watertight STL ready for your slicer.

> Everything runs locally. Photos are never uploaded anywhere.

## Features

- **Four ornament bodies** — sphere, dome, flat plaque, and curved plaque.
- **Multiple photo layers** on one shared map, each with position, scale, rotation, fit, and opacity.
- **Interactive photo map** — drag to move a layer, scroll to scale, Shift+scroll to rotate, double-click to reset.
- **One-piece, watertight geometry** with a flat print bed contact surface.
- **Sphere and dome** have a bottom light opening, optional top opening, and printable collars.
- **Standing plaques** use a low foot and optional plinth so they stay upright without supports.
- **Millimetre or inch display** — one switch in the top bar changes every length in the app; saved settings and STLs stay in millimetres.
- **Auto-size a plaque to the photo** — one toggle reshapes the face so its opening matches the first photo's aspect ratio, letting Contain fill it edge to edge.
- **Optional display stand for every body** — a separate part or fused into the ornament, shaped as a round cradle for spheres/domes or a low plinth for plaques, with adjustable flare, edge chamfer and (for plaques) plinth size and pocket depth.
- **Three photo placements** for sphere and dome — front only, front + back, or a full 360° wrap.
- **Azimuthal-equidistant projection** for front and front + back modes, so the photo keeps its proportions instead of stretching at the edges.
- **Fine control** over dimensions, wall thickness, openings, photo size, tone, mesh detail, and print hints.
- **Hardware presets** for a ribbon loop with an LED underneath, or an LED inserted through the top (sphere and dome).
- **Live 3D preview** with orbit, zoom, backlight simulation, and separate photo-map and backlit views.
- **Thickness calibration coupon** included with every export.
- **Offline after install** — Three.js is vendored, there are no CDNs or accounts.
- **Sensible defaults** for a 60 mm ornament with 0.8–2.8 mm walls and a 0.4 mm nozzle.

## Requirements

- Windows 10/11 for `run.bat`, or any OS for the manual start.
- Python 3.10 or newer (developed on 3.13).
- A modern browser with WebGL.

## Quick start (Windows)

1. Double-click `run.bat`.
2. The first run creates `.venv` and installs the few dependencies.
3. Your browser opens at <http://127.0.0.1:8765>.
4. Close the console window (or press `Ctrl+C`) to stop the server.

## Manual start

```bash
py -3 -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn litho.server:app --host 127.0.0.1 --port 8765
```

Then open <http://127.0.0.1:8765>.

## Workflow

1. **Add your photos** to the Photos card. JPG, PNG and WEBP up to 30 MB work; EXIF rotation is honoured. Drop several files at once or add more later.
2. **Choose a body** — Sphere, Dome, Plaque or Curved — in the Ornament card.
3. **Arrange the layers.** Select a layer in the list or on the photo map, then set its position, scale, rotation, fit and opacity. Later layers paint over earlier ones; use the arrow buttons to reorder the stack.
4. **Fit the photo** with Contain, Cover or Stretch. On spheres and domes, also choose a placement and photo width/height. For plaques, tick **Size plaque to photo** to reshape the face to the first layer's aspect ratio. The Photo map tab shows exactly what will be embossed.
5. **Tune the ornament** — dimensions, walls, openings or plaque foot. Applying a hardware preset is a good starting point for sphere and dome bodies. The **mm / in** switch in the top bar changes every displayed length; the model itself is always stored and exported in millimetres.
6. **Add a stand** if you want one: choose Separate or Integrated in the Display stand control, then adjust its height, lip, pedestal flare and edge chamfer. Plaque feet and the foot controls only appear when a stand is selected. Separate plaque stands also expose plinth width/depth and pocket depth.
7. **Check the 3D relief and the Backlit tab**, then press **Export ZIP**.
8. Slice `ornament.stl` (and `stand.stl` if you chose a separate stand), print, and hold it up to a light.

Settings can be saved to and loaded from JSON with the **Save** and **Load** buttons. Photo data stays in memory on the server and is cleared when the server stops.

## Bodies

| Body | Shape | Light path | Notes |
| --- | --- | --- | --- |
| **Sphere** | Hollow sphere with top and bottom openings plus collars | Bottom opening, with an optional top ribbon/LED collar | The original ornament. Front-only, front + back, or 360° wrap. |
| **Dome** | Body of revolution with a solid base plate and a top opening | Bottom opening through the base plate | More photo area per footprint than a shallow sphere. |
| **Plaque** | Upright flat panel, with a low foot when a stand is selected | Displayed in reflected light; no internal light opening | Photo relief on the front face. Choose a stand to give it a foot and keep it upright. |
| **Curved** | Upright panel whose face bows forward | Like the plaque, but with a gently wrapped face | `Curve depth` controls the sagitta; zero gives a flat plaque. |

Sphere and dome share the opening, collar and projection controls. Plaques replace those with width, face height and border; foot height and foot depth appear only when a stand is selected. The curved variant adds a curve-depth control.

Defaults: 60 mm sphere; 60 mm × 52 mm dome; 80 mm wide plaque with a 100 mm face (no stand) or a 12 mm foot and 112 mm overall with a stand; curved plaque with a 16 mm curve. Walls default to 0.8 mm at white, 2.8 mm exposure/thickness and 2.2 mm outside the photo.

Plaques can size themselves to the photo. Turn on **Size plaque to photo** and the face is reshaped so the photo opening matches the first (base) layer's pixel aspect ratio; with Contain the image then fills the opening without bars. Turning it on keeps the longer current inner side, and editing the plaque width or face height afterwards keeps the dimension you just changed. Stacked photos still use the first layer to drive the ratio. Spheres and domes keep their preset shapes.

## Display stands

Every body can sit on an optional stand. The stand is shaped for the body rather than shared:

| Body | Stand shape | How it holds the ornament |
| --- | --- | --- |
| **Sphere** | Round ring cradle with a vertical or gently flared base | The bottom collar drops into a locating recess; the central hole keeps the light path open. |
| **Dome** | Round ring cradle with a vertical or gently flared base | Same cradle and light hole, sized to the dome's base. |
| **Plaque / Curved** | Low rectangular plinth | A shallow pocket sized to the foot holds the plaque upright. The plaque foot is generated with the stand. |

Choose the mode in **Display stand**:

- **None** — no stand and no foot: a plaque is a plain upright panel with a flat bottom edge.
- **Separate** — the stand is a second watertight part, exported as `stand.stl`. Print it on its base and drop the ornament in. A small clearance is built in so the two parts fit without forcing.
- **Integrated** — the stand is fused into `ornament.stl` as one watertight solid. Holes and the light path are preserved.

Stand controls:

| Control | Default | Applies to | What it does |
| --- | --- | --- | --- |
| **Stand height** | 8.0 mm | all | Total height of the pedestal or plinth. |
| **Stand lip** | 6.0 mm | all | Extra material around the ornament footprint for stability. |
| **Pedestal flare** | 0 mm | all | How much wider the base is than the top. 0 gives a clean vertical side; increase it for a tapered pedestal. |
| **Edge chamfer** | 0 mm | all | Bevels the top and bottom edges so they are less sharp. 0 keeps square edges; the value is clamped to keep every face solid. |
| **Fit clearance** | 0.4 mm | separate | Gap between the ornament and a separate stand's locating recess. |
| **Plinth width / depth** | 0 = auto | separate plaque | Overrides the rectangular plinth footprint. Values are clamped to leave a printable wall around the pocket. |
| **Pocket depth** | 0 = auto | separate plaque | How deep the plaque sits in the pocket. 0 uses a shallow 1.2 mm seat; deeper values are capped to leave a solid floor. |

The ornament sits in a separate stand by its bottom collar (up to 3 mm deep on the default sphere) or by 1.2 mm for a plaque pocket. `settings.txt` records the seat depth, the plinth footprint and the assembled height.

For a separate plaque stand the plinth is sized automatically from the plaque foot plus the stand lip. Leave **Plinth width / depth** at 0 to keep that automatic fit, or enter explicit dimensions. **Pocket depth** only changes plaque stands; round stands keep using the collar-derived seat so the light opening stays clear. Plaque foot height and depth are part of the stand, not the bare panel, so choosing **None** removes the foot as well as the plinth.

## Photo layers

Each photo is a layer on one shared greyscale map. Layers are composited bottom to top before the map is wrapped onto the body.

| Control | What it does |
| --- | --- |
| **Position X / Y** | Moves the layer across the map. Values are fractions of the map half-width/height. |
| **Scale** | Shrinks or enlarges the layer. |
| **Rotation** | Rotates the layer in the map plane. |
| **Fit** | `Contain` keeps the whole photo inside the map, `Cover` fills the map and crops, `Stretch` fills without preserving aspect. |
| **Opacity** | Blends the layer with ones below it. |

The photo map editor uses the same values as the sliders:

- **Drag** a layer to move it.
- **Scroll** to scale.
- **Shift + scroll** to rotate.
- **Double-click** to reset the selected layer.

## Photo placement modes (sphere and dome)

| Mode | Projection | Best for |
| --- | --- | --- |
| **Front only** | Azimuthal equidistant patch centred on the front | A portrait or scene on one side of a bauble. |
| **Front + back** | Two patches, one centred on each side | A photo on both faces, e.g. a name on the back. |
| **360° wrap** | Equirectangular, seam hidden at the back | A panorama that goes all the way around. |

`Photo width` and `Photo height` are angular sizes in degrees. In front-only mode a 110° patch leaves a generous solid border around the picture. Values above roughly 200° wide or 170° tall start to run into the sides or the openings; the app warns you when that happens.

Plaques do not use angular placement: their photo map covers the full rectangular front face, inside the solid border set by `Photo border`.

## Key controls

| Group | Setting | What it does |
| --- | --- | --- |
| Photos | Layer list | Select, reorder, or remove stacked photos. |
| Photos | Layer position, scale, rotation, fit, opacity | Places each photo on the shared map. |
| Ornament | Body | Sphere, dome, flat plaque, or curved plaque. |
| Ornament | Diameter / dome height | Size of sphere or dome. |
| Ornament | Plaque width, face height, border | Size of the plaque face. |
| Ornament | Foot height, foot depth | Size of the plaque foot; shown only when a stand is selected. |
| Ornament | Size plaque to photo | Reshapes a plaque opening to the first layer's aspect ratio (plaques only). |
| Ornament | Curve depth | How far the curved plaque bows forward. |
| Ornament | Display stand | None, a separate part, or fused into the ornament. |
| Ornament | Stand height / lip / flare / chamfer | Size and edge shape of the pedestal or plinth. |
| Ornament | Plinth width / depth, pocket depth | Separate plaque stand footprint and seat depth (0 = auto). |
| Ornament | Wall at white / Exposure (lithophane thickness) | Thinnest and thickest parts of the photo relief. Exposure is capped at 3.1 mm. |
| Ornament | Base wall | Thickness outside the photo. |
| Projection | Placement, width, height, roll, feather | Where and how large the photo appears on a sphere or dome. |
| Openings | Top / bottom opening | Clear hole diameters for sphere and dome. |
| Openings | Collar wall, collar height | Material around each opening. |
| Openings | Solid band at openings | Angle over which the wall blends to full thickness near a hole. |
| Tone | Brightness, contrast, gamma, invert | Adjusts the greyscale used for thickness. |
| Tone | Invert photo, Mirror photo | Flips the tonal sense or mirrors the sampling direction. |
| Relief | Outside / inside | Emboss the photo on the outer or inner surface. |
| Detail & print | Max detail spacing | Upper bound on the distance between mesh points. Exports refine it automatically to the photo's effective pixel pitch, then cap the STL size. |
| Detail & print | Nozzle, layer height | Used for warnings and the print notes in the ZIP. |

Inverting is useful for black-background artwork: a lithophane is thinnest where the photo is brightest, so a white subject on black may need `Invert photo`.

## Hardware presets

| Preset | Layout |
| --- | --- |
| **Ribbon on top + LED below** | Small 8 mm top hole for a ribbon, wide 16 mm bottom opening for an LED puck or fairy light. |
| **LED through the top** | Large 20 mm top opening for an LED module, small 5 mm vent at the bottom. |
| **Small 45 mm ornament** | Petite bauble with a ribbon hole and a 10 mm light opening. |
| **Large 100 mm ornament** | Statement piece for a lamp base or a large LED puck. |

Presets target the sphere and dome hardware openings. They only change the listed values; your photos, layers and tone settings stay as they are. Plaques use the foot controls instead and need no internal light opening.

## Printing

The model is designed around a **0.4 mm nozzle**:

- 0.12 mm layers (0.10–0.16 mm also works)
- Arachne wall generator, or enable “detect thin walls”
- 7 or more perimeters, all walls, no gaps
- 10–15% gyroid or grid infill
- 4–6 top/bottom shells
- 10–20 mm brim
- No supports

**Sphere and dome:** print with the flat bottom ring on the bed and the top collar pointing up.

**Plaques:** with a stand, print with the flat foot or plinth on the bed and the photo facing forward. The low foot keeps the ornament from tipping; keep it solid. With **None** selected the panel has a flat bottom edge and no base, so print a separate holder if it needs to stand up. If the plaque is very tall and narrow, widen it or increase the foot depth.

**Stands:** a separate stand prints flat on its base and needs no supports; a petg/PLA stand is fine. An integrated stand is already oriented correctly in `ornament.stl`—the flat base is on the bed. Keep the locating recess clean so the ornament seats fully.

White or natural PLA/PETG transmits light best for sphere and dome bodies. The thinnest walls are delicate, so remove the brim carefully.

If your slicer complains about the internal surface, lower the minimum wall slightly or increase mesh detail.

### Choosing wall thickness

Every export includes `calibration.stl`: eight 12 × 12 mm tiles from **0.4 to 3.2 mm** in 0.4 mm steps. Print it with the same filament, hold it against your light, and pick the thinnest tile that still blocks enough light. Use that value for “Wall at white” and set **Exposure (lithophane thickness)** a couple of millimetres higher; it can go up to 3.1 mm.

## What's in the export

| File | Contents |
| --- | --- |
| `ornament.stl` | The watertight binary STL, in millimetres. Includes the stand when the integrated mode is selected. |
| `stand.stl` | A separate watertight stand, only when the Separate mode is selected. |
| `settings.txt` | Every setting plus human-readable print notes for the selected body and stand. |
| `preview.png` | A backlit or reflected-light simulation of the finished ornament. |
| `photo_map.png` | The composited photo map as it is projected. |
| `calibration.stl` | The eight-tile thickness coupon. |
| `source.txt` | The original file name (or a summary for multiple layers), when available. |

### Export resolution

The STL is sampled from the same photo map used by the preview. Before export, LithoOrb compares that map's pixel pitch with each photo's pixel pitch on the surface and refines the mesh spacing down to the coarser of the two, so every pixel of usable photo detail gets its own mesh point. The **Max detail spacing** control is an upper bound on that process, not a fixed value.

Very large phone photos can demand millions of triangles. Exports are capped at about **4 million triangles** (roughly 200 MB of binary STL); when the cap applies, the stats panel and `settings.txt` say so. The mesh spacing actually used is shown under **Point spacing**, and the matched or capped state appears under **Export match**.

## How it works

Every body is built as a closed shell:

- **Sphere and dome:** an outer surface and an inner surface are sampled on the same angular grid, with wall thickness taken from the photo at each direction. The two surfaces are joined by a flat annulus at each opening, so there are no open edges. Cylindrical collars extend the openings.
- **Plaques:** front and back faces share the same outline and are joined around the border. The front face carries the photo relief; the back is flat and flares into the foot. The whole panel is a single closed solid.
- **Integrated stands:** the body's bottom rim is routed into a pedestal or plinth instead of a flat cap. The shared rim keeps the result one closed shell, so the exported STL stays watertight and the light hole continues through the stand.
- The relief is embossed on the outside by default; switching to inside keeps the outside smooth.

Sphere and dome front patches use the azimuthal equidistant formula `ρ = angular distance from the patch centre`, with `x = ρ · cos(angle)` and `y = ρ · sin(angle)` scaled by the requested angular width and height. This preserves shapes near the edge of the picture. Full 360° mode uses longitude/latitude sampling with the seam at the back.

Openings are reinforced by blending the wall to maximum thickness over the configured solid band, so the rims and collars stay strong. The inner surface stays smooth, which keeps the inside printable.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The suite covers settings validation, projection orientation, mirroring and roll, plaque sampling, watertightness for all four bodies, analytic mesh counts, preview texture layouts, multi-layer compositing and opacity, STL headers and sizes, calibration tiles, body-aware ZIP contents and print notes, stand geometry and fit across flare, chamfer, plinth size and pocket depth, integrated-stand watertightness and counts, and image tone controls.

## Project layout

```text
litho/
  config.py      settings model, validation, presets
  imaging.py     image loading, layer compositing, tone, preview PNGs
  mapping.py     azimuthal / equirectangular / panel sampling, thickness, textures
  mesh.py        watertight sphere, dome and plaque construction
  resolution.py  photo-matched export spacing and triangle budget
  stl.py         binary STL writer and calibration coupon
  export.py      ZIP packaging and print notes
  server.py      FastAPI endpoints
web/
  index.html     layout
  style.css      styling
  app.js         UI state and API calls
  js/viewer.js   body-aware Three.js preview
  vendor/        vendored Three.js and OrbitControls (offline)
tests/           pytest suite
run.bat          Windows launcher
```

## Limits and roadmap

LithoOrb v1 deliberately focuses on monochrome lithophanes: spheres, domes, and standing plaques.

- No colour or chromophane output.
- No lamp-shade or light-box generators.
- Split-half printing is planned but not implemented yet; v1 exports one piece.
- Photos and layers are kept in memory only and disappear when the server stops.

## License

MIT. See [LICENSE](LICENSE).
