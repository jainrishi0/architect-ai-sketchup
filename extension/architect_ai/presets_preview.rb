# frozen_string_literal: true

require 'json'
require 'fileutils'
require 'tmpdir'

module ArchitectAI
  module Presets
    # Rendered pictures of the built-in presets: each preset is applied to a sample room of its room type in a small sample
    # house, a hero camera (eye 1.4 m, two-point verticals, 22 mm lens) is put in the room and ARCHITECT AI Render (Cycles)
    # draws it. Real 3D only: nothing is pasted or mapped from a photo. The pictures live in
    # <Models.root>/_assets/presets/<id>.jpg (not in git); presets_list returns the path as `preview` (Assets.url).
    # The action presets_previews_build runs only in a model that has no house or whose house is the sample house
    # (attribute preview_house): it applies presets, so it must never touch the owner's own house.
    module Preview
      SAMPLE_BRIEF = { 'bhk' => 2, 'carpet_sqft' => 1300, 'floors' => 1, 'rooms' => [{ 'type' => 'study', 'count' => 1 }, { 'type' => 'dining', 'count' => 1 }],
                       'must_have' => ['pooja', 'balcony', 'separate dining'], 'avoid' => [], 'unclear' => [] }.freeze
      MARK = 'preview_house'
      BASE = 'preview baseline'
      EYE_MM = 1400
      FOCAL_MM = 22
      W = 1280
      H = 800
      WAIT_MAX = 20 * 60 # seconds one render may take before it is given up
      # which sample room shows each preset room type: [engine room type, which one by area]. The planner leaves rooms unnamed,
      # so rooms are picked by type and size. A balcony is not a room the planner builds: its presets are shown in the utility
      # utility room (a long narrow space with a window, applied with force) and the report says so.
      ROOM_OF = { 'living' => ['living', :max], 'bedroom' => ['bedroom', :max], 'kids' => ['bedroom', :min], 'kitchen' => ['kitchen', :max],
                  'bathroom' => ['bathroom', :max], 'dining' => ['dining', :max], 'office' => ['study', :max], 'prayer' => ['room', :max],
                  'balcony' => ['utility', :max] }.freeze
      FORCE = %w[balcony].freeze
      # hand-tuned views by room type (feature wall side and the end of the room the eye stands in), from looking at the pictures
      OVERRIDE = { 'living' => { 'feature' => 'n', 'end' => 'e' }, 'bedroom' => { 'feature' => 'e', 'end' => 'n' }, 'kids' => { 'feature' => 's', 'end' => 'e' },
                   'kitchen' => { 'feature' => 'w', 'end' => 'n' }, 'bathroom' => { 'feature' => 's', 'end' => 'w' }, 'dining' => { 'feature' => 'w', 'end' => 's' },
                   'office' => { 'feature' => 's', 'end' => 'w' }, 'prayer' => { 'feature' => 'n', 'end' => 'w' } }.freeze

      @state = nil

      def self.dir = File.join(Models.root, '_assets', 'presets')
      def self.file(id) = File.join(dir, "#{id.to_s.gsub(/[^\w-]/, '_')}.jpg")
      def self.url(id) = Assets.url(file(id))
      def self.state = @state

      def self.sample_house?(house) = house.get_attribute(DICT, MARK) == true

      # The sample room (a room hash of the house) for a preset room type, or nil.
      def self.room_for(house, room_type)
        pick = ROOM_OF[room_type]
        return nil unless pick

        type, how = pick
        rooms = House.read(house, 'rooms', []).select { |r| r['type'] == type }
        rooms = rooms.select { |r| r['area_m2'].to_f.between?(2.5, 6.0) } if how == :small
        return nil if rooms.empty?

        how == :min ? (rooms.size > 1 ? rooms.min_by { |r| r['area_m2'].to_f } : nil) : how == :small ? rooms.min_by { |r| r['area_m2'].to_f } : rooms.max_by { |r| r['area_m2'].to_f }
      end

      # World boxes [[x0,x1],[y0,y1],[z0,z1]] in mm of every furniture piece (instances marked spec or role) of the house.
      def self.furniture_boxes(house)
        out = []
        walk = lambda do |ents, tr, depth|
          ents.each do |e|
            next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

            t = tr * e.transformation
            if e.get_attribute(DICT, 'spec') || e.get_attribute(DICT, 'role')
              b = e.definition.bounds
              pts = (0..7).map { |i| (t * b.corner(i)).to_a.map { |v| v.to_f.to_mm } }
              out << (0..2).map { |k| pts.map { |q| q[k] }.minmax }
            elsif depth < 10
              walk.call(e.definition.entities, t, depth + 1)
            end
          end
        end
        walk.call(house.entities, house.transformation, 0)
        out
      end

      # The hero view of a room, in mm. Openings show in the outline as recesses (a door or window cuts the wall line back), so the
      # side with the least recess is the feature wall; the eye stands 350 mm off the opposite wall, in the end nearest the
      # openings, and looks at the middle of the feature wall at eye height (target at eye height = two-point verticals).
      # { 'eye', 'target', 'focal_mm', 'feature' }
      def self.camera(room, boxes = [], force = {})
        o = Array(room['outline']).map { |p| [p[0].to_f, p[1].to_f] }
        xs = o.map(&:first)
        ys = o.map(&:last)
        x0, x1, y0, y1 = xs.min, xs.max, ys.min, ys.max
        z = (room['z'] || 0).to_f + EYE_MM
        recess = { 's' => 0.0, 'n' => 0.0, 'w' => 0.0, 'e' => 0.0 }
        o.each_with_index do |p, i|
          q = o[(i + 1) % o.size]
          if (p[1] - q[1]).abs < 2 # a horizontal edge
            d = [(p[1] - y0).abs, (p[1] - y1).abs].min
            recess[(p[1] - y0).abs < (p[1] - y1).abs ? 's' : 'n'] += (p[0] - q[0]).abs if d > 60 && d < 600
          elsif (p[0] - q[0]).abs < 2
            d = [(p[0] - x0).abs, (p[0] - x1).abs].min
            recess[(p[0] - x0).abs < (p[0] - x1).abs ? 'w' : 'e'] += (p[1] - q[1]).abs if d > 60 && d < 600
          end
        end
        span = { 's' => x1 - x0, 'n' => x1 - x0, 'w' => y1 - y0, 'e' => y1 - y0 }
        # furniture weighs more than openings: the side with the most furniture volume within 1 m of it is the feature wall
        mine = boxes.select { |b| (b[0][0] + b[0][1]) / 2 > x0 && (b[0][0] + b[0][1]) / 2 < x1 && (b[1][0] + b[1][1]) / 2 > y0 && (b[1][0] + b[1][1]) / 2 < y1 && b[2][1] > 300 }
        load = { 's' => 0.0, 'n' => 0.0, 'w' => 0.0, 'e' => 0.0 }
        mine.each do |b|
          vol = (b[0][1] - b[0][0]) * (b[1][1] - b[1][0]) * [b[2][1] - [b[2][0], 0].max, 2200].min / 1e9
          load['s'] += vol if b[1][0] - y0 < 1000
          load['n'] += vol if y1 - b[1][1] < 1000
          load['w'] += vol if b[0][0] - x0 < 1000
          load['e'] += vol if x1 - b[0][1] < 1000
        end
        feature = load.values.max > 0.05 ? load.max_by { |_, v| v }.first : %w[s n w e].min_by { |k| [recess[k], -span[k]] }
        feature = force['feature'].to_s.downcase if %w[s n w e].include?(force['feature'].to_s.downcase)
        opp = { 's' => 'n', 'n' => 's', 'w' => 'e', 'e' => 'w' }[feature]
        side = (feature == 's' || feature == 'n') ? %w[w e] : %w[s n]
        inset = 250.0
        collide = ->(x, y) { mine.any? { |b| b[2][1] > 500 && x > b[0][0] - 300 && x < b[0][1] + 300 && y > b[1][0] - 300 && y < b[1][1] + 300 } }
        spot = lambda do |end_side|
          if %w[s n].include?(feature)
            [end_side == 'w' ? x0 + inset : x1 - inset, opp == 's' ? y0 + inset : y1 - inset]
          else
            [opp == 'w' ? x0 + inset : x1 - inset, end_side == 's' ? y0 + inset : y1 - inset]
          end
        end
        near = side.max_by { |k| recess[k] } # the end of the room with the openings: the eye stands there
        near = force['end'].to_s.downcase if side.include?(force['end'].to_s.downcase)
        far_end = side.find { |k| k != near }
        ex, ey = spot.call(near)
        ex, ey = spot.call(far_end) if force['end'].nil? && collide.call(ex, ey) && !collide.call(*spot.call(far_end))
        if %w[s n].include?(feature)
          tx = ex < (x0 + x1) / 2 ? x0 + (x1 - x0) * 0.62 : x1 - (x1 - x0) * 0.62
          ty = feature == 's' ? y0 : y1
        else
          ty = ey < (y0 + y1) / 2 ? y0 + (y1 - y0) * 0.62 : y1 - (y1 - y0) * 0.62
          tx = feature == 'w' ? x0 : x1
        end
        area = (x1 - x0) * (y1 - y0) / 1e6
        { 'eye' => [ex.round, ey.round, z.round], 'target' => [tx.round, ty.round, z.round], 'focal_mm' => area < 12 ? 20 : FOCAL_MM, 'feature' => feature.upcase, 'furniture_load' => load.transform_values { |v| v.round(2) } }
      end

      def self.start_timer(secs, &blk) = UI.start_timer(secs, false, &blk)

      # args: id (one preset) or ids; rebuild: true draws pictures that exist again; limit: at most that many in this call
      # (call again to go on: the ones with a picture are skipped, so it is resumable); quality draft (default) | standard.
      def self.build(args, &done)
        return done.call(false, 'A preview build is already running') if @state && @state['running']

        house = House.find
        if house && !sample_house?(house)
          return done.call(false, 'This model has a house of its own: previews are drawn in a separate sample house, so no preset is applied here. Open an empty model and run presets_previews_build again')
        end

        want = Array(args['ids'] || args['id']).map(&:to_s).reject(&:empty?)
        pool = BUILTIN.select { |p| want.empty? || want.include?(p['id']) }
        return done.call(false, "No built-in preset #{want.join(', ')}") if pool.empty?

        todo = pool.select { |p| args['rebuild'] == true || !File.file?(file(p['id'])) }
        skipped = pool.size - todo.size
        todo = todo.first(args['limit'].to_i) if args['limit'].to_i.positive?
        FileUtils.mkdir_p(dir)
        @state = { 'running' => true, 'total' => todo.size, 'done' => 0, 'failed' => [], 'ok' => [], 'skipped' => skipped, 'seconds' => {}, 'started' => Time.now.to_f }
        quality = args['quality'].to_s == 'standard' ? 'standard' : 'draft'
        finish = lambda do
          @state['running'] = false
          s = @state
          secs = s['seconds'].values
          avg = secs.empty? ? 0 : (secs.sum / secs.size).round(1)
          done.call(s['failed'].empty?, "#{s['ok'].size} preview(s) drawn, #{s['failed'].size} failed, #{skipped} already there; #{avg} s per render on average (#{(Time.now.to_f - s['started']).round} s in all). Pictures in #{dir}",
                    s.merge('folder' => dir, 'average_s' => avg, 'remaining' => pool.count { |p| !File.file?(file(p['id'])) }))
        end
        return finish.call if todo.empty?

        ensure_house(house) do |ok, text|
          next (@state['failed'] << { 'id' => '*', 'why' => text }) && finish.call unless ok

          step(todo, quality, nil, finish)
        end
      end

      # The sample house, built once from SAMPLE_BRIEF and kept as the baseline every preset starts from.
      def self.ensure_house(house, &done)
        return done.call(true, 'sample house there') if house && baseline_index(house)

        build = lambda do
          House.from_brief('brief' => SAMPLE_BRIEF) do |ok, text, _d|
            next done.call(false, "sample house: #{text}") unless ok

            h = House.find
            Builder.operation(Sketchup.active_model, 'mark sample house') { h.set_attribute(DICT, MARK, true) }
            House.keep('label' => BASE) { |ok2, t2, _| done.call(ok2, t2) }
          end
        end
        house ? House.keep('label' => BASE) { |ok, t, _| ok ? done.call(true, t) : done.call(false, t) } : build.call
      end

      def self.baseline_index(house)
        House.read(house, 'history', []).rindex { |h| h['label'] == BASE }
      end

      def self.step(todo, quality, prev_room, finish)
        return finish.call if todo.empty?

        p = todo.first
        rest = todo.drop(1)
        t0 = Time.now.to_f
        fail = lambda do |why|
          @state['failed'] << { 'id' => p['id'], 'why' => why.to_s[0, 300] }
          @state['done'] += 1
          step(rest, quality, prev_room, finish)
        end
        house = House.find
        room = room_for(house, p['room_type'])
        return fail.call("no sample room for #{p['room_type']}") unless room

        restore = lambda do |&cont|
          i = baseline_index(house)
          next fail.call('baseline version missing') unless i

          House.restore('index' => i) { |ok, text, _| ok ? cont.call : fail.call("restore: #{text}") }
        end
        restore.call do
          Presets.apply({ 'id' => p['id'], 'room_id' => room['id'], 'apply' => true, 'force' => FORCE.include?(p['room_type']) }) do |ok, text, _d|
            next fail.call("apply: #{text.to_s[0, 200]}") unless ok

            h2 = House.find
            r2 = room_for(h2, p['room_type']) || room
            draw(p, r2, quality) do |ok2, why|
              next fail.call(why) unless ok2

              @state['ok'] << p['id']
              @state['done'] += 1
              @state['seconds'][p['id']] = (Time.now.to_f - t0).round(1)
              step(rest, quality, room['id'], finish)
            end
          end
        end
      rescue StandardError => e
        @state['failed'] << { 'id' => todo.first['id'], 'why' => "#{e.class}: #{e.message}" }
        @state['done'] += 1
        step(todo.drop(1), quality, prev_room, finish)
      end

      # One render of room, copied to file(id) as a jpg.
      def self.draw(preset, room, quality, &after)
        cam = camera(room, furniture_boxes(House.find), OVERRIDE[preset['room_type']] || {}).merge('two_point' => true, 'source' => 'custom')
        (@state['cameras'] ||= {})[preset['id']] = cam.merge('room' => room['id'], 'area_m2' => room['area_m2'])
        tmp = File.join(Dir.tmpdir, 'ArchitectAI_preset_previews')
        FileUtils.mkdir_p(tmp)
        settings = { 'quality' => quality, 'width' => W, 'height' => H, 'lighting' => 'day', 'camera' => cam, 'post' => { 'exposure' => 0.4 }, 'jpeg' => true, 'name' => "preview_#{preset['id']}", 'folder' => tmp }
        RenderStudio.render_start('type' => 'photo', 'settings' => settings) do |ok, text, data|
          next after.call(false, "render_start: #{text}") unless ok

          id = data['id']
          t0 = Time.now
          poll = lambda do
            RenderStudio.render_status('id' => id) do |_ok, _t, j|
              case j['status']
              when 'done'
                src = (j['output'].to_s.sub(/\.png\z/, '.jpg'))
                src = j['output'].to_s unless File.file?(src)
                FileUtils.cp(src, file(preset['id']))
                after.call(true, nil)
              when 'failed', 'cancelled' then after.call(false, "render #{j['status']}: #{j['error']}")
              else
                next after.call(false, 'render timed out') if Time.now - t0 > WAIT_MAX

                start_timer(2.0) { poll.call }
              end
            end
          end
          start_timer(3.0) { poll.call }
        end
      end

      def self.status = @state
    end

    def self.previews_build(args, &done) = Preview.build(args, &done)
  end

  module Actions
    def self.presets_previews_build(args, &done)
      guard(done) { Presets.previews_build(args, &done) }
    end
  end
end
