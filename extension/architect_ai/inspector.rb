# frozen_string_literal: true

require 'json'
require 'fileutils'
require 'digest'
require 'tmpdir'

module ArchitectAI
  # The properties of the one group or component the owner has selected, and the tools that change it: its size along
  # its own axes, its height above the floor, its rotation, the materials on it (replace one, turn / move / scale its
  # texture), and a better-looking SketchUp view. Nothing here builds geometry: it only reads and edits what is selected.
  # Pictures go to a temp folder, never into the model or the project.
  module Inspector
    DIR = File.join(Dir.tmpdir, 'ArchitectAI', 'inspector').freeze
    LOOK_KEY = 'inspector_look' # model attribute: the view settings from before "studio"
    UV_KEY = 'inspector_uv'     # instance attribute: texture angle / offset / scale per material name
    SIZE_MM = [10.0, 20_000.0].freeze
    AXES = %w[length_mm width_mm height_mm].freeze
    CONTAINERS = %w[house storey zone room].freeze
    FLOOR = /\A(Floor|Slab)/i.freeze
    # The categories the engine gives the parts that may be moved here (builder.rb tags every part with type "part" and
    # a category: "Furniture", "Styling - Rug", "Decor", "Lighting - linear" ...). A part of any other category (Wall,
    # Slab, Beam, Column, Lintel, Chajja, Plinth, Parapet, Roof, Facade, Ceiling, Cornice, Skirting, Finish, Flooring,
    # Electrical ...) is refused.
    EDITABLE = /\A(Furniture|Styling|Decor|Lighting)\b/i.freeze
    NAMED = /\A(Stairs|Parapet|Plinth|Coping|Chajja)\b|\blintel\b/i.freeze # structure names DesignNL::STRUCTURE misses
    FLOOR_MM = [-5000.0, 50_000.0].freeze
    TURN_DEG = [-3600.0, 3600.0].freeze
    UV_DEFAULT = { 'angle_deg' => 0.0, 'offset_u_pct' => 0.0, 'offset_v_pct' => 0.0, 'scale_u_pct' => 100.0, 'scale_v_pct' => 100.0 }.freeze
    # the studio look; a key SketchUp does not have, or holds as another type, is left alone
    LOOK = { 'RenderMode' => 2, 'Texture' => true, 'DisplayColorByLayer' => false, 'ModelTransparency' => false, 'DrawSilhouettes' => false,
             'DrawDepthQue' => false, 'ExtendLines' => false, 'JitterEdges' => false, 'DrawLineEnds' => false, 'DrawBackEdges' => false,
             'DrawHorizon' => false, 'DrawGround' => false, 'DisplaySketchAxes' => false, 'BackgroundColor' => [236, 233, 228],
             'AmbientOcclusion' => true }.freeze
    SHADOWS = { 'DisplayShadows' => true, 'Light' => 80, 'Dark' => 60, 'UseSunForAllShading' => true, 'DisplayOnAllFaces' => true,
                'DisplayOnGroundPlane' => false }.freeze

    # A request that cannot be done: reported as a failed action with this text (and nothing changed).
    class Refused < StandardError; end

    def self.model = Sketchup.active_model
    def self.instance?(e) = e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
    def self.corners(box, tr) = (0..7).map { |i| tr * box.corner(i) }
    def self.label(inst) = inst.name.to_s.empty? ? inst.definition.name.to_s : inst.name.to_s

    def self.selected
      sel = model.selection.to_a
      sel.size == 1 && instance?(sel[0]) ? sel[0] : nil
    end

    # Nothing usable is selected: a plain answer for object_selected (ok), a refusal for the actions that change it.
    def self.none(ok = false, &done)
      n = model.selection.size
      done.call(ok, n.zero? ? 'Nothing is selected' : 'Select one group or component (not loose faces, not several objects)',
                'selected' => false, 'count' => n)
    end

    # Why this one object is structure by itself, or nil. First the engine's own word: a part whose category is not
    # an editable one. Then, as a second net, the part names of DesignNL::STRUCTURE and NAMED (finish parts named
    # "<what> - <room>" and wall dressing are not structure). A piece of furniture or a library model is never
    # structure, whatever its name ("Wall cabinet").
    def self.own_structure(inst)
      if inst.get_attribute(DICT, 'type') == 'part'
        cat = inst.get_attribute(DICT, 'category').to_s
        return cat =~ EDITABLE ? nil : "an engine part of category #{cat.empty? ? '(none)' : cat}"
      end
      return nil if inst.get_attribute(DICT, 'spec') || inst.get_attribute(DICT, 'role') == 'library model'

      [inst.name.to_s, inst.definition.name.to_s].find do |n|
        (n =~ DesignNL::STRUCTURE || n =~ NAMED) && n !~ DesignNL::NOT_STRUCTURE && !n.include?(' - ')
      end
    end

    # Why this object is structure (never resized, lifted or turned here), or nil: a house / storey / room container,
    # structure by itself (own_structure), or a group or component that holds structure at any depth.
    def self.structure(inst, seen = nil)
      type = inst.get_attribute(DICT, 'type').to_s
      return "a #{type} container" if CONTAINERS.include?(type)

      why = own_structure(inst)
      return why if why
      return nil if type == 'part' || inst.get_attribute(DICT, 'spec') || inst.get_attribute(DICT, 'role') == 'library model'
      return nil if seen && seen[inst.definition]

      top = seen.nil?
      seen ||= {}
      seen[inst.definition] = true
      inst.definition.entities.each do |e|
        inner = instance?(e) ? structure(e, seen) : nil
        return top ? "it holds #{inner}" : inner if inner
      end
      nil
    end

    # A finite number from the arguments, nil when the key is not given; anything else is refused.
    def self.number(args, key)
      v = args[key]
      return nil if v.nil? || v.to_s.strip.empty?

      f = Float(v)
      raise Refused, "#{key}: a number is needed" unless f.finite?

      f
    rescue ArgumentError, TypeError
      raise Refused, "#{key}: a number is needed"
    end

    # ---- reading -------------------------------------------------------------------------------------------------

    # Size along the object's own axes, its lowest world point, bottom centre and centre (world), rotation about Z.
    # The selection is always in the open context, where SketchUp gives transformations in world coordinates.
    def self.measure(inst)
      tr = inst.transformation
      box = inst.definition.bounds
      x = tr.xaxis
      { size: [box.width * tr.xscale, box.height * tr.yscale, box.depth * tr.zscale].map { |v| v.to_f.to_mm },
        bottom: box.empty? ? tr.origin.z : corners(box, tr).map(&:z).min,
        base: box.empty? ? tr.origin : tr * Geom::Point3d.new(box.center.x, box.center.y, box.min.z),
        centre: box.empty? ? tr.origin : tr * box.center,
        rotation: (Math.atan2(x.y, x.x) * 180 / Math::PI) % 360 }
    end

    def self.typed?(e) = e.respond_to?(:get_attribute) && %w[storey zone room].include?(e.get_attribute(DICT, 'type'))

    # Every room there is to stand in, with its transformation to world: single rooms, and the zones of a built house.
    def self.rooms
      out = model.entities.grep(Sketchup::Group).select { |g| g.get_attribute(DICT, 'type') == 'room' }.map { |g| [g, g.transformation] }
      house = defined?(House) ? House.find : nil
      return out unless house

      House.storey_groups(house).each do |s|
        st = house.transformation * s.transformation
        s.entities.grep(Sketchup::Group).each { |z| out << [z, st * z.transformation] if z.get_attribute(DICT, 'type') == 'zone' }
      end
      out
    end

    # The floor inside a room or storey: the top of its highest part named Floor / Slab that is below the object,
    # else the container's own origin. kids_tr takes its parts to world, own_tr the container itself.
    def self.level(ents, kids_tr, own_tr, below)
      tops = ents.select { |e| instance?(e) && e.name.to_s =~ FLOOR }.map { |k| corners(k.bounds, kids_tr).map(&:z).max }.select { |z| z <= below }
      tops.empty? ? own_tr.origin.z : tops.max
    end

    # World height of the floor the object stands over: the room / storey it is inside (open for editing, or holding
    # its centre), else z = 0.
    # shortcut: the floor is found by part name (Floor / Slab), upgrade when rooms store their finished floor level.
    def self.floor_z(centre)
      path = (model.active_path || []).to_a
      i = path.rindex { |e| typed?(e) }
      if i
        open = i == path.size - 1 # the parts of the open context are already given in world coordinates
        tr = open ? model.edit_transform : Sketchup::InstancePath.new(path[0..i]).transformation
        return level(path[i].definition.entities, open ? IDENTITY : tr, tr, centre.z)
      end
      hit = rooms.map { |g, tr| [g, tr, Geom::BoundingBox.new.add(corners(g.definition.bounds, tr))] }
                 .select { |_, _, b| centre.x.between?(b.min.x, b.max.x) && centre.y.between?(b.min.y, b.max.y) && centre.z.between?(b.min.z - 100.mm, b.max.z + 100.mm) }
                 .min_by { |_, _, b| b.width.to_f * b.height.to_f }
      hit ? level(hit[0].definition.entities, hit[1], hit[1], centre.z) : 0.0
    end

    # Material => faces showing it on the object, nested parts included. A face with no paint shows the paint of the
    # nearest painted parent; a material used only on a back face or on an instance with no bare faces counts 0.
    def self.tally(inst, inherited = nil, out = Hash.new(0), memo = {})
      own = inst.material || inherited
      out[own] += 0 if own
      part = memo[[inst.definition, own]] ||= begin # a component used 200 times is walked once, not 200 times
        h = Hash.new(0)
        inst.definition.entities.each do |e|
          if e.is_a?(Sketchup::Face)
            front = e.material || own
            h[front] += 1 if front
            h[e.back_material] += 0 if e.back_material
          elsif instance?(e)
            tally(e, own, h, memo)
          end
        end
        h
      end
      part.each { |mat, n| out[mat] += n }
      out
    end

    def self.uv_state(inst)
      v = JSON.parse(inst.get_attribute(DICT, UV_KEY) || '{}')
      v.is_a?(Hash) ? v : {}
    rescue JSON::ParserError
      {}
    end

    # A picture of the material in the temp folder (made once per look of the material), as a file URL, or nil.
    def self.material_thumb(mat)
      tex = mat.texture
      sig = [mat.name, mat.color.to_a, mat.alpha, tex && tex.filename, tex && mat.materialType].inspect
      file = File.join(DIR, "mat_#{Digest::MD5.hexdigest(sig)[0, 16]}.png")
      FileUtils.mkdir_p(DIR)
      Assets.material_thumb(mat, file) unless File.file?(file) && File.size(file).positive?
      Assets.url(file)
    rescue StandardError
      nil
    end

    THUMB_FACES = 150_000 # above this SketchUp's redraw of the thumbnail takes seconds: redraw leaves the picture as it is
    @thumbs = {}

    def self.face_count(defn, memo = {})
      memo[defn] ||= defn.entities.sum { |e| e.is_a?(Sketchup::Face) ? 1 : instance?(e) ? face_count(e.definition, memo) : 0 }
    end

    # SketchUp's stored picture of the object, written once and kept until the model changes (ModelWatch). It is never
    # redrawn here: refresh_thumbnail records an undo step of its own and empties the redo list (measured: after a
    # build the first Ctrl+Z did nothing, and Ctrl+Y after an undo was lost), and took 1 s on a 67,000-face bed.
    # So the picture does not follow a change made by hand in SketchUp, nor other objects repainted by a model-wide
    # material replace: only redraw (below) updates it.
    def self.object_thumb(inst)
      FileUtils.mkdir_p(DIR)
      d = inst.definition
      file = File.join(DIR, "obj_#{Process.pid}_#{d.entityID}.png") # this SketchUp's own: a second one open has the same ids
      unless @thumbs[file] && File.file?(file)
        d.save_thumbnail(file)
        @thumbs[file] = (Time.now.to_f * 1000).to_i
      end
      url = Assets.url(file)
      url && "#{url}?t=#{@thumbs[file]}"
    rescue StandardError
      nil
    end

    def self.thumbs_stale = @thumbs.clear

    # After our own change to an object's look (its materials): its picture is redrawn, merged into that change's undo step.
    def self.redraw(inst)
      return unless inst.valid? && face_count(inst.definition) < THUMB_FACES

      model.start_operation('Object picture', true, false, true) # transparent: one Ctrl+Z still takes the change back
      begin
        inst.definition.refresh_thumbnail
      ensure
        model.commit_operation # never aborted: an abort would take the merged material change back with it
      end
    rescue StandardError => e
      warn "ARCHITECT AI object picture: #{e.class}: #{e.message}"
    end

    def self.data(inst)
      m = measure(inst)
      floor = floor_z(m[:centre])
      state = uv_state(inst)
      why = structure(inst)
      mats = tally(inst).sort_by { |mat, n| [-n, mat.display_name] }.map do |mat, n|
        c = mat.color
        { 'name' => mat.name, 'display_name' => mat.display_name, 'colour' => format('#%02x%02x%02x', c.red, c.green, c.blue),
          'texture' => !mat.texture.nil?, 'thumb' => material_thumb(mat), 'faces' => n, 'adjust' => UV_DEFAULT.merge(state[mat.name] || {}) }
      end
      { 'selected' => true, 'entity' => inst.entityID, 'name' => inst.name.to_s, 'definition' => inst.definition.name.to_s,
        'kind' => inst.is_a?(Sketchup::Group) ? 'group' : 'component', 'thumb' => object_thumb(inst),
        'size' => AXES.zip(m[:size].map { |v| v.round(1) }).to_h,
        'floor_mm' => (m[:bottom] - floor).to_f.to_mm.round(1), 'floor_level_mm' => floor.to_f.to_mm.round(1),
        'rotation_deg' => m[:rotation].round(1) % 360, 'locked' => inst.locked?,
        'structure' => why ? true : false, 'editable' => !inst.locked? && !why && !editing?, 'materials' => mats }
        .merge(toolbar_data(inst, why))
    end

    def self.object_selected(_args, &done)
      inst = selected
      return none(true, &done) unless inst

      done.call(true, "#{label(inst)} selected", data(inst))
    end

    # ---- size, height, rotation ----------------------------------------------------------------------------------

    def self.clamp(v) = [[v, SIZE_MM[0]].max, SIZE_MM[1]].min

    # Scale factors along the object's own axes for the sizes asked (nil = keep). uniform: the first size given sets one
    # factor for all three, held so that no side leaves 10..20000 mm.
    def self.factors(size, want, uniform)
      first = want.index { |v| v }
      return [1.0, 1.0, 1.0] unless first

      want.each_with_index { |v, k| raise Refused, "The object has no size along its #{AXES[k].sub('_mm', '')}: it cannot be scaled there" if v && size[k] < 0.01 }
      return want.each_with_index.map { |v, k| v ? clamp(v) / size[k] : 1.0 } unless uniform

      real = size.select { |s| s >= 0.01 }
      f = [[clamp(want[first]) / size[first], SIZE_MM[0] / real.min].max, SIZE_MM[1] / real.max].min
      [f, f, f]
    end

    # A group or component is open for editing: SketchUp then gives the transformations of what is inside it in
    # another space than it takes them back in, so nothing is moved until it is closed.
    def self.editing? = !(model.active_path || []).empty?

    def self.object_set(args, &done)
      inst = selected
      return none(&done) unless inst
      return done.call(false, "#{label(inst)} is locked: unlock it in SketchUp first", data(inst)) if inst.locked?
      return done.call(false, "A group or component is open for editing: close the group first (click outside it), then change #{label(inst)}", data(inst)) if editing?

      why = structure(inst)
      return done.call(false, "#{label(inst)} is structure (#{why}): walls, slabs, doors, windows, beams and columns are never resized, lifted or turned here", data(inst)) if why

      m = measure(inst)
      want = AXES.map { |k| number(args, k) }
      turn = number(args, 'rotation_deg')&.clamp(*TURN_DEG)
      lift = number(args, 'floor_mm')&.clamp(*FLOOR_MM)
      return done.call(false, 'Nothing to change: give length_mm, width_mm, height_mm, floor_mm or rotation_deg', data(inst)) if want.none? && turn.nil? && lift.nil?

      box = inst.definition.bounds
      tr = inst.transformation
      scale = factors(m[:size], want, args['uniform'] == true)
      # about the bottom centre, along the object's own axes: it stays standing where it stands
      tr *= Geom::Transformation.scaling(Geom::Point3d.new(box.center.x, box.center.y, box.min.z), *scale) unless scale == [1.0, 1.0, 1.0]
      tr = Geom::Transformation.rotation(m[:base], Z_AXIS, (turn - m[:rotation]) * Math::PI / 180) * tr if turn
      if lift
        bottom = box.empty? ? tr.origin.z : corners(box, tr).map(&:z).min
        tr = Geom::Transformation.translation([0, 0, floor_z(m[:centre]).to_f + lift.mm.to_f - bottom.to_f]) * tr
      end
      Builder.operation(model, 'Object size and position') { inst.transformation = tr }
      d = data(inst)
      s = d['size']
      done.call(true, "#{label(inst)}: #{s['length_mm']} x #{s['width_mm']} x #{s['height_mm']} mm, #{d['floor_mm']} mm above the floor, turned #{d['rotation_deg']} deg", d)
    rescue Refused => e
      done.call(false, e.message, inst && inst.valid? ? data(inst) : nil)
    end

    # ---- materials -----------------------------------------------------------------------------------------------

    # Does this definition show `mat`: painted on a face or a nested part, or (inherits) on a face with no paint?
    def self.shows?(defn, mat, inherits, memo)
      key = [defn, inherits]
      return memo[key] if memo.key?(key)

      memo[key] = false
      memo[key] = defn.entities.any? do |e|
        if e.is_a?(Sketchup::Face)
          e.material == mat || e.back_material == mat || (inherits && e.material.nil?)
        elsif instance?(e)
          e.material == mat || shows?(e.definition, mat, inherits && e.material.nil?, memo)
        else
          false
        end
      end
    end

    # The object's own copy of every part that shows `mat`: a definition shared with other objects is made unique first
    # (once: repeated components inside the object stay one definition), then each face and each instance is yielded as
    # (entity, inherits), inherits being true where a face with no paint would show `mat`. inherit: false looks at paint
    # only (replacing a material never needs the unpainted faces).
    def self.walk(inst, mat, inherit, state, inherited = nil, &blk)
      own = inst.material || inherited
      inherits = inherit && own == mat
      if shows?(inst.definition, mat, inherits, state[:memo])
        key = [inst.definition, inherits]
        copy = state[:copies][key]
        if copy && inst.is_a?(Sketchup::ComponentInstance)
          inst.definition = copy # the copy already changed for an earlier instance of the same component
        else
          inst.make_unique if inst.definition.instances.size > 1
          state[:copies][key] = inst.definition
          inst.definition.entities.to_a.each do |e|
            if e.is_a?(Sketchup::Face)
              blk.call(e, inherits)
            elsif instance?(e)
              walk(e, mat, inherit, state, own, &blk)
            end
          end
        end
      end
      blk.call(inst, false)
    end

    # Swap paint on one face or instance; returns 1 when its visible (front / own) paint changed.
    def self.swap(e, from, to)
      hit = e.material == from
      e.material = to if hit
      e.back_material = to if e.is_a?(Sketchup::Face) && e.back_material == from
      hit ? 1 : 0
    end

    # May the paint of this object and of what is inside it be replaced by a model-wide change? Not when it is locked
    # or structure by itself; a house / storey / room container is entered (its furniture may change), not painted.
    def self.guarded?(e) = e.locked? || (!CONTAINERS.include?(e.get_attribute(DICT, 'type').to_s) && !own_structure(e).nil?)

    # Replace `from` by `to` on every placed face and object of the model, structure and locked objects (and all that
    # is inside them) left as they are; a definition one of whose instances is guarded is left too, since its faces
    # are shared. Returns [painted parts changed, of these outside `inst`, objects left alone].
    # shortcut: a definition placed both inside and outside `inst` is counted where it is met first.
    def self.swap_model(inst, from, to)
      n = outside = skipped = 0
      seen = {}
      walk = lambda do |ents, inside|
        ents.each do |e|
          if e.is_a?(Sketchup::Face)
            hit = swap(e, from, to)
            n += hit
            outside += hit unless inside
          elsif instance?(e)
            if guarded?(e)
              skipped += 1
            else
              here = inside || e == inst
              unless CONTAINERS.include?(e.get_attribute(DICT, 'type').to_s)
                hit = swap(e, from, to)
                n += hit
                outside += hit unless here
              end
              defn = e.definition
              unless seen.key?(defn)
                seen[defn] = true
                if defn.instances.any? { |i| guarded?(i) }
                  skipped += 1
                else
                  walk.call(defn.entities, here)
                end
              end
            end
          end
        end
      end
      walk.call(model.entities, false)
      [n, outside, skipped]
    end

    # `to` as something that gives the model material when called inside the operation: a material already in the
    # model by name, else a library asset id (the owner's "mat:..." or a built-in finish "fin:..."). Yields (maker, error).
    def self.resolve(to, &blk)
      return blk.call(nil, 'to: give a library asset id or the name of a material in the model') if to.empty?
      return blk.call(-> { model.materials[to] }, nil) if model.materials[to]

      Assets.all do |items, err, store|
        item = items.find { |i| i['id'] == to && i['type'] == 'material' }
        if item.nil?
          blk.call(nil, "No material in the model and no library material is called #{to}#{err ? " (#{err})" : ''}")
        elsif item['source'] == 'mine'
          blk.call(-> { Assets.own_material(model, store['items'][to]) }, nil)
        else
          # shortcut: assets.rb keeps the built-in finish records in @specs with no reader, add Assets.spec(id) when it is next edited
          blk.call(-> { Builder.material(model, Assets.spec(to)) }, nil)
        end
      end
    end

    def self.material_replace(args, &done)
      inst = selected
      return none(&done) unless inst
      return done.call(false, "#{label(inst)} is locked: unlock it in SketchUp first", data(inst)) if inst.locked?

      scope = args['scope'].to_s == 'same_in_model' ? 'same_in_model' : 'object'
      from = model.materials[args['from'].to_s]
      return done.call(false, "from: no material named #{args['from']} in the model", data(inst)) unless from
      return done.call(false, "#{from.display_name} is not used on #{label(inst)}", data(inst)) unless tally(inst).key?(from)

      resolve(args['to'].to_s) do |make, err|
        Actions.guard(done) do
          if err
            done.call(false, err, data(inst))
          elsif !inst.valid?
            done.call(false, 'The object was deleted meanwhile; nothing changed')
          else
            to = nil
            outside = skipped = 0
            refusal = nil
            n = begin
              Builder.operation(model, "Replace material #{from.display_name}") do
                to = make.call
                if to.nil? || to == from
                  0
                else
                  state = uv_state(inst)
                  if state.delete(from.name) # the texture position record belonged to the old material
                    state.empty? ? inst.delete_attribute(DICT, UV_KEY) : inst.set_attribute(DICT, UV_KEY, JSON.generate(state))
                  end
                  if scope == 'object'
                    count = 0
                    walk(inst, from, false, { memo: {}, copies: {} }) { |e, _| count += swap(e, from, to) }
                    count
                  else
                    count, outside, skipped = swap_model(inst, from, to)
                    raise Refused, "#{from.display_name} was not replaced: every part that carries it is structure or locked (#{skipped} left as they are)" if count.zero?

                    count
                  end
                end
              end
            rescue Refused => e # the operation was aborted: nothing changed
              refusal = e.message
              0
            end
            if refusal
              done.call(false, refusal, data(inst))
            elsif to.nil? || to == from
              done.call(false, to ? "#{from.display_name} is already that material" : "The library material #{args['to']} could not be made", data(inst))
            else
              redraw(inst)
              where = scope == 'object' ? "on #{label(inst)}" : "everywhere in the model except structure and locked objects (#{outside} outside #{label(inst)}, #{skipped} object(s) left as they are)"
              done.call(true, "#{from.display_name} replaced by #{to.display_name} #{where} (#{n} painted part(s))",
                        data(inst).merge('replaced' => n, 'scope' => scope, 'material' => to.name, 'outside_selection' => outside, 'skipped' => skipped))
            end
          end
        end
      end
    end

    # The 2 x 2 matrix that takes face coordinates to texture coordinates for a texture turned by angle_deg and scaled
    # by scale_u / scale_v percent, in tile units (w x h is the tile's real size, so a turn stays a turn on a tile that
    # is not square): [a, b, c, d] for [[a, b], [c, d]].
    def self.uv_matrix(s, w, h)
      t = s['angle_deg'] * Math::PI / 180
      ku = 100.0 / s['scale_u_pct']
      kv = 100.0 / s['scale_v_pct']
      [ku * Math.cos(t), ku * Math.sin(t) * h / w, -kv * Math.sin(t) * w / h, kv * Math.cos(t)]
    end

    # Move one face's texture from the recorded state `old` to `new`, about the face's centre. The position the face has
    # now is read back (so a model's own UV mapping is kept, not replaced by a flat one) and only the difference is
    # applied. False when the face cannot be done: a distorted (perspective) texture, or SketchUp refusing the points.
    def self.reposition(face, mat, old, new, w, h)
      face.material = mat unless face.material == mat # a face with no paint cannot hold a texture position
      ax = face.normal.axes
      c = face.bounds.center.project_to_plane(face.plane)
      pts = [c, c.offset(ax[0], 10), c.offset(ax[1], 10)]
      helper = face.get_UVHelper(true, false)
      cur = pts.map do |p|
        q = helper.get_front_UVQ(p)
        return false if (q.z - 1.0).abs > 1e-6 # not an affine mapping: three points cannot carry it

        [q.x.to_f, q.y.to_f]
      end
      a, b, cc, d = uv_matrix(old, w, h)
      det = a * d - b * cc
      na, nb, nc, nd = uv_matrix(new, w, h)
      ou, ov = old['offset_u_pct'] / 100.0, old['offset_v_pct'] / 100.0
      nu, nv = new['offset_u_pct'] / 100.0, new['offset_v_pct'] / 100.0
      pu, pv = cur[0][0] + ou, cur[0][1] + ov # the pivot: the centre's texture point before any adjustment
      uvs = cur.map do |u, v|
        x, y = u + ou - pu, v + ov - pv
        bx, by = (d * x - b * y) / det, (a * y - cc * x) / det # back to the unadjusted position
        Geom::Point3d.new(pu + na * bx + nb * by - nu, pv + nc * bx + nd * by - nv, 0)
      end
      face.position_material(mat, pts.zip(uvs).flatten(1), true)
      true
    rescue ArgumentError
      false
    end

    def self.material_adjust(args, &done)
      inst = selected
      return none(&done) unless inst
      return done.call(false, "#{label(inst)} is locked: unlock it in SketchUp first", data(inst)) if inst.locked?

      mat = model.materials[args['material'].to_s]
      return done.call(false, "material: no material named #{args['material']} in the model", data(inst)) unless mat
      return done.call(false, "#{mat.display_name} is not used on #{label(inst)}", data(inst)) unless tally(inst).key?(mat)
      return done.call(false, "#{mat.display_name} is a plain colour: only a material with a texture can be turned, moved or scaled", data(inst)) unless mat.texture

      old = UV_DEFAULT.merge(uv_state(inst)[mat.name] || {}).transform_values(&:to_f)
      reset = args['reset'] == true
      new = reset ? UV_DEFAULT.dup : old.merge(UV_DEFAULT.keys.to_h { |k| [k, number(args, k)] }.compact)
      %w[scale_u_pct scale_v_pct].each { |k| raise Refused, "#{k}: 1 to 10000" unless new[k].between?(1, 10_000) }
      new['angle_deg'] %= 360
      return done.call(reset, reset ? "#{mat.display_name} already has its own texture position" : 'Nothing to change: give angle_deg, offset_u_pct, offset_v_pct, scale_u_pct, scale_v_pct or reset', data(inst)) if new == old

      w = mat.texture.width.to_f
      h = mat.texture.height.to_f
      moved = skipped = 0
      Builder.operation(model, "Texture position #{mat.display_name}") do
        walk(inst, mat, true, { memo: {}, copies: {} }) do |e, inherits|
          if e.is_a?(Sketchup::Face) && (e.material == mat || (inherits && e.material.nil?))
            if reposition(e, mat, old, new, w, h)
              moved += 1
            else
              skipped += 1
            end
          end
        end
        raise Refused, "No face of #{label(inst)} could take the new texture position (#{skipped} face(s) carry a distorted texture)" if moved.zero?

        state = uv_state(inst)
        state[mat.name] = new
        state.delete(mat.name) if new == UV_DEFAULT
        state.empty? ? inst.delete_attribute(DICT, UV_KEY) : inst.set_attribute(DICT, UV_KEY, JSON.generate(state))
      end
      redraw(inst)
      note = skipped.zero? ? '' : "; #{skipped} face(s) with a distorted texture left as they were"
      done.call(true, "#{mat.display_name} on #{label(inst)}: turned #{new['angle_deg'].round(1)} deg, moved #{new['offset_u_pct'].round(1)} / #{new['offset_v_pct'].round(1)} %, " \
                      "scaled #{new['scale_u_pct'].round(1)} / #{new['scale_v_pct'].round(1)} % on #{moved} face(s)#{note}",
                data(inst).merge('faces_changed' => moved, 'faces_skipped' => skipped))
    rescue Refused => e
      done.call(false, e.message, inst && inst.valid? ? data(inst) : nil)
    end

    # ---- the view ------------------------------------------------------------------------------------------------

    # Set every wanted value SketchUp has under that key with the same kind of value; returns what was there before.
    def self.put(opts, wanted)
      keys = opts.keys
      wanted.each_with_object({}) do |(k, v), prev|
        old = keys.include?(k) ? opts[k] : nil
        val = v.is_a?(Array) ? Sketchup::Color.new(*v) : v
        same = [true, false].include?(val) ? [true, false].include?(old) : old.is_a?(val.is_a?(Numeric) ? Numeric : val.class)
        if same
          opts[k] = val
          prev[k] = old.is_a?(Sketchup::Color) ? { 'rgba' => old.to_a } : old
        end
      end
    end

    def self.restore(opts, prev)
      keys = opts.keys
      prev.each { |k, v| opts[k] = v.is_a?(Hash) ? Sketchup::Color.new(*v['rgba']) : v if keys.include?(k) }
    end

    def self.look_stored
      v = model.get_attribute(DICT, LOOK_KEY)
      v ? JSON.parse(v) : nil
    rescue JSON::ParserError
      nil
    end

    def self.look_status
      ro = model.rendering_options
      keys = ro.keys
      stored = look_stored
      { 'mode' => stored ? 'studio' : 'plain',
        'ambient_occlusion' => keys.include?('AmbientOcclusion'), 'ambient_occlusion_on' => keys.include?('AmbientOcclusion') ? ro['AmbientOcclusion'] == true : nil,
        'shadows' => model.shadow_info.keys.include?('DisplayShadows') ? model.shadow_info['DisplayShadows'] == true : nil,
        'applied' => stored ? stored['rendering'].keys + stored['shadow'].keys : [],
        'unsupported' => LOOK.keys - keys + (SHADOWS.keys - model.shadow_info.keys) }
    end

    def self.viewport_look(args, &done)
      mode = %w[studio plain status].include?(args['mode'].to_s) ? args['mode'].to_s : 'status'
      stored = look_stored
      case mode
      when 'studio'
        Builder.operation(model, 'Studio view') do
          prev = { 'rendering' => put(model.rendering_options, LOOK), 'shadow' => put(model.shadow_info, SHADOWS) }
          model.set_attribute(DICT, LOOK_KEY, JSON.generate(prev)) unless stored # the first look is the one to go back to
        end
        st = look_status
        done.call(true, "Studio view on#{st['ambient_occlusion'] ? ', with ambient occlusion' : ' (this SketchUp has no ambient occlusion setting)'}", st)
      when 'plain'
        return done.call(true, 'The view is already as it was', look_status) unless stored

        Builder.operation(model, 'Plain view') do
          restore(model.rendering_options, stored['rendering'] || {})
          restore(model.shadow_info, stored['shadow'] || {})
          model.attribute_dictionary(DICT)&.delete_key(LOOK_KEY)
        end
        done.call(true, 'The view is back as it was before the studio view', look_status)
      else
        done.call(true, "View: #{stored ? 'studio' : 'plain'}", look_status)
      end
    end

    # ---- object toolbar: flip, rotate, align, copy, replace, hide / lock, delete ------------------------------------
    # Each one works on the one selected group / component, refuses locked objects, structure and an open group exactly
    # like object_set, is one undo step, and answers with the fresh object_selected data (the copy, for a duplicate).

    GAP_MM = 10.0 # between a piece pushed against a wall and that wall
    PUSH_S = 0.15 # the selection is sent to the page this long after the last change
    AXIS = { 'x' => [1, 0, 0], 'y' => [0, 1, 0], 'z' => [0, 0, 1] }.freeze

    # furniture / decor / lighting / owner model / other, from the engine's category, else from how it came to be here.
    def self.kind_of(inst)
      if inst.get_attribute(DICT, 'type') == 'part'
        c = inst.get_attribute(DICT, 'category').to_s
        return c =~ /\AFurniture/i ? 'furniture' : c =~ /\ALighting/i ? 'lighting' : c =~ /\A(Styling|Decor)/i ? 'decor' : 'other'
      end
      return 'owner model' if inst.get_attribute(DICT, 'role') == 'library model'

      inst.get_attribute(DICT, 'spec') ? 'furniture' : 'other'
    end

    # The Assets library id ("skp:...") of a placed library model: recorded when this panel placed it, else found by the
    # file name the engine and the place tool record.
    def self.library_id(inst)
      id = inst.get_attribute(DICT, 'library_id')
      return id if id

      file = inst.get_attribute(DICT, 'model_file')
      return nil unless file

      Assets.own_furniture(Assets.store).find { |i| File.basename(i['path'].to_s) == file }&.dig('id')
    rescue StandardError
      nil
    end

    # Rotation about the world X, Y, Z in degrees, read as R = Rz * Ry * Rx (z is rotation_deg).
    def self.axes_deg(tr)
      a = [tr.xaxis, tr.yaxis, tr.zaxis].map { |v| v.length.zero? ? v : v.normalize }
      { 'x' => (Math.atan2(a[1].z, a[2].z) * 180 / Math::PI).round(1),
        'y' => (-Math.asin(a[0].z.clamp(-1.0, 1.0)) * 180 / Math::PI).round(1),
        'z' => ((Math.atan2(a[0].y, a[0].x) * 180 / Math::PI) % 360).round(1) }
    end

    def self.toolbar_data(inst, why)
      ok = !inst.locked? && !why && !editing?
      lib = inst.get_attribute(DICT, 'role') == 'library model' || inst.get_attribute(DICT, 'spec') ? true : false
      { 'kind' => kind_of(inst), 'library_id' => library_id(inst), 'hidden' => !inst.visible?,
        'can' => { 'resize' => ok, 'flip' => ok, 'rotate' => ok, 'align' => ok, 'duplicate' => ok, 'replace' => ok, 'delete' => ok, 'hide' => ok, 'lock' => !why && !editing? },
        'axes_deg' => axes_deg(inst.transformation), 'proportion_locked' => lib }
    end

    # The one selected object, when it may be changed; else nil after answering done with the reason (as object_set does).
    # unlock: a locked object may still be unlocked.
    def self.gate(done, unlock: false)
      inst = selected
      return none(&done) && nil unless inst
      return done.call(false, "#{label(inst)} is locked: unlock it in SketchUp first", data(inst)) && nil if inst.locked? && !unlock
      return done.call(false, "A group or component is open for editing: close the group first (click outside it), then change #{label(inst)}", data(inst)) && nil if editing?

      why = structure(inst)
      return done.call(false, "#{label(inst)} is structure (#{why}): walls, slabs, doors, windows, beams and columns are never changed here", data(inst)) && nil if why

      inst
    end

    # gate, then the block (given the object, answering the text) in one undo step, then the fresh data.
    def self.edit(done, name, unlock: false)
      inst = gate(done, unlock: unlock)
      return unless inst

      text = nil
      Builder.operation(model, name) { text = yield(inst) }
      done.call(true, text, data(model.selection.size == 1 && instance?(model.selection[0]) ? model.selection[0] : inst))
    rescue Refused => e
      done.call(false, e.message, inst && inst.valid? ? data(inst) : nil)
    end

    def self.axis_of(args)
      a = args['axis'].to_s.downcase
      raise Refused, 'axis: x, y or z' unless AXIS.key?(a)

      a
    end

    def self.flip(args, &done)
      edit(done, 'Flip object') do |inst|
        a = axis_of(args)
        box = inst.definition.bounds
        raise Refused, "#{label(inst)} is empty: nothing to flip" if box.empty?

        c = box.center
        # along its own axis, about its bottom centre; up-down about its middle so it stays where it stands
        pivot = Geom::Point3d.new(c.x, c.y, a == 'z' ? c.z : box.min.z)
        inst.transformation *= Geom::Transformation.scaling(pivot, *AXIS[a].map { |v| v.zero? ? 1 : -1 })
        "#{label(inst)} flipped along its #{a}"
      end
    end

    def self.rotate(args, &done)
      edit(done, 'Rotate object') do |inst|
        a = axis_of(args)
        deg = number(args, 'deg')
        raise Refused, 'deg: a number is needed' if deg.nil?

        deg = deg.clamp(*TURN_DEG)
        inst.transformation = Geom::Transformation.rotation(measure(inst)[:base], Geom::Vector3d.new(*AXIS[a]), deg * Math::PI / 180) * inst.transformation
        "#{label(inst)} turned #{deg.round(1)} deg about #{a}"
      end
    end

    # The room (zone / room group) the point stands in and the world box inside its walls: the box of its Floor / Slab
    # parts, else of the room. nil when the point is in no room.
    # shortcut: world-axis rooms only, a room turned about Z is boxed by its corners; upgrade with the room outline.
    def self.room_box(centre)
      hit = rooms.map { |g, tr| [g, tr, Geom::BoundingBox.new.add(corners(g.definition.bounds, tr))] }
                 .select { |_, _, b| centre.x.between?(b.min.x, b.max.x) && centre.y.between?(b.min.y, b.max.y) && centre.z.between?(b.min.z - 100.mm, b.max.z + 100.mm) }
                 .min_by { |_, _, b| b.width.to_f * b.height.to_f }
      return nil unless hit

      floors = hit[0].definition.entities.select { |e| instance?(e) && e.name.to_s =~ FLOOR }
      floors.empty? ? hit[2] : Geom::BoundingBox.new.add(floors.flat_map { |k| corners(k.bounds, hit[1]) })
    end

    def self.world_box(inst) = Geom::BoundingBox.new.add(corners(inst.definition.bounds, inst.transformation))

    def self.align(args, &done)
      edit(done, 'Align object') do |inst|
        to = args['to'].to_s
        raise Refused, 'to: floor, wall or centre_room' unless %w[floor wall centre_room].include?(to)

        m = measure(inst)
        room = to == 'floor' ? nil : room_box(m[:centre])
        raise Refused, "#{label(inst)} is not inside a room: it cannot be put against a wall or centred" if to != 'floor' && room.nil?

        case to
        when 'floor'
          inst.transformation = Geom::Transformation.translation([0, 0, floor_z(m[:centre]).to_f - m[:bottom].to_f]) * inst.transformation
          "#{label(inst)} put down on the floor"
        when 'centre_room'
          b = world_box(inst)
          inst.transformation = Geom::Transformation.translation([room.center.x - b.center.x, room.center.y - b.center.y, 0]) * inst.transformation
          "#{label(inst)} centred in its room"
        else
          b = world_box(inst)
          # nearest wall: 0 west (x min), 1 east, 2 south (y min), 3 north
          gaps = [b.min.x - room.min.x, room.max.x - b.max.x, b.min.y - room.min.y, room.max.y - b.max.y]
          side = gaps.each_index.min_by { |i| gaps[i] }
          inward = [[1, 0], [-1, 0], [0, 1], [0, -1]][side]
          # the front of a piece is its -Y (as the library places them): turn it to look into the room
          want = Math.atan2(inward[0], -inward[1])
          inst.transformation = Geom::Transformation.rotation(m[:base], Z_AXIS, want - m[:rotation] * Math::PI / 180) * inst.transformation
          b = world_box(inst)
          gap = GAP_MM.mm
          dx = [room.min.x + gap - b.min.x, room.max.x - gap - b.max.x, 0, 0][side]
          dy = [0, 0, room.min.y + gap - b.min.y, room.max.y - gap - b.max.y][side]
          inst.transformation = Geom::Transformation.translation([dx, dy, 0]) * inst.transformation
          "#{label(inst)} against the #{%w[west east south north][side]} wall, #{GAP_MM.round} mm off it, facing into the room"
        end
      end
    end

    # Everything the owner set on an object (attributes, name, layer, paint, hidden) onto another one.
    def self.copy_props(from, to)
      (from.attribute_dictionaries || []).each { |d| d.each_pair { |k, v| to.set_attribute(d.name, k, v) } }
      to.name = from.name
      to.layer = from.layer
      to.material = from.material if from.material
      to.visible = from.visible?
    end

    def self.duplicate(args, &done)
      edit(done, 'Copy object') do |inst|
        off = args['offset_mm']
        if off.nil?
          off = [(world_box(inst).width.to_f.to_mm + 100.0), 0.0]
        else
          raise Refused, 'offset_mm: [x, y] in millimetres' unless off.is_a?(Array) && off.size == 2 && off.all? { |v| v.is_a?(Numeric) && v.to_f.finite? }
        end
        ents = inst.parent.entities
        copy = ents.add_instance(inst.definition, Geom::Transformation.translation([off[0].to_f.mm, off[1].to_f.mm, 0]) * inst.transformation)
        copy_props(inst, copy)
        model.selection.clear
        model.selection.add(copy)
        "#{label(inst)} copied #{off[0].to_f.round} / #{off[1].to_f.round} mm beside it"
      end
    end

    # The library furniture file of an id, nil when the id is no .skp furniture of the owner's library.
    def self.library_item(id)
      item = Assets.own_furniture(Assets.store).find { |i| i['id'] == id && i['path'] }
      item && Models.library_file?(item['path']) ? item : nil
    end

    def self.replace(args, &done)
      edit(done, 'Replace object') do |inst|
        id = args['asset_id'].to_s
        item = library_item(id)
        raise Refused, "asset_id: no library furniture model with the id #{id.inspect}" unless item

        fit = args['fit'].to_s == 'keep_scale' ? 'keep_scale' : 'keep_size'
        m = measure(inst)
        tr = inst.transformation
        defn = model.definitions.load(item['place_path'] || item['path'])
        b = defn.bounds
        raise Refused, "#{item['name']} has no size" if b.empty? || b.width.zero? || b.height.zero? || b.depth.zero?

        # the old piece's frame (turn, tilt, mirror) with its bottom centre as the origin; the new model stands on it
        old = [tr.xscale, tr.yscale, tr.zscale]
        sc = fit == 'keep_scale' ? old : [m[:size][0] / b.width.to_f.to_mm, m[:size][1] / b.height.to_f.to_mm, m[:size][2] / b.depth.to_f.to_mm]
        raise Refused, 'The old object has no size to fit the new model to: use fit keep_scale' unless sc.all? { |v| v.between?(0.0002, 3000.0) }

        frame = Geom::Transformation.axes(m[:base], *[tr.xaxis, tr.yaxis, tr.zaxis].map(&:normalize))
        t = frame * Geom::Transformation.scaling(*sc) * Geom::Transformation.translation(Geom::Vector3d.new(-b.center.x, -b.center.y, -b.min.z))
        fresh = inst.parent.entities.add_instance(defn, t)
        copy_props(inst, fresh)
        %w[spec model_file library_id].each { |k| fresh.delete_attribute(DICT, k) }
        fresh.delete_attribute(DICT, UV_KEY)
        fresh.set_attribute(DICT, 'role', 'library model')
        fresh.set_attribute(DICT, 'model_file', File.basename(item['path']))
        fresh.set_attribute(DICT, 'library_id', id)
        inst.erase!
        model.selection.clear
        model.selection.add(fresh)
        "Replaced by #{item['name']} (#{fit == 'keep_scale' ? 'same scale' : 'same size'})"
      end
    end

    def self.visibility(args, &done)
      hide = args['hide']
      lock = args['lock']
      unless [true, false, nil].include?(hide) && [true, false, nil].include?(lock) && !(hide.nil? && lock.nil?)
        return done.call(false, 'Nothing to change: give hide and / or lock as true or false', selected && data(selected))
      end

      edit(done, 'Object visibility', unlock: lock == false) do |inst|
        raise Refused, "#{label(inst)} is locked: unlock it first (lock: false), then hide it" if inst.locked? && !hide.nil?

        inst.visible = !hide unless hide.nil?
        inst.locked = lock unless lock.nil?
        [hide.nil? ? nil : (hide ? 'hidden' : 'shown'), lock.nil? ? nil : (lock ? 'locked' : 'unlocked')].compact.join(', ').then { |w| "#{label(inst)} #{w}" }
      end
    end

    def self.delete(args, &done)
      return done.call(false, 'Deleting needs confirm: true', selected && data(selected)) unless args['confirm'] == true

      inst = gate(done)
      return unless inst

      name = label(inst)
      Builder.operation(model, 'Delete object') { inst.erase! }
      done.call(true, "#{name} deleted (undo brings it back)", 'selected' => false, 'count' => model.selection.size, 'deleted' => true)
    end

    # ---- the selection goes to the page by itself --------------------------------------------------------------------

    class SelectionWatch < Sketchup::SelectionObserver
      def onSelectionBulkChange(_sel) = Inspector.selection_changed
      def onSelectionCleared(_sel) = Inspector.selection_changed
      def onSelectionAdded(_sel, _ent) = Inspector.selection_changed
      def onSelectionRemoved(_sel, _ent) = Inspector.selection_changed
    end

    # Any finished change to the model (the owner's or ours), an undo or a redo: the kept object pictures are redrawn.
    class ModelWatch < Sketchup::ModelObserver
      def onTransactionCommit(_m) = Inspector.thumbs_stale
      def onTransactionUndo(_m) = Inspector.thumbs_stale
      def onTransactionRedo(_m) = Inspector.thumbs_stale
    end

    @watched = {}

    # Listen to the selection of a model (main.rb: at startup and from AppObserver onNewModel / onOpenModel). Once per model.
    def self.watch(m = Sketchup.active_model)
      thumbs_stale # another model: its objects reuse the same ids
      return false if m.nil?

      @model_watch ||= ModelWatch.new # before the once-per-guid check below: two new models can share a guid
      m.remove_observer(@model_watch)
      m.add_observer(@model_watch)
      return false if @watched[m.guid]

      @observer ||= SelectionWatch.new # one shared observer: File > New can keep the selection while the guid changes
      m.selection.remove_observer(@observer)
      @watched[m.guid] = m.selection.add_observer(@observer)
    rescue StandardError => e
      warn "ARCHITECT AI selection watch: #{e.class}: #{e.message}"
      false
    end

    # A change of selection: one send, PUSH_S after the first change of a burst, with what is selected by then.
    def self.selection_changed
      return if @push_timer || !Panel.visible?

      @push_timer = UI.start_timer(PUSH_S, false) do
        @push_timer = nil
        push_selected
      end
    end

    # App.selected(object_selected data) for exactly one group / component, App.selected(null) otherwise.
    def self.push_selected
      inst = selected
      t0 = Process.clock_gettime(Process::CLOCK_MONOTONIC)
      Panel.js("App.selected(#{JSON.generate(inst ? data(inst) : nil)})")
      Panel.held('selection', t0)
    rescue StandardError => e
      warn "ARCHITECT AI selection push: #{e.class}: #{e.message}"
    end
  end

  module Actions
    def self.object_selected(args, &done) = guard(done) { Inspector.object_selected(args, &done) }
    def self.object_set(args, &done) = guard(done) { Inspector.object_set(args, &done) }
    def self.object_material_replace(args, &done) = guard(done) { Inspector.material_replace(args, &done) }
    def self.object_material_adjust(args, &done) = guard(done) { Inspector.material_adjust(args, &done) }
    def self.viewport_look(args, &done) = guard(done) { Inspector.viewport_look(args, &done) }
    def self.object_flip(args, &done) = guard(done) { Inspector.flip(args, &done) }
    def self.object_rotate(args, &done) = guard(done) { Inspector.rotate(args, &done) }
    def self.object_align(args, &done) = guard(done) { Inspector.align(args, &done) }
    def self.object_duplicate(args, &done) = guard(done) { Inspector.duplicate(args, &done) }
    def self.object_replace(args, &done) = guard(done) { Inspector.replace(args, &done) }
    def self.object_visibility(args, &done) = guard(done) { Inspector.visibility(args, &done) }
    def self.object_delete(args, &done) = guard(done) { Inspector.delete(args, &done) }
  end
end
