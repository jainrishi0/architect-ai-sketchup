require 'json'

module ArchitectAI
  # W4: AI on the Furniture Studio pieces. Two actions, both with the usual (args, &done) signature:
  #   furniture_nl   a typed command on the selected Studio piece ("make it 2400 wide, 2 more shelves, walnut finish")
  #                  -> /v1/furniture2/nl -> the existing update_furniture path (one undo step, same position and rotation)
  #   furniture_fit  clearance / ergonomic check of every Studio piece in the model against its room
  #                  -> /v1/furniture2/fit; the pieces with an issue are selected and listed
  # Nothing here edits furniture_studio.rb: it only calls its helpers (selected_furniture, update_furniture, furniture_items).
  module Actions
    def self.nl_change_text(c)
      from = c['from'].nil? ? '' : " (was #{nl_value(c['from'])})"
      "#{c['key']} #{nl_value(c['to'])}#{from}"
    end

    def self.nl_value(v)
      return "#{v.size} sections" if v.is_a?(Array)

      v.to_s
    end

    # args: text (the command), entity (optional: the item), plus anything update_furniture takes (lod, style).
    def self.furniture_nl(args, &done)
      guard(done) do
        text = args['text'].to_s.strip
        return done.call(false, 'Type what to change, for example: make it 2400 wide, 2 more shelves, walnut finish') if text.empty?

        item = selected_furniture(args) or return done.call(false, 'Select the furniture item to change first')
        spec = JSON.parse(item.get_attribute(DICT, 'spec').to_s)
        Bridge.post('/v1/furniture2/nl', 'spec' => spec, 'text' => text) do |ok, d|
          next done.call(false, d) unless ok

          changes = d['changes'] || []
          extra = { 'changes' => changes, 'unknown' => d['unknown'], 'notes' => d['notes'], 'pending_generator' => d['pending_generator'] }
          if changes.empty?
            hint = d['unknown'].to_a.empty? ? 'nothing to change' : "not understood: #{d['unknown'].join('; ')}"
            next done.call(false, "No change made (#{hint})", extra)
          end
          guard(done) do
            update_furniture(args.merge('params' => d['params'], 'entity' => item.entityID)) do |ok2, msg, data|
              next done.call(false, msg, extra) unless ok2

              line = changes.map { |c| nl_change_text(c) }.join('; ')
              line += "; clamped: #{d['notes'].join(' ')}" unless d['notes'].to_a.empty?
              line += "; not understood: #{d['unknown'].join('; ')}" unless d['unknown'].to_a.empty?
              line += "; not built yet by the generator: #{d['pending_generator'].join(', ')}" unless d['pending_generator'].to_a.empty?
              done.call(true, "#{msg}. #{line}", (data.is_a?(Hash) ? data : {}).merge(extra))
            end
          end
        end
      end
    end

    # ---- room data for the fit check ------------------------------------------------------------------------------------
    def self.fit_world_transformation(entity)
      tr = entity.transformation
      parent = entity.parent
      while parent.is_a?(Sketchup::ComponentDefinition) && (inst = parent.instances.first)
        tr = inst.transformation * tr
        parent = inst.parent
      end
      tr
    end

    def self.fit_wall_mm(room)
      walls = begin
        JSON.parse(room.get_attribute(DICT, 'walls_mm').to_s)
      rescue JSON::ParserError
        nil
      end
      uniform = (room.get_attribute(DICT, 'wall_mm') || 230).to_f
      %w[S E N W].to_h { |k| [k, ((walls.is_a?(Hash) && walls[k]) || uniform).to_f] }
    end

    # A built ARCHITECT AI room: its inside outline (inside the four walls) and its stored doors and windows, in model millimetres.
    # An opening offset runs along the inside face from the start corner of its wall: S from the west, E from the south, N from the
    # east, W from the north (architecture.py _frames). Door swing and hinge are not stored: an inward door hinged on the left is assumed
    # (a sliding door does not swing).
    def self.fit_room_data(room)
      w = room.get_attribute(DICT, 'width_mm').to_f
      d = room.get_attribute(DICT, 'depth_mm').to_f
      return nil unless w > 0 && d > 0

      t = fit_wall_mm(room)
      tr = room.transformation
      pt = lambda do |x, y|
        p = Geom::Point3d.new(x.mm, y.mm, 0).transform(tr)
        [p.x.to_mm.round(1), p.y.to_mm.round(1)]
      end
      poly = [pt.call(t['W'], t['S']), pt.call(w - t['E'], t['S']), pt.call(w - t['E'], d - t['N']), pt.call(t['W'], d - t['N'])]
      spot = {
        'S' => ->(o) { pt.call(t['W'] + o, t['S']) }, 'E' => ->(o) { pt.call(w - t['E'], t['S'] + o) },
        'N' => ->(o) { pt.call(w - t['E'] - o, d - t['N']) }, 'W' => ->(o) { pt.call(t['W'], d - t['N'] - o) }
      }
      ops = begin
        JSON.parse(room.get_attribute(DICT, 'openings').to_s)
      rescue JSON::ParserError
        []
      end
      doors = []
      windows = []
      Array(ops).each do |o|
        next unless o.is_a?(Hash) && spot[o['wall']]

        at = spot[o['wall']].call(o['offset'].to_f)
        if o['kind'] == 'door'
          doors << { 'position' => at, 'width' => o['width'].to_f, 'swing' => (o['type'].to_s =~ /slid|pocket/ ? 'out' : 'in'), 'hinge' => 'left' }
        elsif o['kind'] == 'window'
          windows << { 'position' => at, 'span' => o['width'].to_f, 'sill' => (o['sill'] || 900).to_f, 'height' => (o['height'] || 1200).to_f }
        end
      end
      { 'polygon' => poly, 'doors' => doors, 'windows' => windows, 'known_openings' => !ops.nil? && !ops.empty? }
    end

    # A Studio item as a fit piece: footprint box (the item own size), centre, rotation, height and height above the room floor.
    def self.fit_piece(item, floor_z)
      tr = fit_world_transformation(item)
      b = item.definition.bounds
      c = b.center.transform(tr)
      x = Geom::Vector3d.new(1, 0, 0).transform(tr)
      {
        'id' => "#{item.name}##{item.entityID}", 'kind' => item.get_attribute(DICT, 'template').to_s,
        'center' => [c.x.to_mm.round(1), c.y.to_mm.round(1)], 'w' => b.width.to_mm.round(1), 'd' => b.height.to_mm.round(1),
        'height' => b.depth.to_mm.round(1), 'z0' => (b.min.transform(tr).z - floor_z).to_mm.round(1),
        'rot' => (Math.atan2(x.y, x.x) * 180.0 / Math::PI).round(2) % 360
      }
    end

    def self.fit_rooms(args)
      sel = model.selection.to_a
      rooms = sel.select { |e| e.is_a?(Sketchup::Group) && e.valid? && e.get_attribute(DICT, 'type') == 'room' }
      rooms = model.entities.grep(Sketchup::Group).select { |e| e.get_attribute(DICT, 'type') == 'room' } if rooms.empty? && !args['selected_only']
      rooms
    end

    # args: selected_only (true: only a selected room). Rooms: every room group in the model, else the selected ones.
    def self.furniture_fit(args, &done)
      guard(done) do
        rooms = fit_rooms(args)
        return done.call(false, 'No ARCHITECT AI room in the model: build a room first, then place furniture in it') if rooms.empty?

        items = furniture_items
        return done.call(false, 'No ARCHITECT AI furniture in this model yet') if items.empty?

        work = rooms.filter_map do |room|
          data = fit_room_data(room)
          next unless data

          floor_z = room.transformation.origin.z
          pts = data['polygon']
          x0, x1 = pts.map(&:first).minmax
          y0, y1 = pts.map(&:last).minmax
          nested = furniture_items(room.entities)
          mine = nested + (items - nested).select { |it| fit_inside_room?(x0, x1, y0, y1, fit_world_transformation(it).origin) }
          next if mine.empty?

          [room, data, mine.map { |it| [fit_piece(it, floor_z), it] }]
        end
        return done.call(false, 'No furniture stands inside a room') if work.empty?

        by_id = {}
        results = []
        step = lambda do |i|
          if i >= work.size
            next fit_finish(results, by_id, done)
          end
          room, data, pairs = work[i]
          pairs.each { |p, it| by_id[p['id']] = it }
          Bridge.post('/v1/furniture2/fit', 'room' => data.reject { |k, _| k == 'known_openings' }, 'pieces' => pairs.map(&:first)) do |ok, d|
            next done.call(false, d) unless ok

            results << { 'room' => room.name, 'ok' => d['ok'], 'issues' => d['issues'], 'checked' => d['checked'], 'openings_known' => data['known_openings'] }
            step.call(i + 1)
          end
        end
        step.call(0)
      end
    end

    # Furniture nested in the room (room > Interior > item) comes from walking the room entities; a piece that is free in the model
    # counts when its origin is inside the room outline.
    def self.fit_inside_room?(x0, x1, y0, y1, origin)
      ox = origin.x.to_mm
      oy = origin.y.to_mm
      ox >= x0 - 1 && ox <= x1 + 1 && oy >= y0 - 1 && oy <= y1 + 1
    end

    def self.fit_finish(results, by_id, done)
      issues = results.flat_map { |r| r['issues'] }
      bad = issues.map { |i| by_id[i['piece']] }.compact.uniq
      model.selection.clear
      bad.each { |it| model.selection.add(it) if it.valid? }
      checked = results.sum { |r| r['checked'].to_i }
      lines = issues.first(3).map do |i|
        "#{i['piece'].to_s.sub(/#\d+\z/, '')}: #{i['rule'].tr('_', ' ')} (needs #{Units.length(i['need_mm'])}, has #{Units.length(i['have_mm'])}) - #{i['fix']}"
      end
      note = results.any? { |r| !r['openings_known'] } ? ' Rooms with no stored doors or windows were checked without them.' : ''
      msg = if issues.empty?
              "All #{checked} pieces clear their room rules.#{note}"
            else
              "#{issues.size} fit issue#{issues.size == 1 ? '' : 's'} on #{bad.size} of #{checked} pieces (selected). #{lines.join(' | ')}#{note}"
            end
      done.call(true, msg, 'ok' => issues.empty?, 'issues' => issues, 'rooms' => results)
    end
  end
end
