# Architect AI Procedural Design Engine - benchmark F: furniture manufacturing. A three-door wardrobe and a four-drawer
# chest built by the casework engine, then taken to shop data by the manufacturing module: machining worked out from
# the assembly as built, nesting on boards, edge banding, hardware, one DXF per panel; documented as schedules, a
# general arrangement, an exploded axonometric, CNC panel drawings and nesting layouts.
module ArchitectAI
  module Procedural
    module BenchmarkFurniture
      module_function

      def mat(model, name, rgb) = Benchmark.mat(model, name, rgb)

      def build(model)
        m = { carcass: mat(model, 'FB carcass laminate', [238, 236, 230]), front: mat(model, 'FB walnut laminate', [116, 84, 60]),
              hardware: mat(model, 'FB brass', [184, 150, 96]) }
        f = {}
        Procedural.operation('Benchmark furniture', model) do |ents|
          f[:wardrobe] = Casework.cabinet(ents, 0, 0, 1800, 2100, 600,
                                          bays: [{ w: 1, shelves: 4, doors: 1 }, { w: 1, drawers: [220, 220], rail: 320, doors: 1 }, { w: 1, shelves: 4, doors: 1, hinge: :right }],
                                          materials: m, name: 'W1 Wardrobe 1800')
          f[:chest] = Casework.cabinet(ents, 2400, 0, 900, 850, 500, bays: [{ drawers: [178.5] * 4 }], materials: m, name: 'C1 Chest of drawers 900')
          f[:exploded] = [Casework.explode(ents, f[:wardrobe], factor: 0.45, offset: [0, 3500, 0]), Casework.explode(ents, f[:chest], factor: 0.6, offset: [1200, 3500, 0])]
          [f[:wardrobe], f[:chest]].each { |c| c.layer = Drawings.tag(model, 'FLOOR AND FF&E') }
          f[:exploded].each { |c| c.layer = Drawings.tag(model, 'EXPLODED') } # only on the exploded view
        end
        f[:mach] = { 'W1' => Manufacturing.machine(f[:wardrobe]), 'C1' => Manufacturing.machine(f[:chest]) }
        f[:mach].each { |code, mc| mc[:panels].each_with_index { |p, i| p[:code] = format('%s-%02d', code, i + 1) } }
        f[:panels] = f[:mach].values.flat_map { |mc| mc[:panels] }
        f[:nest], f[:sheets] = Manufacturing.nest(f[:panels])
        f
      end

      # Hardware counted from the model: hinges, handles, runner pairs; connectors and pins from the machining.
      def hardware(f)
        cnt = lambda do |ents, re|
          ents.to_a.sum { |x| next 0 unless x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance); (x.name =~ re ? 1 : 0) + cnt.call(x.definition.entities, re) }
        end
        ops = f[:panels].flat_map { |p| p[:ops] }
        cabs = [f[:wardrobe], f[:chest]]
        { 'Cup hinges 35, soft close' => cabs.sum { |c| cnt.call(c.definition.entities, /\ACup hinge/) },
          'Bar handles' => cabs.sum { |c| cnt.call(c.definition.entities, /\ABar handle/) },
          'Full-extension runner pairs' => cabs.sum { |c| Casework.cut_list(c).count { |r| r['part'] =~ /runner/ } } / 2,
          'Minifix cams 15 + bolts' => ops.count { |o| o[:why] == 'cam' },
          'Dowels 8 x 30' => ops.count { |o| o[:why] == 'dowel' },
          'Shelf pins 5' => ops.count { |o| o[:why] == 'shelf pin' } }
      end

      def drawings(model, f)
        Drawings.style!(model)
        e = model.entities
        t_ga = Drawings.tag(model, 'DIM F-101 elevation')
        t_ffe = Drawings.tag(model, 'FLOOR AND FF&E')
        Drawings.dim_chain(e, [[0, -700, 0], [600, -700, 0], [1200, -700, 0], [1800, -700, 0]], [0, 0, -250], t_ga)
        Drawings.dim_chain(e, [[2400, -700, 0], [3300, -700, 0]], [0, 0, -250], t_ga)
        Drawings.dim_chain(e, [[1800, -700, 0], [1800, -700, 100], [1800, -700, 2100]], [250, 0, 0], t_ga)
        Drawings.dim_chain(e, [[3300, -700, 0], [3300, -700, 100], [3300, -700, 850]], [250, 0, 0], t_ga)
        t_exp = Drawings.tag(model, 'EXPLODED')
        all = [t_ga, t_ffe, t_exp]
        ga = Drawings.scene_stack(model, 'F-101 General arrangement', [1650, -20000, 1100], [1650, 0, 1100], [0, 0, 1], 3200, [0, -900, 0], [0, 1, 0], [t_ga, t_ffe], all, { 'obj' => [t_ffe], 'anno' => [t_ga] })
        ex = Drawings.scene(model, 'F-201 Exploded', [-6000, -5000, 7000], [1700, 4200, 900], [0, 0, 1], 5200, [0, -900, 0], [0, 1, 0], [t_exp], all)
        model.entities.active_section_plane = nil
        all.each { |t| t.visible = true }
        hw = hardware(f)
        band = Manufacturing.banding(f[:panels])
        ns = f[:nest].group_by { |o| [o[:board], o[:t]] }.map do |(b, t), os|
          sh = f[:sheets][[b, t]]
          size = os.first[:size]
          used = os.sum { |o| o[:l] * o[:w] } / (sh * size[0] * size[1])
          ["#{b} #{t}", os.size.to_s, "#{sh} x #{size.map(&:round).join(' x ')}", format('%.0f %%', used * 100)]
        end
        cut = f[:panels].group_by { |p| [p[:name].sub(/\A.* bay \d+ /, '').gsub(/ \d+/, ''), p[:rec]['board'], p[:rec]['t'], p[:size][0].round, p[:size][1].round, p[:rec]['band']] }
                        .map { |(n, b, t, l, w, bd), ps| [ps.map { |p| p[:code] }.first, n[0, 26], ps.size.to_s, "#{b} #{t}", "#{l} x #{w}", bd.to_s.empty? ? '-' : bd] }
        index = [['F-001', 'Schedules', 'NTS'], ['F-002', 'Cut list', 'NTS'], ['F-101', 'General arrangement', '1:25'], ['F-201', 'Exploded axonometric', 'NTS'],
                 ['F-301', 'CNC panel drawings', '1:20'], ['F-401', 'Nesting layouts', '1:40']]
        cnc = %w[W1 C1].flat_map { |c| f[:mach][c][:panels] }.select { |p| p[:name] =~ /\A(Side L|Top)\z|shutter 1\z|drawer 1 front\z/ }.first(4)
        [{ number: 'F-001', title: 'Schedules',
           tables: [{ title: 'Sheet index', header: %w[No. Title Scale], rows: index, widths: [1.0, 4.2, 1.0] },
                    { title: 'Hardware (counted from the model and the machining)', header: %w[Item Qty], rows: hw.map { |k, v| [k, v.to_s] }, widths: [4.2, 1.0] },
                    { title: 'Edge banding 1 mm (measured edges)', header: %w[Board Metres], rows: band.map { |k, v| [k, format('%.2f', v)] }, widths: [4.2, 1.0] },
                    { title: 'Nesting (kerf 4, trim 10)', header: ['Board', 'Parts', 'Sheets', 'Yield'], rows: ns, widths: [2.6, 0.8, 2.2, 0.9] }] },
         { number: 'F-002', title: 'Cut list', tables: [{ title: 'Cut list (read from the model; L along the grain)', header: ['First code', 'Part', 'Qty', 'Board', 'L x W', 'Banding'],
                                                          rows: cut, widths: [0.9, 2.6, 0.5, 2.2, 1.2, 1.4], row_h: 0.2 }] },
         { number: 'F-101', title: 'General arrangement', scene: ga.name, scale: 25, camera: ga.camera, cut: ga.get_attribute('architect_ai', 'cut'), stack: true,
           extent: [[0, -900, 0], [3300, 600, 2100]], labels: [['W1 WARDROBE, 3 DOORS, 2 DRAWERS', [900, 0, 1800]], ['C1 CHEST, 4 DRAWERS', [2850, 0, 600]]] },
         { number: 'F-201', title: 'Exploded axonometric', scene: ex.name, camera: ex.camera, cut: ex.get_attribute('architect_ai', 'cut'),
           notes: ['Parts pushed apart from each cabinet centre', '(45 % wardrobe, 60 % chest).'] },
         { number: 'F-301', title: 'CNC panel drawings', scale: 20, draw: ->(doc, layer, page) { cnc_sheet(doc, layer, page, cnc) } },
         { number: 'F-401', title: 'Nesting layouts', scale: 40, draw: ->(doc, layer, page) { nest_sheet(doc, layer, page, f[:nest]) } }]
      end

      # Four panels at 1:20, each with its outline, drill circles (diameter to scale, at least 0.02 in), grooves (dashed)
      # and edge bores (marks on the edge), a title, and its operations listed beside it.
      def cnc_sheet(doc, layer, page, panels)
        s = 20 * 25.4
        put = ->(x) { doc.add_entity(x, layer, page) }
        boxes = []
        panels.each_with_index do |p, k|
          ox, oy = 0.8, 0.9 + k * 2.4 # stacked down the page; each with its operations table beside it
          l, w = p[:size][0] / s, p[:size][1] / s
          pw, ph = l, w # L across the page, W0 at the bottom edge
          xy = ->(a, b) { [ox + a / s, oy + (p[:size][1] - b) / s] }
          boxes << Drawings.rect(doc, layer, page, ox, oy, pw, ph, stroke: 0.6)
          p[:ops].each do |o|
            case o[:kind]
            when :drill
              cx, cy = xy.call(*o[:at])
              r = [o[:d] / 2.0 / s, 0.01].max
              put.(Drawings.styled(Layout::Ellipse.new(Geom::Bounds2d.new(cx - r, cy - r, 2 * r, 2 * r)), width: 0.3))
            when :groove
              a, b = xy.call(*o[:from]), xy.call(*o[:to])
              ln = Layout::Path.new(Geom::Point2d.new(*a), Geom::Point2d.new(*b))
              st = ln.style
              st.stroke_width = 0.3
              ln.style = st
              put.(ln)
            when :edge
              cx, cy = xy.call(*o[:at])
              put.(Drawings.styled(Layout::Rectangle.new(Geom::Bounds2d.new(cx - 0.015, cy - 0.015, 0.03, 0.03)), width: 0.3, fill: [0, 0, 0]))
            end
          end
          Drawings.text(doc, layer, page, "#{p[:code]}  #{p[:name][-34..] || p[:name]}   #{p[:size][0].round} x #{p[:size][1].round} x #{p[:size][2].round}, #{p[:rec]['board']}", ox, oy - 0.2, size: 7, bold: true)
          # operations: tool and depth, position from the panel's L0 / W0 corner (drawn bottom left), purpose
          rows = p[:ops].map { |o| o[:kind] == :groove ? ["groove #{o[:width]} x #{o[:depth]} #{o[:face]}", "0-#{o[:to][0]}", o[:from][1].to_s, o[:why]] : ["#{o[:d]} x #{o[:depth].round} #{o[:face]}", o[:at][0].to_s, o[:at][1].to_s, o[:why]] }
          tx = ox + 4.15
          [['Tool x depth, face', 'L', 'W', 'Purpose']].concat(rows.first(10)).each_with_index do |row, i|
            [0, 1.0, 1.6, 2.2].zip(row).each { |dx, c| Drawings.text(doc, layer, page, c.to_s, tx + dx, oy + i * 0.15, size: 5.5, bold: i.zero?) }
          end
          Drawings.text(doc, layer, page, "+ #{rows.size - 20} more: all operations are in #{p[:code]}.dxf", tx, oy + 11 * 0.15, size: 5.5) if rows.size > 20
          rows.drop(10).first(10).each_with_index do |row, i|
            [0, 1.0, 1.6, 2.2].zip(row).each { |dx, c| Drawings.text(doc, layer, page, c.to_s, tx + 3.6 + dx, oy + (i + 1) * 0.15, size: 5.5) }
          end
        end
        { 'panels' => panels.size, 'ops' => panels.sum { |p| p[:ops].size } }
      end

      # Every sheet at 1:40 with its parts (outline and code), four sheets to a row.
      def nest_sheet(doc, layer, page, nest)
        s = 40 * 25.4
        sheets = nest.group_by { |o| [o[:board], o[:t], o[:sheet]] }.sort_by { |(b, t, i), _| [b, t, i] }
        sheets.each_with_index do |((b, t, i), os), k|
          size = os.first[:size]
          ox, oy = 0.7 + (k % 4) * 2.85, 1.0 + (k / 4) * 2.35
          Drawings.rect(doc, layer, page, ox, oy, size[0] / s, size[1] / s, stroke: 0.8)
          Drawings.text(doc, layer, page, "#{b} #{t} - sheet #{i + 1}", ox, oy - 0.2, size: 6, bold: true)
          os.each do |o|
            Drawings.rect(doc, layer, page, ox + o[:x] / s, oy + o[:y] / s, o[:l] / s, o[:w] / s, stroke: 0.3)
            Drawings.text(doc, layer, page, o[:panel][:code], ox + o[:x] / s + 0.02, oy + o[:y] / s + 0.02, size: 4) if o[:l] / s > 0.35 && o[:w] / s > 0.12
          end
        end
        { 'sheets' => sheets.size }
      end
    end
  end
end
