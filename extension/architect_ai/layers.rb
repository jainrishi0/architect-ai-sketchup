require 'json'

module ArchitectAI
  # Interactive building layers: roof, walls, structure, openings, finishes, ceilings, furniture, decor, lighting,
  # landscape. A layer is a class of parts of the built house, read from what the builder writes (system tag of the part,
  # its category attribute, its name, and the Roof storey). Isolate / toggle are VIEW changes (tag visibility; a part is
  # hidden by its own flag only where its tag is shared with another layer) and are stored so show_all restores exactly.
  module Layers
    VIEW_KEY = 'layers_view'.freeze

    # key => [label, system tags the engine writes (cad_house._system, building.py), regenerate reason or nil]
    DEFS = {
      'roof' => ['Roof', [], 'The roof is part of the shell and follows the plan: rebuild the house instead'],
      'walls' => ['Walls', ['AI Walls', 'AI Facade'], 'Walls follow the plan: edit the plan, then rebuild the house'],
      'structure' => ['Structure', ['AI Structure', 'AI Stairs'], 'Structure is never regenerated here'],
      'openings' => ['Openings', ['AI Doors', 'AI Windows'], 'Doors and windows follow the plan: use the plan tools'],
      'finishes' => ['Floors and finishes', ['AI Floor finishes', 'AI Wall finishes', 'AI Trim', 'AI Finishes'], nil],
      'ceilings' => ['Ceilings', ['AI Ceilings', 'AI Ceiling'], nil],
      'furniture' => ['Furniture', ['AI Furniture', 'AI Joinery', 'AI Sanitary', 'furniture'], nil],
      'decor' => ['Decor', ['AI Decor', 'AI Styling', 'AI Soft furnishings'], nil],
      'lighting' => ['Lighting', ['AI Lighting', 'AI Lighting & Electrical'], nil],
      'landscape' => ['Landscape / site', %w[SITE AI\ Site AI\ Landscape], 'The site follows the plot in the plan: rebuild the house']
    }.freeze
    KEYS = DEFS.keys.freeze
    BY_TAG = DEFS.each_with_object({}) { |(k, v), h| v[1].each { |t| h[t] = k } }.freeze
    # untagged parts: a guess from the name
    GUESS = [[/light|pendant|lamp|downlight/i, 'lighting'], [/ceiling|cornice/i, 'ceilings'], [/door|window/i, 'openings'],
             [/column|beam|slab|lintel|stair|plinth/i, 'structure'], [/wall/i, 'walls'], [/floor|skirting/i, 'finishes']].freeze

    Unit = Struct.new(:ent, :storey, :zone, :key, :roof)

    def self.model = Sketchup.active_model

    def self.classify(tag, name, category, roof)
      return 'roof' if roof
      return 'landscape' if name.to_s == 'Site' || category.to_s.start_with?('Site') || BY_TAG[tag.to_s] == 'landscape'

      BY_TAG[tag.to_s] || (GUESS.find { |re, _| name.to_s =~ re } || [nil, 'other']).last
    end

    # Every part of the house: the groups / instances placed directly in a zone (room or shell) of a storey.
    def self.units(house)
      House.storey_groups(house).flat_map do |s|
        roof = [s.name.to_s, s.get_attribute(DICT, 'name').to_s].include?('Roof')
        s.entities.grep(Sketchup::Group).select { |z| z.get_attribute(DICT, 'type') == 'zone' }.flat_map do |z|
          z.entities.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) }.map do |e|
            Unit.new(e, s, z, classify(e.layer.name, e.name, e.get_attribute(DICT, 'category'), roof), roof)
          end
        end
      end
    end

    def self.shown?(u)
      [u.ent, u.zone, u.storey].all? { |x| !x.hidden? && x.layer.visible? }
    end

    def self.storey_match?(s, want)
      w = want.to_s.downcase.strip
      w.empty? || [s.name, s.layer.name].any? { |x| x.to_s.downcase.include?(w) }
    end

    def self.pick(house, args)
      key = args['layer'].to_s.downcase.strip
      key = { 'floors' => 'finishes', 'floor' => 'finishes', 'site' => 'landscape', 'ceiling' => 'ceilings', 'door' => 'openings',
              'window' => 'openings', 'windows' => 'openings', 'doors' => 'openings', 'light' => 'lighting' }.fetch(key, key)
      return [nil, "Unknown layer #{args['layer'].inspect}; use one of #{KEYS.join(', ')}"] unless KEYS.include?(key)

      rid = args['room_id'].to_s
      us = units(house).select do |u|
        u.key == key && storey_match?(u.storey, args['storey']) && (rid.empty? || u.zone.get_attribute(DICT, 'room_id') == rid)
      end
      [key, us]
    end

    # ---- the stored view (what was visible before the first isolate / toggle) ----------------------------------------
    def self.snapshot
      raw = model.get_attribute(DICT, VIEW_KEY)
      raw ? JSON.parse(raw) : nil
    end

    def self.ensure_snapshot
      snap = snapshot
      return snap if snap

      snap = { 'tags' => model.layers.to_h { |l| [l.name, l.visible?] }, 'units' => [], 'isolated' => nil }
      model.set_attribute(DICT, VIEW_KEY, JSON.generate(snap))
      snap
    end

    def self.save(snap) = model.set_attribute(DICT, VIEW_KEY, JSON.generate(snap))

    def self.set_tag(layer, v)
      layer.visible = v unless layer.name == 'Layer0' # Untagged cannot be hidden
    rescue StandardError
      nil
    end

    def self.hide_unit(snap, u)
      return unless u.ent.visible? && !u.ent.hidden?

      u.ent.visible = false
      snap['units'] << u.ent.persistent_id
    end

    def self.restore(house, snap)
      snap['tags'].each { |n, v| (l = model.layers[n]) && set_tag(l, v) }
      ids = snap['units']
      units(house).each { |u| u.ent.visible = true if ids.include?(u.ent.persistent_id) }
      snap['units'] = []
    end

    # ---- list -----------------------------------------------------------------------------------------------------
    def self.list(_args, &done)
      house = House.find
      return done.call(false, 'Build the house first') unless house

      all = units(house)
      layers = KEYS.map do |k|
        us = all.select { |u| u.key == k }
        { 'layer' => k, 'label' => DEFS[k][0], 'count' => us.size, 'visible_count' => us.count { |u| shown?(u) },
          'visible' => us.any? { |u| shown?(u) }, 'tags' => us.map { |u| u.ent.layer.name }.uniq.sort,
          'storeys' => us.group_by { |u| u.storey.name.to_s }.transform_values(&:size),
          'categories' => us.map { |u| u.ent.get_attribute(DICT, 'category').to_s }.reject(&:empty?).tally.max_by(5) { |_, c| c }.to_h,
          'regenerate' => DEFS[k][2].nil?, 'regenerate_note' => DEFS[k][2] }
      end
      other = all.select { |u| u.key == 'other' }
      layers << { 'layer' => 'other', 'label' => 'Other', 'count' => other.size, 'visible_count' => other.count { |u| shown?(u) },
                  'visible' => other.any? { |u| shown?(u) }, 'tags' => other.map { |u| u.ent.layer.name }.uniq.sort, 'regenerate' => false } unless other.empty?
      used = (all.map { |u| [u.ent.layer, 'part'] } + all.map { |u| [u.zone.layer, 'zone'] } + all.map { |u| [u.storey.layer, 'storey'] } +
              [[house.layer, 'house']]).uniq { |l, _| l.name }
      tags = used.map do |l, role|
        { 'name' => l.name, 'role' => role, 'visible' => l.visible?, 'folder' => (l.respond_to?(:folder) && l.folder ? l.folder.name : nil),
          'parts' => all.count { |u| u.ent.layer == l } }
      end
      storeys = House.storey_groups(house).map { |s| { 'name' => s.name.to_s, 'tag' => s.layer.name, 'visible' => s.layer.visible? && !s.hidden? } }
      snap = snapshot
      done.call(true, "#{layers.count { |l| l['count'].positive? }} layers, #{all.size} parts",
                'layers' => layers, 'storeys' => storeys, 'tags' => tags.sort_by { |t| t['name'] }, 'isolated' => snap && snap['isolated'])
    end

    # ---- isolate / toggle / show all / select ---------------------------------------------------------------------
    def self.isolate(args, &done)
      house = House.find
      return done.call(false, 'Build the house first') unless house

      key, us = pick(house, args)
      return done.call(false, us) unless key
      return done.call(false, "No #{DEFS[key][0].downcase} parts#{args['storey'] ? " on #{args['storey']}" : ''}") if us.empty?

      Builder.operation(model, "isolate #{key}") do
        snap = ensure_snapshot
        restore(house, snap) if snap['isolated'] # switching layer: start again from what was visible before
        allow = [house.layer.name] + us.flat_map { |u| [u.ent.layer.name, u.zone.layer.name, u.storey.layer.name] }
        model.layers.each { |l| set_tag(l, allow.include?(l.name)) }
        mine = us.map { |u| u.ent.persistent_id }
        # a tag shared with another layer (structure / roof / site share "AI Structure"): those parts are hidden one by one
        units(house).each { |u| hide_unit(snap, u) if shown?(u) && !mine.include?(u.ent.persistent_id) }
        snap['isolated'] = key
        save(snap)
      end
      done.call(true, "Only #{DEFS[key][0].downcase} shown (#{us.size} parts); Show all brings the rest back", 'layer' => key, 'parts' => us.size)
    end

    def self.show_all(_args, &done)
      house = House.find
      return done.call(false, 'Build the house first') unless house

      snap = snapshot
      return done.call(true, 'Nothing was isolated: every layer is as saved', 'restored' => false) unless snap

      Builder.operation(model, 'show all layers') do
        restore(house, snap)
        model.set_attribute(DICT, VIEW_KEY, nil)
      end
      done.call(true, 'Every layer is visible as before', 'restored' => true)
    end

    def self.toggle(args, &done)
      house = House.find
      return done.call(false, 'Build the house first') unless house

      key, us = pick(house, args)
      return done.call(false, us) unless key
      return done.call(false, "No #{DEFS[key][0].downcase} parts") if us.empty?

      v = [true, 'true', 1, '1'].include?(args['visible'])
      Builder.operation(model, "#{v ? 'show' : 'hide'} #{key}") do
        snap = ensure_snapshot
        all = units(house)
        mine = us.map { |u| u.ent.persistent_id }
        rest = us.dup
        by_tag = all.group_by { |u| u.ent.layer.name }
        by_storey = all.group_by { |u| u.storey.layer.name }
        # whole tag (or whole storey) when only this layer uses it; otherwise the part itself
        rest.map { |u| u.ent.layer }.uniq.each do |l|
          next unless by_tag[l.name].all? { |u| mine.include?(u.ent.persistent_id) }

          set_tag(l, v)
          rest.reject! { |u| u.ent.layer == l }
        end
        rest.map { |u| u.storey.layer }.uniq.each do |l|
          next unless by_storey[l.name].all? { |u| mine.include?(u.ent.persistent_id) }

          set_tag(l, v)
          rest.reject! { |u| u.storey.layer == l }
        end
        if v
          us.each { |u| [u.ent.layer, u.zone.layer, u.storey.layer].each { |l| set_tag(l, true) } }
          us.each { |u| u.ent.visible = true }
        else
          rest.each { |u| hide_unit(snap, u) }
        end
        save(snap)
      end
      done.call(true, "#{DEFS[key][0]} #{v ? 'shown' : 'hidden'} (#{us.size} parts)", 'layer' => key, 'visible' => v, 'parts' => us.size)
    end

    def self.select(args, &done)
      house = House.find
      return done.call(false, 'Build the house first') unless house

      key, us = pick(house, args)
      return done.call(false, us) unless key
      return done.call(false, "No #{DEFS[key][0].downcase} parts") if us.empty?

      model.selection.clear
      model.selection.add(us.map(&:ent))
      done.call(true, "#{us.size} #{DEFS[key][0].downcase} parts selected", 'layer' => key, 'parts' => us.size)
    end

    # ---- regenerate -----------------------------------------------------------------------------------------------
    # The same house build the engine ran (stored design), but only this layer's parts (optionally one room) replace
    # the old ones; every other part stays untouched. One undo step.
    def self.regenerate(args, &done)
      house = House.find
      return done.call(false, 'Build the house first') unless house

      key, old = pick(house, args.merge('storey' => nil))
      return done.call(false, old) unless key
      return done.call(false, DEFS[key][2]) if DEFS[key][2]

      plan = House.plan_of(house)
      return done.call(false, 'The plan files of this house are missing; build it again from the drawing') unless plan

      rid = args['room_id'].to_s
      design = House.read(house, 'design', {})
      Jobs.run('house.build', plan.merge('design' => design), label: "Regenerate #{DEFS[key][0].downcase}#{rid.empty? ? '' : " (#{rid})"}") do |ok, d|
        next done.call(false, d) unless ok

        Actions.guard(done) do
          ops = d['operations'].select do |o|
            item = o['item'] || {}
            classify(o['tag'], o['name'], item['category'] || o['category'], o['path'][0]['name'] == 'Roof') == key &&
              (rid.empty? || o['path'][1]['room_id'] == rid)
          end
          old = old.select { |u| u.ent.valid? }
          if ops.empty? && old.empty?
            done.call(false, "The design has no #{DEFS[key][0].downcase} parts#{rid.empty? ? '' : " in #{rid}"}; nothing changed")
          else
            Builder.apply(model, ops, name: "Regenerate #{key}", root: house, erase: old.map(&:ent))
            done.call(true, "#{DEFS[key][0]} rebuilt: #{ops.size} parts (was #{old.size}); the rest of the house is unchanged (Ctrl+Z to undo)",
                      'layer' => key, 'room_id' => rid.empty? ? nil : rid, 'parts' => ops.size, 'replaced' => old.size)
          end
        end
      end
    end
  end

  module Actions
    def self.layers_list(args, &done) = guard(done) { Layers.list(args, &done) }
    def self.layers_isolate(args, &done) = guard(done) { Layers.isolate(args, &done) }
    def self.layers_show_all(args, &done) = guard(done) { Layers.show_all(args, &done) }
    def self.layers_toggle(args, &done) = guard(done) { Layers.toggle(args, &done) }
    def self.layers_select(args, &done) = guard(done) { Layers.select(args, &done) }
    def self.layers_regenerate(args, &done) = guard(done) { Layers.regenerate(args, &done) }
  end
end
