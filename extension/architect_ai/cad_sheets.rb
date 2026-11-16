# frozen_string_literal: true

require 'json'
require 'fileutils'
require 'tmpdir'

module ArchitectAI
  # CAD drawing tools on the built house: the vendored CAD automation generators (engine cad_bridge / cad_jobs) draw wardrobe
  # sheets, feature-wall elevations + false-ceiling plans, kitchen / bath interiors, a plan audit and the HALO ceiling set.
  # This file reads the real model (rooms, openings, the largest bedroom's wardrobe) into a plain dict, hands it to the engine
  # and returns the sheets (DXF + SVG + PNG preview). Nothing here changes the model.
  module CadSheets
    TOOLS = {
      'cad_wardrobe_sheets' => ['cad.wardrobe_sheets', 'Wardrobe sheets'],
      'cad_ceiling_halo' => ['cad.halo_ceiling', 'Halo ceiling set'],
      'cad_feature_walls' => ['cad.feature_wall_sheets', 'Feature walls and ceilings'],
      'cad_interior_sheets' => ['cad.interior_sheets', 'Kitchen and bath interiors'],
      'cad_plan_audit' => ['cad.plan_audit', 'Plan audit']
    }.freeze
    DICT = 'ArchitectAI_cad_sheets'
    EXT_WALL = 230
    INT_WALL = 150

    def self.model = Sketchup.active_model

    def self.num(v)
      s = v.to_s.strip
      s.empty? ? nil : Float(s)
    rescue ArgumentError, TypeError
      nil
    end

    # the house as the engine needs it: rooms of one storey as rectangles (mm, house frame), openings by centre, wall thicknesses
    def self.scene(args = {})
      house = House.find or raise 'Build a house first (AI Plan or House > Build): there are no rooms to draw'
      rooms = DrawingsAI.rooms
      raise 'The house has no rooms to draw' if rooms.empty?

      storeys = House.read(house, 'storeys', []).map { |l| l['name'] }
      storeys = rooms.map(&:storey).uniq if storeys.empty?
      st = args['storey'].to_s.empty? ? storeys.first : args['storey'].to_s
      st = storeys.first unless storeys.include?(st)
      sel = rooms.select { |r| r.storey == st }
      inv = house.transformation.inverse
      ops = House.read(house, 'schedule', []).select { |o| o['storey'].nil? || o['storey'] == st }.map do |o|
        c = o['centre'] || [0, 0]
        { 'ref' => o['ref'], 'kind' => o['kind'], 'width_mm' => o['width_mm'], 'height_mm' => o['height_mm'], 'sill_mm' => o['sill_mm'],
          'exterior' => o['exterior'] ? true : false, 'centre' => [c[0].to_f, c[1].to_f] }
      end
      { 'name' => (model.title.to_s.empty? ? 'House' : model.title), 'storey' => st, 'storeys' => storeys,
        'ext_wall_mm' => num(args['ext_wall_mm']) || EXT_WALL, 'int_wall_mm' => num(args['int_wall_mm']) || INT_WALL, 'openings' => ops,
        'rooms' => sel.map do |r|
          { 'id' => r.id, 'name' => r.name.to_s, 'type' => r.type.to_s, 'x0' => r.bbox[0], 'y0' => r.bbox[1], 'x1' => r.bbox[2], 'y1' => r.bbox[3], 'pieces' => (pieces_of(r, inv) rescue []) }
        end }
    end

    # pieces of a room (name, category, box in the house frame, heights above its floor): what the CAD sheets draw instead of generic fixtures
    def self.pieces_of(room, inv)
      Present.items(room).filter_map do |i|
        next unless i[:type] == 'furniture' || i[:cat].to_s =~ /Joinery|Kitchen|Wardrobe|Sanitar|Bath|Appliance/i

        b = i[:bb]
        pts = Present.box_pts(b).map { |q| Geom::Point3d.new(q[0].mm, q[1].mm, q[2].mm).transform(inv) }
        xs = pts.map { |q| q.x.to_mm }
        ys = pts.map { |q| q.y.to_mm }
        { 'name' => i[:name].to_s, 'cat' => i[:cat].to_s, 'x0' => xs.min.round, 'y0' => ys.min.round, 'x1' => xs.max.round, 'y1' => ys.max.round,
          'z0' => (b[2] - room.z0).round, 'z1' => (b[5] - room.z0).round }
      end.first(80)
    end

    # the longest wall of the room with the fewest openings and no bed head against it: [side, length mm, openings on it]
    def self.free_wall(room, house, items)
      x0, y0, x1, y1 = room.bbox
      ops = House.read(house, 'schedule', []).select { |o| o['storey'].nil? || o['storey'] == room.storey }
      beds = items.select { |i| i[:name].to_s =~ /\bbed\b/i && i[:name].to_s !~ /side/i }
      inv = house.transformation.inverse
      bpts = beds.flat_map { |i| Present.box_pts(i[:bb]).map { |q| Geom::Point3d.new(q[0].mm, q[1].mm, q[2].mm).transform(inv) } }.map { |q| [q.x.to_mm, q.y.to_mm] }
      # [line, along from, along to, index of the across coordinate]
      sides = { 'S' => [y0, x0, x1, 1], 'N' => [y1, x0, x1, 1], 'W' => [x0, y0, y1, 0], 'E' => [x1, y0, y1, 0] }.map do |sd, (line, lo, hi, ax)|
        n = ops.count do |o|
          c = o['centre'] || [0, 0]
          (c[ax].to_f - line).abs < 400 && c[1 - ax].to_f.between?(lo - 100, hi + 100)
        end
        bed = bpts.any? { |q| (q[ax] - line).abs < 350 }
        [sd, hi - lo, n, bed]
      end
      sides.min_by { |_sd, len, n, bed| [bed ? 1 : 0, n, -len] }
    end

    # the wardrobe to draw: args first, else the largest wardrobe piece in the bedrooms; with none, one sized to the free wall of the largest bedroom
    def self.wardrobe_params(args)
      p = { 'preset' => args['preset'] || 'symmetrical' }
      w, h, d = %w[width_mm height_mm depth_mm].map { |k| num(args[k]) }
      src = 'sizes given'
      if w.nil?
        src = 'default sizes (no house)'
        house = House.find
        beds = house ? DrawingsAI.rooms.select { |r| r.type.to_s =~ /bed/i }.sort_by { |r| -r.area_m2.to_f } : []
        beds.each do |room|
          piece = Present.items(room).select { |i| i[:name].to_s =~ /wardrobe|almirah|closet/i || i[:cat].to_s =~ /Wardrobe/i }.max_by { |i| Present.foot(i[:bb]) }
          next unless piece

          bb = piece[:bb]
          ex = [bb[3] - bb[0], bb[4] - bb[1]]
          w = ex.max.round(-1)
          d = ex.min.round(-1)
          h = (bb[5] - bb[2]).round(-1)
          p['ceiling_mm'] = Present.ceiling_mm(room)
          src = "#{room.name} wardrobe in the model"
          break
        end
        if w.nil? && !beds.empty?
          room = beds.first
          sd, len, n, = free_wall(room, house, Present.items(room))
          ceil = Present.ceiling_mm(room)
          w = [((len - 300) / 50.0).floor * 50, 3600].min
          d = 600
          h = [ceil - 300, 2400].min
          p['ceiling_mm'] = ceil
          src = "no wardrobe in the model: drawn for the #{sd} wall of #{room.name} (#{len.round} mm long, #{n} opening#{n == 1 ? '' : 's'} on it), 300 mm kept clear"
        end
      end
      w = (w || 2700).clamp(600, 6000)
      h = (h || 2400).clamp(2100, 2400)
      d = (d || 600).clamp(500, 700)
      p.merge('width_mm' => w, 'height_mm' => h, 'depth_mm' => d, 'source' => src)
    end

    def self.out_dir(args, tool)
      base = args['dir'].to_s
      if base.empty?
        base = model.path.to_s.empty? ? File.join(Dir.tmpdir, 'ArchitectAI', 'cad_sheets') : File.join(File.dirname(model.path), "#{model.title}_cad_sheets")
      end
      d = File.join(base, tool.sub('cad_', ''))
      FileUtils.mkdir_p(d)
      d
    end

    def self.last
      raw = model.get_attribute(DICT, 'last')
      raw.is_a?(String) && !raw.empty? ? JSON.parse(raw) : {}
    rescue JSON::ParserError
      {}
    end

    def self.remember(tool, d)
      all = last.merge(tool => d.slice('dir', 'sheets', 'notes', 'warnings', 'report'))
      model.start_operation('ARCHITECT AI: remember CAD sheets', true)
      model.set_attribute(DICT, 'last', JSON.generate(all))
      model.commit_operation
    rescue StandardError
      model.abort_operation
    end

    def self.progress(tool, p, msg)
      Panel.js("window.cadProgress && window.cadProgress(#{JSON.generate(tool)}, #{p.to_f}, #{JSON.generate(msg.to_s)})")
    rescue StandardError
      nil
    end

    # args: dir; per tool: wardrobe width_mm / height_mm / depth_mm / preset / loft_mm; storey, sides ("N", "NESW"), rooms_filter for the plan tools
    def self.run(tool, args, &done)
      kind, label = TOOLS.fetch(tool)
      params = { 'dir' => out_dir(args, tool), 'pdf' => args['pdf'] ? true : false }
      case tool
      when 'cad_wardrobe_sheets'
        params.merge!(wardrobe_params(args))
        params['loft_mm'] = num(args['loft_mm']) if num(args['loft_mm'])
      when 'cad_ceiling_halo'
        nil
      else
        params['scene'] = scene(args)
        params['sides'] = args['sides'].to_s.empty? ? 'N' : args['sides'].to_s.upcase.gsub(/[^NESW]/, '')
        params['rooms_filter'] = Array(args['rooms_filter']) unless Array(args['rooms_filter']).empty?
        params['twin'] = args['twin'] ? true : false
      end
      Jobs.run(kind, params, label: label, on_progress: ->(p, m) { progress(tool, p, m) }) do |ok, d|
        next done.call(false, d.to_s, nil) unless ok

        remember(tool, d)
        n = Array(d['sheets']).size
        done.call(true, tool == 'cad_plan_audit' ? "Plan audit: #{d['total_fails']} failing check(s)" : "#{label}: #{n} sheet(s) in #{d['dir']}", d.merge('tool' => tool, 'label' => label))
      end
    end

    # the panel's section: which tools exist, the library status, the last run of each
    def self.info(_args, &done)
      Jobs.run('cad.block_library', {}, label: 'CAD block library') do |ok, d|
        done.call(true, 'CAD tools', { 'tools' => TOOLS.map { |k, v| { 'id' => k, 'label' => v[1] } }, 'library' => ok ? d : nil, 'last' => last,
                                       'wardrobe' => (House.find ? wardrobe_params({}) : nil) })
      end
    end
  end

  module Actions
    def self.cad_wardrobe_sheets(args, &done) = guard(done) { CadSheets.run('cad_wardrobe_sheets', args, &done) }
    def self.cad_ceiling_halo(args, &done) = guard(done) { CadSheets.run('cad_ceiling_halo', args, &done) }
    def self.cad_feature_walls(args, &done) = guard(done) { CadSheets.run('cad_feature_walls', args, &done) }
    def self.cad_interior_sheets(args, &done) = guard(done) { CadSheets.run('cad_interior_sheets', args, &done) }
    def self.cad_plan_audit(args, &done) = guard(done) { CadSheets.run('cad_plan_audit', args, &done) }
    def self.cad_block_library(args, &done) = guard(done) { CadSheets.info(args, &done) }
  end
end
