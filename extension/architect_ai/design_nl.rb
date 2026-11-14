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
    # structural part names (finish parts are named "<what> - <room>", so a name with " - " is never structure)
    STRUCTURE = /\A(Wall|Walls|Column|Beam|Slab|Window|Door|Opening|Partition|Staircase|Stair|Roof|Plinth)\b/.freeze

    def self.preview_text(plan)
      rows = plan['before_after'].map do |r|
        "#{r['name'] || r['id']}: " + r['changes'].map { |f, c| "#{f.tr('_', ' ')} #{c['before'] || '-'} -> #{c['after']}" }.join(', ')
      end
      extra = []
      extra << "not in the library: #{plan['unresolved'].map { |u| u['phrase'] }.join('; ')}" unless plan['unresolved'].empty?
      extra << "not built yet: #{plan['unsupported'].map { |u| u['phrase'] }.join('; ')}" unless plan['unsupported'].empty?
      extra << "refused: #{plan['rejected'].map { |x| x['reason'] }.join('; ')}" unless plan['rejected'].empty?
      extra << "questions: #{plan['questions'].join(' ')}" unless plan['questions'].empty?
      [plan['summary'], *rows, *extra].compact.join("\n")
    end

    # Names and counts of the structural parts of a house (walls, openings, columns, beams ...), to prove a rebuild kept them.
    def self.structure(house)
      out = Hash.new(0)
      walk = lambda do |ents|
        ents.each do |e|
          next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

          n = e.respond_to?(:name) ? e.name.to_s : ''
          out[n] += 1 if n =~ STRUCTURE && !n.include?(' - ')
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

    # Checks the new design makes worse: failing now and passing before, or failing with more findings than before.
    # [[id, severity, before count, after count, new evidence]]
    def self.worse(qa0, qa1)
      qa1.filter_map do |id, r|
        was = qa0[id]
        next if was && r['count'] <= was['count']

        [id, r['severity'], was ? was['count'] : 0, r['count'], (r['evidence'] - (was ? was['evidence'] : [])).first(3)]
      end
    end

    def self.run(args, &done)
      house = House.find or return done.call(false, 'Build the house first')
      text = args['text'].to_s.strip
      return done.call(false, 'Say what to change, e.g. "make all bedrooms warm and minimalistic"') if text.empty?

      rooms = House.read(house, 'rooms', []).map { |r| r.slice('id', 'name', 'type') }
      talk = args['new_conversation'] == true ? [] : House.read(house, 'conversation', [])
      job = { 'text' => text, 'design' => House.read(house, 'design', nil), 'rooms' => rooms, 'history' => talk }
      sel = args.key?('room_id') ? args['room_id'] : (AIDesign.context(house) rescue nil)&.dig('room', 'id') # "this room": the selected one
      job['selected'] = sel.to_s if sel
      job['intent'] = args['intent'] if args['intent'].is_a?(Hash) # a reading given (tests, or the owner's edit of it): no model call
      Jobs.run('design.plan', job, label: 'Design request (local AI)') do |ok, d|
        next done.call(false, d) unless ok

        plan = d['plan']
        data = { 'intent' => d['intent'], 'plan' => plan.reject { |k, _| k == 'design' }, 'model' => d['model'], 'warnings' => d['warnings'] }
        next done.call(true, "Preview (nothing changed yet):\n#{preview_text(plan)}", data) unless args['apply'] == true
        next done.call(false, "Nothing to change: #{preview_text(plan)}", data) if plan['edits'].empty?

        before = structure(house)
        qa0 = failing(house)
        House.rebuild_all(house, plan['design'], "Design: #{text[0, 40]}") do |ok2, msg, built|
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
          done.call(true, "#{msg}\n#{preview_text(plan)}\nStructure unchanged (#{before.values.sum} parts).#{warn}",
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
