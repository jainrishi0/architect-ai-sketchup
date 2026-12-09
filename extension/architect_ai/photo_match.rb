# frozen_string_literal: true

require 'json'

# ARCHITECT AI - Photo match. The model rendered from the photo's own viewpoint (V-Ray or Blender, with the room's own
# lights) and measured against the photo it was built from (furnimaker/photo_match.py): how far apart they are, where
# the render is brighter or darker, warmer or cooler, flatter or harsher, and what to change. The way the owner's bedroom
# was brought to its photo on 13-14 November, as one button in the Room Generator and in FurniMaker. It measures colour
# and light, never shape; it judges, it never changes the model.
module ArchitectAI
  module PhotoMatch
    SCENE = "Photo's viewpoint"
    SCRIPT = File.join(__dir__, 'furnimaker', 'photo_match.py')
    RENDERERS = %w[vray blender].freeze

    # A scene looking at a generated room as a photographer stands for it: at the middle of its open front, 1.4 m up,
    # toward the back wall, a 40 degree lens. Outside the front for a room of its own (no front wall is built); just
    # inside it for a space of a project, whose front is another room. Kept if the owner already has one.
    def self.viewpoint(model, group, inside: false)
      return model.pages[SCENE] if model.pages[SCENE]

      b = group.bounds
      cx = (b.min.x + b.max.x) / 2
      eye = Geom::Point3d.new(cx, inside ? b.min.y + 300.mm : b.min.y - 1800.mm, b.min.z + 1400.mm)
      keep = model.active_view.camera
      model.active_view.camera = Sketchup::Camera.new(eye, Geom::Point3d.new(cx, b.max.y, b.min.z + 1000.mm), Z_AXIS, true, 40)
      page = model.pages.add(SCENE)
      model.active_view.camera = keep
      page
    end

    # A camera read from the photo itself (spec 'camera': eye mm in the room, f, cx and horizon in photo pixels, photo
    # [w, h]): a level camera with a shifted lens, as interior renders are shot. SketchUp has no lens shift, so the
    # frame is drawn wider, centred on the vanishing point, and the photo is its `crop`. origin: the room's corner.
    # Returns [camera, [frame w, frame h], [crop x, crop y, crop w, crop h]] in photo pixels (scale all three alike).
    def self.photo_camera(spec, origin = ORIGIN)
      pw, ph = spec['photo']
      f, cx, hz = spec['f'].to_f, spec['cx'].to_f, spec['horizon'].to_f
      half_w, half_h = [cx, pw - cx].max, [hz, ph - hz].max
      eye = origin + Geom::Vector3d.new(*spec['eye'].map { |v| v.to_f.mm })
      cam = Sketchup::Camera.new(eye, eye.offset(Y_AXIS, 5000.mm), Z_AXIS, true, 2 * Math.atan(half_h / f).radians) # fov: the frame's height
      [cam, [(2 * half_w).round, (2 * half_h).round], [(half_w - cx).round, (half_h - hz).round, pw, ph]]
    end

    # The picture's size: the photo's proportions, `width` across.
    def self.size_of(photo, width = 1100)
      rep = Sketchup::ImageRep.new(photo)
      [width, (width.to_f * rep.height / rep.width).round]
    rescue StandardError
      [width, (width * 0.75).round]
    end

    # The model from the photo's viewpoint (if it has one) rendered to `path`; done.call(ok, text).
    def self.render(model, path, renderer, size, &done)
      model.active_view.camera = model.pages[SCENE].camera if model.pages[SCENE]
      case renderer
      when 'vray'
        return done.call(false, 'V-Ray for SketchUp is not installed here') unless VRayLights.available?

        VRayLights.render(path, width: size[0], height: size[1], minutes: 3.0) { |ok, text| done.call(ok, text) }
      when 'blender'
        r = Procedural::BlenderLink.picture(model, path, width: size[0], height: size[1])
        done.call(r['ok'], r['ok'] ? path : "Blender: #{r['error']}")
      else done.call(false, "Unknown renderer #{renderer}")
      end
    end

    # The measurement of a render against the photo (or its crop [x0, y0, x1, y1], fractions). Returns its result hash.
    def self.compare(photo, picture, out_dir, crop = nil)
      return { 'ok' => false, 'error' => 'Needs the FurniMaker environment on A:' } unless File.file?(FurniMaker.python) && File.file?(SCRIPT)

      cmd = [FurniMaker.python, '-I', SCRIPT, photo, picture, out_dir] + (crop ? ['--crop', *crop.map(&:to_s)] : [])
      line = HiddenSpawn.capture(*cmd, merge_err: false).first.to_s.lines.last.to_s
      JSON.parse(line)
    rescue JSON::ParserError, SystemCallError => e
      { 'ok' => false, 'error' => "the measurement did not answer (#{e.message})" }
    end

    # Render, then measure. done.call(ok, text, data) - data: the measurement, with the pictures' paths and file:// urls.
    def self.run(model, photo, renderer: 'vray', crop: nil, &done)
      return done.call(false, 'Choose the photo first', {}) unless photo.is_a?(String) && File.file?(photo)
      return done.call(false, "Renderer #{renderer}? (vray or blender)", {}) unless RENDERERS.include?(renderer)

      dir = File.join(FurniMaker::HOME, 'jobs', "match-#{Time.now.strftime('%Y%m%d-%H%M%S')}")
      FileUtils.mkdir_p(dir)
      pic = File.join(dir, "render_#{renderer}.png")
      render(model, pic, renderer, size_of(photo)) do |ok, text|
        next done.call(false, "The render failed: #{text}", {}) unless ok

        res = compare(photo, pic, dir, crop)
        next done.call(false, "The measurement failed: #{res['error']}", {}) unless res['ok']

        url = ->(f) { "file:///#{f.tr('\\', '/')}" }
        data = res.merge('render' => pic, 'compare_url' => url.call(res['compare']), 'lightmap_url' => url.call(res['lightmap']))
        done.call(true, "#{renderer == 'vray' ? 'V-Ray' : 'Blender'} against the photo: #{res['difference']} of 255 apart. #{res['advice'].join('; ')}.", data)
      end
    rescue StandardError => e
      done.call(false, "#{e.class}: #{e.message}", {})
    end
  end
end
