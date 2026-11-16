# Architect AI Procedural Design Engine - cross-engine exchange (P10). Parts are classified with IFC 2x3 entities,
# the model is exported to every format SketchUp writes, each file is validated by reading it back (counts,
# units, names, bounding sizes), and round trips re-import IFC, DAE and a GLB made by Blender to prove dimensions,
# names and classes survive. Blender runs as its own background process (fault isolated, time-limited).
require 'json'
require 'timeout'

module ArchitectAI
  module Procedural
    module Exchange
      module_function

      SCHEMA = 'IFC 2x3'
      CLASSES = [[/\AWall /, 'IfcWall'], [/\ACeiling slab/, 'IfcSlab'], [/\AWindow glass/, 'IfcWindow'],
                 [/\A(Herringbone|Skirting|Cornice|Fluted panel)/, 'IfcCovering'], [/\A(Recessed downlight|Table lamp)/, 'IfcFlowTerminal'],
                 [//, 'IfcFurnishingElement']].freeze
      FORMATS = %w[ifc dae obj fbx stl dwg dxf 3ds].freeze

      def schema!(model)
        return true if model.classifications[SCHEMA]
        f = Sketchup.find_support_file("#{SCHEMA}.skc", 'ShippedClassifications') ||
            Dir[File.join(File.dirname(Sketchup.find_support_file('Resources').to_s), 'ShippedClassifications', "#{SCHEMA}.skc").tr('\\', '/')].first
        raise ArgumentError, "#{SCHEMA} schema not found" unless f
        model.classifications.load_schema(f)
      end

      # Every top-level part of `root` becomes a classified component (SketchUp classifies definitions). Returns
      # the tally of IFC types.
      def classify!(model, root)
        schema!(model)
        tally = Hash.new(0)
        Procedural.operation('Classify for IFC', model) do
          root.definition.entities.to_a.each do |x|
            next unless x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance)
            name = x.name.to_s.empty? ? x.definition.name : x.name
            type = CLASSES.find { |re, _| name =~ re }.last
            inst = x.is_a?(Sketchup::Group) ? x.to_component : x
            inst.name = name
            inst.definition.name = model.definitions.unique_name(name) unless inst.definition.name.start_with?(name)
            inst.definition.add_classification(SCHEMA, type)
            tally[type] += 1
          end
        end
        tally
      end

      # Exporters write only what is visible, so every tag but the drawing annotation is shown and the active
      # section cut cleared for the export, then both are put back.
      # options: {'obj' => {an export's own options}} for a format exported other than as SketchUp last did.
      def export_all(model, dir, base, formats = FORMATS, options = {})
        Dir.mkdir(dir) unless Dir.exist?(dir)
        layers = model.layers.to_a
        was = layers.map(&:visible?)
        cut = model.entities.active_section_plane
        layers.each { |l| l.visible = true unless l.name.start_with?('DIM') }
        model.entities.active_section_plane = nil
        export_each(model, dir, base, formats, options)
      ensure
        layers&.zip(was)&.each { |l, v| l.visible = v if l.valid? }
        model.entities.active_section_plane = cut if cut&.valid?
      end

      def export_each(model, dir, base, formats, options = {})
        formats.to_h do |ext|
          path = File.join(dir, "#{base}.#{ext}")
          File.delete(path) if File.exist?(path)
          ok = begin
            (options[ext] && model.export(path, options[ext])) || model.export(path, false)
          rescue StandardError => e
            Procedural.log(:warn, "export #{ext}: #{e.message}")
            false
          end
          [ext, { 'ok' => ok && File.size?(path).to_i.positive?, 'bytes' => File.size?(path).to_i, 'path' => path }]
        end
      end

      # Read each exported file back: what it holds, in its own terms.
      def validate(files, expect_mm)
        out = {}
        if (f = files['ifc']) && f['ok']
          s = File.read(f['path'], mode: 'rb')
          # SketchUp 2026 writes IFC4 and maps the 2x3 classes onto IFC4 entities (a flow terminal becomes a
          # distribution flow element); lengths in metres
          kinds = %w[IFCWALL IFCWALLSTANDARDCASE IFCSLAB IFCWINDOW IFCCOVERING IFCFURNISHINGELEMENT IFCFURNITURE IFCFLOWTERMINAL
                     IFCDISTRIBUTIONFLOWELEMENT IFCLIGHTFIXTURE IFCBUILDINGELEMENTPROXY]
          out['ifc'] = { 'schema' => s[/FILE_SCHEMA\(\('([^']+)'/, 1], 'entities' => kinds.to_h { |k| [k, s.scan(/=\s*#{k}\(/).size] },
                         'length_unit' => s[/IFCSIUNIT\(\*,\.LENGTHUNIT\.,([^)]*)\)/, 1], 'names' => s.include?('Wardrobe W1') }
        end
        if (f = files['obj']) && f['ok']
          vs = File.foreach(f['path']).grep(/\Av /).map { |l| l.split[1, 3].map(&:to_f) }
          dims = vs.transpose.map { |c| c.max - c.min }.sort
          unit = { 'mm' => 1.0, 'cm' => 10.0, 'm' => 1000.0, 'inch' => 25.4 }.find { |_, k| dims.zip(expect_mm.sort).all? { |d, w| (d * k - w).abs <= w * 0.002 } }
          out['obj'] = { 'vertices' => vs.size, 'size' => dims.map { |d| d.round(1) }, 'unit_match' => unit&.first }
        end
        if (f = files['dae']) && f['ok']
          s = File.read(f['path'])
          out['dae'] = { 'geometries' => s.scan('<geometry ').size, 'names' => s.include?('Wardrobe_W1') || s.include?('Wardrobe W1'), 'unit' => s[/<unit[^>]*>/] }
        end
        head = ->(k, n) { files[k] && files[k]['ok'] ? File.binread(files[k]['path'], n) : '' }
        fh = head.call('fbx', 32)
        out['fbx'] = { 'header' => fh.start_with?('Kaydara FBX Binary') ? 'binary' : fh[/; FBX [\d.]+/], 'ascii' => fh.start_with?('; FBX') }
        stl = head.call('stl', 84)
        out['stl'] = { 'triangles' => stl.bytesize == 84 ? stl[80, 4].unpack1('V') : 0 }
        out['dwg'] = { 'version' => head.call('dwg', 6) }
        out['dxf'] = { 'sections' => files['dxf'] && files['dxf']['ok'] ? File.read(files['dxf']['path']).scan(/^\s*SECTION\s*$/).size : 0 }
        out['3ds'] = { 'main_chunk' => head.call('3ds', 2).unpack1('v') == 0x4D4D }
        out
      end

      BUILDING = %w[IfcWall IfcSlab IfcWindow IfcCovering IfcFurniture IfcFurnishingElement IfcDistributionFlowElement IfcFlowTerminal].freeze

      # World-space size (mm) of the classified building elements under a definition: an IFC import also carries
      # the site, the project and unclassified proxies, which are not the room.
      def classified_size(defn)
        pts = []
        walk = lambda do |d, t|
          d.entities.each do |e|
            next unless e.respond_to?(:definition)
            t2 = t * e.transformation
            if BUILDING.include?(e.definition.attribute_dictionary('AppliedSchemaTypes')&.to_h&.values&.first)
              b = e.definition.bounds
              8.times { |k| pts << t2 * b.corner(k) }
            else
              walk.call(e.definition, t2)
            end
          end
        end
        walk.call(defn, Geom::Transformation.new)
        pts.empty? ? [] : (0..2).map { |k| (pts.map { |p| p.to_a[k] }.minmax.then { |lo, hi| hi - lo }).to_mm.round(1) }
      end

      # World-space size (mm) of all the faces under a definition, through every nested instance's transformation.
      def world_size(defn)
        pts = []
        walk = lambda do |d, t|
          d.entities.each do |e|
            if e.is_a?(Sketchup::Face)
              e.vertices.each { |v| pts << t * v.position }
            elsif e.respond_to?(:definition)
              walk.call(e.definition, t * e.transformation)
            end
          end
        end
        walk.call(defn, Geom::Transformation.new)
        pts.empty? ? [] : (0..2).map { |k| (pts.map { |p| p.to_a[k] }.minmax.then { |lo, hi| hi - lo }).to_mm.round(1) }
      end

      # Import a file and measure what came in, in world space from the import's root definition (the new one no
      # other new definition contains): its size (mm; classified: only its building elements) and IFC classes.
      def import_back(model, path, classified: false)
        before = model.definitions.to_a
        ok = model.import(path, false)
        fresh = model.definitions.to_a - before
        roots = fresh.reject { |d| d.instances.any? { |i| fresh.include?(i.parent) } }
        root = roots.max_by { |d| d.entities.size }
        size = if root.nil? then []
               elsif classified then classified_size(root)
               else world_size(root)
               end
        classes = fresh.flat_map { |d| d.attribute_dictionary('AppliedSchemaTypes')&.to_h&.values || [] }.tally
        whole = root ? world_size(root) : []
        root_name = root&.name
        # a measurement, not a change: whatever the import placed in the model is removed again
        placed = fresh.flat_map(&:instances).select { |i| i.valid? && i.parent == model }
        model.entities.erase_entities(placed) unless placed.empty?
        model.definitions.purge_unused
        { 'ok' => ok && !fresh.empty?, 'definitions' => fresh.size, 'root' => root_name, 'size' => size,
          'whole_import' => whole, 'classes' => classes, 'removed_after' => placed.size }
      end

      def blender
        ENV['ARCHITECT_AI_BLENDER'] || Dir['C:/Program Files/Blender Foundation/Blender */blender.exe'].max
      end

      # Blender in the background, as its own process: import the file (OBJ or binary FBX; SketchUp's FBX is ASCII,
      # which Blender refuses), measure, write a GLB. scale: model units per metre of the source (OBJ carries none).
      # Never raises; a hung or failed Blender is reported and its process ended (it is ours).
      def blender_round_trip(src, glb, out_json, scale: 1.0, limit: 180)
        exe = blender or return { 'ok' => false, 'error' => 'Blender not installed' }
        script = File.join(__dir__, 'blender_exchange.py')
        File.delete(out_json) if File.exist?(out_json)
        pid = HiddenSpawn.spawn(exe, '-b', '--factory-startup', '-P', script, '--', src, glb, out_json, scale.to_s, %i[out err] => File::NULL)
        begin
          Timeout.timeout(limit) { HiddenSpawn.wait(pid) }
        rescue Timeout::Error
          HiddenSpawn.kill(pid, tree: true) rescue nil
          return { 'ok' => false, 'error' => "Blender did not finish in #{limit} s" }
        end
        File.exist?(out_json) ? JSON.parse(File.read(out_json)).merge('exe' => exe) : { 'ok' => false, 'error' => 'Blender wrote no result' }
      end
    end
  end
end
