# frozen_string_literal: true

require 'json'
require 'fileutils'

module ArchitectAI
  # The studio screen's picture of the model: a real image of the SketchUp view for the panel's centre, in the view the
  # owner asks for. "current" pictures the view as it is; "2d" and "3d" set SketchUp's own camera (top, or a three-quarter
  # view) and picture that; "exploded" pictures one floor on its own (the other floors hidden only while the picture is
  # taken: nothing in the model is changed). Images go to a temp folder, never into the model or the project.
  module Studio
    DIR = File.join(Dir.tmpdir, 'ArchitectAI', 'studio').freeze
    SIZE = [1280, 720].freeze

    def self.model = Sketchup.active_model

    def self.floors(house)
      return [] unless house

      House.storey_groups(house).map { |s| s.name.to_s.empty? ? s.get_attribute(DICT, 'name').to_s : s.name.to_s }.reject(&:empty?)
    end

    def self.url(path) = "file:///#{path.tr('\\', '/').gsub(' ', '%20')}?t=#{(Time.now.to_f * 1000).to_i}"

    def self.shoot(name)
      FileUtils.mkdir_p(DIR)
      Dir.glob(File.join(DIR, '*.png')).sort_by { |f| File.mtime(f) }[0...-6].each { |f| File.delete(f) rescue nil } # keep the last few
      path = File.join(DIR, "#{name}_#{(Time.now.to_f * 1000).to_i}.png")
      model.active_view.write_image(filename: path, width: SIZE[0], height: SIZE[1], antialias: true, transparent: false)
      File.file?(path) ? path : nil
    end

    def self.camera(kind)
      view = model.active_view
      b = model.bounds
      return if b.empty?

      c = b.center
      r = [b.diagonal, 1.m].max
      if kind == '2d'
        cam = Sketchup::Camera.new(Geom::Point3d.new(c.x, c.y, c.z + r * 2), c, Y_AXIS)
        cam.perspective = false
      else
        eye = Geom::Point3d.new(c.x - r * 0.75, c.y - r * 0.95, c.z + r * 0.6)
        cam = Sketchup::Camera.new(eye, c, Z_AXIS)
        cam.perspective = true
      end
      view.camera = cam
      view.zoom_extents
    end

    # args: view current | 2d | 3d | exploded, floor (a name from floors, for exploded)
    def self.snapshot(args, &done)
      kind = %w[current 2d 3d exploded].include?(args['view'].to_s) ? args['view'].to_s : 'current'
      house = House.find
      names = floors(house)
      title = model.title.to_s.empty? ? (model.path.empty? ? nil : File.basename(model.path, '.skp')) : model.title.to_s
      data = { 'floors' => names, 'has_house' => !house.nil?, 'view' => kind, 'project' => title }
      return done.call(true, 'The model is empty', data.merge('image' => nil)) if model.bounds.empty?

      path = nil
      if kind == 'exploded' && house && names.size > 1
        want = names.include?(args['floor'].to_s) ? args['floor'].to_s : names.first
        model.start_operation('ARCHITECT AI: floor picture', true)
        begin
          House.storey_groups(house).each { |s| s.hidden = true unless [s.name.to_s, s.get_attribute(DICT, 'name').to_s].include?(want) }
          camera('3d')
          path = shoot("floor_#{names.index(want)}")
        ensure
          model.abort_operation # the floors come back: only the picture was wanted
        end
        data['floor'] = want
      else
        camera(kind) if %w[2d 3d].include?(kind)
        camera('3d') if kind == 'exploded' # one floor only: the whole model
        path = shoot(kind)
      end
      return done.call(false, 'SketchUp could not write the picture of the view', data) unless path

      done.call(true, "Picture of the model (#{kind}#{data['floor'] ? ", #{data['floor']} floor" : ''})", data.merge('image' => url(path)))
    end

    # Pictures of the design concepts for the concept cards: files named <concept id>.jpg / .png in the extension's
    # ui/concepts folder or in %LOCALAPPDATA%/ArchitectAI/concepts (renders the owner keeps). None is invented.
    def self.concept_images(_args, &done)
      dirs = [File.join(__dir__, 'ui', 'concepts'), File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI', 'concepts')]
      images = {}
      dirs.each do |d|
        Dir.glob(File.join(d, '*.{jpg,jpeg,png,webp}')).each { |f| images[File.basename(f, '.*')] = url(f) }
      end
      done.call(true, "#{images.size} concept picture(s)", 'images' => images)
    end
  end

  module Studio
    # The panel as a full-screen studio or as a half panel beside SketchUp's 3D view. args: mode full | half | compact,
    # screen_w, screen_h (the screen's usable size, from the page: SketchUp's Ruby cannot ask Windows for it).
    def self.panel_size(args, &done)
      mode = %w[full half compact].include?(args['mode'].to_s) ? args['mode'].to_s : 'half'
      sw, sh = args['screen_w'].to_i, args['screen_h'].to_i
      return done.call(false, 'The screen size was not given') unless sw >= 800 && sh >= 600

      d = Panel.dialog
      case mode
      when 'full'
        d.set_position(0, 0)
        d.set_size(sw, sh)
      when 'half' # the right half: the model stays visible on the left
        d.set_size([sw / 2, 1000].max, sh)
        d.set_position(sw - [sw / 2, 1000].max, 0)
      else
        d.set_size(1360, [820, sh].min)
        d.center
      end
      done.call(true, "Panel: #{mode}", 'mode' => mode)
    end
  end

  module Actions
    def self.panel_size(args, &done) = guard(done) { Studio.panel_size(args, &done) }
    def self.model_snapshot(args, &done) = guard(done) { Studio.snapshot(args, &done) }
    def self.concept_images(args, &done) = guard(done) { Studio.concept_images(args, &done) }
  end
end
