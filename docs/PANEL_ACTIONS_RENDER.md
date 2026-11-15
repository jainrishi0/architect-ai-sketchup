# Render Studio actions (for the panel / UI agent)

Backend: `extension/architect_ai/render_studio.rb` (Ruby, SketchUp) + `extension/architect_ai/render_studio_blender.py`
(runs inside Blender). Every action has the usual panel shape: `args` hash in, `done.call(ok, text, data)` out.
Until the registration lines at the end are added, call them as `ArchitectAI::RenderStudio.<name>(args) { |ok, text, data| ... }`.

One render runs at a time (`render_start` answers `ok:false` while another is busy). `render_start` answers at once;
poll `render_status` every 1-2 s. Closing the panel does not stop a render.

## render_caps {}
`data`: `engines[]` each `{name, available, reason, resolutions[], types[]}` (+ `version`, `device`, `max`, `installed`, `loaded`, `licence` where they apply),
names `vray | cycles | eevee | viewport`; `types` (photo, panorama, video, walkthrough, top); `qualities` (fast, draft, standard, high, ultra);
`quality_engines` (order tried per tier); `resolutions` `{name: [w,h]}` for 16:9; `panorama_resolutions` (2:1, height = the name's height);
`aspects`, `fps`, `lighting`, `samples {still, video}`, `ffmpeg {path, version}|null`, `gpu`, `ram_gb`, `root`, `busy` (id or null),
`post` (ranges), `camera` (option names).

## render_estimate {type, settings}
`data`: `engine` (the one that would run), `width`, `height`, `megapixels`, `frames`, `fps`, `duration_s`, `samples`, `bands`, `seconds`, `human`,
`memory_mb`, `notes[]` (why an earlier engine of the tier was skipped), `calibrated` (true once real renders have been timed on this PC), `warning`.
`ok:false` + `data.refused:true` when the size or engine is impossible; `text` says why (never a silent downscale).

## render_start {type, settings}
`type`: `photo | panorama | video | walkthrough | top`. `settings` (all optional):

| key | values |
|---|---|
| `quality` | `fast` viewport studio look; `draft` Eevee; `standard` / `high` / `ultra` V-Ray if loaded, else Cycles (samples 96 / 256 / 640, video 24 / 48 / 96) |
| `engine` | `auto` (default) or `viewport | eevee | cycles | vray` (refused with a reason if it cannot do this job) |
| `resolution` | `720p 1080p 1440p 2160p 4320p 16k 18k` (16:9 = 1280x720 .. 15360x8640 .. 17280x9720), or `width` + `height` |
| `aspect` | `16:9 4:3 1:1 9:16` (the resolution is the short side); panorama is always 2:1 |
| `fps` / `duration` | video and walkthrough: fps 24 25 30 50 60, duration seconds (1-600; default: walkthrough = route length at about 1 m/s, video = 4 s per scene) |
| `lighting` | `day golden_hour dusk night overcast site_sun` (site_sun = the model's own shadow_info sun) or `{mode, sun_elevation, sun_azimuth}` (degrees; azimuth clockwise from model +Y) |
| `camera` | `{source: current|scene|room|custom|top, scene: name, room_id, eye:[mm], target:[mm], eye_height_mm, fov (horizontal deg), focal_mm (35 mm equivalent), two_point: true, scenes: [names] (video)}` |
| `top_mode` | top view: `plan` (straight down, default) or `axonometric`; roof / ceiling tags are hidden for the render and put back |
| `post` | `{exposure (stops), white_balance_k, contrast (-1..1), bloom (0..1), denoise (true/false)}` |
| `samples`, `vray_minutes`, `folder`, `name`, `keep_frames` | overrides |

`data` = the job: `id, type, engine, quality, status, stage, progress (0-1), width, height, fps, frames, duration_s, estimate_s, eta_s, output, thumb, sidecar, folder, notes[]`.

## render_status {id}
Same job hash plus `elapsed_s`. `status`: `queued | exporting | rendering | encoding | posting | done | failed | cancelled`;
`stage` is a human line ("rendering band 3/11", "rendering frame 40/120"); `progress` 0-1; `eta_s` seconds left; on `done`: `seconds`, `bytes`,
`device`, `metered_stops`, `result`; on `failed`: `error`.

## render_cancel {id}
Stops Blender and its ffmpeg (process tree) or the viewport loop; V-Ray gets a stop request. `status` becomes `cancelled`.

## render_gallery {folder?}
`data.items[]`: every sidecar under `<root>/<date>/` newest first: `id, type, engine, quality, width, height, fps, frames, duration_s, status, created, seconds, output, thumb, sidecar, exists, file_bytes, is_video, settings, notes`.

## render_open {path}
Opens a result in the default app (only inside an `ArchitectAI Renders` folder).

## render_cameras {}
`data`: `current`, `scenes[]` `{name, eye, target, hfov, perspective}` (mm), `rooms[]` `{id, name, type, storey, eye, target, hfov, source: house_views|auto_corner}`,
`walkthrough` `{available, rooms[] (plan order), length_m, door_indexes, points_mm (the route through the doors), preview_mm (smoothed, ~every 400 mm), default_duration_s}`,
`eye_height_mm`, `house_bounds_mm`.

## Output
`<project folder or Documents>/ArchitectAI Renders/<YYYY-MM-DD>/<model>_<type>_<WxH>_<HHMMSS>.png|mp4` + `.json` sidecar (all settings, engine, timings, notes) + `.thumb.jpg`.

## Registration lines (not applied by this agent)
See the end of the agent report; the three files are `main.rb` (load list), `actions.rb` (methods + PUBLIC) and `mcp.rb`.

## 720 degree VR tour: `render_start {type: 'tour', settings}`
Several 360 panoramas (equirectangular, Cycles, 2:1) stitched into one offline viewer. Up to 50 panoramas; each at most 8192x4096 (browser texture limit; default 4096x2048).
`settings`: `rooms: [room id or name, ...]` (from `render_cameras`.rooms; default all rooms) or `cameras: [{name, eye: [x,y,z] mm}]`; `start` (room id / name of the first view, default the first);
`music` (path of an audio file, copied next to the viewer, played from a Music button); plus the usual `quality`, `resolution` / `width` / `height`, `lighting`, `post`, `samples`, `camera.eye_height_mm`.
Panoramas are taken at each room centre at eye height. Hotspots are placed toward the doors between toured rooms (from the house walkthrough record); every room is also in a drop-down.
Result job: `type:'tour'`, `status:'touring'` while it runs (sub-renders are normal panorama jobs, listed in the gallery too), `progress` over all panoramas, then `done` with
`output` = `<stem>_tour/index.html` (open it with `render_open`; it needs no server, no CDN: plain WebGL, panoramas embedded as data URIs in `pano_N.js`), `tour {folder, rooms, hotspots, start, music}`.
Cancel works on the tour id (stops the current panorama).

## Draft first, then render again in higher resolution
`render_start {from: <gallery item id or its sidecar path>, settings: {resolution: '4320p', quality: 'high', ...}}` repeats a gallery item with overrides.
The camera it was rendered from is kept (the same view), everything else comes from the sidecar. Typical flow: `quality: 'fast'` (viewport, seconds) -> pick in the gallery -> render again with `quality: 'high'` and a bigger `resolution`.
The type is taken from the item (a tour re-render is not supported; start a new tour).
