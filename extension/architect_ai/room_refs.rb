# Room references: after the house is built, each room takes reference images, each marked a room photo (the room is
# generated to match it) or a mood board (its colours, materials and style are applied to that room). They are stored
# on the house group as JSON {room_id => [{path, kind, added}]} and carried over every rebuild (House.rebuild_all).
require 'json'

module ArchitectAI
  module RoomRefs
    KEY = 'room_refs'.freeze
    KINDS = %w[photo moodboard].freeze
    MAX = 12
    @busy = false

    def self.model = Sketchup.active_model

    def self.same?(a, b) = File.expand_path(a.to_s).casecmp?(File.expand_path(b.to_s)) # Windows paths: case does not matter

    def self.view(refs)
      refs.map { |r| { 'path' => r['path'], 'file' => File.basename(r['path'].to_s), 'kind' => r['kind'], 'added' => r['added'], 'exists' => File.file?(r['path'].to_s) } }
    end

    def self.store(house, all)
      all = all.reject { |_, v| v.empty? }
      Builder.operation(model, 'room references', transparent: true) { house.set_attribute(DICT, KEY, JSON.generate(all)) }
    end

    # [house, room, all references] or a refusal through done (nil returned).
    def self.room_of(args, done)
      house = House.find
      unless house
        done.call(false, 'Build the house first')
        return nil
      end
      rid = args['room_id'].to_s
      room = House.read(house, 'rooms', []).find { |r| r['id'] == rid }
      unless room
        done.call(false, rid.empty? ? 'room_id is needed' : "No room #{rid} in this house")
        return nil
      end
      [house, room, House.read(house, KEY, {})]
    end

    def self.list(_args, &done)
      house = House.find or return done.call(false, 'Build the house first')
      all = House.read(house, KEY, {})
      rooms = House.read(house, 'rooms', []).map do |r|
        refs = view(all[r['id']] || [])
        { 'id' => r['id'], 'name' => (r['name'] || r['type'].to_s.capitalize), 'type' => r['type'], 'storey' => r['storey'], 'area_m2' => r['area_m2'],
          'references' => refs, 'photos' => refs.count { |x| x['kind'] == 'photo' }, 'moodboards' => refs.count { |x| x['kind'] == 'moodboard' } }
      end
      with = rooms.count { |r| !r['references'].empty? }
      total = rooms.sum { |r| r['references'].size }
      done.call(true, "#{rooms.size} rooms; #{total} reference image#{'s' unless total == 1} in #{with} room#{'s' unless with == 1}",
                'rooms' => rooms, 'room_count' => rooms.size, 'reference_count' => total, 'rooms_with_references' => with, 'max_per_room' => MAX)
    end

    # args: room_id, kind (photo | moodboard), paths [image files]. Without paths the file dialog opens once (SketchUp's
    # UI.openpanel picks one file only): that file is added and the caller may call again for the next.
    def self.add(args, &done)
      house, room, all = room_of(args, done)
      return unless house

      kind = args['kind'].to_s
      return done.call(false, "kind: one of #{KINDS.join(', ')}") unless KINDS.include?(kind)

      paths = Array(args['paths']).map(&:to_s).reject(&:empty?)
      picked = paths.empty?
      if picked
        chosen = UI.openpanel(kind == 'photo' ? 'Room photo' : 'Mood board', '', 'Images|*.jpg;*.jpeg;*.png;*.webp;*.bmp||')
        return done.call(false, 'No image chosen', 'room_id' => room['id'], 'picked' => true) unless chosen

        paths = [chosen]
      end
      refs = all[room['id']] || []
      added, refused = [], []
      paths.each do |p|
        full = File.expand_path(p).tr('\\', '/')
        reason = if !File.file?(full) then 'file not found'
                 elsif full !~ FurniMaker::PHOTO then 'not an image (JPG, PNG, WebP, BMP)'
                 elsif refs.any? { |r| same?(r['path'], full) } then 'already a reference of this room'
                 elsif refs.size >= MAX then "this room already has #{MAX} references (the most)"
                 end
        next refused << { 'path' => p, 'reason' => reason } if reason

        refs << { 'path' => full, 'kind' => kind, 'added' => Time.now.strftime('%Y-%m-%d %H:%M') }
        added << full
      end
      store(house, all.merge(room['id'] => refs)) unless added.empty?
      note = refused.empty? ? '' : "; refused: #{refused.map { |r| "#{File.basename(r['path'])} (#{r['reason']})" }.join('; ')}"
      done.call(!added.empty?, "#{added.size} #{kind == 'photo' ? 'room photo' : 'mood board'}#{'s' unless added.size == 1} added to #{room['name'] || room['id']}#{note}",
                'room_id' => room['id'], 'kind' => kind, 'added' => added, 'refused' => refused, 'references' => view(refs), 'picked' => picked, 'max_per_room' => MAX)
    end

    # args: room_id, path (one reference) or all: true (every reference of that room).
    def self.remove(args, &done)
      house, room, all = room_of(args, done)
      return unless house

      refs = all[room['id']] || []
      keep = args['all'] == true ? [] : refs.reject { |r| same?(r['path'], args['path']) }
      return done.call(false, args['all'] == true ? 'This room has no references' : "Not a reference of #{room['name'] || room['id']}: #{args['path']}") if keep.size == refs.size

      store(house, all.merge(room['id'] => keep))
      n = refs.size - keep.size
      done.call(true, "#{n} reference#{'s' unless n == 1} removed from #{room['name'] || room['id']}", 'room_id' => room['id'], 'removed' => n, 'references' => view(keep))
    end

    # The steps of a run. Style steps (mood boards, and room photos after the first) restyle the room through the house
    # design and REBUILD the house, which brings back the furniture a generated room set aside: so every style step of
    # the run comes first, and the Room Generator steps (one per room with a photo, its first photo) come last.
    def self.steps(house, ids)
      all = House.read(house, KEY, {})
      rooms = House.read(house, 'rooms', []).select { |r| ids.include?(r['id']) && !(all[r['id']] || []).empty? }
      style, gen = [], []
      rooms.each do |room|
        refs = all[room['id']]
        first = refs.find { |r| r['kind'] == 'photo' }
        refs.each { |r| (r.equal?(first) ? gen : style) << { 'room' => room, 'ref' => r, 'via' => r.equal?(first) ? 'room_generator' : 'reference_ai' } }
      end
      [rooms, style + gen]
    end

    # One step, never raising: done.call(ok, text). The house is found again here (an earlier step rebuilt it).
    def self.step(s, &done)
      path, rid = s['ref']['path'], s['room']['id']
      return done.call(false, 'the image file is no longer on disk') unless File.file?(path.to_s)

      house = House.find or return done.call(false, 'the house is no longer in the model')
      return done.call(false, "room #{rid} is no longer in the house") unless House.read(house, 'rooms', []).any? { |r| r['id'] == rid }

      if s['via'] == 'room_generator'
        RoomGenerator.generate_action('space' => rid, 'photo' => path) { |ok, text, _| done.call(ok ? true : false, text.to_s) }
      else
        House.reference_ai('kind' => 'room', 'image_path' => path, 'target' => "room:#{rid}") { |ok, text, _| done.call(ok ? true : false, text.to_s) }
      end
    rescue StandardError => e
      done.call(false, "#{e.class}: #{e.message}")
    end

    # args: room_id (one room) or all: true (every room with references). One report at the end; a failed image or room
    # is reported and the rest continue.
    def self.generate(args, &done)
      return done.call(false, 'Already generating rooms from references: wait for it to finish') if @busy

      house = House.find or return done.call(false, 'Build the house first')
      known = House.read(house, 'rooms', []).map { |r| r['id'] }
      ids = args['all'] == true ? known : [args['room_id'].to_s]
      return done.call(false, args['room_id'].to_s.empty? ? 'room_id (or all: true) is needed' : "No room #{args['room_id']} in this house") unless (ids - known).empty?

      rooms, todo = steps(house, ids)
      return done.call(false, args['all'] == true ? 'No room has references yet: add a room photo or a mood board first' : "#{ids.first} has no references yet") if todo.empty?

      @busy = true
      used = Hash.new { |h, k| h[k] = [] }
      run = lambda do |i|
        if i >= todo.size
          @busy = false
          next done.call(*report(rooms, used))
        end
        s = todo[i]
        called = false
        step(s) do |ok, text|
          next if called # a step reports once, whatever happens after it

          called = true
          used[s['room']['id']] << { 'path' => s['ref']['path'], 'file' => File.basename(s['ref']['path']), 'kind' => s['ref']['kind'], 'via' => s['via'], 'ok' => ok, 'text' => text }
          run.call(i + 1)
        end
      end
      run.call(0)
    rescue StandardError => e
      @busy = false
      done.call(false, "#{e.class}: #{e.message}")
    end

    def self.report(rooms, used)
      results = rooms.map do |room|
        u = used[room['id']]
        good = u.count { |x| x['ok'] }
        gen = u.find { |x| x['via'] == 'room_generator' }
        more = u.count { |x| x['kind'] == 'photo' && x['via'] == 'reference_ai' }
        parts = u.map { |x| "#{x['file']} (#{x['via'] == 'room_generator' ? 'room photo, Room Generator' : "#{x['kind'] == 'photo' ? 'further photo' : 'mood board'}, style applied"}): #{x['ok'] ? 'done' : 'FAILED'} - #{x['text']}" }
        note = gen && more.positive? ? " The Room Generator matches one photo: #{gen['file']} was used; the #{more} further photo#{'s' unless more == 1} went in as style references." : ''
        { 'room_id' => room['id'], 'name' => room['name'], 'used' => u, 'ok' => good == u.size, 'done' => good, 'failed' => u.size - good,
          'text' => "#{room['name'] || room['id']}: #{good} of #{u.size} reference#{'s' unless u.size == 1} applied.#{note} #{parts.join(' | ')}" }
      end
      ok_rooms = results.count { |r| r['ok'] }
      steps_ok = results.sum { |r| r['done'] }
      steps_all = results.sum { |r| r['used'].size }
      [steps_ok.positive?, "#{ok_rooms} of #{results.size} room#{'s' unless results.size == 1} fully done; #{steps_ok} of #{steps_all} references applied. #{results.map { |r| r['text'] }.join(' || ')}",
       { 'results' => results, 'rooms' => results.size, 'rooms_ok' => ok_rooms, 'steps' => steps_all, 'steps_ok' => steps_ok }]
    end
  end
end
