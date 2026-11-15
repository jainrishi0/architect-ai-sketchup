# frozen_string_literal: true

require 'json'

module ArchitectAI
  # AI4: a design request in the owner's own words ("make all bedrooms warm and minimalistic") read by the local model
  # into a design intent, resolved to the library's finishes and concepts, and checked as design-spec edits by the
  # engine (job design.plan, which changes nothing). apply: false returns that plan as a preview (room by room, before and
  # after); apply: true rebuilds the house from the planned design through the same path as concepts and instructions
  # (House.rebuild_all: one undo step, a version in the history). The plan can only hold design-spec fields, so walls,
  # openings, columns and beams cannot move; the rebuild is checked for that afterwards (structure parts kept).
  module DesignNL
    # structural part names (finish parts are named "<what> - <room>", so a name with " - " is never structure); the same
    # rule as the engine's cad_house._structural: wall art, wall lights, rails and panels are dressing, not structure
    STRUCTURE = /\A(Wall|Walls|Column|Beam|Slab|Window|Door|Opening|Partition|Staircase|Stair|Roof|Plinth)\b/.freeze
    NOT_STRUCTURE = /\AWall (art|light|rails|panel)/i.freeze

    def self.preview_text(plan)
      show = lambda do |v|
        v.is_a?(Hash) ? v.map { |k, x| "#{k} #{x.is_a?(Hash) ? x.map { |a, b| "#{a}=#{b}" }.join(',') : Array(x).join(', ')}" }.join('; ') : v
      end
      rows = plan['before_after'].map do |r|
        "#{r['name'] || r['id']}: " + r['changes'].map { |f, c| "#{f.tr('_', ' ')} #{show.call(c['before']) || '-'} -> #{show.call(c['after'])}" }.join(', ')
      end
      extra = []
      extra << "not in the library: #{plan['unresolved'].map { |u| u['phrase'] }.join('; ')}" unless plan['unresolved'].empty?
      extra << "not done: #{plan['unsupported'].map { |u| "#{u['phrase']} (#{u['reason']})" }.join('; ')}" unless plan['unsupported'].empty?
      extra << "refused: #{plan['rejected'].map { |x| x['reason'] }.join('; ')}" unless plan['rejected'].empty?
      extra << "questions: #{plan['questions'].join(' ')}" unless plan['questions'].empty?
      extra << "design rules followed: #{plan['rules'].map { |r| "[#{r['id']}] #{r['title']}" }.join('; ')}" unless (plan['rules'] || []).empty?
      extra << "notes: #{plan['notes'].join('; ')}" unless (plan['notes'] || []).empty?
      [plan['summary'], *rows, *extra].compact.join("\n")
    end

    # Names and counts of the structural parts of a house (walls, openings, columns, beams ...), to prove a rebuild kept them.
    def self.structure(house)
      out = Hash.new(0)
      walk = lambda do |ents|
        ents.each do |e|
          next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

          n = e.respond_to?(:name) ? e.name.to_s : ''
          out[n] += 1 if n =~ STRUCTURE && n !~ NOT_STRUCTURE && !n.include?(' - ')
          walk.call(e.definition.entities) if e.is_a?(Sketchup::Group)
        end
      end
      walk.call(house.entities)
      out
    end

    # {rule id => {severity, count, evidence}} of the checks the house fails now (stored with it at each build).
    def self.failing(house)
      (House.read(house, 'validation', {})['results'] || []).select { |r| r['result'] == 'fail' }
                                                       .to_h { |r| [r['id'], { 'severity' => r['severity'], 'count' => r['count'].to_i, 'evidence' => Array(r['evidence']) }] }
    end

    # Per-room rebuild: when the plan changes ONE room, only that room's zone is replaced (every other part of the house stays
    # exactly as it was), in one undo step, and the new check results and design are stored with the house, so the same QA gate
    # and undo history as a whole-house rebuild apply. done.(ok, text, {parts, ai4, design}).
    def self.rebuild_one(house, design, rid, label, &done)
      plan = House.plan_of(house) or return done.call(false, 'The plan files of this house are missing; build it again from the drawing')
      old = House.zones(house).find { |z| z.get_attribute(DICT, 'room_id') == rid }
      return done.call(false, "No room #{rid} in this house") unless old

      history = House.read(house, 'history', [])
      Jobs.run('house.build', plan.merge('design' => design), label: label) do |ok, d|
        next done.call(false, d) unless ok

        ops = d['operations'].select { |o| (o['path'] || [])[1].is_a?(Hash) && o['path'][1]['room_id'] == rid }
        hist = (history + [{ 'label' => label, 'time' => Time.now.strftime('%Y-%m-%d %H:%M'), 'design' => d['design'] }]).last(House::HISTORY_MAX)
        Builder.apply(Sketchup.active_model, ops, name: label, root: house, erase: [old],
                                                   attributes: { 'design' => JSON.generate(d['design']), 'history' => JSON.generate(hist),
                                                                 'validation' => JSON.generate((d['report'] || {})['validation'] || {}) })
        done.call(true, "#{label}: room #{rid} rebuilt, #{ops.size} parts; the rest of the house is unchanged (Ctrl+Z to undo)",
                  'parts' => ops.size, 'rooms' => d['report']['rooms'], 'design' => d['design'], 'ai4' => d['report']['ai4_rooms'],
                  'history' => House.history_rows(hist))
      end
    end

    # The one room a plan changes (its id), or nil when it changes several: those rebuild the whole house.
    def self.single_room(plan, args)
      return nil if args['per_room'] == false

      ids = (plan['before_after'] || []).map { |r| r['id'] }.uniq
      ids.size == 1 ? ids.first : nil
    end

    # Checks the new design makes worse: failing now and passing before, or failing with more findings than before.
    # [[id, severity, before count, after count, new evidence]]
    def self.worse(qa0, qa1)
      qa1.filter_map do |id, r|
        was = qa0[id]
        next if was && r['count'] <= was['count']

        [id, r['severity'], was ? was['count'] : 0, r['count'], (r['evidence'] - (was ? was['evidence'] : [])).first(3)]
      end
    end

    # The owner's own library, compact (never file contents): furniture the model library files under a kind ({id, name, kind}) and
    # materials ({id, name}). The engine matches the owner's words ("my grey sofa", "my marble") against these names.
    def self.library
      data = Assets.store
      furn = Assets.own_furniture(data).select { |i| i['kind'] }.map { |i| { 'id' => i['id'], 'type' => 'furniture', 'name' => i['name'].to_s[0, 80], 'kind' => i['kind'] } }
      mats = Assets.own_materials(data).map { |i| { 'id' => i['id'], 'type' => 'material', 'name' => i['name'].to_s[0, 80] } }
      (furn + mats).first(400)
    rescue StandardError
      []
    end

    # Library materials a plan names (design.rooms.*.materials) that are not in the model yet: loaded now, so the rebuild
    # finds them (the builder keeps a model material as it is).
    def self.load_library_materials(design)
      names = (design['rooms'] || {}).values.flat_map { |r| (r['materials'] || {}).values }.uniq
      return if names.empty?

      data = Assets.store
      names.each do |n|
        next if Sketchup.active_model.materials[n]

        meta = data['items'].values.find { |m| m.is_a?(Hash) && m['name'] == n && m['model_name'].to_s != 'x' && (m['rgb'] || m['texture'] || m['skm']) }
        Builder.operation(Sketchup.active_model, 'library material') { Assets.own_material(Sketchup.active_model, meta) } if meta
      end
    rescue StandardError => e
      warn "ARCHITECT AI AI4: library materials: #{e.class}: #{e.message}"
    end

    # What the build did with the pieces asked for, from the engine's report (house.build report.ai4_rooms).
    def self.pieces_text(ai4)
      (ai4 || {}).filter_map do |rid, r|
        parts = []
        parts << "added #{r['added'].join(', ')}" if (r['added'] || []).any?
        parts << "refused #{r['refused'].map { |x| "#{x['piece']} (#{x['reason']})" }.join('; ')}" if (r['refused'] || []).any?
        parts << "own models: #{r['use'].map { |k, v| "#{k} -> #{v}" }.join(', ')}" if (r['use'] || {}).any?
        parts << "not applied: #{r['not_applied'].join('; ')}" if (r['not_applied'] || []).any?
        "#{rid}: #{parts.join('; ')}" unless parts.empty?
      end.join("\n")
    end

    def self.run(args, &done)
      house = House.find or return done.call(false, 'Build the house first')
      text = args['text'].to_s.strip
      return done.call(false, 'Say what to change, e.g. "make all bedrooms warm and minimalistic"') if text.empty?

      rooms = House.read(house, 'rooms', []).map { |r| r.slice('id', 'name', 'type') }
      talk = args['new_conversation'] == true ? [] : House.read(house, 'conversation', [])
      job = { 'text' => text, 'design' => House.read(house, 'design', nil), 'rooms' => rooms, 'history' => talk }
      sel_note = nil
      sel = if args.key?('room_id') then args['room_id'] # "this room": the given or the selected one
            else
              begin
                AIDesign.context(house)&.dig('room', 'id')
              rescue StandardError => e
                sel_note = "the selected room could not be read (#{e.class}); 'this room' needs a room named or selected"
                nil
              end
            end
      job['selected'] = sel.to_s if sel
      # materials the owner brought in (Architextures, AmbientCG, Cosmos ...), so "the Architextures oak" can name one
      job['materials'] = Sketchup.active_model.materials.map(&:name).reject { |n| n.start_with?('AI ') || n.empty? }.first(400)
      job['library'] = library
      job['intent'] = args['intent'] if args['intent'].is_a?(Hash) # a reading given (tests, or the owner's edit of it): no model call
      Jobs.run('design.plan', job, label: 'Design request (local AI)') do |ok, d|
        next done.call(false, d) unless ok

        plan = d['plan']
        opts = plan['options'] || []
        lean = ->(p) { p.reject { |k, _| %w[design options].include?(k) } }
        data = { 'intent' => d['intent'], 'plan' => lean.call(plan), 'options' => opts.map { |o| o.reject { |k, _| k == 'options' } }, 'model' => d['model'], 'warnings' => (d['warnings'] || []) + [sel_note].compact }
        unless args['apply'] == true
          more = opts.each_with_index.map { |o, i| "\nOption #{i + 1}: #{o['name']} - #{o['description']}\n#{preview_text(o)}" }.join
          tail = opts.empty? ? '' : "\n(apply with option: 1..#{opts.size} and this intent, or with no option for the first plan)"
          next done.call(true, "Preview (nothing changed yet):\n#{preview_text(plan)}#{more}#{tail}", data)
        end
        if args['option'].to_i.positive? # one of the options shown in the preview (same intent: the same plans again)
          plan = opts[args['option'].to_i - 1] or next done.call(false, "No option #{args['option']}: this request gave #{opts.size}", data)
        end
        next done.call(false, "Nothing to change: #{preview_text(plan)}", data) if plan['edits'].empty?

        before = structure(house)
        qa0 = failing(house)
        load_library_materials(plan['design'])
        one = single_room(plan, args)
        rebuild = one ? ->(&blk) { rebuild_one(house, plan['design'], one, "Design: #{text[0, 40]}", &blk) } : ->(&blk) { House.rebuild_all(house, plan['design'], "Design: #{text[0, 40]}", &blk) }
        rebuild.call do |ok2, msg, built|
          next done.call(false, msg, data) unless ok2

          after = (h = House.find) ? structure(h) : {}
          moved = (before.keys | after.keys).reject { |k| before[k] == after[k] }
          if moved.any? # the design spec cannot move structure; if a rebuild ever does, it is undone, not kept
            Sketchup.undo
            next done.call(false, "Refused and undone: the rebuild changed structure (#{moved.first(6).map { |k| "#{k} #{before[k]} -> #{after[k]}" }.join(', ')})", data)
          end
          qa1 = h ? failing(h) : {}
          got = worse(qa0, qa1)
          errors = got.select { |_, sev, *| sev == 'error' }
          if errors.any? # an error-level check fails where it passed, or fails more: the design is not kept (the Check tab says why)
            Sketchup.undo
            why = errors.map { |id, _, a, b, ev| "#{id} #{a} -> #{b} finding(s)#{ev.empty? ? '' : ": #{ev.join('; ')[0, 200]}"}" }
            next done.call(false, "Refused and undone: the new design makes checks worse (#{why.join(' | ')})", data.merge('new_errors' => errors.map(&:first)))
          end
          turn = { 'said' => text, 'applied' => plan['before_after'].map { |r| "#{r['id']}: #{r['changes'].keys.join(', ')}" } }
          Builder.operation(Sketchup.active_model, 'conversation', transparent: true) do # "it", "that room" next time mean these rooms
            h.set_attribute(DICT, 'conversation', JSON.generate((talk + [turn]).last(House::CONVERSATION_MAX)))
          end
          new_warn = got.map(&:first)
          warn = got.empty? ? '' : "\nCheck warnings that got worse: #{got.map { |id, _, a, b, _| "#{id} #{a} -> #{b}" }.join(', ')} (see Check)."
          pieces = pieces_text((built || {})['ai4'])
          done.call(true, "#{msg}\n#{preview_text(plan)}#{pieces.empty? ? '' : "\nPieces: #{pieces}"}\nStructure unchanged (#{before.values.sum} parts).#{warn}",
                    (built || {}).merge(data).merge('structure' => before, 'new_warnings' => new_warn))
        end
      end
    end
  end

  module Actions
    def self.house_design(args, &done)
      guard(done) { DesignNL.run(args, &done) }
    end
  end
end
