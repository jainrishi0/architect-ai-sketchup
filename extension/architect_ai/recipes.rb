# ARCHITECT AI Wave 3 - JSON recipes: {"name": "...", "steps": [{"tool": "wall", "args": {...}, "as": "w1"}, ...]}.
# A recipe is validated first (tool names, argument names and types; nothing is touched when it is invalid), then
# run against the ModellingTools.apply_* functions inside ONE operation: one undo step, and the first failing step
# aborts the whole recipe (the model is left exactly as it was).
#
# Arguments are the apply_* arguments in mm, as JSON. Entities are referenced as:
#   "$prev"        the entity the previous step produced (a face for rect_face, a group for most others)
#   "$alias"       an entity a step named with "as": "alias" (it follows when a boolean replaces a board or wall)
#   "$alias.lintel" the lintel an opening step made
#   "pid:123" or 123   persistent id;  "name:Wall 1"  first group / component with that name;  "selection"  first selected
# Recipes live in A:/SKETCHUP/ArchitectAI_recipes/ (never C:).
require 'json'
require 'fileutils'

module ArchitectAI
  module Recipes
    DIR = 'A:/SKETCHUP/ArchitectAI_recipes'.freeze
    MAX_STEPS = 200

    class StepError < StandardError
      attr_reader :index, :tool

      def initialize(index, tool, cause_error)
        @index = index
        @tool = tool
        super("step #{index + 1} (#{tool}): #{cause_error.message}")
      end
    end

    # name => [type, required]. Types: :num :str :bool :point :points :ref :refs :rect5 :pt_list
    SCHEMA = {
      'rect_face' => { args: { 'origin' => [:point, true], 'w' => [:num, true], 'h' => [:num, true], 'plane' => [:str, false], 'room' => [:str, false] },
                       run: lambda { |m, a, _c|
                         ModellingTools.apply_rect_face(m, origin: a['origin'], w: a['w'], h: a['h'], plane: a['plane'] || 'xy', room: a['room'])
                       } },
      'panel_from_face' => { args: { 'face' => [:ref, true], 't' => [:num, true], 'kind' => [:str, false], 'name' => [:str, false], 'band' => [:str, false],
                                     'grain' => [:str, false], 'board' => [:str, false], 'direction' => [:str, false], 'toward' => [:point, false],
                                     'keep_source' => [:bool, false] },
                             run: lambda { |m, a, c|
                               ModellingTools.apply_panel_from_face(m, c.ent(a['face']), t: a['t'], kind: a['kind'] || 'panel', name: a['name'], band: a['band'] || '',
                                                                     grain: a['grain'] || 'L', board: a['board'] || 'MR plywood', direction: a['direction'] || 'out',
                                                                     toward: a['toward'], keep_source: a.key?('keep_source') ? a['keep_source'] : true)
                             } },
      'drill' => { args: { 'board' => [:ref, true], 'point' => [:point, true], 'normal' => [:point, true], 'dia' => [:num, true], 'depth' => [:num, true] },
                   run: lambda { |m, a, c|
                     ModellingTools.apply_drill(m, c.ent(a['board']), a['point'], a['normal'], dia: a['dia'], depth: a['depth'])
                   } },
      'groove' => { args: { 'board' => [:ref, true], 'p0' => [:point, true], 'p1' => [:point, true], 'normal' => [:point, true], 'width' => [:num, true],
                            'depth' => [:num, true], 'through' => [:bool, false] },
                    run: lambda { |m, a, c|
                      ModellingTools.apply_groove(m, c.ent(a['board']), a['p0'], a['p1'], a['normal'], width: a['width'], depth: a['depth'],
                                                                                                    through: a.key?('through') ? a['through'] : true)
                    } },
      'rabbet' => { args: { 'board' => [:ref, true], 'p0' => [:point, true], 'p1' => [:point, true], 'normal' => [:point, true], 'inward' => [:point, true],
                            'width' => [:num, true], 'depth' => [:num, true] },
                    run: lambda { |m, a, c|
                      ModellingTools.apply_rabbet(m, c.ent(a['board']), a['p0'], a['p1'], a['normal'], a['inward'], width: a['width'], depth: a['depth'])
                    } },
      'round_corner' => { args: { 'board' => [:ref, true], 'corner' => [:point, true], 'radius' => [:num, true], 'axis' => [:point, false] },
                          run: lambda { |m, a, c|
                            ModellingTools.apply_round_corner(m, c.ent(a['board']), corner: a['corner'], radius: a['radius'], axis: a['axis'] || [0, 0, 1])
                          } },
      'edge_profile' => { args: { 'board' => [:ref, true], 'where' => [:str, false], 'profile' => [:str, false], 'size' => [:num, true] },
                          run: lambda { |m, a, c|
                            b = c.ent(a['board'])
                            ModellingTools.apply_edge_profile(m, b, ModellingTools.pick_edges(b, a['where'] || 'top'), profile: a['profile'] || 'chamfer', size: a['size'])
                          } },
      'align' => { args: { 'entities' => [:refs, true], 'axis' => [:str, true], 'mode' => [:str, false] },
                   run: ->(m, a, c) { ModellingTools.apply_align(m, c.ents(a['entities']), axis: a['axis'], mode: a['mode'] || 'min') } },
      'distribute' => { args: { 'entities' => [:refs, true], 'axis' => [:str, true], 'gap' => [:num, false] },
                        run: ->(m, a, c) { ModellingTools.apply_distribute(m, c.ents(a['entities']), axis: a['axis'], gap: a['gap']) } },
      'mirror' => { args: { 'entities' => [:refs, true], 'point' => [:point, true], 'axis' => [:str, true], 'copy' => [:bool, false] },
                    run: lambda { |m, a, c|
                      ModellingTools.apply_mirror(m, c.ents(a['entities']), point: a['point'], axis: a['axis'], copy: a.key?('copy') ? a['copy'] : true)
                    } },
      'array_along_path' => { args: { 'source' => [:ref, true], 'path' => [:points, true], 'spacing' => [:num, true] },
                              run: ->(m, a, c) { ModellingTools.apply_array_along_path(m, c.ent(a['source']), path: a['path'], spacing: a['spacing']) } },
      'smart_offset' => { args: { 'face' => [:ref, true], 'distance' => [:num, true], 'replace' => [:bool, false] },
                          run: ->(m, a, c) { ModellingTools.apply_smart_offset(m, c.ent(a['face']), distance: a['distance'], replace: a['replace'] ? true : false) } },
      'wall' => { args: { 'p0' => [:point, true], 'p1' => [:point, true], 'kind' => [:str, false], 'thickness' => [:num, false], 'height' => [:num, false],
                          'justify' => [:str, false], 'name' => [:str, false] },
                  run: lambda { |m, a, _c|
                    ModellingTools.apply_wall(m, a['p0'], a['p1'], kind: a['kind'] || 'external', thickness: a['thickness'], height: a['height'] || 2700,
                                                                    justify: a['justify'] || 'center', name: a['name'])
                  } },
      'opening' => { args: { 'wall' => [:ref, true], 'point' => [:point, true], 'normal' => [:point, true], 'width' => [:num, true], 'height' => [:num, true],
                             'kind' => [:str, false], 'sill' => [:num, false], 'lintel' => [:bool, false], 'bearing' => [:num, false], 'lintel_h' => [:num, false] },
                     run: lambda { |m, a, c|
                       ModellingTools.apply_opening(m, c.ent(a['wall']), point: a['point'], normal: a['normal'], width: a['width'], height: a['height'],
                                                                         kind: a['kind'] || 'door', sill: a['sill'], lintel: a.key?('lintel') ? a['lintel'] : true,
                                                                         bearing: a['bearing'] || 150, lintel_h: a['lintel_h'] || 150)
                     } },
      'roof' => { args: { 'face' => [:ref, false], 'rect' => [:rect5, false], 'kind' => [:str, false], 'pitch' => [:num, false], 'overhang' => [:num, false] },
                  run: lambda { |m, a, c|
                    raise ModellingTools::ToolError, 'give face or rect' unless a['face'] || a['rect']

                    ModellingTools.apply_roof(m, a['face'] ? c.ent(a['face']) : a['rect'], kind: a['kind'] || 'gable', pitch: a['pitch'] || 25, overhang: a['overhang'] || 600)
                  } },
      'room_areas' => { args: { 'rooms' => [:refs, false] },
                        run: ->(m, a, c) { ModellingTools.apply_room_areas(m, a['rooms'] ? c.ents(a['rooms']) : nil) } },
      'stair' => { args: { 'origin' => [:point, true], 'rise' => [:num, true], 'shape' => [:str, false], 'width' => [:num, false], 'going' => [:num, false],
                           'max_riser' => [:num, false] },
                   run: lambda { |m, a, _c|
                     ModellingTools.apply_stair(m, origin: a['origin'], rise: a['rise'], shape: a['shape'] || 'straight', width: a['width'] || 1100,
                                                   going: a['going'] || 270, max_riser: a['max_riser'] || 170)
                   } },
      'solid_check' => { args: { 'targets' => [:refs, false] },
                         run: ->(m, a, c) { ModellingTools.apply_solid_check(m, a['targets'] ? c.ents(a['targets']) : nil) } },
      'solid_repair' => { args: { 'targets' => [:refs, true], 'close_holes' => [:bool, false], 'max_hole_edges' => [:num, false], 'merge' => [:bool, false] },
                          run: lambda { |m, a, c|
                            ModellingTools.apply_solid_repair(m, c.ents(a['targets']), close_holes: a.key?('close_holes') ? a['close_holes'] : true,
                                                                                        max_hole_edges: a['max_hole_edges'] || 12, merge: a.key?('merge') ? a['merge'] : true)
                          } },
      'cleanup' => { args: { 'targets' => [:refs, false], 'purge' => [:bool, false], 'merge' => [:bool, false] },
                     run: lambda { |m, a, c|
                       ModellingTools.apply_cleanup(m, a['targets'] ? c.ents(a['targets']) : nil, purge: a.key?('purge') ? a['purge'] : true,
                                                                                                  merge: a.key?('merge') ? a['merge'] : true)
                     } }
    }.freeze

    # ---- validation ------------------------------------------------------------------------------------------------
    def self.ref?(v)
      v.is_a?(Integer) || (v.is_a?(String) && (v == 'selection' || v.start_with?('$', 'pid:', 'name:')))
    end

    def self.point?(v)
      v.is_a?(Array) && v.size == 3 && v.all? { |x| x.is_a?(Numeric) }
    end

    def self.type_ok?(type, v)
      case type
      when :num then v.is_a?(Numeric)
      when :str then v.is_a?(String)
      when :bool then v == true || v == false
      when :point then point?(v)
      when :points then v.is_a?(Array) && v.size >= 2 && v.all? { |p| point?(p) }
      when :ref then ref?(v)
      when :refs then v.is_a?(Array) && !v.empty? && v.all? { |r| ref?(r) }
      when :rect5 then v.is_a?(Array) && v.size == 5 && v.all? { |x| x.is_a?(Numeric) }
      else false
      end
    end

    # Returns a list of problems (empty = valid). Never touches the model.
    def self.validate(recipe)
      errs = []
      return ['recipe must be an object {name, steps}'] unless recipe.is_a?(Hash)

      errs << 'name must be a text' unless recipe['name'].is_a?(String) && !recipe['name'].strip.empty?
      steps = recipe['steps']
      return errs + ['steps must be a list'] unless steps.is_a?(Array)

      errs << 'steps is empty' if steps.empty?
      errs << "too many steps (max #{MAX_STEPS})" if steps.size > MAX_STEPS
      aliases = []
      steps.each_with_index do |st, i|
        at = "step #{i + 1}"
        unless st.is_a?(Hash)
          errs << "#{at}: must be an object {tool, args}"
          next
        end
        spec = SCHEMA[st['tool']]
        unless spec
          errs << "#{at}: unknown tool #{st['tool'].inspect} (known: #{SCHEMA.keys.join(', ')})"
          next
        end
        args = st['args'] || {}
        unless args.is_a?(Hash)
          errs << "#{at} (#{st['tool']}): args must be an object"
          next
        end
        (args.keys - spec[:args].keys).each { |k| errs << "#{at} (#{st['tool']}): unknown argument #{k}" }
        spec[:args].each do |k, (type, req)|
          if !args.key?(k) || args[k].nil?
            errs << "#{at} (#{st['tool']}): missing #{k}" if req
          elsif !type_ok?(type, args[k])
            errs << "#{at} (#{st['tool']}): #{k} must be #{type}"
          end
        end
        if st.key?('as')
          errs << "#{at}: as must be a plain name" unless st['as'].is_a?(String) && st['as'] =~ /\A[A-Za-z0-9_]+\z/
          aliases << st['as']
        end
        # a $alias used before it is defined is a mistake we can see without running anything
        args.each_value do |v|
          Array(v).each do |r|
            next unless r.is_a?(String) && r.start_with?('$') && r != '$prev'

            base = r[1..-1].split('.').first
            errs << "#{at}: #{r} is used before a step names it with as" unless aliases.include?(base)
          end
        end
      end
      errs
    end

    # ---- running ---------------------------------------------------------------------------------------------------
    class Ctx
      def initialize(model)
        @model = model
        @prev = nil
        @named = {}
      end

      def ent(ref)
        e = case ref
            when Integer then @model.find_entity_by_persistent_id(ref)
            when 'selection' then @model.selection.first
            when '$prev' then @prev
            when /\Apid:(\d+)\z/ then @model.find_entity_by_persistent_id(Regexp.last_match(1).to_i)
            when /\Aname:(.+)\z/
              nm = Regexp.last_match(1)
              @model.active_entities.find { |x| ModellingTools.instance?(x) && x.name == nm }
            when /\A\$(.+)\z/ then @named[Regexp.last_match(1)]
            end
        raise ModellingTools::ToolError, "could not find the entity #{ref.inspect}" if e.nil? || (e.respond_to?(:valid?) && !e.valid?)

        e
      end

      def ents(refs)
        refs.map { |r| ent(r) }
      end

      # remember what a step produced; follow entities a boolean replaced (the old group is gone)
      def record(step, r)
        old = r[:replaced]
        if old
          @named.each { |k, v| @named[k] = r[:entity] if v.equal?(old) }
          @prev = r[:entity] if @prev.equal?(old)
        end
        @prev = r[:entity] if r[:entity]
        return unless step['as']

        @named[step['as']] = r[:entity] if r[:entity]
        @named["#{step['as']}.lintel"] = r[:lintel] if r[:lintel]
      end
    end

    def self.plain(v)
      case v
      when Sketchup::Entity then ModellingTools.describe(v)
      when Hash then v.each_with_object({}) { |(k, x), h| h[k.to_s] = plain(x) }
      when Array then v.map { |x| plain(x) }
      when String, Numeric, true, false, nil then v
      else v.to_s
      end
    end

    # Run a recipe Hash (string or symbol keys). ONE operation: one undo; the first error aborts everything.
    # Returns {ok:, name:, steps_run:, results: [...]} or {ok: false, error:, failed_step: (1-based or nil)}.
    def self.run(model, recipe)
      rec = JSON.parse(JSON.generate(recipe))
      errs = validate(rec)
      return { ok: false, name: (rec.is_a?(Hash) ? rec['name'] : nil), error: errs.join('; '), failed_step: nil, errors: errs } unless errs.empty?

      ctx = Ctx.new(model)
      results = []
      begin
        ModellingTools.operation(model, "Recipe #{rec['name']}") do
          rec['steps'].each_with_index do |st, i|
            begin
              r = SCHEMA[st['tool']][:run].call(model, st['args'] || {}, ctx)
            rescue StandardError => e
              raise StepError.new(i, st['tool'], e)
            end
            ctx.record(st, r)
            results << { 'step' => i + 1, 'tool' => st['tool'], 'as' => st['as'], 'result' => plain(r) }
          end
        end
      rescue StepError => e
        return { ok: false, name: rec['name'], error: e.message, failed_step: e.index + 1, tool: e.tool }
      rescue StandardError => e
        return { ok: false, name: rec['name'], error: "#{e.class}: #{e.message}", failed_step: nil }
      end
      { ok: true, name: rec['name'], steps_run: results.size, results: results }
    end

    def self.path_for(name_or_path)
      s = File.basename(name_or_path.to_s) # recipes run only from the recipe folder
      raise ModellingTools::ToolError, 'recipe name: letters, digits, _ and -' unless s.sub(/\.json\z/, '') =~ /\A[A-Za-z0-9_\-]+\z/

      File.join(DIR, s.end_with?('.json') ? s : "#{s}.json")
    end

    def self.run_file(path, model = Sketchup.active_model)
      rec = JSON.parse(File.read(path_for(path), encoding: 'UTF-8'))
      run(model, rec)
    rescue JSON::ParserError => e
      { ok: false, error: "not valid JSON: #{e.message}", failed_step: nil }
    rescue SystemCallError => e
      { ok: false, error: "cannot read the recipe: #{e.message}", failed_step: nil }
    end

    def self.ensure_dir!
      raise ModellingTools::ToolError, "#{File.dirname(DIR)} is not available: recipes are kept on A:, never on C:" unless File.directory?(File.dirname(DIR))

      FileUtils.mkdir_p(DIR)
      DIR
    end

    def self.save(recipe, file_name = nil)
      rec = JSON.parse(JSON.generate(recipe))
      errs = validate(rec)
      raise ModellingTools::ToolError, errs.join('; ') unless errs.empty?

      ensure_dir!
      base = (file_name || rec['name']).to_s.sub(/\.json\z/, '').gsub(/[^A-Za-z0-9_\-]+/, '_')
      path = File.join(DIR, "#{base}.json")
      File.write(path, JSON.pretty_generate(rec), encoding: 'UTF-8')
      path
    end

    def self.list
      return [] unless File.directory?(DIR)

      Dir.glob(File.join(DIR, '*.json')).sort.map { |f| File.basename(f, '.json') }
    end

    # ---- the two example recipes -------------------------------------------------------------------------------------
    # A carcass bookshelf from rectangles: 2 sides, bottom, top, evenly spaced shelves and a 6 mm back, every part
    # an ai_part board ready for the cut list.
    def self.bookshelf_recipe(w: 800, d: 300, h: 1800, t: 18, shelves: 3)
      steps = []
      panel = lambda do |origin, rw, rh, plane, toward, kind, thick, board|
        steps << { 'tool' => 'rect_face', 'args' => { 'origin' => origin, 'w' => rw, 'h' => rh, 'plane' => plane } }
        steps << { 'tool' => 'panel_from_face', 'args' => { 'face' => '$prev', 't' => thick, 'kind' => kind, 'toward' => toward, 'keep_source' => false, 'board' => board } }
      end
      dd = d - 6
      panel.call([0, 0, 0], d, h, 'yz', [1, 0, 0], 'side', t, 'MR plywood')
      panel.call([w - t, 0, 0], d, h, 'yz', [1, 0, 0], 'side', t, 'MR plywood')
      panel.call([t, 0, 0], w - 2 * t, dd, 'xy', [0, 0, 1], 'bottom', t, 'MR plywood')
      panel.call([t, 0, h - t], w - 2 * t, dd, 'xy', [0, 0, 1], 'top', t, 'MR plywood')
      shelves.times do |i|
        z = ((i + 1) * (h - 2 * t).to_f / (shelves + 1)).round + t - t / 2
        panel.call([t, 0, z], w - 2 * t, dd, 'xy', [0, 0, 1], 'shelf', t, 'MR plywood')
      end
      panel.call([t, dd, 0], w - 2 * t, h, 'xz', [0, 1, 0], 'back', 6, 'HDHMR')
      { 'name' => 'bookshelf_from_face', 'description' => "Carcass bookshelf #{w} x #{d} x #{h} mm, #{shelves} shelves", 'steps' => steps }
    end

    # Four 230 mm external walls round a 4 x 3 m room, a 900 x 2100 door with its lintel in the front wall, the
    # floor tagged as a room, the area table, and a solid check of the four walls.
    def self.room_with_door_recipe
      walls = [[[0, 0, 0], [4000, 0, 0]], [[4000, 0, 0], [4000, 3000, 0]], [[4000, 3000, 0], [0, 3000, 0]], [[0, 3000, 0], [0, 0, 0]]]
      steps = walls.each_with_index.map { |(a, b), i| { 'tool' => 'wall', 'as' => "w#{i + 1}", 'args' => { 'p0' => a, 'p1' => b, 'kind' => 'external', 'height' => 2700 } } }
      steps << { 'tool' => 'opening', 'as' => 'front', 'args' => { 'wall' => '$w1', 'point' => [2000, -115, 0], 'normal' => [0, -1, 0], 'width' => 900, 'height' => 2100, 'kind' => 'door' } }
      steps << { 'tool' => 'rect_face', 'as' => 'floor', 'args' => { 'origin' => [115, 115, 0], 'w' => 3770, 'h' => 2770, 'plane' => 'xy', 'room' => 'Living room' } }
      steps << { 'tool' => 'room_areas', 'args' => { 'rooms' => ['$floor'] } }
      steps << { 'tool' => 'solid_check', 'args' => { 'targets' => ['$w1', '$w2', '$w3', '$w4'] } }
      { 'name' => 'room_with_door', 'description' => '4 x 3 m room, 230 mm walls, door with lintel, area table', 'steps' => steps }
    end

    EXAMPLES = %i[bookshelf_recipe room_with_door_recipe].freeze

    def self.install_examples
      EXAMPLES.map do |m|
        rec = send(m)
        path = File.join(DIR, "#{rec['name']}.json")
        File.exist?(path) ? path : save(rec) # an existing (maybe edited) copy is kept
      end
    end
  end
end
