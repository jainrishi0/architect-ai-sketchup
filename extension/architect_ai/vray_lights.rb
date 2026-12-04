# frozen_string_literal: true

# ARCHITECT AI - V-Ray lights. When V-Ray for SketchUp renders, the model's light fittings (the groups the generators
# name: recessed downlights, LED strips, backlight strips, pendant shades, lamp globes) become V-Ray lights. They are
# added to the renderer as the model is exported (V-Ray's own Ruby API: Context > ModelExporter > on_model_exported),
# so nothing is added to the model, and every V-Ray render - interactive or production, started here or from V-Ray's
# own buttons - is lit by the room's own lamps. The glows drawn for SketchUp's own view (a spot's pool, a backlight's
# halo) are hidden in the render: the real lights throw them. Does nothing when V-Ray is not installed.
module ArchitectAI
  module VRayLights
    LM_PER_W = 22.0 # the light rig's watts are LED watts x 4 (tuned for Blender); a LED gives about 90 lm per watt
    # An interior render's look, tuned against the owner's bedroom photo by measuring the same zones in both (not photometric):
    AMBIENT = 0.1   # the fill through an open side, in V-Ray's colour units
    SHARE = { 'SPOT' => 1.0, 'POINT' => 3, 'Backlight strip' => 5.7 }.freeze # each lamp's share of its lumens beside the soft lights: a pool on a wall or a mural burns out at full; a strip hidden behind a panel needs more to show in the gap at its edge
    FILL = { front: 0.1, top: 0.9, up: 0.45 }.freeze # the soft lights (V-Ray's default units, no fall-off): from above the camera, from under the ceiling, and a shadowless one from the floor up
    FILL_KELVIN = 2900
    FILL_SIDE = 1800 # mm to the camera's right (negative: left)
    FRONT_BEAM = 0.5 # how straight ahead the camera-side light shines (0: every way, lighting the ceiling over the camera)
    WASH = 0.2 # the far wall's wash
    WASH_OFF = 900 # mm in front of the far wall
    GI_SATURATION = 0.45
    EXPOSURE = -1.3 # stops against V-Ray's automatic exposure, which sets a pale room brighter than the photo shows it
    TOP_BEAM = 0.08
    GROUP = (ENV['ARCHITECT_AI_LIGHT_GROUP'] || 0).to_i # review tool: one light group alone (see `gate`)
    FIT_SCALE = 1 # all the fittings' lights together
    TOP_SIZE = 1500 # mm, the light under the ceiling (each side)
    TOP_FALL = 0 # 1: it dims with distance
    PAINTED = /Room (spot|edge) wash/.freeze
    WHITE_BALANCE = 3350 # kelvin: an interior render's camera, so lamps of 2700-3000 K read neutral as the photo's light does

    def self.available? = defined?(::VRay::Context) ? true : false

    # Optional fit from tools/photo_match/inverse_light.py (Mitsuba 3), read when ARCHITECT_AI_LIGHT_FIT names a file:
    # { "lights": { "strip": { "gain": 1.3, "kelvin": 2800 }, "spot": {...}, "point": {...}, "area": {...} } }. A light's class is
    # 'strip' (Backlight strip) or its kind in lower case. No file, no change. The gain is held to 0.25-4.
    def self.fit = fit_all['lights'] || {}

    # The whole fit file. Besides "lights", { "soft": { "fittings": 1.0, "front": 1.0, "top": 1.0, "up": 1.0, "wash": 1.0, "ambient": 1.0 }, "exposure": -0.2 }
    # scale the soft lights (multipliers on the constants above) and shift the automatic exposure (stops). Fitted per photo by the group renders (GROUP).
    def self.fit_all
      path = ENV['ARCHITECT_AI_LIGHT_FIT'].to_s
      return {} if path.empty? || !File.file?(path)

      require 'json'
      JSON.parse(File.read(path))
    rescue StandardError
      {}
    end

    def self.soft_gain(k) = ((fit_all['soft'] || {})[k.to_s] || 1.0).to_f

    def self.fit_for(fit, l)
      f = fit[l['fitting'] == 'Backlight strip' ? 'strip' : l['kind'].to_s.downcase] || {}
      [(f['gain'] || 1.0).to_f.clamp(0.25, 4.0), (f['kelvin'] || l['kelvin']).to_f]
    end

    def self.last = (@last ||= {})

    # Subscribes to V-Ray once. False when V-Ray is not loaded (yet).
    def self.install
      return false unless available?
      return true if @installed

      ::VRay::Context.subscribe(self) # contexts made from now on
      ::VRay::Context.active(false)&.subscribe(self) # ... and the one already here
      @installed = true
    end

    def self.on_context_created(context) = context.subscribe(self)

    def self.on_model_exporter_created(exporter) = exporter.subscribe(self)

    def self.on_model_exported(exporter)
      return if @exported.equal?(exporter) # (subscribed by two roads: once an export)

      @exported = exporter
      add(exporter.renderer, Sketchup.active_model)
    rescue StandardError => e
      last['error'] = "#{e.class}: #{e.message}"
      Procedural.log(:warn, "V-Ray lights: #{e.message}")
    end

    # A light's axes for V-Ray (it shines along its own -Z): [x axis, y axis, z axis], each [x, y, z]. A strip standing
    # up keeps its length (the light's y) vertical.
    def self.axes(dir)
      len = Math.sqrt(dir.sum { |v| v * v })
      z = dir.map { |v| -v / len }
      x = z[2].abs > 0.9 ? [1.0 - z[0] * z[0], -z[0] * z[1], -z[0] * z[2]] : [-z[1], z[0], 0.0] # near the vertical: X less its part along z; else Z x z
      xl = Math.sqrt(x.sum { |v| v * v })
      x = x.map { |v| v / xl }
      y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
      [x, y, z]
    end

    # Black-body colour at k kelvin (Tanner Helland's fit), 0-1.
    def self.kelvin(k)
      t = k / 100.0
      r = t <= 66 ? 255 : 329.698727446 * ((t - 60)**-0.1332047592)
      g = t <= 66 ? 99.4708025861 * Math.log(t) - 161.1195681661 : 288.1221695283 * ((t - 60)**-0.0755148492)
      b = t >= 66 ? 255 : (t <= 19 ? 0 : 138.5177312231 * Math.log(t - 10) - 305.0447927307)
      [r, g, b].map { |v| (v / 255.0).clamp(0.0, 1.0) }
    end

    # The fittings as V-Ray lights in the renderer `r` (inches, lumens). Returns how many.
    # One group of lights alone (0: all): 1 the fittings, 2 the camera-side light, 3 under the ceiling, 4 from the floor up,
    # 5 the far wall's wash, 6 the ambient fill. For fitting the look to a photo: each group rendered alone, linear, then
    # the mix of them that best matches the photo found by least squares (review tool, not used in a normal render).
    GROUP_BOOST = (ENV['ARCHITECT_AI_LIGHT_BOOST'] || { 1 => 10, 4 => 1, 5 => 30 }.fetch(GROUP, 150)).to_f # a group alone is rendered brighter (8-bit linear picture); the fit divides it out
    def self.gate(n) = GROUP.zero? ? 1.0 : (GROUP == n ? GROUP_BOOST : 0.0)

    def self.add(r, model)
      return 0 if model.get_attribute('architect_ai', 'persistent_vray_lights') # the model carries its own saved V-Ray lights: adding these would double them
      n = 0
      fit = self.fit
      Procedural::BlenderLink.light_rig(model).each do |l|
        next if l['fitting'].to_s.start_with?('Window') # daylight is V-Ray's own sun and sky

        name = "/ArchitectAI Light #{n += 1}"
        r.delete(name) if r[name] # (an interactive render keeps its renderer: yesterday's light of this name goes first)
        pl = case l['kind']
             when 'SPOT'
               r.create(:LightSpot, name).tap { |x| x[:coneAngle] = l['beam_deg'].to_f.degrees; x[:penumbraAngle] = 0.25 }
             when 'POINT'
               r.create(:LightSphere, name).tap { |x| x[:radius] = l['radius_mm'].to_f / 25.4; x[:invisible] = 1 }
             else
               r.create(:LightRectangle, name).tap do |x|
                 x[:u_size] = l['size_mm'][0] / 2.0 / 25.4
                 x[:v_size] = l['size_mm'][1] / 2.0 / 25.4
                 x[:invisible] = 1
               end
             end
        gain, kel = fit_for(fit, l)
        pl[:units] = 1 # lumens
        pl[:intensity] = l['watts'].to_f * LM_PER_W * SHARE.fetch(l['fitting'], SHARE.fetch(l['kind'], 1.0)) * FIT_SCALE * soft_gain(:fittings) * gate(1) * gain
        pl[:color] = ::VRay::AColor.new(*kelvin(kel), 1.0)
        pl[:transform] = ::VRay::Transform.new(*axes(l['direction'] || [0, 0, -1]).flatten, *l['location_mm'].map { |v| v / 25.4 })
      end
      hidden = 0
      r.each do |pl| # the painted glows: their material made clear (a face may share its node with others, so the node stays)
        next unless pl.name =~ %r{\A/#{PAINTED.source}/BRDFVRayMtl\z}

        begin
          pl[:opacity_source] = 0
          pl[:opacity] = 0.0
          hidden += 1
        rescue StandardError => e
          last['painted'] = "#{e.message} | #{pl.dump.to_s.lines.grep(/opac/i).map(&:strip).join('; ')[0, 300]}"
        end
      end
      mirrors = 0
      seen = []
      r.each { |pl| seen << pl.name.to_s if pl.name.to_s =~ /bronze|mirror|glass/i && seen.size < 14 }
      last['mat_names'] = seen
      cnt = 0
      r.each { |_| cnt += 1 }
      last['plugin_count'] = cnt
      r.each do |pl| # the wall team's bronze mirror finishes (alpha 0.3 in SketchUp) are true mirrors: opaque, metal, near-zero roughness, bronze tint.
        # option_use_roughness is on in the exported Mtl: its roughness then rules and reflect_glossiness is ignored (a blurred, flat mirror), so it goes off.
        next unless pl.name.to_s =~ %r{(warm.?bronze.?glass|smoked.?bronze.?glass|ai.?mirror|mirror.?bronze)[^/]*/(BRDFVRayMtl|VRay Mtl)\z}i && pl.name.to_s !~ /champagne|light|lit/i

        begin
          last['mirror_dump'] = pl.dump.to_s[0, 6000] if ENV['AAI_MIR_DUMP'] && !last['mirror_dump']
          next if ENV['AAI_MIR'] == 'skip' # (test hook: leave the material as the exporter wrote it)

          smoked = pl.name =~ /smoked/i
          tint = smoked ? [0.62, 0.52, 0.42] : [0.85, 0.78, 0.70]
          { opacity_source: 0, opacity: 1.0, refract: ::VRay::AColor.new(0, 0, 0, 1), metalness: 1.0, option_use_roughness: false, reflect_glossiness: 0.995, hilight_glossiness_lock: 1,
            diffuse: ::VRay::AColor.new(*tint, 1.0), reflect: ::VRay::AColor.new(*tint.map { |v| [v * 1.15, 1.0].min }, 1.0) }.each do |k, v|
            pl[k] = v
          rescue StandardError => e
            last["mirror #{k}"] = e.message
          end
          if ENV['AAI_MIR_JSON'] # (test hook: set these plugin parameters after the defaults, numbers or [r,g,b])
            JSON.parse(ENV['AAI_MIR_JSON']).each do |k, v|
              pl[k.to_sym] = v.is_a?(Array) ? ::VRay::AColor.new(*v, 1.0) : v
            rescue StandardError => e
              last["mirror json #{k}"] = e.message
            end
          end
          mirrors += 1
        rescue StandardError => e
          last['mirror'] = e.message
        end
      end
      last['mirrors'] = mirrors
      r.each do |pl| # the bench's sphere foot (finish "Polished Bronze"): a dark smoked chrome ball, a true polished metal, not a brown matte ball
        next unless pl.name.to_s =~ %r{polished.?bronze[^/]*/(BRDFVRayMtl|VRay Mtl)\z}i

        begin
          { metalness: 1.0, option_use_roughness: false, reflect_glossiness: 0.97, hilight_glossiness_lock: 1,
            diffuse: ::VRay::AColor.new(0.20, 0.17, 0.14, 1.0), reflect: ::VRay::AColor.new(0.72, 0.66, 0.58, 1.0) }.each { |k, v| pl[k] = v }
        rescue StandardError => e
          last['chrome'] = e.message
        end
      end
      r.each do |pl| # velvets (tray, headboard, throw): a soft wide sheen on the crests and at grazing angles, no mirror streaks (round 7; Cycles gets Sheen Weight in render_studio_blender)
        next unless pl.name.to_s =~ %r{velvet[^/]*/(BRDFVRayMtl|VRay Mtl)\z}i

        begin
          { option_use_roughness: false, reflect_glossiness: 0.42, hilight_glossiness_lock: 1, reflect: ::VRay::AColor.new(0.085, 0.082, 0.078, 1.0) }.each { |k, v| pl[k] = v }
        rescue StandardError => e
          last['velvet sheen'] = e.message
        end
      end
      fabric_bump(r)
      fit_materials(r)
      if ENV['AAI_MIR_DUMP'] # (test hook)
        %w[/SettingsOptions /SettingsRaycaster /SettingsGI /SettingsLightCache /SettingsDMCGI /SettingsEnvironment /SettingsRTEngine /SettingsImageSampler].each { |n| (last['dump ' + n] = r[n].dump.to_s[0, 5000]) if r[n] }
      end
      if @interior # a room by its own lamps: no sun, and one flat warm colour in place of the sky as its fill
        if (sun = r['/SunLight'])
          %i[enabled intensity_multiplier].each do |k|
            sun[k] = 0
          rescue StandardError => e
            last["sun #{k}"] = e.message
          end
        end
        if (cam = r['/CameraPhysical']) # the camera balanced for warm lamps: they read near white, a little warm, not orange
          begin
            cam[:white_balance] = ::VRay::Color.new(*kelvin((fit_all['white_balance'] || WHITE_BALANCE).to_f.clamp(2500, 7000))) # fit file "white_balance": kelvin, higher reads warmer
            cam[:exposure] = 0 unless GROUP.zero? # a group alone: raw light, no camera exposure, so the groups add up
          rescue StandardError => e
            last['white balance'] = e.message
          end
        end
        # A wide soft light above the camera, shining down into what it looks at: it lights what the picture shows evenly,
        # walls more than floor, and casts its shadows out of sight. It stays under a ceiling over the camera.
        view = model.active_view.camera
        over = model.raytest([view.eye, Z_AXIS])
        up = [over ? (over[0].z - view.eye.z).to_mm - 150 : 1200.0, 1200.0].min.clamp(0.0, 1200.0)
        from = view.eye.offset(Z_AXIS, up.mm).offset(view.xaxis, FILL_SIDE.mm) # off to one side, as a room's light comes from its windows: one side wall lit, the other in shade
        aim = view.eye.offset(view.direction, 4000.mm).offset(Z_AXIS, -800.mm)
        soft = lambda do |name, at, toward, half, power, shadows, k = FILL_KELVIN, beam = 0.0, glint = 0, fall = false| # fall: dims with distance, as a real ceiling light does (walls brighter at the top) # a wide soft light with no fall-off, unseen and without glints unless `glint`; beam: 0 spreads all ways, 1 shines straight ahead
          r.delete(name) if r[name]
          f = r.create(:LightRectangle, name)
          { u_size: half / 25.4, v_size: half / 25.4, noDecay: fall ? 0 : 1, invisible: 1, affectSpecular: glint, affectReflections: glint, units: 0, intensity: power, shadows: shadows ? 1 : 0, directional: beam }.each do |k, v|
            f[k] = v
          rescue StandardError => e
            last["#{name} #{k}"] = e.message
          end
          f[:color] = ::VRay::AColor.new(*kelvin(k), 1.0)
          f[:transform] = ::VRay::Transform.new(*axes(toward).flatten, *at.to_a.map(&:to_f))
        end
        soft.call('/ArchitectAI Fill', from, (aim - from).to_a, 2000.0, FILL[:front] * soft_gain(:front) * gate(2), true, FILL_KELVIN, FRONT_BEAM, 1) # the one soft light polished bronze and glass mirror, as a photographer's does
        # Where the camera looks, if a ceiling is over it and a floor under: a soft light from just under the ceiling (the
        # even light of the photo, with soft shadows under the furniture), and a shadowless one from the floor up, which
        # lights the ceiling as a bright room's floor does.
        mid = view.eye.offset(view.direction, 4500.mm)
        mid = Geom::Point3d.new(mid.x, mid.y, view.eye.z)
        top, bottom = model.raytest([mid, Z_AXIS]), model.raytest([mid, Z_AXIS.reverse])
        if top && bottom
          soft.call('/ArchitectAI Top', top[0].offset(Z_AXIS, -100.mm), [0, 0, -1], TOP_SIZE.to_f, FILL[:top] * soft_gain(:top) * gate(3), true, FILL_KELVIN, TOP_BEAM, 0, TOP_FALL == 1) # mostly downward: the floor, rug and bed as bright beside the walls as the photo has them
          soft.call('/ArchitectAI Up', bottom[0].offset(Z_AXIS, 30.mm), [0, 0, 1], 1500.0, FILL[:up] * soft_gain(:up) * gate(4), false, FILL_KELVIN - 300) # a little warmer: a ceiling lit only by it read violet
        end
        # Round 8 light lever: fit file { "bed_light": { "at": [x, y, z] mm, "dir": [..], "half_mm": 800, "power": 1.0, "beam": 0.3, "kelvin": 2900 } }: a soft rectangle over the bed that lifts
        # a dim bed zone by light, so the colour fit does not have to brighten the finishes (the same key adds a rectangle light in render_studio_blender.py).
        (fit_all['bed_lights'] || [fit_all['bed_light']].compact).each_with_index do |b, i|
          soft.call("/ArchitectAI BedFill #{i}", Geom::Point3d.new(*b['at'].map { |v| v.to_f.mm }), b['dir'] || [0, 0, -1], (b['half_mm'] || 800).to_f, b['power'].to_f, true, (b['kelvin'] || FILL_KELVIN).to_f, (b['beam'] || 0.3).to_f)
        end
        # The far wall washed from just under the ceiling in front of it, as the photo's back wall and mural are lit at
        # their top and fade downward: what the camera looks at reads brightest, the room around it falls off.
        if (back = model.raytest([view.eye, Geom::Vector3d.new(view.direction.x, view.direction.y, 0)])) && top
          to = Geom::Vector3d.new(view.direction.x, view.direction.y, 0).normalize
          at = Geom::Point3d.new(back[0].x, back[0].y, top[0].z).offset(to.reverse, WASH_OFF.mm).offset(Z_AXIS, -60.mm)
          soft.call('/ArchitectAI Wash', at, [to.x, to.y, -0.8], 2200.0, WASH * soft_gain(:wash) * gate(5), true, FILL_KELVIN - 200, 0.3)
          last['wash_mm'] = at.to_a.map { |v| v.to_mm.round }
        end
        if (gi = r['/SettingsGI']) # less of each surface's colour carried onto its neighbours: a red mural and a warm floor tint a pale room pink
          begin
            gi[:saturation] = GI_SATURATION
          rescue StandardError => e
            last['gi saturation'] = e.message
          end
        end
        if (dn = r['/RenderChannelDenoiser']) # a short render's grain smoothed
          begin
            dn[:enabled] = fit_all.key?('denoise') ? fit_all['denoise'].to_i : 1 # round 8: fit file "denoise": 0 leaves the grain (a denoised render scores about 0.1 lower on fine-weave texture; photo_match/texture.py)
          rescue StandardError => e
            last['denoiser'] = e.message
          end
        end
        if (env = r['/SettingsEnvironment'])
          t = r['/ArchitectAI Ambient'] || r.create(:TexAColor, '/ArchitectAI Ambient')
          t[:texture] = ::VRay::AColor.new(*kelvin(FILL_KELVIN).map { |v| v * AMBIENT * soft_gain(:ambient) * gate(6) }, 1.0) # the soft lights' own colour: neutral to the camera (a fixed warm white read blue on the ceiling)
          %i[gi_tex bg_tex reflect_tex refract_tex].each { |k| env[k] = t }
        end
      end
      last.merge!('lights' => n, 'painted_hidden' => hidden, 'interior' => @interior ? true : false)
      n
    end

    # Round 9: the bed fabrics' picture (the lift map: the scan's weave) also drives the bump, so V-Ray shows the same relief Cycles gets from the scan's height.
    # Fit file "bump": amount (default 0.3, 0 = off). Only materials whose diffuse is a plugin (a picture); a plain colour has no relief to give.
    FABRIC_RX = /coverlet|duvet|velvet|throw|jacquard|bolster|mattress|boucle|bench.?pad|tweed.?rug|knit/i.freeze
    def self.fabric_bump(r)
      amt = (fit_all['bump'] || 0.3).to_f
      return if amt <= 0

      r.each do |pl|
        next unless pl.name.to_s =~ %r{\A/(.+)/(BRDFVRayMtl|VRay Mtl)\z}i

        nm = Regexp.last_match(1)
        next unless nm =~ FABRIC_RX

        begin
          d = pl[:diffuse]
          next if d.nil? || d.is_a?(Array) || d.is_a?(Numeric)

          pl[:bump_map] = d
          pl[:bump_amount] = nm =~ /velvet|throw/i ? amt * 0.3 : amt # velvet is smooth: its weave must not read as fur
          (last['bump_set'] ||= []) << nm
        rescue StandardError => e
          (last['bump_err'] ||= []) << "#{nm}: #{e.class} #{e.message}"[0, 160]
        end
      end
    end

    # Material gains from the fit file (a lever for a zone's brightness where the picture, not the colour, rules): { "materials": { "regex": mult | [r, g, b] } },
    # the regex matched against the material's name. A plain diffuse colour is scaled; a textured one is wrapped in a TexAColorOp whose mult_a is the gain
    # (a colour gain on a texture is its mean). AAI_MAT_DUMP=1 lists every V-Ray Mtl with the class of its diffuse in last['mat_probe'].
    def self.fit_materials(r)
      table = fit_all['materials']
      probe = []
      return unless table.is_a?(Hash) || ENV['AAI_MAT_DUMP']

      r.each do |pl|
        next unless pl.name.to_s =~ %r{\A/(.+)/(BRDFVRayMtl|VRay Mtl)\z}i

        nm = Regexp.last_match(1)
        begin
          d = pl[:diffuse] # (nil for a plain colour: the plugin API does not return it, so it is read from the dump)
          if d.nil? && (c3 = pl.dump.to_s.match(/^\s*diffuse = A?Color\(([-\d.e]+), ([-\d.e]+), ([-\d.e]+)/))
            d = [c3[1], c3[2], c3[3]].map(&:to_f)
          end
          probe << [nm, d.class.to_s, d.to_s[0, 60]] if ENV['AAI_MAT_DUMP'] && probe.size < 300
          (table || {}).each do |rx, m|
            next unless nm =~ Regexp.new(rx, Regexp::IGNORECASE)

            gains = m.is_a?(Array) ? m.map(&:to_f) : [m.to_f] * 3
            if d.is_a?(Array)
              pl[:diffuse] = ::VRay::AColor.new(*d.zip(gains).map { |c, k| (c * k).clamp(0.0, 1.0) }, 1.0)
            elsif d
              op = r.create(:TexAColorOp, "/ArchitectAI Gain #{nm}")
              op[:color_a] = d
              op[:mult_a] = gains.sum / 3.0
              pl[:diffuse] = op
            end
            (last['materials_set'] ||= []) << nm
          end
        rescue StandardError => e
          (last['materials_err'] ||= []) << "#{nm}: #{e.class} #{e.message}"[0, 200]
        end
      end
      last['mat_probe'] = probe unless probe.empty?
    end

    # The frame buffer saved as it is shown: with V-Ray's display correction baked in. Saved without it the picture is
    # linear - every colour's contrast and saturation about squared (a dusty pink reads coral, a warm white orange).
    # With several channels in the frame buffer (the denoiser's, the effects result) V-Ray writes each as
    # <name>.<channel>.png and none at `path`: the finished picture is the effects result.
    def self.save(rn, path)
      ok = begin
        GROUP.zero? ? rn.save_vfb_image(path, apply_color_corrections: true) : rn.save_vfb_image(path) # a group alone: linear
      rescue ArgumentError, TypeError => e
        last['save'] = e.message
        rn.save_vfb_image(path)
      end
      base = path.sub(/\.[^.\/]+\z/, '')
      ext = File.extname(path)
      unless File.file?(path)
        pick = %w[effectsResult denoiser RGB_color].map { |c| "#{base}.#{c}#{ext}" }.find { |f| File.file?(f) }
        File.rename(pick, path) if pick
      end
      Dir.glob("#{base}.*#{ext}").each { |f| File.delete(f) rescue nil }
      ok && File.file?(path)
    end

    # The active view as one lit picture at `path` (production render, at most `minutes`). interior: no sun, soft even
    # light, the camera balanced for the lamps, automatic exposure - a room by its own lamps. done.call(ok, text) when it is saved.
    def self.render(path, width: 1600, height: 1200, minutes: 4.0, interior: true, &done)
      return done&.call(false, 'V-Ray for SketchUp is not installed') unless install

      ctx = ::VRay::Context.active
      return done&.call(false, 'V-Ray has no scene for this model yet') unless ctx

      sc = ctx.scene
      sc.change do
        sc['/SettingsOutput'][:img_width] = width.to_i
        sc['/SettingsOutput'][:img_height] = height.to_i
        sc['/SettingsImageSampler'][:progressive_maxTime] = minutes.to_f
        if interior
          sc['/SettingsCamera'][:auto_exposure] = GROUP.zero? ? 1 : 0
          sc['/SettingsCamera'][:auto_exposure_compensation] = EXPOSURE + (fit_all['exposure'] || 0).to_f
        end
        # (the sun is put out in the renderer, as the model is exported: changing it here hangs SketchUp)
      end
      @interior = interior
      rn = ctx.renderer
      begin
        ::VRay::Command.render_production(context: ctx)
      rescue StandardError => e
        @interior = false # (left on, every later V-Ray render would be lit as an interior)
        done&.call(false, "V-Ray did not start: #{e.message}")
        return false
      end
      ticks = 0
      busy = false
      UI.start_timer(2, true) do
        next if ticks.negative?

        begin
          ticks += 1
          st = rn.state
          busy ||= %i[preparing rendering].include?(st)
          over = ticks * 2 > minutes * 60 + 240
          next unless over || (busy && %i[idleDone idleStopped idleError fatalError].include?(st)) || (!busy && ticks > 30)

          ticks = -1
          @interior = false
          rn.stop if over && %i[preparing rendering].include?(st) # time up: the render does not run on behind the message
          ok = st == :idleDone && save(rn, path)
          done&.call(ok ? true : false, ok ? path : "V-Ray ended #{st}#{' (time up)' if over}: #{last['error']}")
        rescue StandardError => e
          ticks = -1
          @interior = false
          done&.call(false, "V-Ray: #{e.message}")
        end
      end
      true
    end
  end
end
