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
      @refs.each_with_index.map do |r, i|
        { 'index' => i + 1, 'name' => File.basename(r['source'] || r['path']), 'path' => r['path'], 'roles' => r['roles'], 'crop' => r['crop'] }
      end
    end

    ROLES = %w[ceiling walls floor furniture lighting palette].freeze
    CROPS = { 'left' => [0, 0, 0.5, 1], 'right' => [0.5, 0, 1, 1], 'top' => [0, 0, 1, 0.5], 'bottom' => [0, 0.5, 1, 1],
              'centre' => [0.2, 0.2, 0.8, 0.8] }.freeze

    # One part of a reference photo, saved as its own picture (ImageRep: no extra library): box = [x0, y0, x1, y1] as
    # fractions from the top-left. The written picture is read back and compared with the original at test points,
    # and the pixel order that matches is kept, so the crop is never flipped or colour-swapped.
    def self.crop(path, box)
      x0, y0, x1, y1 = box.map(&:to_f)
      raise ArgumentError, 'crop: fractions with x0 < x1 and y0 < y1 inside 0..1' unless x0 >= 0 && x0 < x1 && x1 <= 1 && y0 >= 0 && y0 < y1 && y1 <= 1

      rep = Sketchup::ImageRep.new(path)
      w = [[((x1 - x0) * rep.width).round, 32].max, 768].min
      h = [[(w * (y1 - y0) * rep.height / ((x1 - x0) * rep.width)).round, 32].max, 1024].min
      # texture UV: v = 0 at the bottom; the box is from the top
      uv = ->(u, v) { [x0 + u * (x1 - x0), (1 - y1) + v * (y1 - y0)] }
      rows = (0...h).map { |j| (0...w).map { |i| rep.color_at_uv(*uv.call((i + 0.5) / w, (j + 0.5) / h)).to_a.first(3) } }
      dir = File.join(Dir.tmpdir, 'ArchitectAI', 'crops')
      FileUtils.mkdir_p(dir)
      out = File.join(dir, "#{File.basename(path, '.*')}_#{box.map { |f| (f.to_f * 100).round }.join('-')}.png")
      tests = [[0.2, 0.2], [0.8, 0.3], [0.5, 0.8]]
      [[false, false], [true, false], [false, true], [true, true]].each do |flip, bgr|
        data = (flip ? rows.reverse : rows).map { |row| row.map { |c| (bgr ? c.reverse : c).pack('C3') }.join }.join
        img = Sketchup::ImageRep.new
        img.set_data(w, h, 24, 0, data)
        img.save_file(out)
        back = Sketchup::ImageRep.new(out)
        ok = tests.all? do |u, v|
          a = back.color_at_uv(u, v).to_a.first(3)
          b = rep.color_at_uv(*uv.call(u, v)).to_a.first(3)
          a.zip(b).all? { |p, q| (p - q).abs <= 24 }
        end
        return out if ok
      end
      raise 'the cropped picture did not match its source at the test points'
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
      piece = sel.size == 1 && sel[0].respond_to?(:definition) && !%w[zone storey house].include?(sel[0].get_attribute(DICT, 'type')) &&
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
      c = world_box(house, zone).center
      floors = House.read(house, 'storeys', []).map { |st| st['name'] }
      { 'room' => r.slice('id', 'type', 'name', 'area_m2', 'storey').merge('height_mm' => height), 'piece' => piece && piece_view(piece),
        'scope' => piece ? 'piece' : wall ? 'wall' : 'room', 'point' => [c.x.to_mm.round, c.y.to_mm.round],
        'floor' => [floors.index(r['storey']) || 0, 0].max }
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

      @refs << { 'path' => path, 'pixels' => pixels_of(path), 'source' => path }
      done.call(true, "Reference #{@refs.size}: #{File.basename(path)}", 'references' => refs_view)
    end

    # args: index (1-based), roles ([] = use the instruction's words), crop (left|right|top|bottom|centre|whole or
    # [x0, y0, x1, y1] fractions from the top-left). A crop makes the image only that part (one object, one detail).
    def self.set_reference(args, &done)
      r = @refs[args['index'].to_i - 1] or return done.call(false, 'No such reference')
      r['roles'] = (args['roles'] & ROLES) if args['roles'].is_a?(Array)
      if args.key?('crop')
        c = args['crop']
        if c.nil? || c == 'whole'
          r['path'] = r['source']
          r['crop'] = nil
        else
          box = CROPS[c] || (c.is_a?(Array) && c.size == 4 ? c : nil) or return done.call(false, 'crop: left, right, top, bottom, centre, whole or [x0, y0, x1, y1]')
          r['path'] = crop(r['source'], box)
          r['crop'] = c
        end
        r['pixels'] = pixels_of(r['path'])
      end
      done.call(true, "Reference #{args['index']}: #{(r['roles'] || []).empty? ? 'roles from your words' : r['roles'].join(', ')}#{r['crop'] ? "; cropped (#{r['crop']})" : ''}",
                'references' => refs_view)
    rescue StandardError => e
      done.call(false, "Reference #{args['index']}: #{e.message}")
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
              'room' => ctx['room'], 'design' => House.read(house, 'design', nil), 'scope' => scope,
              'roles' => @refs.each_with_index.to_h { |r, i| [i.to_s, r['roles']] }.reject { |_, v| v.nil? || v.empty? },
              'rejected' => House.read(house, 'ai_memory', {})['rejected'] || [] }
      folder = house.get_attribute(DICT, 'plan_folder')
      if folder && ctx['point']
        job['plan_folder'] = folder
        job['point'] = ctx['point']
        job['floor'] = ctx['floor'] || 0
      end
      Jobs.run('ai.design', job, label: "AI Design: #{ctx['room']['id']} from #{@refs.size} reference(s)") do |ok, d|
        next done.call(false, d) unless ok

        @last = d.merge('room' => ctx['room'], 'scope' => scope, 'text' => args['text'].to_s, 'floor' => ctx['floor'])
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
                                               'reading' => @last && @last['composition']['reading'], 'design' => House.read(house, 'design', nil),
                                               'last' => @last && { 'composition' => @last['composition'],
                                                                    'alternatives' => @last['alternatives'].map { |a| a.reject { |k, _| k == 'design' } } } } }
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
      when 'reject'
        alt = @last && @last['alternatives'].find { |x| x['key'] == d['key'] }
        mem = House.read(house, 'ai_memory', {})
        (mem['rejected'] ||= []) << { 'room' => ctx.dig('room', 'id'), 'key' => d['key'], 'title' => alt && alt['title'],
                                      'changes' => alt && alt['changes'], 'time' => Time.now.strftime('%Y-%m-%d %H:%M') }
        Builder.operation(model, 'AI Design memory', transparent: true) { house.set_attribute(DICT, 'ai_memory', JSON.generate(mem)) }
        done.call(true, "#{say}: it will not be proposed again for #{ctx.dig('room', 'id')}", d)
      when 'reuse_finish'
        return done.call(false, 'Select a room first') unless ctx['room']

        House.rebuild_room('room_id' => ctx['room']['id'], 'changes' => { d['field'] => d['finish'] }) { |ok, t, data| done.call(ok, "#{say}. #{t}", data) }
      when 'explain', 'suggest', 'consistency'
        done.call(true, "#{say}: #{(d['lines'] || []).join('; ')}", d)
      when 'instruct'
        args = { 'text' => ctx['room'] ? "#{msg} in #{ctx['room']['id']}" : msg, 'ai' => true }
        Actions::PUBLIC['house_instruct'].call(args) { |ok, t, data| done.call(ok, t, data) }
      else
        done.call(true, say || 'Tell me what to change', d)
      end
    end

    # The pieces the references show and the room lacks, added through the drafted plan (a previewed plan version).
    def self.add_pieces(args, &done)
      return done.call(false, 'Design from references first') unless @last && @last['plan_room']

      pieces = Array(args['pieces'] || @last['missing_pieces']) & AIDesign::PIECES
      return done.call(false, 'No pieces to add') if pieces.empty?

      text = pieces.map { |w| "add a #{w}" }.join('; ')
      House.plan_edit({ 'text' => text, 'selected' => @last['plan_room'], 'floor' => @last['floor'] || 0 }, &done)
    end
    PIECES = ['sofa', 'armchair', 'coffee table', 'side table', 'console', 'tv unit', 'desk', 'office chair', 'bed', 'bedside',
              'wardrobe', 'dining table', 'dining chair'].freeze

    # A furniture photo applied to the SELECTED generated piece: same generator, its sizes kept, the photo's forms and
    # materials (arm and leg style, upholstery, frame). A photo of another kind of piece is refused, not forced.
    def self.replace_piece(args, &done)
      house = House.find
      ctx = house && context(house)
      piece = ctx && ctx['piece'] or return done.call(false, 'Select the generated piece to restyle first')
      return done.call(false, 'That piece is a library model: restyle a generated piece, or replace the model file') if piece['library']

      path = args['image_path'] || UI.openpanel('Furniture photo', '', 'Images|*.jpg;*.jpeg;*.png;*.bmp;*.webp||')
      return done.call(false, 'No photo chosen') unless path && File.file?(path)

      Jobs.run('ai.furniture_ref', { 'image_path' => path, 'pixels' => pixels_of(path), 'dims' => {} }, label: 'Read furniture photo (local AI)') do |ok, d|
        next done.call(false, d) unless ok
        next done.call(false, "The photo shows a #{d['spec']['template']}; the selected piece is a #{piece['template']}") if d['spec']['template'] != piece['template']

        keep = %w[width depth height length seat_height seats size mattress_width mattress_length]
        params = d['spec']['params'].reject { |k, _| keep.include?(k) }
        Actions::PUBLIC['update_furniture'].call('params' => params, 'style' => d['spec']['style']) do |ok2, text, data|
          done.call(ok2, ok2 ? "#{text}. Restyled from the photo (sizes kept): #{params.map { |k, v| "#{k} #{v}" }.join(', ')}" : text, data)
        end
      end
    end

    # The selected piece documented: front, side, top and 3D scenes framed on it, and a CSV of its parts (name,
    # material, size) and of its boards (a cutting list: parts no thicker than 40 mm, length x width x thickness).
    def self.piece_sheet(_args, &done)
      house = House.find
      ctx = context(house) if house
      sel = model.selection.to_a
      item = sel.size == 1 && sel[0].respond_to?(:definition) ? sel[0] : nil
      return done.call(false, 'Select one piece of furniture') unless item

      bb = Geom::BoundingBox.new
      (0..7).each { |i| bb.add(model.edit_transform * item.bounds.corner(i)) }
      c = bb.center
      r = bb.diagonal * 1.6
      views = { 'Front' => [0, -1, 0], 'Side' => [1, 0, 0], 'Top' => [0, 0, 1], '3D' => [1, -1, 0.8] }
      name = item.name.to_s.empty? ? item.definition.name : item.name
      model.start_operation('ARCHITECT AI: piece sheet', true)
      views.each do |v, dir|
        eye = c.offset(Geom::Vector3d.new(*dir).normalize, r)
        up = v == 'Top' ? Y_AXIS : Z_AXIS
        model.active_view.camera = Sketchup::Camera.new(eye, c, up, v != '3D')
        page = model.pages.add("Piece - #{name[0, 30]} - #{v}")
        page.use_camera = true
      end
      model.commit_operation
      parts = []
      walk = lambda do |ents, tr|
        ents.each do |e|
          next unless e.respond_to?(:definition)

          t = tr * e.transformation
          kids = e.definition.entities.select { |x| x.respond_to?(:definition) }
          if kids.empty?
            b = e.bounds
            dims = [b.width, b.height, b.depth].map { |x| x.to_mm.round }.sort.reverse
            mat = e.material&.display_name || e.definition.entities.grep(Sketchup::Face).map { |f| f.material&.display_name }.compact.first
            parts << { 'part' => (e.name.to_s.empty? ? e.definition.name : e.name), 'material' => mat.to_s, 'mm' => dims }
          else
            walk.call(e.definition.entities, t)
          end
        end
      end
      walk.call(item.definition.entities, IDENTITY)
      dir = model.path.empty? ? File.join(Dir.tmpdir, 'ArchitectAI') : File.dirname(model.path)
      FileUtils.mkdir_p(dir)
      csv = File.join(dir, "#{name.gsub(/[^\w\- ]/, '_')[0, 40]}_parts.csv")
      File.open(csv, 'w') do |f|
        f.puts 'part,material,length_mm,width_mm,thickness_mm,cutting_list'
        parts.each { |pt| f.puts [pt['part'], pt['material'], *pt['mm'], pt['mm'][2] <= 40 ? 'board' : ''].map { |x| %("#{x.to_s.gsub('"', "'")}") }.join(',') }
      end
      boards = parts.count { |pt| pt['mm'][2] <= 40 }
      done.call(true, "#{name}: 4 scenes (front, side, top, 3D) and #{parts.size} parts (#{boards} boards for the cutting list) in #{csv}",
                'csv' => csv, 'parts' => parts.first(200), 'scenes' => views.keys)
    end

    # Right-click in the model: the AI Design workflow on what is selected (room, wall or piece).
    def self.open_from_selection
      Panel.show('ai')
      Panel.later("AIDesign.status(); var el = document.getElementById('aid-add'); if (el) el.scrollIntoView();")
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
      return nil unless defn&.save_as(file)

      meta = Models.library_meta(item) # W2: spec, generator + version and licence beside the model, to rebuild it later
      File.write("#{file}.ai.json", JSON.pretty_generate(meta)) if meta
      file
    rescue StandardError => e
      warn "ARCHITECT AI save to library: #{e.message}"
      nil
    end
  end

  unless file_loaded?(__FILE__)
    UI.add_context_menu_handler do |menu|
      next unless Sketchup.active_model && House.find

      menu.add_separator
      menu.add_item('ARCHITECT AI: Design from reference images') { AIDesign.open_from_selection }
    end
    file_loaded(__FILE__)
  end
end
