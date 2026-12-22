require 'json'
require 'fileutils'
require 'tmpdir'

module ArchitectAI
  # The Command bar (panel and Room Generator): a request in plain words -> an AI plans a few steps, each a whitelisted
  # ARCHITECT AI action (the MCP bridge's list plus the Room Generator's) -> the steps run one after another through
  # the same actions the buttons use. The AI only names actions and their plain JSON arguments: nothing it writes is
  # ever run as code, a name outside the list is refused, and the only files a step may name are photos the user
  # attached (written "@photo1", "@photo2"). Planning runs ai/command_ai.py beside SketchUp (never blocking it): the
  # local model by default; a cloud model only when the owner chose one and set its key under AI connections.
  module Commander
    SCRIPT = File.join(__dir__, 'ai', 'command_ai.py').freeze
    HOME = File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI').freeze
    PROVIDERS = File.join(HOME, 'ai_providers.json').freeze # the owner's AI connections (keys stay on this computer)
    MAX_STEPS = 8
    KINDS = { 'local' => 'Local AI (Ollama, this computer)', 'openai' => 'OpenAI-compatible', 'gemini' => 'Google Gemini', 'anthropic' => 'Anthropic Claude' }.freeze
    ENV_KEYS = { 'openai' => %w[OPENAI_API_KEY], 'gemini' => %w[GEMINI_API_KEY GOOGLE_API_KEY], 'anthropic' => %w[ANTHROPIC_API_KEY] }.freeze
    LOCAL_URL = %r{\Ahttps?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?(/|\z)}
    FILE_ARG = /(\A|_)(paths?|files?|folder|dir|photos?|images?|refs?|init|masks?|audio)(_|\z)/i # whole name parts: "direction" is not a dir (it refused a section, 2026-11-15)
    EXTRA = {
      'room_generator_spaces' => ["The open project's spaces (rooms) the Room Generator can build: id, name, type, storey", false],
      'room_generator_generate' => ['Build one space of the open project from a room photo with the local vision AI: its furniture, finishes and ' \
                                    'fittings placed in that space (args: space: its id or name, e.g. "Bedroom 3"; photo: "@photo1"; ' \
                                    'type: bedroom|living room|dining room|study|kitchen|bathroom, optional)', true],
      'furnimaker_open' => ['Open FurniMaker (a furniture photo to an editable model)', false],
      'room_generator_open' => ['Open the Room Generator window', false],
      'room_generator_change' => ['Change only the named things in the room last generated and rebuild it in place (args: finishes {floor, walls, rug_size mm, rug_shape, ceiling, bedding_colour [r,g,b], rug_colour [r,g,b], wall_colour [r,g,b], floor_colour [r,g,b] ...}; drop [piece kinds to leave out]; set [{kind, colour [r,g,b]}])', true],
      'design_reader_open' => ['Open the Design Reader window: read every detail of a photo before modelling it, then check the model against it', false]
    }.freeze

    # name => [description, changes the model?, schema or nil]
    def self.catalog = MCP.tools.merge(EXTRA.transform_values { |d, w, s| [d, w, s] }).merge(more)

    # ---- the rest of the actions the owner can ask for in words: precise descriptions + argument schemas ----
    # Only plain JSON values; a file-like argument (path, file, dir, photo, image) is never listed: the file dialog opens instead.
    def self.t(d = nil) = { 'type' => 'string', 'description' => d }.compact
    def self.n(d = nil) = { 'type' => 'number', 'description' => d }.compact
    def self.b(d = nil) = { 'type' => 'boolean', 'description' => d }.compact
    def self.e(*v) = { 'type' => 'string', 'enum' => v }
    def self.o(props = {}, req = []) = { 'type' => 'object', 'properties' => props, 'required' => req }.reject { |_, v| v == [] }

    # id (room type, style) of the built-in presets, so "the Japandi bedroom preset" needs no lookup step
    def self.preset_ids
      Presets.all.select { |p| p['source'] == 'builtin' }.map { |p| "#{p['id']} (#{p['room_type']} #{p['style']})" }.join(', ')
    rescue StandardError
      'see presets_list'
    end

    def self.more
      @more ||= {
        'ai_plan' => ['Draft a floor plan (options A-C, one or more floors) from a brief and build it. Give text = the WHOLE instruction in the owner words, ' \
                      'including every rule to follow (wall thickness, Vastu, room positions, style, codes); the local AI reads it. Or brief = the form (no AI): bhk 0-10, ' \
                      'carpet_sqft, floors 1-5, facing N|E|S|W, plot_ft [width, depth], rooms [{type, count, note}], style, concept, must_have [words], avoid [words]. ' \
                      'Room types: living dining kitchen bedroom bathroom study hall landing garage shaft room wardrobe theatre utility pantry', true,
                      o('text' => t('the whole brief and rules'), 'brief' => { 'type' => 'object' })],
        'house_design' => ['Change the interior design of the built house from words, read by the local AI into checked design changes (finishes, ceilings, panelling, ' \
                           'lighting, furniture style; structure never moves). text = the whole request including rules to follow. room_id limits it to one room (default: the selected room, else the whole house). ' \
                           'apply false = preview only, true = rebuild in one undo step', true,
                           o('text' => t, 'room_id' => t('a room id from model_info rooms, e.g. G-R3'), 'apply' => b, 'option' => n('apply option n of a previewed set'))],
        'plan_edit' => ['Edit the drafted plan in words (rooms, sizes, doors, windows, balconies, furniture); text = the whole instruction. apply true builds it, false = preview version', true,
                        o('text' => t, 'ai' => b, 'floor' => n, 'apply' => b)],
        'house_qa' => ['Check the house against every planning, structure and comfort rule; lists failing rules with their fix', false, o],
        'house_package' => ['Build the issue package of the house (drawings, schedules, documents)', true, o],
        'house_documents' => ['Export the house documents (plans, schedules) next to the saved model', true, o],
        'house_scenes' => ['Create the AI scenes (one camera scene per floor and room view)', true, o],
        'present_style' => ['Presentation style of the SketchUp view: variant clean_white (white, thin dark edges, textures, soft shadows), linework, presentation, dark_studio; status reads it', true,
                            o('variant' => e('clean_white', 'linework', 'presentation', 'dark_studio', 'status'))],
        'present_restore' => ['Give back the style the user had before the presentation style', true, o],
        'present_views' => ['Presentation views as scenes + 4K PNG: kinds dollhouse, plan, cutaway (per room), eye (eye-level per room); rooms = ids or names (default the main rooms)', true,
                            o('kinds' => { 'type' => 'array', 'items' => e('dollhouse', 'plan', 'cutaway', 'eye') }, 'rooms' => { 'type' => 'array', 'items' => t }, 'style' => t, 'width' => n)],
        'present_room_axon_sheet' => ['Labelled axonometric section sheet of a room (room = id or name; default the selected room or the largest bedroom): callouts and dimensions, SVG + PNG + PDF', true, o('room' => t)],
        'present_furniture_sheet' => ['Furniture detail sheet (the selected piece, or object = a name like dining table): top and front views with dimensions, exploded axonometric, perspective with callouts, materials', true,
                                      o('object' => t, 'set' => b)],
        'present_board' => ['Board of a room: its dimensioned wall elevations above matching eye-level views (images = rendered pictures to use instead, one per wall)', true,
                            o('room' => t, 'images' => { 'type' => 'array', 'items' => t })],
        'present_deck' => ['PowerPoint deck of the project (PPTX, 16:9): a cover, the plan and dollhouse views, and the A1 drawing sheet and the elevations-and-views board of every room, a slide each; rooms = ids or names (default the main rooms); images = renders to add; views / sheets / boards false leave those out; made in the background (SketchUp stays usable, the panel shows it with Cancel) unless background is false', true,
                           o('rooms' => { 'type' => 'array', 'items' => t }, 'images' => { 'type' => 'array', 'items' => t }, 'views' => b, 'sheets' => b, 'boards' => b, 'dir' => t, 'background' => b)],
        'cad_wardrobe_sheets' => ['CAD wardrobe drawing sheets (DXF + SVG + PNG): elevations, plan, sections, 1:5 details; sizes from the largest bedroom wardrobe unless width_mm / height_mm / depth_mm / preset are given', true,
                                  o('width_mm' => n, 'height_mm' => n, 'depth_mm' => n, 'preset' => t)],
        'cad_ceiling_halo' => ['CAD halo-tiers false-ceiling drawing set (22 sheets, fixed 4877 x 4572 mm room)', true, o],
        'cad_feature_walls' => ['CAD feature-wall elevations, wall panel section and false-ceiling plan of each bedroom and living room of the house (sides = N, NESW)', true, o('sides' => t)],
        'cad_interior_sheets' => ['CAD kitchen and bathroom elevations, toilet detail, section and ceiling plan of the house', true, o],
        'cad_plan_audit' => ['Audit the built plan against the design-check rules and list the failures', true, o],
        'cad_block_library' => ['Where the owner CAD block library is, the wardrobe the CAD sheets will use and the last CAD runs', true, o],
        'house_layout' => ['Make a LayOut sheet set from the AI scenes (SketchUp Pro)', true, o],
        'project_pipeline' => ['Run the project pipeline tasks and report their status', true, o],
        'navigator' => ['List the floors and rooms of the house that can be shown or zoomed to', false, o],
        'navigator_show' => ['Show one floor (floor = its name) and optionally zoom to a room (room = room id)', true, o('floor' => t, 'room' => t)],
        'render' => ['Save a 4K picture of the current view (a Save dialog opens for the file name)', false, o],
        'render_photoreal' => ['Photoreal render of the model with V-Ray; dry_run true only checks it can run', false, o('dry_run' => b)],
        'boq_export' => ['Save the bill of quantities as a file (a Save dialog opens)', false, o],
        'upgrade_room' => ['Rebuild the selected plain ARCHITECT AI room as a finished room (size and openings kept)', true, o],
        'furnish_room' => ['Furnish the selected ARCHITECT AI room; room_type bedroom|living|dining|study|kitchen|bathroom', true, o('room_type' => t)],
        'insert_furniture' => ['Build one piece of furniture in the selected room (item = a name from furniture_catalog)', true, o('item' => t)],
        'presets_list' => ['List the Inspiration library presets (looks) for a room type and the rooms of the house they fit', false,
                           o('room_type' => e('living', 'bedroom', 'kitchen', 'bathroom', 'dining', 'kids', 'office', 'balcony', 'prayer'), 'source' => e('builtin', 'mine'), 'q' => t)],
        'presets_apply' => ['Apply a preset to a room (room_id) or to every room that fits it (all_of_type true); apply false previews; force true for a room of another type. ' \
                            'A text preset takes seconds, a photo or mood board preset minutes per room (local AI). Built-in ids: ' + preset_ids, true,
                            o('id' => t('preset id from presets_list'), 'room_id' => t, 'all_of_type' => b, 'force' => b, 'apply' => b), ['id']],
        'presets_add' => ['Add inspiration images to the library; a file dialog opens to pick them (args: room_type, kind photo|moodboard, name, style)', true,
                          o('room_type' => t, 'kind' => e('photo', 'moodboard'), 'name' => t, 'style' => t), %w[room_type kind]],
        'presets_remove' => ['Remove one of the owner presets (never a built-in one)', true, o('id' => t), ['id']],
        'object_flip' => ['Mirror the selected furniture piece in place along its own x, y or z axis', true, o({ 'axis' => e('x', 'y', 'z') }, ['axis'])],
        'object_rotate' => ['Turn the selected furniture piece by deg degrees about its own x, y or z axis (z = turn on the floor)', true, o({ 'axis' => e('x', 'y', 'z'), 'deg' => n }, %w[axis deg])],
        'object_align' => ['Put the selected piece on the floor, back against the nearest wall of its room, or in the centre of the room', true, o({ 'to' => e('floor', 'wall', 'centre_room') }, ['to'])],
        'object_duplicate' => ['Copy the selected piece beside itself; offset_mm [x, y] optional', true, o('offset_mm' => { 'type' => 'array', 'items' => n })],
        'object_replace' => ['Swap the selected piece for a library furniture item (asset_id from assets_list); fit keep_size or keep_scale', true, o({ 'asset_id' => t, 'fit' => e('keep_size', 'keep_scale') }, ['asset_id'])],
        'object_visibility' => ['Hide / show or lock / unlock the selected piece', true, o('hide' => b, 'lock' => b)],
        'object_delete' => ['Delete the selected furniture piece (never structure); needs confirm true', true, o({ 'confirm' => b }, ['confirm'])],
        'sim_report' => ['Live simulation of the built house for its site: daylight (glazing to floor, orientation, direct sun hours 21 Mar / 21 Jun / 21 Dec), ventilation (openable area, cross ventilation, prevailing wind), carpet and built-up areas, and the house QA rules merged into pass / warn / fail with fixes', false, o('north_angle' => n)],
        'sim_sun_set' => ['Set SketchUp shadows to the site for a date and time (date YYYY-MM-DD, time HH:MM, north_angle)', true, o('date' => t, 'time' => t, 'north_angle' => n)],
        'sim_shadow_study' => ['Hourly shadow study as images or scenes (dates, hours, mode images|scenes|both, folder, width)', true, o('mode' => t, 'folder' => t, 'width' => n)],
        'site_lookup' => ['Site and climate of a place: surroundings, 10-year climate, rain, wind rose, sun path, overshadowing at a floor height, design advice (query = address or lat,lon; floor or height_m; facing_deg)', false, o('query' => t, 'floor' => n, 'height_m' => n, 'facing_deg' => n)],
        'site_apply_sun' => ['Set the model shadows (latitude, longitude, time zone) from the last site lookup', true, o],
        'site_open_map' => ['Open the site of the last lookup in Google Maps / OpenStreetMap in the browser', false, o],
        'layers_list' => ['List the building layers (roof, walls, structure, openings, finishes, ceilings, furniture, decor, lighting, landscape) with counts', false, o],
        'layers_isolate' => ['Show only one building layer (view only); storey optional', false, o({ 'layer' => t, 'storey' => t }, ['layer'])],
        'layers_show_all' => ['Show every building layer again exactly as before', false, o],
        'layers_select' => ['Select all parts of one layer (then Modify applies to them)', false, o({ 'layer' => t, 'storey' => t }, ['layer'])],
        'layers_regenerate' => ['Rebuild only one layer: finishes, ceilings, furniture, decor or lighting (room_id optional); structure is never rebuilt', true, o({ 'layer' => t, 'room_id' => t }, ['layer'])],
        'render_caps' => ['What the renderers on this computer can do: engines (V-Ray, Blender Cycles / Eevee, viewport), max resolution, ffmpeg', false, o],
        'render_ai_caps' => ['What the AI render layer can do here: art director model, camera planner, local enhancers and upscalers, cloud keys, missing renderer hooks', false, o],
        'render_ai_direct' => ['Art-directed render of a view: draft rounds judged by the local vision model and tuned (exposure, white balance, contrast, lens, verticals), then the final; mode fast = low samples + OIDN + local upscale. camera (scene / room / current), settings (resolution, quality, lighting), rounds', false, o({ 'camera' => { 'type' => 'object' }, 'settings' => { 'type' => 'object' }, 'rounds' => n, 'mode' => e('directed', 'fast'), 'type' => e('photo', 'panorama') })],
        'render_ai_status' => ['Progress and result of an AI render or storyboard job (id)', false, o({ 'id' => t }, ['id'])],
        'render_ai_cancel' => ['Cancel an AI render job (id)', false, o({ 'id' => t }, ['id'])],
        'render_ai_cameras' => ['Plan interior cameras per room (hero, corner, 360 panorama point) and a smooth walkthrough path through the doors; creates SketchUp scenes (AI ...)', true, o({ 'rooms' => { 'type' => 'array' }, 'scenes' => b, 'walk' => b, 'pano' => b })],
        'render_ai_walkthrough' => ['Render the AI walkthrough path as a video (or a 360 tour, or the house route): type video | tour | walkthrough, duration_s, fast, settings (resolution, fps, lighting)', true, o({ 'type' => e('video', 'tour', 'walkthrough'), 'duration_s' => n, 'fast' => b, 'settings' => { 'type' => 'object' } })],
        'render_ai_storyboard' => ['Camera director: text like "90-second walkthrough, start aerial, entrance, living, kitchen, master bedroom, terrace, end sunset" -> a storyboard (shots, path, duration, speed, transitions, estimate) to approve; then { id, approve: true } renders it', true, o({ 'text' => t, 'id' => t, 'approve' => b, 'settings' => { 'type' => 'object' } })],
        'render_ai_enhance' => ['Enhance a finished render picture with the local models (hybrid / cloud only with a key and consent from the owner, never from a plan), geometry-gated; saves a separate AI-enhanced / AI-upscaled file, the render is never overwritten', false, o({ 'image' => t, 'id' => t, 'mode' => e('local', 'hybrid', 'cloud'), 'scale' => n })],
        'render_start' => ['Render: type photo | panorama | video | walkthrough | top | tour; settings: resolution 720p|1080p|1440p|2160p|4320p|16k|18k, aspect, quality fast|draft|standard|high|ultra, fps 24|25|30|50|60, duration_s, lighting day|golden_hour|dusk|night|overcast|site_sun, camera (current, a scene name, or a room), post; or from = a gallery item id to render it again bigger', false, o({ 'type' => e('photo', 'panorama', 'video', 'walkthrough', 'top', 'tour'), 'settings' => { 'type' => 'object' }, 'from' => t })],
        'ai_view_render_start' => ['AI Render this view: the current camera as a photoreal picture on the local GPU (mood preset, strength, preserve, variations, aspect, size 4k|2k|none, init view|cycles, style_ref auto, engine local|cloud: cloud needs consent from the owner in the AI Render window, a plan cannot give it)', true, o({ 'preset' => e('morning', 'golden', 'evening', 'moody', 'bright', 'none'), 'strength' => n, 'preserve' => n, 'variations' => n, 'aspect' => e('view', '16:9', '4:5', '3:4', '9:16'), 'size' => e('4k', '2k', 'none'), 'init' => e('view', 'cycles'), 'style_ref' => t, 'engine' => e('local', 'cloud', 'auto') })],
        'ai_concept_start' => ['Concept images from a brief in words on the local GPU (SDXL): brief = what to show; presets from '                                "#{AIStudio::PRESETS.join(' ')}; discipline architecture|interior|landscape|urban|product; aspect 16:9|4:3|3:2|1:1|3:4|2:3|9:16|21:9; "                                'mode fast|balanced|best; hd none|2k|4k|8k; count 1-4; negative = what to keep out; op tile = a seamless material picture of the brief (e.g. "honed travertine"). (Editing a picture: op image|fill|extend|remove '                                'with a picture and a painted mask is done in the AI Studio window.) Follow it with ai_view_render_status (id)', false,
                               o({ 'brief' => t, 'presets' => { 'type' => 'array', 'items' => { 'type' => 'string' } }, 'discipline' => t, 'aspect' => t,
                                   'mode' => e('fast', 'balanced', 'best'), 'hd' => e('none', '2k', '4k', '8k'), 'count' => n, 'negative' => t,
                                   'op' => e('text', 'tile') }, ['brief'])],
        'ai_video_start' => ['A short video from the current SketchUp view: a camera move through the picture (2.5D depth parallax, no scene motion). '                              'move push_in|pull_out|pan_left|pan_right|rise|fall|orbit_left|orbit_right; seconds 1-20; fps 24|25|30; amount 0.2-2 (travel); '                              'effects [rain|snow|fog] (procedural weather); source view (default) | render (AI-renders the view first with mood preset, then moves through the render). '                              'Follow it with ai_view_render_status (id)', false,
                             o({ 'move' => e('push_in', 'pull_out', 'pan_left', 'pan_right', 'rise', 'fall', 'orbit_left', 'orbit_right'), 'seconds' => n, 'fps' => n, 'amount' => n,
                                 'effects' => { 'type' => 'array', 'items' => e('rain', 'snow', 'fog') }, 'source' => e('view', 'render'),
                                 'preset' => e('morning', 'golden', 'evening', 'moody', 'bright', 'none') })],
        'ai_day_night_start' => ['Day to night video of the current view: two AI renders (day mood, evening mood, same seed), then a camera move that cross-fades '                                  'from day to night. day/night = mood presets (default bright / evening); move; seconds 2-20; ' \
                                 'scenes "all" or [names] = the same for every saved scene (up to 6)', false,
                                 o({ 'day' => t, 'night' => t, 'move' => t, 'seconds' => n, 'scenes' => { 'anyOf' => [e('all'), { 'type' => 'array', 'items' => t }], 'description' => 'all, or scene names; leave out for this view' } })],
        'ai_render_batch' => ['AI Render every saved scene (or scenes [names]) with one mood and seed; match true (default) gives every later scene the first '                               "result's look. preset, variations 1-3, size 2k|4k|none", false,
                              o({ 'scenes' => { 'type' => 'array', 'items' => { 'type' => 'string' } }, 'preset' => t, 'match' => b, 'variations' => n, 'size' => t })],
        'ai_board_start' => ['A3 presentation board (PNG pages + one PDF) of finished AI results: ids [job ids], or the last n results (default 4); '                             'per_page 1|2|4, title, subtitle. Captions come from each result', false,
                             o({ 'ids' => { 'type' => 'array', 'items' => t }, 'last' => n, 'per_page' => n, 'title' => t, 'subtitle' => t })],
        'ai_studio_open' => ['Open AI Studio (render, concept, video, model and agent in one window); tab render|concept|video|model|agent', false, o({ 'tab' => e('render', 'concept', 'video', 'model', 'agent') })],
        'ai_view_render_status' => ['Progress and result of an AI view render (id)', false, o({ 'id' => t }, ['id'])],
        'ai_view_render_cancel' => ['Cancel an AI view render (id)', false, o({ 'id' => t }, ['id'])],
        'render_gallery' => ['List past renders (images, panoramas, videos, tours) with their settings', false, o],
        'render_cameras' => ['Cameras for rendering: saved scenes, one per room, and the walkthrough path', false, o],
        'floor_info' => ['Read the storeys: levels, room heights, slabs, false ceilings, rooms and areas, wall / floor opacity', false, o],
        'floor_set' => ['Set storey heights: room_height_mm 2400-4500 and slab_mm 100-300 apply to EVERY storey (rebuilds the plan); ceiling_mm sets a false ceiling on the named storey ' \
                        '(100-600 below the slab). storey = a name or index (default 0)', true,
                        o('storey' => t, 'room_height_mm' => n, 'slab_mm' => n, 'ceiling_mm' => n)],
        'floor_opacity' => ['Make walls and/or floors transparent to see inside: walls_pct / floors_pct 0-100 (100 opaque), reset true restores. Edits the model materials', true,
                            o('walls_pct' => n, 'floors_pct' => n, 'reset' => b)],
        'plan_tools' => ['List the plan tools (doors, windows, balcony, wall move, partition, staircase ...) with their variants and what each needs', false, o],
        'plan_tool_apply' => ['Edit the drafted plan with one tool: tool and variant from plan_tools, room_id (e.g. G-R3), wall n|e|s|w, offset_mm, width_mm, depth_mm, size_mm, corner, to_room_id, floor. ' \
                              'Examples: tool door variant single room_id G-R2 wall s; tool window variant bay room_id G-R1 wall e. Variants: ' +
                              ((Floorplan::TOOLS.reject { |x| x[5].empty? }.map { |x| "#{x[0]} #{x[5].map(&:first).join('|')}" }.join('; ')) rescue 'see plan_tools'), true,
                              o('tool' => t, 'variant' => t, 'room_id' => t, 'wall' => e('n', 'e', 's', 'w'), 'offset_mm' => n, 'width_mm' => n, 'depth_mm' => n, 'size_mm' => n,
                                'corner' => t, 'to_room_id' => t, 'floor' => n), ['tool']],
        'object_selected' => ['Read the one selected group or component: size mm, height above floor, rotation, materials, whether it can be edited', false, o],
        'object_set' => ['Resize / lift / turn the selected object (not structure): length_mm, width_mm, height_mm 10-20000, uniform true scales all sides from the first size, floor_mm lowest point above the floor, rotation_deg absolute', true,
                         o('length_mm' => n, 'width_mm' => n, 'height_mm' => n, 'uniform' => b, 'floor_mm' => n, 'rotation_deg' => n)],
        'object_material_replace' => ['Replace one material of the selected object (from = a material name from object_selected, to = an asset id from assets_list or a model material). scope object|same_in_model', true,
                                      o('from' => t, 'to' => t, 'scope' => e('object', 'same_in_model')), %w[from to]],
        'object_material_adjust' => ['Move / scale / turn the texture of one material on the selected object: angle_deg, offset_u_pct, offset_v_pct, scale_u_pct, scale_v_pct (100 = as is), reset true', true,
                                     o('material' => t, 'angle_deg' => n, 'offset_u_pct' => n, 'offset_v_pct' => n, 'scale_u_pct' => n, 'scale_v_pct' => n, 'reset' => b), ['material']],
        'viewport_look' => ['SketchUp view look: studio (textures, soft shadows, no edges clutter), plain (back to before), status', false, o('mode' => e('studio', 'plain', 'status'))],
        'model_snapshot' => ['A picture of the model view: view current|2d|3d|exploded (exploded: floor = a floor name)', false, o('view' => e('current', '2d', '3d', 'exploded'), 'floor' => t)],
        'panel_size' => ['Resize this panel: mode full|half|compact', false, o('mode' => e('full', 'half', 'compact'))],
        'ar_export' => ['Export the model for AR / VR viewing (a .glb or .usdz file next to the project) and open its folder', false, o('format' => e('glb', 'usdz'))],
        'furniture_schedule' => ['Furniture schedule of every ARCHITECT AI furniture piece in the model: items, sizes, boards, hardware, upholstery totals (read-only)', false, o],
        'furniture_schedule_export' => ['Save the last furniture schedule as a CSV file (a Save dialog opens); run furniture_schedule first', false, o],
        'furniture_manufacturing' => ['Shop data of the selected furniture piece: machining (hinge cups, plate holes, shelf pins, cams, dowels, grooves, handle holes, runner screws), nesting on sheets, edge banding metres per thickness, hardware counts and one DXF per panel (folder beside the model or under A:\SKETCHUP\ArchitectAI_exports; never C:)', false, o],
        'furniture_shop_sheet' => ['Shop drawing sheet of the selected furniture piece: plan, front, side, section, exploded view, part and hardware schedules, title block (DXF, DWG, PDF, PNG; plotted QC)', false, o],
        'modelling_tools_list' => ['List the interactive modelling tools (furniture and joinery, transform, architecture, geometry quality) and saved recipes; read-only', false, o],
        'modelling_tool' => ['Activate an interactive modelling tool by id (from modelling_tools_list); the owner then picks in the viewport', true, o('tool' => t)],
        'recipe_run' => ['Run a saved JSON recipe by name (from A:/SKETCHUP/ArchitectAI_recipes) in one undo step', true, o('name' => t)],
        'furniture_nl' => ['Change the selected Studio piece by a typed command (text): sizes in mm/cm/m/ft-in, shelves, drawers, shutters, door style overlay|inset|shaker|glass|sliding, finish, handles; one undo step', false, o('text' => t)],
        'furniture_fit' => ['Clearance and ergonomic check of every Studio piece against its room: walkways, door and drawer fronts, bed sides, door swings, window sills, kitchen aisle and work triangle; offenders are selected; read-only', false, o],
        'terrain_from_contours' => ['Terrain surface from the selected contour edges or curves (each at its height); optional boundary and pad faces; reports slope and cut/fill; one undo step', false, o('max_spacing' => t, 'level' => t)],
        'site_massing_build' => ['Site massing on the selected plot face: setbacks, FAR, ground coverage %, height limit and floor height give the buildable envelope and one block per floor; one undo step', false, o('setback' => t, 'far' => t, 'coverage_pct' => t, 'height_limit' => t, 'floor_height' => t)],
        'apply_material' => ['Apply one material to the selected faces, groups or components: material {name, color [r, g, b] 0-255, alpha 0-1 optional}, e.g. walnut brown [92, 64, 51]', true,
                             o({ 'material' => o({ 'name' => t, 'color' => { 'type' => 'array', 'items' => n }, 'alpha' => n }, %w[name color]) }, ['material'])],
        'layers_toggle' => ['Hide or show one building layer (roof, walls, structure, openings, finishes, ceilings, furniture, decor, lighting, landscape): visible true shows, false hides; storey or room_id optional', true,
                            o({ 'layer' => t, 'visible' => b, 'storey' => t, 'room_id' => t }, %w[layer visible])],
        'floor_add' => ['Add a floor above or below the drafted plan (where above|below). Not available yet: it explains why and what to do (draft the plan again with more floors)', false, o({ 'where' => e('above', 'below') }, ['where'])],
        'cad_from_image' => ['Image to CAD: a PNG or JPEG plan drawing (dark lines on a light page) becomes an editable DXF: walls as closed polylines on A-WALL, thin lines on A-LINE, what it cannot read (arcs, text, hatching) boxed on A-UNCLASSIFIED. Scale is never guessed: mm_per_px, or known_mm with known_px, or overall_width_mm; without one the DXF is in pixels. Writes the DXF, an overlay picture and a report', true,
                             o('image' => t, 'mm_per_px' => n, 'known_mm' => n, 'known_px' => n, 'overall_width_mm' => n, 'dir' => t)],
        'image_remove_background' => ['Background remover: a picture of a piece (furniture, a plant, an object) without its background: a transparent PNG and a mask, cut out on this computer, nothing uploaded. A plain backdrop or a picture already cut out works best; on a busy picture draw a box round the subject (box = fractions x0 y0 x1 y1); a part it missed, such as a metal or mirror table panel, is added with include = boxes round it; a thin rail or mesh nothing was kept of is added with add = polygons (flat fractions x1 y1 x2 y2 ...). Writes <name>_cutout.png and <name>_mask.png', true,
                                      o('image' => t, 'box' => { 'type' => 'array', 'items' => n }, 'include' => { 'type' => 'array', 'items' => { 'type' => 'array', 'items' => n } }, 'erase' => { 'type' => 'array', 'items' => { 'type' => 'array', 'items' => n } }, 'add' => { 'type' => 'array', 'items' => { 'type' => 'array', 'items' => n } }, 'dir' => t)],
        'drawings_rooms' => ['List the rooms that drawings and schedules can be made for', false, o],
        'drawings_space_section' => ['Section drawing through a room (the selected one, or room = id or name), looking N, E, S, W or both directions: scenes + SVG/DXF', true,
                                     o('room' => t('room id like F-R1 or name; default the selected room'), 'direction' => e('both', 'N', 'E', 'S', 'W'))],
        'drawings_room_elevations' => ['The interior elevations of a room (selected, or room = id or name) with dimensions and labels: four compass views of a rectangular room, one per wall of any other shape', true, o('room' => t)],
        'drawings_room_wall_elevations' => ['One square-on elevation for every wall of a room at any angle (L-shaped, bayed or splayed rooms too), each with a key plan; walls = wall numbers, default all', true,
                                            o('room' => t, 'walls' => { 'type' => 'array', 'items' => { 'type' => 'integer' } })],
        'drawings_room_ceiling' => ['Reflected ceiling plan and dimensioned floor plan of a room (selected, or room = id or name)', true, o('room' => t)],
        'drawings_room_plan' => ['Dimensioned floor plan of a room (selected, or room = id or name)', true, o('room' => t)],
        'drawings_room_sheet' => ['One A1 sheet of a room: plan, ceiling plan, sections, elevations, schedules, title block (room = id or name; default the selected room)', true, o('room' => t)],
        'model_elevations' => ['Exterior elevations of ANY model (the selected groups/components, or the whole model) with level marks and overall dimensions: SVG/DXF + scenes', true,
                               o('sides' => { 'type' => 'array', 'items' => e('N', 'E', 'S', 'W') }, 'scope' => e('selection', 'model'), 'ground_mm' => n('height of level +0, mm; default a floor at z 0 near the bottom, else the lowest floor at the bottom, else the bottom'), 'pdf' => b)],
        'model_section' => ['Section of ANY model: along the selected edge, line_mm [[x,y],[x,y]], or look N/E/S/W at at_mm (default through the middle); cut faces filled and hatched', true,
                            o('line_mm' => { 'type' => 'array', 'items' => { 'type' => 'array', 'items' => n } }, 'look' => e('N', 'E', 'S', 'W'), 'at_mm' => n('cut position along the looking axis, mm'),
                              'flip' => b('look the other way along a line'), 'name' => t('section letter, default A'),
                              'kind' => e('section', 'elevation'), 'limit' => b('on a line: only as wide as the line (default true)'), 'scope' => e('selection', 'model'), 'pdf' => b, 'ground_mm' => n('height of level +0, mm; default a floor at z 0 near the bottom, else the lowest floor at the bottom, else the bottom'))],
        'model_plan' => ['Plan of ANY model cut 1200 mm above a floor level (level = index from 0, default the lowest) or at cut_mm (absolute height)', true,
                         o('level' => n('index from 0 into plan_levels of an earlier result (the floors a plan can be cut above)'), 'cut_mm' => n('absolute cut height, mm'), 'scope' => e('selection', 'model'), 'pdf' => b, 'ground_mm' => n('height of level +0, mm; default a floor at z 0 near the bottom, else the lowest floor at the bottom, else the bottom'))],
        'model_drawing_set' => ['Full drawing set of ANY model in one go: 4 elevations, sections A (looking N) and B (looking E) through the middle, a plan at every floor level', true,
                                o('scope' => e('selection', 'model'), 'ground_mm' => n('height of level +0, mm; default a floor at z 0 near the bottom, else the lowest floor at the bottom, else the bottom'), 'pdf' => b)],
        'schedules_finish' => ['Finish schedule (floor, walls, ceiling with measured areas) of a room (room = id or name) or the whole house (all true)', false, o('room' => t, 'all' => b)],
        'schedules_doors_windows' => ['Door and window schedule (sizes, sill heights, counts) of a room (room = id or name) or the house (all true)', false, o('room' => t, 'all' => b)],
        'schedules_furniture' => ['Furniture, decor and lighting schedule of a room (room = id or name) or the house (all true)', false, o('room' => t, 'all' => b)],
        'site_sun' => ['Sun position (altitude, azimuth, compass) for a place and time: lat, lon (or the last site lookup), date YYYY-MM-DD, time HH:MM, utc_offset_h; read-only', false,
                       o('lat' => n, 'lon' => n, 'date' => t, 'time' => t, 'utc_offset_h' => n)],
        'phase_set' => ['Renovation phase of the selected groups and components: existing, demolish or new (clear: no phase). Drawings then take phase = existing | demolition | proposed', true,
                        o({ 'phase' => e('existing', 'demolish', 'new', 'clear') }, ['phase'])],
        'phase_list' => ['How many objects in the model are phased existing, demolish or new', false, o]
      }.tap do |all| # every drawing can be drawn for a renovation phase
        %w[drawings_space_section drawings_room_elevations drawings_room_wall_elevations drawings_room_ceiling drawings_room_plan drawings_room_sheet
           model_elevations model_section model_plan model_drawing_set schedules_finish schedules_doors_windows schedules_furniture].each do |k|
          all[k][2]['properties']['phase'] = e('existing', 'demolition', 'proposed') if all[k]
        end
      end
    end

    # What the AI may know of the open model: its house and rooms, the selection, the attached files' names, the project rules.
    def self.context(attached)
      m = Sketchup.active_model
      sel = m.selection.to_a.first(5).map { |e| e.respond_to?(:name) && !e.name.to_s.empty? ? e.name : e.typename }
      ctx = MCP.model_info.slice('title', 'house', 'storeys', 'rooms').merge('selection' => sel, 'attached' => attached.map { |p| File.basename(p) })
      room = (AIDesign.context(House.find)&.dig('room') rescue nil)
      ctx['selected_room'] = room.slice('id', 'name', 'type') if room.is_a?(Hash)
      one = m.selection.size == 1 ? m.selection.first : nil
      ctx['selected_object'] = (one.name.to_s.empty? ? one.definition.name : one.name).to_s if one.respond_to?(:definition)
      mat = m.materials.current
      ctx['active_material'] = mat.display_name if mat
      ctx['screen'] = @screen.to_s unless @screen.to_s.empty?
      ctx
    end

    # The copilot's context chip: what short prompts like "make it warmer" or "bigger" apply to. args screen = the open tab.
    def self.context_chip(args)
      @screen = args['screen'].to_s[0, 40]
      c = context([])
      { 'room' => c.dig('selected_room', 'name'), 'room_id' => c.dig('selected_room', 'id'), 'object' => c['selected_object'],
        'material' => c['active_material'], 'screen' => c['screen'] }
    end

    # ---- the owner's standing "Project rules" and the conversation, kept in the model ----
    RULES_KEY = 'copilot_rules'
    HISTORY_KEY = 'copilot_history'
    HISTORY_MAX = 20
    RULES_MAX = 2000
    TEXT_ACTIONS = %w[ai_plan house_design plan_edit house_instruct].freeze

    def self.rules = Sketchup.active_model.get_attribute(DICT, RULES_KEY, '').to_s

    def self.set_rules(text)
      m = Sketchup.active_model
      m.start_operation('ARCHITECT AI: project rules', true, false, true)
      m.set_attribute(DICT, RULES_KEY, text.to_s.strip[0, RULES_MAX])
      m.commit_operation
      rules
    end

    def self.history
      JSON.parse(Sketchup.active_model.get_attribute(DICT, HISTORY_KEY, '[]'))
    rescue JSON::ParserError
      []
    end

    def self.save_history(list)
      m = Sketchup.active_model
      m.start_operation('ARCHITECT AI: copilot', true, false, true)
      m.set_attribute(DICT, HISTORY_KEY, JSON.generate(list.last(HISTORY_MAX)))
      m.commit_operation
      list.last(HISTORY_MAX)
    end

    # args: add {role, text, ...} appends a turn; clear true empties; otherwise just reads
    def self.history_action(a)
      return save_history([]) if a['clear'] == true
      return save_history(history + [a['add'].slice('role', 'text', 'steps', 'ok', 'at').transform_values { |v| v.is_a?(String) ? v[0, 1500] : v }]) if a['add'].is_a?(Hash)

      history
    end

    # The whole instruction stays in the steps that take text: a plan that cut the request short gets it back, and the
    # project rules travel with it ("what to follow").
    def self.carry_text(steps, request, rules)
      texts = steps.select { |s| TEXT_ACTIONS.include?(s['action']) && s['args'].is_a?(Hash) && !s['args'].key?('brief') }
      texts.each do |s|
        got = s['args']['text'].to_s.strip
        full = texts.size == 1 ? request : got # one text step: the owner's own words, never the planner's paraphrase
        s['args']['text'] = rules.empty? || full.include?(rules) ? full : "#{full}\nRules to follow: #{rules}"
      end
      # the owner sees the plan and presses Run: that is the approval, so a design step changes the model (a preview-only
      # step ran "Done" and changed nothing, measured 2026-11-15 on "sofa thoda bada karo")
      steps.each { |s| s['args']['apply'] = true if s['action'] == 'house_design' && s['args'].is_a?(Hash) }
      steps
    end

    # The interior-design knowledge folder (engine/architect_engine/interior_kb): the copilot loads it for the rules it cites.
    def self.kb_dir
      d = Engine.config&.dig('engine_dir')
      d && File.directory?(File.join(d, 'architect_engine', 'interior_kb')) ? File.join(d, 'architect_engine', 'interior_kb') : nil
    rescue StandardError
      nil
    end

    def self.python = File.file?(FurniMaker.python) ? FurniMaker.python : 'pythonw' # stdlib only: any Python 3.10+ will do

    # Plan a request; done.(ok, text, {reply, steps, notes, question, provider_used}) on SketchUp's thread.
    # opts: mode generate|modify|optimise|comply (what the button asked for). The project rules and the last turns go with it.
    def self.plan(text, provider, attached, opts = {}, &done)
      raise ArgumentError, 'type what ARCHITECT AI should do' if text.to_s.strip.empty?

      attached = photos(attached)
      kind = provider.to_s.empty? ? 'local' : provider.to_s
      raise ArgumentError, "unknown AI provider #{kind}" unless KINDS.key?(kind)

      cat = catalog.map { |n, (d, w, s)| { 'name' => n, 'description' => d, 'changes_model' => w, 'schema' => s }.compact }
      FileUtils.mkdir_p(HOME)
      File.write(File.join(HOME, 'catalog.json'), JSON.generate(cat)) # the command line plans with the same list
      job, out = FurniMaker.new_job('command.json')
      req = File.join(job, 'request.json')
      @screen = opts['screen'].to_s[0, 40] if opts.is_a?(Hash) && opts['screen']
      rl = rules
      talk = history.last(6).map { |h| h.slice('role', 'text') }
      File.write(req, JSON.generate('text' => text.to_s, 'catalog' => cat, 'context' => context(attached), 'provider' => { 'kind' => kind },
                                    'rules' => rl, 'history' => talk, 'mode' => opts.is_a?(Hash) ? opts['mode'].to_s : '', 'kb_dir' => kb_dir))
      FurniMaker.start_job([python, SCRIPT, req, out], FurniMaker::ENV_VARS, job, out) do |res, j|
        if res['error'] || !res['steps'].is_a?(Array)
          done.call(false, "Planning: #{res['error'] || 'no plan'} (log: #{j})")
        else
          carry_text(res['steps'], text.to_s.strip, rl)
          q = res['question'].is_a?(Hash) && !res['question']['text'].to_s.empty?
          said = res['steps'].empty? ? (res['reply'].to_s.empty? ? 'Nothing in ARCHITECT AI does that' : res['reply']) : res['reply']
          done.call(true, q ? res['question']['text'].to_s : "#{said} (#{res['steps'].size} step(s), #{res['provider_used']})", res)
        end
      end
    end

    # The attached files: real files only, as full paths.
    def self.photos(attached)
      Array(attached).map do |p|
        raise ArgumentError, "attached file not found: #{File.basename(p.to_s)}" unless File.file?(p.to_s)

        File.expand_path(p.to_s)
      end
    end

    # A plan checked before anything runs: list size, every action in the catalog, plain JSON arguments, "@photoN" for
    # attached files, and every file-like argument one of those files. Returns the steps with photos filled in.
    def self.check(steps, attached)
      raise ArgumentError, 'no steps to run' unless steps.is_a?(Array) && steps.any?
      raise ArgumentError, "at most #{MAX_STEPS} steps at once" if steps.size > MAX_STEPS

      names = catalog
      steps.each_with_index.map do |s, i|
        raise ArgumentError, "step #{i + 1} is not an action" unless s.is_a?(Hash) && s['action'].is_a?(String)

        name = s['action']
        raise ArgumentError, "step #{i + 1}: #{name.inspect} is not an ARCHITECT AI action" unless name.match?(/\A[a-z][a-z0-9_]*\z/) && names.key?(name)

        args = s['args'].nil? ? {} : s['args']
        raise ArgumentError, "step #{i + 1}: arguments must be a JSON object" unless args.is_a?(Hash)

        dropped = (s['args'].is_a?(Hash) && s['args'].key?('consent'))
        args = fill(args, attached, i).reject { |k, _| k.to_s.start_with?('_') || k.to_s == 'consent' } # internal keys (e.g. _after) are never planned; consent to send a picture to a cloud service comes only from the owner, never from a plan
        args.each do |k, v|
          next unless k.to_s.match?(FILE_ARG) && !v.nil?
          next if k.to_s == 'style_ref' && v == 'auto' # the owner's own reference set: no file named
          next if Array(names[name][2].is_a?(Hash) ? names[name][2].dig('properties', k.to_s, 'enum') : nil).include?(v) # a listed choice (init: view)
          raise ArgumentError, "step #{i + 1}: #{k} must be a photo you attached (@photo1...)" unless v.is_a?(String) && attached.include?(v)
        end
        why = s['why'].to_s
        why = "#{why} (cloud consent removed: only you can give it, in the AI Render window)".strip if dropped
        { 'action' => name, 'args' => args, 'why' => why }
      end
    end

    def self.fill(v, attached, i)
      case v
      when Hash then v.to_h { |k, x| [k.to_s, fill(x, attached, i)] }
      when Array then v.map { |x| fill(x, attached, i) }
      when String
        return v unless (m = v.match(/\A@photo(\d+)\z/))

        attached[m[1].to_i - 1] || raise(ArgumentError, "step #{i + 1}: photo #{m[1]} is not attached")
      when Numeric, true, false, nil then v
      else raise ArgumentError, "step #{i + 1}: arguments must be plain JSON"
      end
    end

    # Run checked steps in order; stops at the first failure. done.(ok, text, {log: [{action, ok, text}]}).
    def self.run(steps, attached, &done)
      steps = check(steps, photos(attached))
      log = []
      go = lambda do |i|
        next done.call(true, "Done: #{steps.size} step(s)", 'log' => log) if i == steps.size

        s = steps[i]
        begin
          MCP.call_tool(s['action'], s['args']) do |ok, text, data|
            job = data.is_a?(Hash) && (data['id'] || data['ids']) ? data.slice('id', 'status', 'kind', 'ids', 'chain') : nil # started AI jobs, for the window to follow
            log << { 'action' => s['action'], 'ok' => ok, 'text' => text.to_s, 'data' => job }.compact
            ok ? UI.start_timer(0, false) { go.call(i + 1) } : done.call(false, "Stopped at step #{i + 1} (#{s['action']}): #{text}", 'log' => log)
          end
        rescue StandardError => e
          log << { 'action' => s['action'], 'ok' => false, 'text' => "#{e.class}: #{e.message}" }
          done.call(false, "Stopped at step #{i + 1} (#{s['action']}): #{e.message}", 'log' => log)
        end
      end
      go.call(0)
    end

    def self.saved
      s = File.file?(PROVIDERS) ? JSON.parse(File.read(PROVIDERS)) : {}
      s.is_a?(Hash) ? s : {}
    rescue JSON::ParserError, SystemCallError
      {}
    end

    # ---- cross-check: every connected AI reviews the same plan or design (ai/review_ai.py) ----
    REVIEW = File.join(__dir__, 'ai', 'review_ai.py').freeze

    # What a reviewer is told about a drafted plan: every room with its size and zone, doors, passages, windows, the
    # plan's own check results. Rooms and numbers only: no file path, no project or client name.
    def self.plan_facts(folder)
      pl = JSON.parse(File.read(File.join(folder, 'plan.json')))
      out = ["Drafted floor plan#{pl['facing'] ? ", entrance facing #{pl['facing']}" : ''}. Brief: #{(pl['brief'] || {}).slice('bhk', 'carpet_sqft', 'floors', 'must_have', 'avoid').to_json}."]
      (pl['floors'] || []).each do |fl|
        p = fl['plan'] || {}
        rooms = p['rooms'] || {}
        out << "#{fl['name']} floor, #{(p['W'].to_f / 1000).round(2)} x #{(p['D'].to_f / 1000).round(2)} m, entry #{fl['entry']}."
        rooms.each do |k, (name, type, zone, x0, y0, x1, y1)|
          w, d = ((x1 - x0) / 1000.0).round(2), ((y1 - y0) / 1000.0).round(2)
          out << "- #{k} #{name} (#{type}, #{zone}): #{w} x #{d} m = #{(w * d).round(1)} m2, at x #{(x0 / 1000.0).round(1)}-#{(x1 / 1000.0).round(1)}, y #{(y0 / 1000.0).round(1)}-#{(y1 / 1000.0).round(1)}"
        end
        link = ->(q) { "#{rooms.dig(q[0], 0) || q[0]} - #{rooms.dig(q[1], 0) || q[1]}" }
        out << "Doors: #{(p['doors'] || []).map(&link).join('; ')}." unless (p['doors'] || []).empty?
        out << "Open passages: #{(p['passages'] || []).map(&link).join('; ')}." unless (p['passages'] || []).empty?
        out << "Windows: #{(p['windows'] || []).size}; balconies: #{(p['balconies'] || []).size}; shafts: #{(p['shafts'] || []).size}."
      end
      rep = (JSON.parse(File.read(File.join(folder, 'report.json'))) rescue {})
      checks = (JSON.parse(File.read(File.join(folder, 'checks.json'))) rescue [])
      fails = checks.is_a?(Array) ? checks.reject { |c| c['pass'] }.map { |c| c['check'] } : []
      out << "The planner's own checks: #{rep['checks_passed']}/#{rep['checks']} pass#{fails.empty? ? '' : "; failing: #{fails.first(10).join('; ')}"}. " \
             "Carpet #{rep['carpet_m2']} m2, circulation #{rep['circulation_pct']} %."
      # the rules the reviewers must cite (written beside the plan by the engine's plan_review): a finding without a rule id is advisory
      rules = [folder, File.dirname(folder), File.dirname(File.dirname(folder))].map { |d| File.join(d, 'review_rules.txt') }.find { |f| File.file?(f) }
      out << File.read(rules, encoding: 'utf-8') if rules
      out.join("\n")
    end

    # Ask every connected AI (kinds, or all) to review `facts`; done.(ok, text, {reviews, score, approved, asked, answered}).
    def self.review(subject, facts, kinds = nil, &done)
      raise ArgumentError, 'nothing to review' if facts.to_s.strip.empty?

      job, out = FurniMaker.new_job('review.json')
      req = File.join(job, 'request.json')
      File.write(req, JSON.generate({ 'subject' => subject, 'facts' => facts.to_s, 'kinds' => kinds }.compact))
      FurniMaker.start_job([python, REVIEW, req, out], FurniMaker::ENV_VARS, job, out) do |res, j|
        next done.call(false, "Cross-check: #{res['error'] || 'no answer'} (log: #{j})") if res['error'] || !res['reviews'].is_a?(Array)

        rows = res['reviews'].map do |r|
          r['error'] ? "#{r['reviewer']}: did not answer (#{r['error'][0, 80]})" : "#{r['reviewer']}: #{r['score']}/10#{r['approve'] ? ', approves' : ''}"
        end
        top = res['reviews'].flat_map { |r| (r['findings'] || []).first(3).map { |f| "[#{r['reviewer'][0, 24]}] #{f['where']}: #{f['problem']} #{f['rule'].to_s.empty? ? '(advisory: no rule cited)' : "(rule #{f['rule']})"} Fix: #{f['fix']}" } }
        head = res['approved'] ? "Approved by all #{res['answered']} reviewer(s), lowest score #{res['score']}/10" :
                                 "Not approved (#{res['answered']} of #{res['asked']} answered, lowest score #{res['score'] || '-'}/10, pass mark #{res['pass_mark']})"
        done.call(true, ([head] + rows + top.first(9)).join("\n"), res)
      end
    end

    # The AI connections for the panel: what is set, never a key.
    def self.providers
      s = saved
      KINDS.map do |kind, label|
        p = s[kind].is_a?(Hash) ? s[kind] : {}
        env = ENV_KEYS.fetch(kind, []).any? { |k| !ENV[k].to_s.empty? }
        local = kind == 'local' || p['base_url'].to_s.match?(LOCAL_URL)
        { 'kind' => kind, 'label' => p['label'].to_s.empty? ? label : p['label'].to_s, 'model' => p['model'].to_s, 'image_model' => p['image_model'].to_s,
          'base_url' => p['base_url'].to_s, 'key_set' => !p['key'].to_s.empty? || env,
          'configured' => kind == 'local' || !p['key'].to_s.empty? || env || (local && !p['base_url'].to_s.empty?), 'internet' => !local }
      end
    end

    # Save one connection from the panel (a blank key keeps the saved one; clear removes the connection).
    def self.set_provider(a)
      kind = a['kind'].to_s
      raise ArgumentError, "unknown AI provider #{kind}" unless KINDS.key?(kind)

      s = saved
      if a['clear'] == true
        s.delete(kind)
      else
        url = a['base_url'].to_s.strip
        raise ArgumentError, 'base URL: http:// or https://' unless url.empty? || url.match?(%r{\Ahttps?://\S+\z})
        raise ArgumentError, 'base URL: a key may only travel over https (http is for this computer)' if url.start_with?('http://') && !url.match?(LOCAL_URL)
        raise ArgumentError, 'the local AI runs on this computer: its base URL is localhost' if kind == 'local' && !url.empty? && !url.match?(LOCAL_URL)

        p = s[kind].is_a?(Hash) ? s[kind] : {}
        p['model'] = a['model'].to_s.strip
        p['base_url'] = url
        p['key'] = a['key'].to_s.strip unless a['key'].to_s.strip.empty?
        s[kind] = p.reject { |_, v| v.to_s.empty? }
      end
      FileUtils.mkdir_p(HOME)
      File.write(PROVIDERS, JSON.pretty_generate(s))
      providers
    end

    # The AI keys dialog's one field: a pasted key. ai/key_connect.py finds its provider (from the key's shape, else by asking
    # each provider), proves it with one "list models" call and picks the text and image models; the key goes to that process
    # in its environment only and is saved here (ai_providers.json) when it works. done.(ok, plain text, providers)
    def self.connect_key(key, &done)
      key = key.to_s.strip
      raise ArgumentError, 'paste an API key' if key.empty?

      job, out = FurniMaker.new_job('key.json')
      env = FurniMaker::ENV_VARS.merge('AAI_KEY' => key)
      FurniMaker.start_job([python, File.join(__dir__, 'ai', 'key_connect.py'), out], env, job, out) do |res, _j|
        File.delete(out) if File.file?(out) # it holds no key, but nothing about the key stays in the job folder
        next done.call(false, res['message'] || res['error'] || 'The key could not be checked', providers) unless res['ok']

        s = saved
        s[res['kind']] = { 'key' => key, 'model' => res['model'], 'image_model' => res['image_model'], 'base_url' => res['base_url'],
                           'label' => res['label'] }.reject { |_, v| v.to_s.empty? }
        FileUtils.mkdir_p(HOME)
        File.write(PROVIDERS, JSON.pretty_generate(s))
        done.call(true, res['message'], providers)
      end
    end

    # Checks without any AI: [[name, ok, detail], ...] (called from the procedural test suite).
    def self.selftest
      photo = File.join(Dir.tmpdir, 'architect_ai_cmd_selftest.jpg')
      File.binwrite(photo, "\xFF\xD8\xFF\xD9")
      plan = [{ 'action' => 'room_generator_spaces' },
              { 'action' => 'room_generator_generate', 'args' => { 'space' => 'Bedroom 3', 'photo' => '@photo1' }, 'why' => 'photo' }]
      refused = lambda do |steps, att = [photo]|
        check(steps, att)
        'not refused'
      rescue ArgumentError => e
        e.message
      end
      ok = check(plan, [photo])
      many = Array.new(MAX_STEPS + 1) { { 'action' => 'room_generator_spaces' } }
      [['commander: a hand-written plan checks, @photo1 becomes the attached file',
        ok.size == 2 && ok[1]['args']['photo'] == photo && ok[0]['args'] == {}, ok.map { |s| s['action'] }.join(', ')],
       ['commander: an action outside the list is refused', (r = refused.call([{ 'action' => 'delete_everything' }])).include?('not an ARCHITECT AI action'), r],
       ['commander: eval-like names are refused', %w[eval instance_eval send system].all? { |n| refused.call([{ 'action' => n }]).include?('not an ARCHITECT AI action') }, 'eval, instance_eval, send, system'],
       ['commander: a file path the AI wrote is refused', (r = refused.call([{ 'action' => 'room_generator_generate', 'args' => { 'photo' => 'C:/Windows/win.ini' } }])).include?('must be a photo you attached'), r],
       ['commander: a photo not attached is refused', (r = refused.call([plan[1]], [])).include?('not attached'), r],
       ["commander: at most #{MAX_STEPS} steps", (r = refused.call(many)).include?("at most #{MAX_STEPS}"), r],
       ['commander: every catalog action can run', catalog.keys.all? { |n| n == 'model_info' || n.start_with?('proc_') || Actions::PUBLIC.key?(n) },
        (catalog.keys.reject { |n| n == 'model_info' || n.start_with?('proc_') || Actions::PUBLIC.key?(n) }.join(', ').then { |m| m.empty? ? "#{catalog.size} actions" : "missing: #{m}" })]]
    ensure
      File.delete(photo) if photo && File.file?(photo)
    end
  end
end
