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
    AMBIENT = 0.2   # the fill through an open side, in V-Ray's colour units
    SHARE = { 'SPOT' => 0.5, 'POINT' => 0.35, 'Backlight strip' => 2.0 }.freeze # each lamp's share of its lumens beside the soft lights: a pool on a wall or a mural burns out at full; a strip hidden behind a panel needs more to show in the gap at its edge
    FILL = { front: 0.4, top: 5.0, up: 2.0 }.freeze # the soft lights (V-Ray's default units, no fall-off): from above the camera, from under the ceiling, and a shadowless one from the floor up
    FILL_KELVIN = 3050
    GI_SATURATION = 0.45
    EXPOSURE = -1.15 # stops against V-Ray's automatic exposure, which sets a pale room brighter than the photo shows it
    TOP_BEAM = 0.08
    PAINTED = /Room (spot|edge) wash/.freeze
    WHITE_BALANCE = 3250 # kelvin: an interior render's camera, so lamps of 2700-3000 K read neutral as the photo's light does

    def self.available? = defined?(::VRay::Context) ? true : false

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
    def self.add(r, model)
      n = 0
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
        pl[:units] = 1 # lumens
        pl[:intensity] = l['watts'].to_f * LM_PER_W * SHARE.fetch(l['fitting'], SHARE.fetch(l['kind'], 1.0))
        pl[:color] = ::VRay::AColor.new(*kelvin(l['kelvin'].to_f), 1.0)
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
            cam[:white_balance] = ::VRay::Color.new(*kelvin(WHITE_BALANCE))
          rescue StandardError => e
            last['white balance'] = e.message
          end
        end
        # A wide soft light above the camera, shining down into what it looks at: it lights what the picture shows evenly,
        # walls more than floor, and casts its shadows out of sight. It stays under a ceiling over the camera.
        view = model.active_view.camera
        over = model.raytest([view.eye, Z_AXIS])
        up = [over ? (over[0].z - view.eye.z).to_mm - 150 : 1200.0, 1200.0].min.clamp(0.0, 1200.0)
        from = view.eye.offset(Z_AXIS, up.mm)
        aim = view.eye.offset(view.direction, 4000.mm).offset(Z_AXIS, -800.mm)
        soft = lambda do |name, at, toward, half, power, shadows, k = FILL_KELVIN, beam = 0.0, glint = 0| # a wide soft light with no fall-off, unseen and without glints unless `glint`; beam: 0 spreads all ways, 1 shines straight ahead
          r.delete(name) if r[name]
          f = r.create(:LightRectangle, name)
          { u_size: half / 25.4, v_size: half / 25.4, noDecay: 1, invisible: 1, affectSpecular: glint, affectReflections: glint, units: 0, intensity: power, shadows: shadows ? 1 : 0, directional: beam }.each do |k, v|
            f[k] = v
          rescue StandardError => e
            last["#{name} #{k}"] = e.message
          end
          f[:color] = ::VRay::AColor.new(*kelvin(k), 1.0)
          f[:transform] = ::VRay::Transform.new(*axes(toward).flatten, *at.to_a.map(&:to_f))
        end
        soft.call('/ArchitectAI Fill', from, (aim - from).to_a, 2000.0, FILL[:front], true, FILL_KELVIN, 0.0, 1) # the one soft light polished bronze and glass mirror, as a photographer's does
        # Where the camera looks, if a ceiling is over it and a floor under: a soft light from just under the ceiling (the
        # even light of the photo, with soft shadows under the furniture), and a shadowless one from the floor up, which
        # lights the ceiling as a bright room's floor does.
        mid = view.eye.offset(view.direction, 4500.mm)
        mid = Geom::Point3d.new(mid.x, mid.y, view.eye.z)
        top, bottom = model.raytest([mid, Z_AXIS]), model.raytest([mid, Z_AXIS.reverse])
        if top && bottom
          soft.call('/ArchitectAI Top', top[0].offset(Z_AXIS, -100.mm), [0, 0, -1], 1500.0, FILL[:top], true, FILL_KELVIN, TOP_BEAM) # mostly downward: the floor, rug and bed as bright beside the walls as the photo has them
          soft.call('/ArchitectAI Up', bottom[0].offset(Z_AXIS, 30.mm), [0, 0, 1], 1500.0, FILL[:up], false, FILL_KELVIN - 300) # a little warmer: a ceiling lit only by it read violet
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
            dn[:enabled] = 1
          rescue StandardError => e
            last['denoiser'] = e.message
          end
        end
        if (env = r['/SettingsEnvironment'])
          t = r['/ArchitectAI Ambient'] || r.create(:TexAColor, '/ArchitectAI Ambient')
          t[:texture] = ::VRay::AColor.new(*kelvin(FILL_KELVIN).map { |v| v * AMBIENT }, 1.0) # the soft lights' own colour: neutral to the camera (a fixed warm white read blue on the ceiling)
          %i[gi_tex bg_tex reflect_tex refract_tex].each { |k| env[k] = t }
        end
      end
      last.merge!('lights' => n, 'painted_hidden' => hidden, 'interior' => @interior ? true : false)
      n
    end

    # The frame buffer saved as it is shown: with V-Ray's display correction baked in. Saved without it the picture is
    # linear - every colour's contrast and saturation about squared (a dusty pink reads coral, a warm white orange).
    def self.save(rn, path)
      rn.save_vfb_image(path, apply_color_corrections: true)
    rescue ArgumentError, TypeError => e
      last['save'] = e.message
      rn.save_vfb_image(path)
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
          sc['/SettingsCamera'][:auto_exposure] = 1
          sc['/SettingsCamera'][:auto_exposure_compensation] = EXPOSURE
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
