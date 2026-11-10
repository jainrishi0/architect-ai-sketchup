# frozen_string_literal: true

require 'json'
require 'fileutils'

module ArchitectAI
  # AI5: AI Design. Select a room, a wall or a piece of furniture in the house, add one or more reference photos, say
  # what you want ("ceiling from the first, panelling from the second"), compare three alternatives (closest, adapted
  # to this room, creative), build one; or, from a furniture photo, build that piece once its sizes are confirmed.
  # The engine reads and composes (engine/architect_engine/ai_design.py); SketchUp builds through the existing,
  # validated paths (rebuild one room, the furniture generator). Photos stay on this computer (Ollama is local).
  module AIDesign
    MAX_REFS = 8
    @refs = [] # [{ 'path', 'pixels' }] for the current design session
    @last = nil # the last composition: { 'room', 'alternatives', 'reading', ... }
    @history = []

    def self.model = Sketchup.active_model

    def self.refs_view
      @refs.each_with_index.map { |r, i| { 'index' => i + 1, 'name' => File.basename(r['path']), 'path' => r['path'] } }
    end

    # The room (and scope) the selection is in: the zone group in the active path or selection, else the zone whose
    # footprint holds the selection's centre. A selected wall narrows the scope to the walls; a selected piece of
    # furniture is returned as the piece.
    def self.context(house = House.find)
      return nil unless house

      rooms = House.read(house, 'rooms', [])
      zones = House.zones(house)
      # the whole house (or a whole floor) selected says nothing about a room
      sel = model.selection.to_a.reject { |e| e.respond_to?(:get_attribute) && %w[house storey].include?(e.get_attribute(DICT, 'type')) }
      path = (model.active_path || [])
      zone = (path + sel).find { |e| e.respond_to?(:get_attribute) && e.get_attribute(DICT, 'type') == 'zone' }
      piece = sel.size == 1 && sel[0].respond_to?(:definition) && sel[0].get_attribute(DICT, 'type').nil? &&
              (sel[0].get_attribute(DICT, 'spec') || sel[0].get_attribute(DICT, 'role') == 'library model') ? sel[0] : nil
      wall = sel.size == 1 && sel[0].respond_to?(:name) && sel[0].name.to_s.start_with?('Walls -')
      unless zone || sel.empty?
        bb = Geom::BoundingBox.new
        sel.each { |e| bb.add(e.bounds) }
        c = model.edit_transform * bb.center
        zone = zones.select { |z| contains?(house, z, c) }.min_by { |z| z.bounds.width * z.bounds.height }
        zone ||= zones.min_by { |z| world_box(house, z).center.distance(c) } if wall
      end
      return { 'room' => nil, 'piece' => piece && piece_view(piece), 'scope' => 'none' } unless zone

      rid = zone.get_attribute(DICT, 'room_id')
      r = rooms.find { |x| x['id'] == rid } || { 'id' => rid }
      height = (JSON.parse(File.read(house.get_attribute(DICT, 'profile_path')))['wall_height'] rescue 3000)
      { 'room' => r.slice('id', 'type', 'name', 'area_m2', 'storey').merge('height_mm' => height), 'piece' => piece && piece_view(piece),
        'scope' => piece ? 'piece' : wall ? 'wall' : 'room' }
    end

    def self.world_box(house, zone)
      t = house.transformation * zone.parent.instances.first.transformation rescue house.transformation
      bb = Geom::BoundingBox.new
      (0..7).each { |i| bb.add(t * zone.bounds.corner(i)) }
      bb
    end

    def self.contains?(house, zone, pt)
      b = world_box(house, zone)
      pt.x.between?(b.min.x, b.max.x) && pt.y.between?(b.min.y, b.max.y) && pt.z.between?(b.min.z - 100.mm, b.max.z + 100.mm)
    end

    def self.piece_view(e)
      spec = (JSON.parse(e.get_attribute(DICT, 'spec')) rescue nil)
      { 'entity' => e.entityID, 'name' => e.name.to_s.empty? ? e.definition.name : e.name, 'template' => spec && spec['template'],
        'library' => e.get_attribute(DICT, 'role') == 'library model' }
    end

    def self.pixels_of(path)
      rep = Sketchup::ImageRep.new(path)
      (0...60).flat_map { |j| (0...80).map { |i| rep.color_at_uv((i + 0.5) / 80, (j + 0.5) / 60).to_a.first(3) } }
    end

    # ---- references --------------------------------------------------------------------------------------------------
    def self.add_reference(args, &done)
      return done.call(false, "Up to #{MAX_REFS} references") if @refs.size >= MAX_REFS

      path = args['image_path'] || UI.openpanel('Reference photo', '', 'Images|*.jpg;*.jpeg;*.png;*.bmp;*.webp||')
      return done.call(false, 'No photo chosen') unless path && File.file?(path)

      @refs << { 'path' => path, 'pixels' => pixels_of(path) }
      done.call(true, "Reference #{@refs.size}: #{File.basename(path)}", 'references' => refs_view)
    end

    def self.clear_references(_args, &done)
      @refs = []
      @last = nil
      @history = []
      done.call(true, 'References cleared', 'references' => [])
    end

    def self.status(_args, &done)
      house = House.find
      ctx = house && context(house)
      done.call(true, ctx && ctx['room'] ? "Selected: #{ctx['room']['name'] || ctx['room']['id']} (#{ctx['scope']})" : 'Select a room, a wall or a piece in the house',
                'context' => ctx, 'references' => refs_view, 'memory' => house ? House.read(house, 'ai_memory', {}) : {})
    end

    # ---- design from the references ---------------------------------------------------------------------------------
    def self.design(args, &done)
      house = House.find or return done.call(false, 'Build the house first')
      ctx = context(house)
      return done.call(false, 'Select a room (or a wall in it) in the house first') unless ctx && ctx['room']
      return done.call(false, 'Add at least one reference photo') if @refs.empty?

      scope = args['scope'] || (ctx['scope'] == 'wall' ? 'wall' : 'room')
      job = { 'images' => @refs.map { |r| r['path'] }, 'pixels' => @refs.map { |r| r['pixels'] }, 'text' => args['text'].to_s,
              'room' => ctx['room'], 'design' => House.read(house, 'design', nil), 'scope' => scope }
      Jobs.run('ai.design', job, label: "AI Design: #{ctx['room']['id']} from #{@refs.size} reference(s)") do |ok, d|
        next done.call(false, d) unless ok

        @last = d.merge('room' => ctx['room'], 'scope' => scope, 'text' => args['text'].to_s)
        src = d['composition']['sources'].map { |k, v| "#{k} from image #{v}" }.join(', ')
        extra = (d['composition']['conflicts'] + d['composition']['notes']).join('; ')
        done.call(true, "Three alternatives for #{ctx['room']['name'] || ctx['room']['id']} (#{scope}): #{src}#{extra.empty? ? '' : ". #{extra}"}",
                  d.merge('context' => ctx))
      end
    end

    # Build alternative key (A / B / C) in the selected room only (one undo step), and remember it as approved.
    def self.apply(args, &done)
      house = House.find or return done.call(false, 'Build the house first')
      return done.call(false, 'Design from references first') unless @last

      alt = @last['alternatives'].find { |a| a['key'] == args['key'].to_s.upcase } or return done.call(false, 'No such alternative')
      rid = @last['room']['id']
      return done.call(false, "Alternative #{alt['key']} changes nothing in #{rid}") if alt['changes'].empty?

      House.rebuild_room('room_id' => rid, 'changes' => alt['changes']) do |ok, text, data|
        remember(house, rid, alt) if ok
        done.call(ok, ok ? "#{text}. Alternative #{alt['key']} (#{alt['title']}): #{alt['applied'].join('; ')}" : text, data)
      end
    end

    def self.remember(house, rid, alt)
      mem = House.read(house, 'ai_memory', {})
      mem['rooms'] ||= {}
      mem['rooms'][rid] = { 'changes' => alt['changes'], 'title' => alt['title'], 'references' => @refs.map { |r| File.basename(r['path']) },
                            'time' => Time.now.strftime('%Y-%m-%d %H:%M') }
      mem['finishes'] = (mem['finishes'] || []) | alt['changes'].values_at('floor', 'walls').compact
      Builder.operation(model, 'AI Design memory', transparent: true) { house.set_attribute(DICT, 'ai_memory', JSON.generate(mem)) }
    end

    # The same approved design in other rooms (design memory): one rebuild of the house, one undo step.
    def self.copy_to(house, from, rooms, &done)
      mem = House.read(house, 'ai_memory', {})
      src = (mem['rooms'] || {})[from] or return done.call(false, "No approved AI Design for #{from} yet: build an alternative first")

      design = House.read(house, 'design', nil) || {}
      design['rooms'] ||= {}
      rooms.each { |r| design['rooms'][r] = (design['rooms'][r] || {}).merge(src['changes']) }
      House.rebuild_all(house, design, "AI Design: #{from} design in #{rooms.join(', ')}", &done)
    end

    # ---- the mini assistant ------------------------------------------------------------------------------------------
    def self.assistant(args, &done)
      house = House.find or return done.call(false, 'Build the house first')
      ctx = context(house) || {}
      # building an alternative replaces the room (the selection goes with it): the session's room stays the context
      ctx = ctx.merge('room' => @last['room'], 'scope' => @last['scope']) if ctx['room'].nil? && @last
      msg = args['message'].to_s
      job = { 'message' => msg, 'context' => { 'room' => ctx['room'], 'piece' => ctx['piece'], 'references' => @refs.map { |_| {} },
                                               'rooms' => House.read(house, 'rooms', []), 'memory' => House.read(house, 'ai_memory', {}),
                                               'reading' => @last && @last['composition']['reading'] } }
      Jobs.run('ai.assistant', job, label: 'AI Design assistant') do |ok, d|
        next done.call(false, d) unless ok

        @history = (@history + [{ 'user' => msg, 'action' => d['action'] }]).last(12)
        run_action(house, ctx, d, msg, &done)
      end
    end

    def self.run_action(house, ctx, d, msg, &done)
      say = d['say'] || d['question'] || d['why']
      case d['action']
      when 'roles', 'alternatives', 'scope'
        text = d['action'] == 'roles' ? msg : (@last && @last['text']).to_s
        design({ 'text' => text, 'scope' => d['scope'] }) { |ok, t, data| done.call(ok, "#{say}. #{t}", data) }
      when 'apply'
        apply('key' => d['key']) { |ok, t, data| done.call(ok, say ? "#{say}. #{t}" : t, data) }
      when 'restyle'
        return done.call(false, 'Design from references first, then restyle it') unless @last && ctx['room']

        Jobs.run('ai.design', { 'reading' => @last['composition']['reading'], 'edit' => d['edit'], 'room' => ctx['room'],
                                'palette' => @last['composition']['palette'],
                                'design' => House.read(house, 'design', nil), 'scope' => @last['scope'] }, label: 'AI Design: restyle') do |ok, r|
          next done.call(false, r) unless ok

          @last = @last.merge(r)
          done.call(true, "#{d['why']}: three alternatives updated", r.merge('context' => ctx))
        end
      when 'copy_to'
        copy_to(house, ctx.dig('room', 'id'), d['rooms']) { |ok, t, data| done.call(ok, "#{say}. #{t}", data) }
      when 'furniture'
        return done.call(false, 'Select the piece of furniture first') unless ctx['piece']
        return done.call(false, 'That piece is a library model: its sizes come from the file; a generated piece can be resized') if ctx.dig('piece', 'library')

        Actions::PUBLIC['update_furniture'].call('params' => d['params'] || {}) { |ok, t, data| done.call(ok, "#{say}. #{t}", data) }
      when 'instruct'
        args = { 'text' => ctx['room'] ? "#{msg} in #{ctx['room']['id']}" : msg, 'ai' => true }
        Actions::PUBLIC['house_instruct'].call(args) { |ok, t, data| done.call(ok, t, data) }
      else
        done.call(true, say || 'Tell me what to change', d)
      end
    end

    # ---- a furniture photo: the piece itself, once its sizes are known ----------------------------------------------
    # args: image_path (else a file dialog), dims ({width: 2100, ...}), save (true: also into the model library).
    def self.furniture(args, &done)
      path = args['image_path'] || @refs.last&.fetch('path') || UI.openpanel('Furniture photo', '', 'Images|*.jpg;*.jpeg;*.png;*.bmp;*.webp||')
      return done.call(false, 'No photo chosen') unless path && File.file?(path)

      job = { 'image_path' => path, 'pixels' => pixels_of(path), 'dims' => args['dims'] || {} }
      Jobs.run('ai.furniture_ref', job, label: 'Read furniture photo (local AI)') do |ok, d|
        next done.call(false, d) unless ok

        r = d['reading']
        seen = [r['style'], r['arm'] && "#{r['arm']} arms", r['legs'] && "#{r['legs']} legs", r['material'], r['tone']].compact.join(', ')
        unless d['needs'].empty?
          q = d['needs'].map { |n| "#{n['label']}#{n['suggested'] ? " (standard: #{n['suggested']})" : ''}" }.join(', ')
          next done.call(true, "A #{d['template_name'].downcase} (#{seen}). Its sizes cannot be measured from a photo: please confirm #{q}",
                         d.merge('image_path' => path, 'ask' => true))
        end
        s = d['spec']
        Actions::PUBLIC['design_furniture'].call('template' => s['template'], 'params' => s['params'], 'style' => s['style'], 'lod' => 2) do |ok2, text, data|
          next done.call(false, text) unless ok2

          saved = args['save'] == true ? save_to_library(data, s) : nil
          note = s['notes'].empty? ? '' : "; #{s['notes'].join('; ')}"
          done.call(true, "#{text}. From the photo: #{r['piece']}, #{seen}; sizes as you confirmed#{note}#{saved ? "; saved to the model library: #{saved}" : ''}",
                    (data || {}).merge('reading' => r, 'spec' => s, 'saved' => saved))
        end
      end
    end

    # The generated piece as a library model (one .skp in its kind's folder): later house builds can place it.
    def self.save_to_library(data, spec)
      item = model.entities.find { |e| e.entityID == data['entity'] } or return nil
      kind = { 'sofa_straight' => 'sofa', 'dining_table' => 'dining_table', 'coffee_table' => 'coffee_table' }[spec['template']] || spec['template']
      return nil unless Models::KINDS.include?(kind)

      dir = File.join(Models.root, kind)
      FileUtils.mkdir_p(dir)
      file = File.join(dir, "ai5_#{kind}_#{Time.now.strftime('%Y%m%d_%H%M%S')}.skp")
      defn = item.respond_to?(:definition) ? item.definition : nil
      defn&.save_as(file) ? file : nil
    rescue StandardError => e
      warn "ARCHITECT AI save to library: #{e.message}"
      nil
    end
  end
end
