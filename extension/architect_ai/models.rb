# frozen_string_literal: true

require 'json'
require 'fileutils'

module ArchitectAI
  # The owner's model library: real furniture and decor models (.skp) placed in a house instead of generated
  # geometry (the owner, 2026-11-10: code-built furniture reads basic beside designer models).
  #
  #   <Documents>/ArchitectAI Models/<kind>/*.skp      one folder per kind (KINDS), any file name
  #
  # Each model: its front faces -Y (SketchUp's front view shows its front), it stands on its floor, real size.
  # The index (kind, path, width x depth x height in mm) is cached in index.json and sent with every house build; the
  # engine picks the model that fits a planned piece (engine/architect_engine/models.py) and Builder places it.
  # Nothing is downloaded: the library is what the owner put there, under its own licences, and it stays local.
  module Models
    KINDS = %w[sofa armchair bed bed_single bedside coffee_table side_table console dining_table dining_chair desk office_chair
               tv_unit bench vase plant books floor_lamp table_lamp decor pendant rug art mirror].freeze
    README = <<~TXT
      ARCHITECT AI model library
      ==========================
      Put .skp models here, each in the folder of its kind (sofa, bed, armchair, coffee_table, vase, plant ...).
      A house build then uses the model that fits each planned piece instead of the built-in generated one.

      A model must:
      - be at real size, standing on its floor (not floating, not sunk);
      - face the front: in SketchUp's Front view you see its front (a sofa's seat, a bed's foot);
      - be one piece of furniture per file (not a whole room).

      Models keep their own licences: use files you are allowed to use. They stay on this computer.
    TXT

    def self.root
      dir = ENV['ARCHITECT_AI_MODELS'].to_s
      # the owner's rule (2026-11-10): downloaded SketchUp material lives on the Sand Box drive, A:\SKETCHUP, not on C:
      dir = File.join('A:/SKETCHUP', 'ArchitectAI Models') if dir.empty? && Dir.exist?('A:/SKETCHUP')
      dir = File.join(Dir.home, 'Documents', 'ArchitectAI Models') if dir.empty?
      File.expand_path(dir)
    end

    # Folders and the README, once.
    def self.setup
      KINDS.each { |k| FileUtils.mkdir_p(File.join(root, k)) }
      readme = File.join(root, 'README.txt')
      File.write(readme, README) unless File.file?(readme)
    rescue SystemCallError
      nil
    end

    # [{kind, path, w, d, h}] for every .skp in the library. Sizes come from the cached index; a new or changed file
    # is measured by loading its definition into `model` (purged again), inside one transparent operation.
    def self.catalog(model = Sketchup.active_model)
      setup
      cache_file = File.join(root, 'index.json')
      cache = File.file?(cache_file) ? (JSON.parse(File.read(cache_file)) rescue {}) : {}
      cache = {} unless cache.is_a?(Hash)
      files = KINDS.flat_map { |k| Dir.glob(File.join(root, k, '*.skp')).sort.map { |f| [k, f] } }
      fresh = files.reject { |_, f| (c = cache[f]) && c['mtime'] == File.mtime(f).to_i && c['bytes'] == File.size(f) && c['v'] == INDEX_V }
      unless fresh.empty?
        model.start_operation('ARCHITECT AI: index model library', true, false, true)
        fresh.each do |k, f|
          defn = model.definitions.load(f)
          removed = strip(defn)
          clean = nil
          unless removed.empty? # the cleaned copy is what the house uses; the downloaded original stays as it was
            clean = File.join(root, '_cleaned', k, File.basename(f))
            FileUtils.mkdir_p(File.dirname(clean))
            defn.save_as(clean)
          end
          b = defn.bounds
          cache[f] = { 'mtime' => File.mtime(f).to_i, 'bytes' => File.size(f), 'w' => b.width.to_mm.round, 'd' => b.height.to_mm.round,
                       'h' => b.depth.to_mm.round, 'faces' => count_faces(defn, {}), 'v' => INDEX_V, 'clean' => clean, 'removed' => removed }
        rescue StandardError => e
          cache[f] = { 'mtime' => File.mtime(f).to_i, 'bytes' => File.size(f), 'faces' => 0, 'error' => e.message[0, 120] }
        end
        model.definitions.purge_unused
        model.commit_operation
        cache.select! { |f, _| File.file?(f) }
        File.write(cache_file, JSON.generate(cache))
      end
      fix = overrides
      files.filter_map do |k, f|
        c = cache[f]
        o = fix["#{k}/#{File.basename(f)}"] || {}
        next nil unless c && c['w'] && [c['w'], c['d'], c['h']].sort[1].positive? && o['skip'] != true # the engine checks the size

        use = c['clean'] && File.file?(c['clean']) ? c['clean'] : f
        { 'kind' => k, 'path' => use, 'w' => c['w'], 'd' => c['d'], 'h' => c['h'], 'faces' => c['faces'].to_i, 'rot' => o['rot'].to_i,
          'removed' => c['removed'] || [] }
      end
    rescue StandardError => e
      warn "ARCHITECT AI model library: #{e.class}: #{e.message}"
      []
    end

    # library.json in the library folder: { "<kind>/<file>.skp": { "rot": 0 | 90 | 180 | 270, "skip": true } }.
    # rot: the turn (anticlockwise, seen from above) that makes the model face -Y; skip: leave the file out.
    def self.overrides
      file = File.join(root, 'library.json')
      data = File.file?(file) ? JSON.parse(File.read(file)) : {}
      data.is_a?(Hash) ? data : {}
    rescue StandardError
      {}
    end

    # The instance of a library model for a furniture op, inside `entities`; nil if the file cannot be used (the
    # caller then builds the generated tree). Only files inside the library folder are ever loaded.
    def self.place(model, entities, spec)
      path = File.expand_path(spec['path'].to_s)
      return nil unless path.start_with?(root + File::SEPARATOR) && File.extname(path).casecmp('.skp').zero? && File.file?(path)

      defn = model.definitions.load(path)
      b = defn.bounds
      sx, sy, sz = Array(spec['scale']).map(&:to_f)
      sy ||= sx
      sz ||= sx
      return nil unless [sx, sy, sz].all? { |v| v.between?(0.0002, 3000.0) } && b.width.positive? # unit repairs: cm, m, inches

      cx, cy = spec['centre'].map { |v| v.to_f.mm }
      # the model's own frame: centred on its footprint, standing on z = 0, turned to face -Y, then scaled and placed
      t = Geom::Transformation.translation(Geom::Vector3d.new(cx, cy, spec['base'].to_f.mm)) *
          Geom::Transformation.scaling(sx, sy, sz) *
          Geom::Transformation.rotation(ORIGIN, Z_AXIS, spec['rot'].to_f.degrees) *
          Geom::Transformation.translation(Geom::Vector3d.new(-b.center.x, -b.center.y, -b.min.z))
      inst = entities.add_instance(defn, t)
      inst.set_attribute(DICT, 'role', 'library model')
      inst.set_attribute(DICT, 'model_file', File.basename(path))
      inst
    rescue StandardError => e
      warn "ARCHITECT AI model #{spec['path']}: #{e.class}: #{e.message}"
      nil
    end

    INDEX_V = 6 # bump to re-measure every model (2: extras stripped into a cleaned copy)
    # people, and the scale figures SketchUp's templates ship (named after people)
    FIGURE = /\b(person|people|figure|human|man|woman|girl|boy|scale|derrick|susan|lisa|chris|steve|nancy|jeff|bryce|niraj|josephine|mahjabeen|ayesha|sophie|paula|emily|peter|kate|lourdes|tina|stan|bob|wang|marissa|raymond)\b/i

    # Extras a downloaded model often carries, removed from its (in-memory) definition: SketchUp scale figures and other
    # people, and backdrop or floor planes - a flat item far larger than the rest of the model. Returns what was removed
    # (names), so the index can say it. The piece itself is never edited (the owner, 2026-11-10: rebuild, don't discard).
    def self.strip(defn)
      size = ->(e) { b = e.bounds; [b.width, b.height, b.depth].map(&:to_mm) }
      named = ->(e) { e.is_a?(Sketchup::Face) ? '' : "#{e.name} #{e.definition.name}" }
      names = []
      3.times do # passes: a room box around the piece comes off wall by wall
        items = defn.entities.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) || e.is_a?(Sketchup::Face) }
        break if items.size < 2

        # the most detailed item is the piece itself (a backdrop, a floor, a wall have few faces): never removed, even
        # when it is drawn in the wrong units and looks room-sized
        piece = items.reject { |e| e.is_a?(Sketchup::Face) }.max_by { |e| count_faces(e.definition, {}) }

        figures = items.select { |e| !e.is_a?(Sketchup::Face) && named.call(e) =~ FIGURE }
        rest = items - figures
        diag = rest.map { |e| size.call(e).max }.sort
        median = diag[diag.size / 2] || 0
        big = rest.select do |e|
          dims = size.call(e).sort
          dims[0] <= 5.0 && dims[2] > [3 * median, 2500].max # a paper-thin sheet far bigger than the piece (only that: safe)
        end
        gone = (figures + big) - [piece]
        break if gone.empty? || gone.size == items.size

        names += gone.map { |e| e.is_a?(Sketchup::Face) ? 'plane' : named.call(e).strip[0, 40] }
        edges = gone.grep(Sketchup::Face).flat_map(&:edges)
        defn.entities.erase_entities(gone)
        loose = edges.select { |ed| ed.valid? && ed.faces.empty? }
        defn.entities.erase_entities(loose) unless loose.empty?
      end
      names
    end

    # Faces in a definition, nested groups and components included (a heavy model slows every view of the house).
    def self.count_faces(defn, memo)
      memo[defn] ||= defn.entities.sum do |e|
        if e.is_a?(Sketchup::Face)
          1
        elsif e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
          count_faces(e.definition, memo)
        else
          0
        end
      end
    end

    def self.summary
      list = catalog
      { 'folder' => root, 'models' => list.size, 'by_kind' => list.group_by { |m| m['kind'] }.transform_values(&:size) }
    end
  end
end
