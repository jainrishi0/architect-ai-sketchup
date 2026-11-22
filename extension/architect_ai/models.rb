# frozen_string_literal: true

require 'json'
require 'fileutils'
require 'uri'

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

    # Where to get more models of a kind. The owner browses and downloads under their own account and each model's own
    # licence; nothing is fetched or scraped here. 3D Warehouse opens SketchUp's own window (signed in there: a model
    # it inserts is then added with add_selection); FurniMesh's library is free with commercial use and no attribution
    # (its .skp downloads need a free FurniMesh account) - checked 2026-11-13 on furnimesh.com/llms.txt.
    SOURCES = {
      '3dwarehouse' => { 'name' => '3D Warehouse', 'note' => "SketchUp's own window; each model has its own terms",
                         'url' => 'https://3dwarehouse.sketchup.com/search/models?q=%s' },
      'furnimesh' => { 'name' => 'FurniMesh free library', 'note' => 'free, commercial use, no attribution; .skp needs a free account',
                       'url' => 'https://furnimesh.com/library/%s/' },
      # Added 2026-11-14 at the owner's request: three sources better than 3D Warehouse for rendered work.
      'cosmos' => { 'name' => 'Chaos Cosmos', 'note' => "free with V-Ray: 30,000+ render-ready models, correctly scaled, its own materials; opens V-Ray's own Cosmos window (your Chaos sign-in)",
                    'url' => 'https://www.chaos.com/cosmos', 'command' => 'Chaos Cosmos', 'what' => 'models' },
      'architextures' => { 'name' => 'Architextures (ARTX)', 'note' => '8,000+ seamless textures, size, pattern and colour adjustable; its SketchUp extension adds them to the materials',
                           'url' => 'https://architextures.org/textures?search=%s', 'command' => 'Architextures', 'what' => 'textures' },
      'ambientcg' => { 'name' => 'AmbientCG', 'note' => 'free CC0 PBR textures (colour, roughness, relief): the kind the texture library is built from',
                       'url' => 'https://ambientcg.com/list?q=%s', 'what' => 'textures' },
      'identic' => { 'name' => 'identic.ai', 'note' => 'a model from one product photo; it does not come at real size: set its size with FurniMaker or the library before use',
                     'url' => 'https://www.identic.ai/', 'what' => 'models' }
    }.freeze
    # What each source is best for, for the owner and for any AI planning with ARCHITECT AI (Claude, the local model,
    # another): render-ready furniture and decor - Cosmos first, then FurniMesh, then 3D Warehouse; a material's pattern
    # and colour - Architextures, AmbientCG; a piece from a photo at its real size - FurniMaker (identic.ai only when
    # FurniMaker cannot, then resized).
    ADVICE = 'For a piece of furniture or decor that will be rendered, use Chaos Cosmos first (render-ready, to scale, its own materials), ' \
             'then the FurniMesh library, then 3D Warehouse. For a material, use Architextures or AmbientCG. For a piece from a photo, use FurniMaker ' \
             '(real size); identic.ai only when FurniMaker cannot, then set its size. Whatever is placed from a source can be added to the model ' \
             'library under its kind (models_add from: selection); then room_generator_change with finishes library_pieces [kinds] (or the Room Generator button "Use library models in this room") builds the room with it in place of the piece it would build.'
    # FurniMesh pages per kind: its SketchUp format pages where it has one, else the category.
    FURNIMESH = { 'sofa' => 'format/skp/sofa', 'armchair' => 'format/skp/armchair', 'bed' => 'format/skp/bed', 'bed_single' => 'format/skp/bed',
                  'dining_table' => 'format/skp/dining-table', 'dining_chair' => 'format/skp/chair', 'office_chair' => 'format/skp/chair',
                  'coffee_table' => 'format/skp/table', 'side_table' => 'format/skp/table', 'bedside' => 'format/skp/table', 'console' => 'format/skp/table',
                  'desk' => 'format/skp/table', 'bench' => 'seating/bench', 'tv_unit' => 'storage', 'floor_lamp' => 'lighting', 'table_lamp' => 'lighting',
                  'pendant' => 'lighting' }.freeze

    # Where downloads are looked for first (the owner's rule: browser downloads go to A:\SKETCHUP, never C:).
    DOWNLOADS = ['A:/SKETCHUP/Downloads', 'A:/SKETCHUP', File.join(Dir.home, 'Downloads')].freeze

    def self.source_url(source, kind)
      s = SOURCES.fetch(source) { raise ArgumentError, "unknown source #{source}" }
      raise ArgumentError, "unknown kind #{kind}" unless KINDS.include?(kind) || s['what'] == 'textures' || !s['url'].include?('%s')

      arg = source == 'furnimesh' ? FURNIMESH.fetch(kind, 'decor') : URI.encode_www_form_component(kind.to_s.tr('_', ' '))
      s['url'].include?('%s') ? format(s['url'], arg) : s['url']
    end

    # Another extension's own command (its menu or toolbar item), found by its menu text: how Chaos Cosmos opens in
    # V-Ray's own window. nil when that extension is not loaded.
    def self.command(text)
      found = nil
      ObjectSpace.each_object(UI::Command) { |c| found ||= c if c.menu_text == text && c.proc }
      found
    end

    # Open a source for a kind. 3D Warehouse: SketchUp's own window where this SketchUp takes the action (the owner is
    # signed in there), else its search page in the browser. Returns what was opened.
    def self.open_source(source, kind)
      url = source_url(source, kind)
      return "SketchUp's 3D Warehouse window (if it did not open: Window > 3D Warehouse)" if source == '3dwarehouse' && (Sketchup.send_action('getModels:') rescue false)

      own = SOURCES[source]['command']
      if own && (cmd = command(own)) # the source's own SketchUp window (V-Ray's Cosmos, the Architextures extension)
        cmd.proc.call
        return "#{SOURCES[source]['name']} (its own window in SketchUp)"
      end

      UI.openURL(url)
      url
    end

    # A model file the owner chose (a download) copied into the library under `kind`, turned by `rot` degrees to face
    # -Y. The original stays where it was. Returns the library path.
    def self.add_file(path, kind, rot: 0)
      path = File.expand_path(path.to_s)
      raise ArgumentError, "unknown kind #{kind}" unless KINDS.include?(kind)
      raise ArgumentError, 'choose a .skp file' unless File.file?(path) && File.extname(path).casecmp('.skp').zero?
      raise ArgumentError, 'file over 500 MB' if File.size(path) > 500 * 1024 * 1024

      dest = free_name(kind, File.basename(path, '.*'))
      FileUtils.cp(path, dest)
      set_rot(kind, dest, rot)
      dest
    end

    # A component in the model (one inserted from 3D Warehouse, say) saved into the library under `kind`.
    # meta (W2, optional): { 'spec', 'generator', 'generator_version', 'licence', 'created' } of a generated piece (library_meta): kept as
    # attributes of the saved definition and as <file>.skp.ai.json beside it, so the piece can be rebuilt from its spec.
    def self.add_definition(defn, kind, rot: 0, meta: nil)
      raise ArgumentError, "unknown kind #{kind}" unless KINDS.include?(kind)

      dest = free_name(kind, defn.name)
      meta&.each { |k, v| defn.set_attribute('architect_ai_library', k.to_s, v.is_a?(String) ? v : JSON.generate(v)) }
      defn.save_as(dest) or raise IOError, "could not save #{dest}"
      File.write("#{dest}.ai.json", JSON.pretty_generate(meta)) if meta
      set_rot(kind, dest, rot)
      dest
    end

    # The library record of a generated Studio piece (the group Builder.apply made): its spec, the generator (template id) and version,
    # the licence (own-generated: the owner's own parametric output) and the date. Returns nil for a group that was not generated.
    def self.library_meta(item)
      spec = item.get_attribute(DICT, 'spec') or return nil
      { 'spec' => JSON.parse(spec), 'generator' => item.get_attribute(DICT, 'template'),
        'generator_version' => item.get_attribute(DICT, 'generator_version'), 'licence' => 'own-generated', 'created' => Time.now.strftime('%Y-%m-%d') }
    end

    # The sidecar of a library file (a hash for the engine's furniture.rebuild job), nil when the file has none.
    def self.read_meta(path)
      file = "#{path}.ai.json"
      File.file?(file) ? JSON.parse(File.read(file)) : nil
    rescue StandardError
      nil
    end

    # A file name in the kind's folder made from `name`, not yet taken.
    def self.free_name(kind, name)
      setup
      base = name.to_s.gsub(/[^\w .()-]/, '_').strip[0, 80]
      base = kind if base.empty?
      n = 1
      n += 1 while File.exist?(dest = File.join(root, kind, n == 1 ? "#{base}.skp" : "#{base} #{n}.skp"))
      dest
    end

    # The turn that makes a library file face -Y, kept in library.json (0 clears it). An unreadable library.json is
    # left alone (it may hold the owner's own entries): the turn is then refused.
    def self.set_rot(kind, dest, rot)
      rot = rot.to_i % 360
      raise ArgumentError, 'turn by 0, 90, 180 or 270' unless (rot % 90).zero?

      file = File.join(root, 'library.json')
      data = File.file?(file) ? JSON.parse(File.read(file)) : {}
      raise IOError, "#{file} is not a JSON object: fix it first" unless data.is_a?(Hash)

      key = "#{kind}/#{File.basename(dest)}"
      return if rot.zero? && !data.key?(key)

      rot.zero? ? data[key]&.delete('rot') : (data[key] ||= {})['rot'] = rot
      data.delete(key) if data[key] && data[key].empty?
      File.write(file, JSON.pretty_generate(data))
    rescue JSON::ParserError
      raise IOError, "#{file} is not valid JSON: fix it first"
    end

    # A .skp inside the library folder. Folders compared as the same folder on disk, not as text: a Windows short name
    # (RISHIJ~1) and its long name are one folder (Ruby's realpath keeps the short name).
    def self.library_file?(path)
      path = File.expand_path(path.to_s)
      return false unless File.file?(path) && File.extname(path).casecmp('.skp').zero? && !path.split('/').include?('..')

      lib = root
      dir = File.dirname(path)
      dir = File.dirname(dir) until File.identical?(dir, lib) || File.dirname(dir) == dir
      File.identical?(dir, lib)
    rescue SystemCallError
      false
    end

    # Hand a library model to SketchUp's place-component tool (the owner clicks where it goes), turned by its library
    # turn so it faces the front as it does in a build. Only library files. Returns the definition placed.
    def self.pick(model, path, rot = 0)
      path = File.expand_path(path.to_s)
      raise ArgumentError, 'not a library model' unless library_file?(path)
      raise ArgumentError, 'turn by 0, 90, 180 or 270' unless (rot.to_i % 90).zero?

      defn = model.definitions.load(path)
      if (rot.to_i % 360).positive?
        turned = model.definitions.add("#{defn.name} (turned #{rot.to_i % 360})")
        turned.entities.add_instance(defn, Geom::Transformation.rotation(ORIGIN, Z_AXIS, rot.to_i.degrees))
        defn = turned
      end
      model.place_component(defn)
      defn
    end

    # The instance of a library model for a furniture op, inside `entities`; nil if the file cannot be used (the
    # caller then builds the generated tree). Only files inside the library folder are ever loaded.
    def self.place(model, entities, spec)
      path = File.expand_path(spec['path'].to_s)
      return nil unless library_file?(path)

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

    # A kit of real parts (bedding) inside a generated node (spec: path, at, scale, parts). The file's groups named duvet /
    # sheet / pillow1 ... are painted with the finish spec['parts'][name without digits], then the kit is scaled and placed at
    # spec['at'] (mm). Nil when the file is missing, so the caller builds the generated children instead.
    def self.place_kit(model, entities, spec)
      path = File.expand_path(spec['path'].to_s)
      return nil unless library_file?(path) && File.file?(path)

      defn = model.definitions.load(path)
      sx, sy, sz = Array(spec['scale']).map(&:to_f)
      t = Geom::Transformation.translation(Geom::Vector3d.new(*Array(spec['at']).map { |v| v.to_f.mm })) * Geom::Transformation.scaling(sx, sy, sz)
      inst = entities.add_instance(defn, t)
      inst.make_unique
      parts = spec['parts'] || {}
      paint = lambda do |ents, mat|
        ents.each do |e|
          if e.is_a?(Sketchup::Face)
            e.material = mat
            e.back_material = mat
          elsif e.is_a?(Sketchup::Group)
            paint.call(e.entities, mat)
          elsif e.is_a?(Sketchup::ComponentInstance)
            paint.call(e.definition.entities, mat)
          end
        end
      end
      inst.definition.entities.grep(Sketchup::Group).each do |g|
        finish = parts[g.name.sub(/\d+\z/, '')]
        next unless finish

        mat = Builder.material(model, finish)
        g.material = mat
        paint.call(g.entities, mat)
      end
      inst.set_attribute(DICT, 'role', 'library kit')
      inst
    rescue StandardError => e
      warn "ARCHITECT AI kit #{spec['path']}: #{e.class}: #{e.message}"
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
