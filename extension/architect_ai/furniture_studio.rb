autoload :CSV, 'csv' # read on first use, not at every SketchUp start
require 'json'

module ArchitectAI
  # Furniture Studio actions (F3). Furniture is designed by the engine and built as nested components;
  # each item keeps its spec and schedule as attributes so it can be inspected, edited and scheduled later.
  module Actions
    STUDIO_LENGTHS = %w[width depth height length diameter return_length seat_height back_height arm_height leg_height
                        mattress_width mattress_length mattress_thickness headboard_height mount_height seat_width
                        seat_depth].freeze

    def self.furniture_catalog(_args, &done)
      Bridge.get('/v1/furniture2/catalog') { |ok, d| done.call(ok, ok ? "#{d['templates'].size} furniture types" : d, d) }
    end

    def self.furniture?(e)
      e.is_a?(Sketchup::Group) && e.valid? && e.get_attribute(DICT, 'type') == 'furniture'
    end

    # The selected item; if nothing furniture-like is selected, the item the Studio made last (args['entity']).
    def self.selected_furniture(args = {})
      e = model.selection.find { |s| furniture?(s) }
      return e if e

      id = args['entity'] && args['entity'].to_i
      found = id && furniture_items.find { |g| g.entityID == id }
      found if found && furniture?(found)
    end

    # Text fields may carry units ("2.1 m", "7'"); numbers and choices pass through. Empty = use style/standard.
    def self.studio_params(args)
      params = {}
      (args['params'] || {}).each do |k, v|
        next if v.nil? || (v.is_a?(String) && v.strip.empty?)

        params[k] = if STUDIO_LENGTHS.include?(k) && v.is_a?(String)
                      Units.parse(v, k.tr('_', ' ').capitalize).to_mm
                    elsif v.is_a?(String) && v =~ /\A\d+\z/
                      v.to_i
                    else
                      v
                    end
      end
      (args['finishes'] || {}).each { |role, fid| params["material_#{role}"] = fid unless fid.to_s.empty? }
      params
    end

    # Spec for the panel: lengths shown in the project unit, every value with its source.
    def self.spec_view(spec)
      rows = spec['params'].map do |k, p|
        v = p['value']
        shown = STUDIO_LENGTHS.include?(k) && v.is_a?(Numeric) ? Units.length(v) : v.to_s
        { 'key' => k, 'value' => shown, 'source' => p['source'], 'note' => p['note'] }
      end
      { 'rows' => rows, 'assumptions' => spec['assumptions'], 'style' => spec['style'], 'lod' => spec['lod'],
        'standards' => spec['standards'] }
    end

    # at: a point, or a full transformation (keeps the rotation of an item placed in a room); into: parent group
    def self.place_furniture(d, at, replacing = nil, into = nil)
      item = Builder.apply(model, [{ 'op' => 'furniture', 'tree' => d['tree'] }], name: d['name'], at: at, into: into,
                           attributes: { 'type' => 'furniture', 'template' => d['template'], 'status' => d['status'],
                                         'spec' => JSON.generate(d['spec']), 'schedule' => JSON.generate(d['schedule']),
                                         'generator_version' => d['generator_version'].to_s })
      if replacing&.valid?
        Builder.operation(model, 'Replace furniture', transparent: true) { replacing.erase! } # merged: one undo step
      end
      item
    end

    def self.furniture_job(args, kind, &block)
      params = begin
        studio_params(args)
      rescue ArgumentError => e
        return block.call(false, e.message)
      end
      job = { 'template' => args['template'], 'params' => params, 'lod' => (args['lod'] || 2).to_i,
              'style' => args['style'].to_s.empty? ? nil : args['style'], 'count' => (args['count'] || 3).to_i }
      Jobs.run(kind, job, label: kind == 'furniture.variations' ? 'Design variations' : 'Design furniture', &block)
    end

    # AI8: a piece from a text brief ("a 2400 wide, 600 deep, 2700 high wardrobe with three shutters, two drawers..."):
    # the engine reads it, asks what is critical, offers alternatives; the chosen one (default the first) is placed with
    # its exploded view beside it, and the questions and assumptions come back for the panel.
    def self.furniture_brief(args, &done)
      text = args['text'].to_s.strip
      return done.call(false, 'Describe the piece (for example: a 1800 mm wide wardrobe with two drawers)') if text.empty?

      Jobs.run('furniture.brief', { 'text' => text }, label: 'Furniture from a brief') do |ok, d|
        next done.call(false, d) unless ok

        alts = d['alternatives'] || []
        next done.call(false, "No design: #{(d['refused'] || []).map { |r| r['why'] }.join('; ')}") if alts.empty?

        alt = alts[[args['choice'].to_i, alts.size - 1].min]
        guard(done) do
          at = free_origin
          name = "#{d['template'].tr('_', ' ').capitalize} (brief)"
          item = place_furniture({ 'tree' => alt['tree'], 'name' => name, 'template' => d['template'], 'status' => 'from a brief: awaiting approval',
                                   'spec' => alt['spec'], 'schedule' => alt['schedule'] }, at)
          w = alt['size_mm'][0].to_f
          exploded = Builder.apply(model, [{ 'op' => 'furniture', 'tree' => alt['exploded'] }], name: "#{name} - exploded view",
                                   at: at.offset(X_AXIS, (w * 1.6 + 1000).mm), attributes: { 'type' => 'drawing', 'of' => item.persistent_id.to_s })
          model.selection.clear
          model.selection.add(item)
          hw = (alt['joinery'] || {})['hardware'] || {}
          done.call(true, "#{alt['label']}: #{alt['parts']} parts, #{(alt['joinery'] || {})['joints'].to_a.size} joints " \
                          "(#{hw.map { |k, v| "#{v} x #{k}" }.join(', ')}); exploded view beside it",
                    'questions' => d['questions'], 'assumptions' => d['assumptions'], 'said' => d['said'],
                    'alternatives' => alts.map { |a| a['label'] }, 'chosen' => alt['label'], 'joinery' => alt['joinery'],
                    'item' => item.persistent_id, 'exploded' => exploded&.persistent_id)
        end
      end
    end

    def self.design_furniture(args, &done)
      furniture_job(args, 'furniture.generate') do |ok, d|
        next done.call(false, d) unless ok

        guard(done) do
          at = args['at'] ? Geom::Point3d.new(*args['at'].map(&:mm)) : free_origin
          item = place_furniture(d, at)
          model.selection.clear
          model.selection.add(item)
          size = d['size_mm'].map { |v| Units.length(v) }.join(' × ')
          done.call(true, "#{d['name']} (#{size}, LOD #{d['spec']['lod']}, #{d['faces']} faces) — #{d['status']}",
                    d.merge('tree' => nil, 'entity' => item.entityID, 'spec_view' => spec_view(d['spec'])))
        end
      end
    end

    def self.furniture_variations(args, &done)
      furniture_job(args, 'furniture.variations') do |ok, d|
        next done.call(false, d) unless ok

        guard(done) do
          d['variations'].each { |v| place_furniture(v, free_origin) } # side by side, never overlapping
          names = d['variations'].map do |v|
            styled = v['spec']['params'].select { |_, p| p['source'] == 'style' }.map { |k, p| "#{k.sub('material_', '')} #{p['value']}" }
            "#{v['variant']}: #{v['name']} (#{styled.first(4).join(', ')})"
          end
          done.call(true, "#{names.size} variations built side by side — #{names.join('; ')}", 'count' => names.size)
        end
      end
    end

    # Load the selected item back into the Studio (only values YOU set come back as inputs).
    def self.furniture_selected(args, &done)
      item = selected_furniture(args) or return done.call(false, 'Select an ARCHITECT AI furniture item first')
      spec = JSON.parse(item.get_attribute(DICT, 'spec'))
      user = spec['params'].select { |_, p| p['source'] == 'user' }.to_h do |k, p|
        [k, STUDIO_LENGTHS.include?(k) && p['value'].is_a?(Numeric) ? Units.length(p['value']) : p['value']]
      end
      done.call(true, "Loaded #{item.name}", 'template' => spec['template'], 'user' => user, 'style' => spec['style'],
                                             'lod' => spec['lod'], 'spec_view' => spec_view(spec))
    end

    def self.update_furniture(args, &done)
      item = selected_furniture(args) or return done.call(false, 'Select the furniture item to update')
      old = JSON.parse(item.get_attribute(DICT, 'spec'))
      keep = old['params'].select { |_, p| p['source'] == 'user' }.transform_values { |p| p['value'] }
      args = args.merge('template' => old['template'], 'params' => keep.merge(args['params'] || {}))
      placement = item.transformation # full transformation: position AND rotation inside its room
      parent = item.parent.is_a?(Sketchup::ComponentDefinition) ? item.parent.instances.first : nil
      furniture_job(args, 'furniture.generate') do |ok, d|
        next done.call(false, d) unless ok
        next done.call(false, 'The item was deleted meanwhile; nothing changed') unless item.valid?

        guard(done) do
          fresh = place_furniture(d, placement, item, parent)
          model.selection.clear
          model.selection.add(fresh) if model.active_entities.include?(fresh) # selectable only in the open context
          done.call(true, "Updated #{d['name']} in place (one Ctrl+Z restores the previous version)",
                    'spec_view' => spec_view(d['spec']), 'entity' => fresh.entityID)
        end
      end
    end

    # every furniture item, also those inside rooms (room > Interior group > item); never inside an item
    def self.furniture_items(ents = model.entities, out = [])
      ents.grep(Sketchup::Group).each { |g| furniture?(g) ? out << g : furniture_items(g.entities, out) }
      out
    end

    # Project furniture schedule: per item lines, combined board materials, hardware, upholstery.
    def self.furniture_schedule(_args, &done)
      items = furniture_items
      return done.call(false, 'No ARCHITECT AI furniture in this model yet') if items.empty?

      rows, hardware, mats = [], Hash.new(0), Hash.new { |h, k| h[k] = { area: 0.0, edge: 0.0 } }
      foam = fabric = 0.0
      items.each do |g|
        s = (JSON.parse(g.get_attribute(DICT, 'schedule').to_s) rescue nil)
        next unless s.is_a?(Hash) # a piece with no stored schedule (a house build's furniture) is skipped, never a TypeError

        (s['cutting_list'] || []).each do |b|
          rows << ['Board', g.name, b['part'], b['material'], Units.length(b['thickness_mm']), Units.length(b['length_mm']),
                   Units.length(b['width_mm']), b['qty'], 'fabrication']
          m = mats[[b['material'], b['thickness_mm']]]
          m[:area] += b['length_mm'] * b['width_mm'] * b['qty'] / 1e6
          m[:edge] += (b['edge_band_visible_m'] + b['edge_band_hidden_m']) * b['qty']
        end
        (s['hardware'] || []).each { |h| hardware[[h['item'], h['basis'], h['modelled'] ? 'modelled in 3D' : 'schedule only (not modelled)']] += h['qty'] }
        if (u = s['upholstery'])
          foam += u['foam_m3']
          fabric += u['fabric_m2']
        end
      end
      mats.each do |(mat, t), v|
        a, au = Units.area(model, v[:area])
        rows << ['Material', 'All items', "#{mat}, #{Units.length(t)}", "#{a.round(2)} #{au} board", '', '', '', '', 'fabrication']
        rows << ['Edge band', 'All items', mat, "#{v[:edge].round(2)} m", '', '', '', '', 'fabrication']
      end
      hardware.each { |(item, basis, geo), q| rows << ['Hardware', 'All items', item, geo, '', '', '', q, basis] }
      if fabric.positive?
        fa, fu = Units.area(model, fabric)
        fv, vu = Units.volume(model, foam)
        rows << ['Upholstery', 'All items', 'Fabric (surface + cutting allowance)', "#{fa.round(2)} #{fu}", '', '', '', '', 'estimate']
        rows << ['Upholstery', 'All items', 'Foam', "#{fv.round(3)} #{vu}", '', '', '', '', 'estimate']
      end
      @last_furniture_schedule = rows
      done.call(true, "Furniture schedule: #{items.size} items, #{rows.size} lines (fabrication-ready and estimated marked)",
                'rows' => rows, 'items' => items.size)
    end

    # W1: every role=cabinet instance of a Studio item (kitchen runs, TV units, bookcases and the library's casework all build theirs
    # with the one cabinet builder). Manufacturing reads the inner cabinet, never the item root that a room may rotate.
    def self.cabinets(item)
      out = []
      walk = lambda do |ents|
        ents.each do |x|
          next unless x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance)
          next if x.get_attribute('ai_part', 'part')

          x.get_attribute(DICT, 'role') == 'cabinet' ? out << x : walk.call(x.definition.entities)
        end
      end
      walk.call(item.entities)
      out
    end

    # Never C:. Beside the saved model (when it is not on C:), else A:\SKETCHUP\ArchitectAI_exports.
    def self.manufacturing_dir(item)
      stamp = item.name.to_s.gsub(/[^A-Za-z0-9]+/, '_')[0, 40]
      here = model.path.to_s.empty? ? nil : File.dirname(model.path)
      base = here && !here.upcase.start_with?('C:') ? File.join(here, 'ArchitectAI_manufacturing') : 'A:/SKETCHUP/ArchitectAI_exports/manufacturing'
      base = 'A:/SKETCHUP/ArchitectAI_exports/manufacturing' unless File.directory?(File.dirname(base)) # UNC or unreachable folder
      return nil if base.upcase.start_with?('C:') || !File.directory?(base[0, 3])

      File.join(base, "#{stamp}_#{item.persistent_id}")
    end

    # The piece's shop data: machine, nest, band and write a DXF per panel for every cabinet in it. A piece built at LOD 1 has no hinges
    # or drawer boxes to machine: it is rebuilt at LOD 2 first (one undo step, as an update).
    def self.furniture_manufacturing(args, &done)
      item = selected_furniture(args) or return done.call(false, 'Select an ARCHITECT AI furniture item first')
      raw = item.get_attribute(DICT, 'spec').to_s
      return done.call(false, 'Only Furniture Studio pieces can be manufactured') if raw.empty?

      spec = JSON.parse(raw) rescue {}
      if spec['lod'].to_i < 2
        return update_furniture(args.merge('lod' => 2, 'style' => spec['style'], 'entity' => item.entityID)) do |ok, text, data = nil|
          next done.call(false, "Rebuilding at LOD 2 failed: #{text}") unless ok

          furniture_manufacturing(args.merge('entity' => data && data['entity']), &done)
        end
      end
      guard(done) do
        cabs = cabinets(item)
        next done.call(false, "#{item.name} has no cabinet to manufacture (casework pieces only)") if cabs.empty?

        dir = manufacturing_dir(item) or next done.call(false, 'No place for the DXF files: save the model on a drive other than C:, or make A:\SKETCHUP')
        r = nil
        Builder.operation(model, 'Manufacturing data') do
          r = Procedural::Manufacturing.run(cabs, dir)
          r[:panels].each { |p| p[:g].set_attribute('ai_part', 'ops', JSON.generate(p[:ops])) } # the contract's `ops`, read by the shop and the CNC
        end
        sheets = r[:sheets].map { |(board, t), n| { 'board' => board, 't' => t, 'sheets' => n } }
        band = r[:banding_by_thickness].sort.map { |mm, m| { 'mm' => mm, 'm' => m.round(2) } }
        hw = r[:hardware].map { |name, (q, price)| { 'item' => name, 'qty' => q, 'unit_price' => price.to_f.round(1) } }
        data = { 'item' => item.name, 'cabinets' => cabs.size, 'parts' => r[:panels].size, 'joints' => r[:joints], 'sheets' => sheets,
                 'sheets_total' => sheets.sum { |s| s['sheets'] }, 'banding' => band, 'banding_total_m' => band.sum { |b| b['m'] }.round(2),
                 'hardware' => hw, 'hardware_cost_indicative' => hw.sum { |h| h['qty'] * h['unit_price'] }.round(0), 'oversize' => r[:oversize],
                 'dxf' => { 'dir' => r[:dxf][:dir], 'files' => r[:dxf][:files], 'read_back' => r[:dxf][:read_back] },
                 'cost' => JSON.parse(JSON.generate(r[:cost] || {})) }
        done.call(r[:dxf][:read_back] == r[:dxf][:files],
                  "#{item.name}: #{data['parts']} panels, #{data['sheets_total']} sheets, #{data['banding_total_m']} m banding, " \
                  "#{hw.map { |h| "#{h['qty']} x #{h['item']}" }.join(', ')}; #{r[:dxf][:read_back]}/#{r[:dxf][:files]} DXF read back in #{dir}", data)
      end
    end

    # W2: the boards of a Studio piece as the shop sheet reads them: one row per ai_part instance, its box in the piece's own axes (mm).
    def self.shop_parts(item, fittings = [])
      out = []
      box_of = lambda do |x, t|
        db = x.definition.bounds # includes nested groups (a rod is a group of mesh groups)
        next nil if db.empty?

        bb = Geom::BoundingBox.new
        (0..7).each { |k| bb.add(db.corner(k).transform(t)) }
        [bb.min.to_a.map { |v| v.to_mm.round(1) }, bb.max.to_a.map { |v| v.to_mm.round(1) }]
      end
      walk = lambda do |ents, tr|
        ents.each do |x|
          next unless x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance)

          t = tr * x.transformation
          hw = (JSON.parse(x.get_attribute('ai_hw', 'json').to_s) rescue nil)
          if hw.is_a?(Hash) && %w[cup_hinge handle].include?(hw['type']) && (b = box_of.call(x, t))
            c = b[0].zip(b[1]).map { |lo, hi| ((lo + hi) / 2.0).round(1) }
            fittings << (hw['type'] == 'cup_hinge' ? { 'type' => 'cup_hinge', 'x' => c[0], 'y' => c[1], 'z' => c[2], 'd' => hw['d'].to_f }
                                                   : { 'type' => 'handle', 'box' => b, 'style' => hw['style'].to_s })
            next
          elsif x.name.to_s =~ /(hanging )?rod/i && !x.get_attribute('ai_part', 'part') && (b = box_of.call(x, t))
            fittings << { 'type' => 'rod', 'box' => b }
            next
          end
          if x.get_attribute('ai_part', 'part')
            bb = Geom::BoundingBox.new
            x.definition.entities.each { |e| e.vertices.each { |v| bb.add(v.position.transform(t)) } if e.respond_to?(:vertices) }
            bb = Geom::BoundingBox.new.tap { |b| b.add(x.bounds.min, x.bounds.max) } if bb.empty?
            a = %w[part kind board t len wid band grain].to_h { |k| [k, x.get_attribute('ai_part', k)] }
            out << { 'name' => a['part'].to_s, 'kind' => a['kind'].to_s, 'board' => a['board'].to_s, 't' => a['t'].to_f,
                     'len' => a['len'].to_f, 'wid' => a['wid'].to_f, 'band' => a['band'].to_s, 'grain' => a['grain'].to_s,
                     'box' => [bb.min.to_a.map { |v| v.to_mm.round(1) }, bb.max.to_a.map { |v| v.to_mm.round(1) }] }
            walk.call(x.definition.entities, t) # fittings (hinge cups) can sit inside a board's group
          else
            walk.call(x.definition.entities, t)
          end
        end
      end
      walk.call(item.entities, Geom::Transformation.new)
      out
    end

    # W2: the per-piece shop sheet (plan, front, side, section, exploded view, part and hardware schedules) as DXF, DWG, PDF and PNG.
    def self.furniture_shop_sheet(args, &done)
      item = selected_furniture(args) or return done.call(false, 'Select an ARCHITECT AI furniture item first')
      spec = (JSON.parse(item.get_attribute(DICT, 'spec').to_s) rescue nil)
      return done.call(false, 'Only Furniture Studio pieces have shop sheets') unless spec

      fittings = []
      parts = shop_parts(item, fittings)
      return done.call(false, "#{item.name} has no boards to draw (casework pieces only)") if parts.empty?

      dir = manufacturing_dir(item) or return done.call(false, 'No place for the sheet: save the model on a drive other than C:, or make A:\SKETCHUP')
      hw = Procedural::Manufacturing.hardware_totals(cabinets(item).map { |c| Procedural::Manufacturing.machine(c) }).map { |n, (q, _)| { 'item' => n, 'qty' => q, 'unit' => 'nos' } }
      data = { 'piece' => { 'name' => item.name, 'template' => item.get_attribute(DICT, 'template').to_s,
                            'material' => spec['material'].to_s, 'door_style' => spec['door_style'] }, 'parts' => parts, 'hardware' => hw, 'fittings' => fittings }
      Jobs.run('furniture2.shop_sheet', { 'data' => data, 'out_dir' => File.join(dir, 'shop_sheet'), 'name' => item.name }, label: 'Shop sheet') do |ok, d|
        next done.call(false, d) unless ok

        qc = d['qc'] || {}
        done.call(qc['pass'] == true, "#{item.name}: shop sheet #{d['sheet']} at 1:#{d['scale']}, QC #{qc['pass'] ? 'passed' : 'flagged'}; #{d['pdf'] || d['dxf']}", d)
      end
    end

    def self.furniture_schedule_export(args, &done)
      return done.call(false, 'Calculate the furniture schedule first') unless @last_furniture_schedule

      path = args['path'] || UI.savepanel('Save furniture schedule', '', 'ARCHITECT_AI_furniture_schedule.csv')
      return done.call(false, 'Export cancelled') unless path

      guard(done) do
        CSV.open(path, 'w') do |csv|
          csv << %w[Section Item Part/Material Material/Quantity Thickness Length Width Qty Basis]
          @last_furniture_schedule.each { |r| csv << r }
        end
        done.call(true, "Furniture schedule saved to #{path}", 'path' => path)
      end
    end
  end
end
