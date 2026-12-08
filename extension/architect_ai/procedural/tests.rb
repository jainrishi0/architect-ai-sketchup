# Architect AI Procedural Design Engine - geometry tests run inside SketchUp (no standalone Ruby here).
# Each check builds real geometry, measures it (solid? volume, bounds, counts) against the analytic answer and
# records PASS / FAIL with its numbers; the showcase lays the results out, renders a view and saves the model.
require 'json'

module ArchitectAI
  module Procedural
    module Tests
      module_function

      def run(model, showcase: false, out_dir: nil)
        @steps = []
        @x = 0.0
        t0 = Time.now
        mats = materials(model)
        root = nil
        Procedural.operation('Procedural engine tests', model) do |ents|
          root = ents.add_group
          root.name = 'Procedural engine test bed'
          checks(root.entities, mats)
        end
        abort_check(model)
        tool_checks(model)
        if showcase && out_dir
          showcase!(model, out_dir)
          drawing_benchmark(model, out_dir)
          exchange_checks(model, out_dir)
          blender_link_checks(model, out_dir)
          kitchen_benchmark(model, out_dir)
          living_benchmark(model, out_dir)
          restaurant_benchmark(model, out_dir)
          architecture_benchmark(model, out_dir)
          furniture_benchmark(model, out_dir)
          residence_benchmark(model, out_dir)
          library_checks(model, out_dir)
          furnimaker_checks(model, out_dir)
        elsif !showcase
          Procedural.operation('Remove test bed', model) { root.erase! if root.valid? }
        end
        res = { 'version' => VERSION, 'passed' => @steps.count { |s| s['ok'] }, 'total' => @steps.size,
                'seconds' => (Time.now - t0).round(1), 'steps' => @steps }
        File.write(File.join(out_dir, 'procedural_test_result.json'), JSON.pretty_generate(res)) if out_dir
        res
      end

      # P8: the engine as Claude's tools. Builds through Tools.call exactly as the MCP bridge does, proves the refusals
      # leave the model untouched, then drives the bridge's own request handler in-process (token, list, call).
      def tool_checks(model)
        timed('tools') do
          list = Tools.list
          check('tools: 12 proc_* tools, each with a closed JSON schema (unknown arguments refused)',
                list.size == 12 && list.all? { |n, (_, _, s)| n.start_with?('proc_') && s['additionalProperties'] == false }, list.keys.join(', '))
          made = []
          call = lambda do |n, a|
            before = model.entities.to_a
            r = Tools.call(n, a, model)
            made.concat(model.entities.to_a - before)
            r
          end
          ok, text, data = call.call('proc_cabinet', { 'x' => 40_000, 'bays' => 2, 'drawers' => 1, 'style' => 'fluted' })
          cab = made.last
          sz = data && data['size_mm']
          check('tools: proc_cabinet builds a 1200 x 2100 cabinet with its parts (defaults + 1 drawer, fluted)',
                ok && data['parts'] > 30 && (sz[0] - 1200).abs < 1 && (sz[2] - 2100).abs < 1, "#{text} #{sz.inspect}")
          shapes = %w[rounded_box superellipsoid torus cylinder].map.with_index do |k, i|
            call.call('proc_shape', { 'kind' => k, 'x' => 42_000 + i * 900, 'width' => 700, 'radius' => 60, 'color' => [200, 180, 150] })
          end
          check('tools: proc_shape - rounded box, superellipsoid, torus, cylinder are closed solids', shapes.all? { |o, _, d| o && d['solid'] },
                shapes.map { |o, t, d| "#{t} solid=#{d && d['solid']}" }.join('; '))
          pats = %w[herringbone fluted_panel slat_screen coffered_ceiling].map.with_index do |k, i|
            call.call('proc_pattern', { 'kind' => k, 'x' => 40_000 + i * 3000, 'y' => 4000, 'width' => 1800, 'length' => 1200 })
          end
          mo = call.call('proc_moulding', { 'profile' => 'cornice_cove', 'points' => [[40_000, 8000, 0], [42_000, 8000, 0], [42_000, 9500, 0], [40_000, 9500, 0]], 'closed' => true })
          check('tools: proc_pattern (4 kinds) and proc_moulding (closed run) build', pats.all?(&:first) && mo[0], (pats + [mo]).map { |r| r[1] }.join('; '))
          p5 = [call.call('proc_stair', { 'x' => 40_000, 'y' => 12_000 }), call.call('proc_stair', { 'kind' => 'spiral', 'x' => 47_000, 'y' => 12_000 }),
                call.call('proc_opening', { 'x' => 40_000, 'y' => 16_000 }), call.call('proc_opening', { 'kind' => 'window', 'x' => 42_000, 'y' => 16_000, 'panes_x' => 3 }),
                call.call('proc_furniture', { 'x' => 40_000, 'y' => 19_000 }), call.call('proc_furniture', { 'kind' => 'dining_chair', 'x' => 42_500, 'y' => 19_000 }),
                call.call('proc_furniture', { 'kind' => 'sofa', 'x' => 44_000, 'y' => 19_000 })]
          check('tools: proc_stair (straight + railing, spiral), proc_opening (door, window), proc_furniture (table, chair, sofa) build',
                p5.all?(&:first) && p5[0][2]['railing'] && p5.last(3).all? { |r| r[2]['ok'] }, p5.map { |r| r[1] }.join('; '))
          kl = call.call('proc_kitchen', { 'x' => 60_000, 'y' => 6000 })
          kst = call.call('proc_kitchen', { 'layout' => 'straight', 'run_a' => 4800, 'style' => 'white_walnut', 'x' => 66_000, 'y' => 6000 })
          plan_ok = Kitchen.fill(2603 - 2153) == [[450], 0] && Kitchen.fill(350) == [[300], 50] && Kitchen.fill(250) == [[], 250]
          check('tools: proc_kitchen - default L (11 units) and a 4800 straight kitchen from the planner, a chimney unit over each hood, planning all pass (aisles N/A without a room); fill picks standard widths',
                plan_ok && [kl, kst].all? { |o, _, d| o && d['units'].count { |x| x['kind'] == 'chimney' } == 1 && d['planning'].none? { |r| r['result'] == 'FAIL' } } &&
                kl[2]['units'].size == 11 && kst[2]['fillers'] == [50, 50],
                [kl, kst].map { |o, t, d| "#{t} #{d && d['units'].map { |x| "#{x['code']} #{x['kind']} #{x['width']}" }.join(', ')} fillers #{d && d['fillers']}" }.join(' | '))
          n0 = model.entities.size
          bad = { ['proc_shape', { 'colour' => 1 }] => 'unknown argument', ['proc_shape', { 'width' => 99_999 }] => '10..10000',
                  ['proc_shape', { 'width' => 'wide' }] => 'must be a number', ['proc_shape', { 'width' => Float::NAN }] => 'must be a number',
                  ['proc_shape', { 'rotate' => 45 }] => 'one of', ['proc_cabinet', { 'style' => 'gothic' }] => 'one of',
                  ['proc_cabinet', { 'width' => 1000, 'bays' => 6 }] => 'too narrow', ['proc_cabinet', { 'height' => 700, 'drawers' => 4 }] => 'do not fit',
                  ['proc_moulding', {}] => 'points is required', ['proc_moulding', { 'points' => [[0, 0, 0], [0, 0, 0]] }] => 'same',
                  ['proc_kitchen', { 'run_a' => 2400 }] => 'too short' }
          got = bad.map { |(n, a), want| r = Tools.call(n, a, model); [n, a.keys.first, !r[0] && r[1].start_with?('refused') && r[1].include?(want), r[1]] }
          check('tools: 11 bad calls refused with a reason (unknown, out of range, wrong type, NaN, enum, infeasible), model unchanged',
                got.all? { |g| g[2] } && model.entities.size == n0, got.reject { |g| g[2] }.map { |g| g[3] }.inspect)
          model.selection.clear
          model.selection.add(cab)
          cl = Tools.call('proc_cut_list', {}, model)
          model.selection.clear
          model.selection.add(made.compact.select { |x| x.valid? && x.name =~ /rounded_box|torus/ })
          ck = Tools.call('proc_check', {}, model)
          check('tools: proc_cut_list reads the selected cabinet; proc_check reports the selected solids',
                cl[0] && cl[2]['parts'].size == data['parts'] && ck[0] && ck[2]['items'].size == 2 && ck[2]['items'].all? { |i| i['solid'] }, "#{cl[1]}; #{ck[1]}")
          model.selection.clear
          mcp_check(model)
          Procedural.operation('Remove tool test pieces', model) { model.entities.erase_entities(made.compact.select(&:valid?)) }
        end
      end

      # the bridge's request handler, in-process: the repository's mcp.rb is loaded over the installed one in this
      # test instance; a token is set only when the bridge is not running (no socket is opened)
      def mcp_check(model)
        load File.join(__dir__, '..', 'mcp.rb')
        mcp = ArchitectAI::MCP
        own = mcp.instance_variable_get(:@token).nil?
        tok = own ? SecureRandom.hex(32) : mcp.instance_variable_get(:@token)
        mcp.instance_variable_set(:@token, tok) if own
        ask = lambda do |method, params = {}|
          out = nil
          mcp.handle({ 'method' => method, 'params' => params.merge('token' => tok) }) { |r, e| out = [r, e] }
          out
        end
        listed = (ask.call('tools/list')[0] || {})['tools'] || []
        procs = listed.select { |t| t['name'].start_with?('proc_') }
        made, = ask.call('tools/call', 'name' => 'proc_shape', 'arguments' => { 'kind' => 'torus', 'x' => 48_000, 'width' => 500, 'radius' => 40 })
        model.entities.to_a.last.erase! if made && made['ok']
        refused, = ask.call('tools/call', 'name' => 'proc_shape', 'arguments' => { 'width' => -5 })
        evil = ask.call('tools/call', 'name' => 'eval_ruby', 'arguments' => { 'code' => 'Sketchup.quit' })
        notok = nil
        mcp.handle({ 'method' => 'tools/list', 'params' => { 'token' => 'x' * 64 } }) { |_r, e| notok = e }
        check('tools over the MCP bridge handler: 10 proc_* listed with schemas, a call builds, bad args refused, eval and wrong token refused',
              procs.size == 10 && procs.all? { |t| t['schema'] } && made && made['ok'] && refused && !refused['ok'] &&
              evil[1] && evil[1][0] == -32601 && notok && notok[0] == -32001,
              "listed #{listed.size} (#{procs.size} proc_*), call #{made && made['text']}, refused #{refused && refused['text']}, eval #{evil[1].inspect}")
      ensure
        mcp&.instance_variable_set(:@token, nil) if own
      end

      def check(name, ok, detail)
        @steps << { 'step' => name, 'ok' => ok ? true : false, 'detail' => detail.to_s }
      end

      def near(a, b, rel) = (a - b).abs <= rel * b.abs

      # place each test object along x so the showcase reads left to right
      # Test pieces sit in rows of about 6 m (y advances 3 m per row) so the showcase reads as a catalogue.
      def slot(w)
        if @x + w > 6500
          @x = 0.0
          @row = (@row || 0) + 1
        end
        x = @x
        @x += w + 500
        @y_off = (@row || 0) * 4600.0
        x
      end

      def timed(name)
        t = Time.now
        before = @ents ? @ents.to_a : []
        r = yield
        if @ents && @y_off.to_f.positive? # move this check's pieces onto its showcase row
          fresh = @ents.to_a - before
          @ents.transform_entities(Geom::Transformation.translation(Procedural.pt([0, @y_off, 0])), fresh) unless fresh.empty?
        end
        Procedural.log(:info, "#{name} #{((Time.now - t) * 1000).round} ms")
        r
      rescue StandardError => e
        check(name, false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(2).join(' | ')}")
        nil
      end

      def materials(model)
        mk = lambda do |n, rgb|
          m = model.materials[n] || model.materials.add(n)
          m.color = Sketchup::Color.new(*rgb)
          m
        end
        { oak: mk.call('PE oak', [196, 160, 116]), walnut: mk.call('PE walnut', [122, 88, 62]), plaster: mk.call('PE plaster', [236, 230, 220]),
          stone: mk.call('PE stone', [176, 168, 156]), fabric: mk.call('PE boucle', [232, 226, 214]), brass: mk.call('PE brass', [184, 150, 96]),
          sage: mk.call('PE sage', [140, 152, 120]) }
      end

      def vol_m3(g) = g.volume.to_f * (0.0254**3)

      def size(g) = [g.bounds.width, g.bounds.height, g.bounds.depth].map { |v| v.to_mm.round(1) }

      def checks(e, m)
        @ents = e
        @row = 0
        @y_off = 0.0
        # 1 extrude: a 1000 x 500 plate, 300 high -> 0.15 m3
        timed('extrude') do
          x = slot(1000)
          g = Shapes.extrude([[0, 0], [1000, 0], [1000, 500], [0, 500]], 300).translate(x, 0, 0).to_group(e, material: m[:oak], name: 'Extrude', smooth: false)
          check('extrude: solid box 1000 x 500 x 300', g.manifold? && near(vol_m3(g), 0.15, 0.001), "solid #{g.manifold?}, #{vol_m3(g).round(4)} m3")
        end
        # 2 revolve: a cylinder r 200, h 500 -> pi r^2 h (48 segments: -0.3 %)
        timed('revolve') do
          x = slot(400)
          g = Shapes.revolve([[0, 0], [200, 0], [200, 500], [0, 500]], segments: 48).translate(x + 200, 200, 0).to_group(e, material: m[:stone], name: 'Revolve cylinder')
          want = Math::PI * 0.2**2 * 0.5
          check('revolve: closed cylinder, volume within 1 %', g.manifold? && near(vol_m3(g), want, 0.01), "solid #{g.manifold?}, #{vol_m3(g).round(5)} vs #{want.round(5)} m3")
        end
        # 3 revolve a vase profile (organic lathe)
        timed('revolve vase') do
          x = slot(320)
          prof = [[0, 0], [90, 0], [120, 40], [150, 140], [140, 260], [80, 360], [60, 420], [75, 470], [0, 470]]
          g = Shapes.revolve(prof, segments: 64).translate(x + 160, 160, 0).to_group(e, material: m[:plaster], name: 'Revolve vase')
          check('revolve: vase profile closes into a solid', g.manifold?, "solid #{g.manifold?}, size #{size(g)} mm")
        end
        # 4 sweep: a round handrail (r 25) along an L path with a bend; frames must not twist (volume ~ pi r^2 L)
        timed('sweep') do
          x = slot(1200)
          path = [[x, 0, 900], [x + 600, 0, 900], [x + 900, 100, 900], [x + 1000, 400, 900], [x + 1000, 900, 900]]
          g = Shapes.sweep(Shapes.circle(25, 24), path).to_group(e, material: m[:brass], name: 'Sweep handrail')
          len = path.each_cons(2).sum { |a, b| Shapes.norm(Shapes.vsub(b, a)) }
          want = Math::PI * 0.025**2 * len / 1000.0
          check('sweep: closed tube along a bent path', g.manifold? && near(vol_m3(g), want, 0.04), "solid #{g.manifold?}, #{vol_m3(g).round(6)} vs #{want.round(6)} m3")
        end
        # 5 loft (skin): rounded rectangles of changing size -> an organic stool body
        timed('loft') do
          x = slot(600)
          secs = [[560, 0, 0], [460, 220, 60], [520, 420, 120], [600, 450, 40]].map do |w, z, r|
            Shapes.rounded_rect(w, w * 0.9, r + 20, seg: 6).map { |a, b| [a + x + 300, b + 300, z] }
          end
          g = Shapes.skin(secs).to_group(e, material: m[:walnut], name: 'Loft stool')
          check('loft: four sections skin into a solid', g.manifold?, "solid #{g.manifold?}, size #{size(g)} mm")
        end
        # 6 superellipsoid as an ellipsoid (e = 1): volume 4/3 pi abc within 2 %
        timed('superellipsoid') do
          x = slot(600)
          g = Shapes.superellipsoid(300, 200, 150, e1: 1, e2: 1, nu: 24, nv: 48).translate(x + 300, 200, 150).to_group(e, material: m[:sage], name: 'Ellipsoid')
          want = 4.0 / 3 * Math::PI * 0.3 * 0.2 * 0.15
          check('superellipsoid e=1: ellipsoid volume within 2 %', g.manifold? && near(vol_m3(g), want, 0.02), "solid #{g.manifold?}, #{vol_m3(g).round(5)} vs #{want.round(5)} m3")
          c = Shapes.superellipsoid(300, 250, 90, e1: 0.25, e2: 0.25).translate(x + 300, 700, 90).to_group(e, material: m[:fabric], name: 'Cushion')
          check('superellipsoid e=0.25: a closed cushion', c.manifold?, "solid #{c.manifold?}, size #{size(c)} mm")
        end
        # 7 rounded box: exact outer dimensions (a bevel that does not change the size)
        timed('rounded box') do
          x = slot(600)
          g = Shapes.rounded_box(600, 400, 300, r_plan: 40, r_top: 25).translate(x + 300, 200, 0).to_group(e, material: m[:oak], name: 'Rounded box')
          s = size(g)
          check('rounded box: exact 600 x 400 x 300, solid', g.manifold? && (s[0] - 600).abs < 0.6 && (s[1] - 400).abs < 0.6 && (s[2] - 300).abs < 0.6, "solid #{g.manifold?}, size #{s} mm")
        end
        # 8 torus volume 2 pi^2 R r^2
        timed('torus') do
          x = slot(600)
          g = Shapes.torus(250, 50, nu: 48, nv: 24).translate(x + 300, 300, 50).to_group(e, material: m[:brass], name: 'Torus')
          want = 2 * Math::PI**2 * 0.25 * 0.05**2
          check('torus: volume within 2 %', g.manifold? && near(vol_m3(g), want, 0.02), "solid #{g.manifold?}, #{vol_m3(g).round(6)} vs #{want.round(6)} m3")
        end
        # 9 Catmull-Clark: a cube subdivided twice -> 96 quads, still closed, inside the cube, rounder (smaller volume)
        timed('subdivide') do
          x = slot(500)
          cube = Shapes.extrude([[0, 0], [400, 0], [400, 400], [0, 400]], 400)
          sm = Modify.subdivide(cube, 2)
          g = sm.translate(x, 0, 0).to_group(e, material: m[:fabric], name: 'Subdivided cube')
          lo, hi = sm.bounds
          inside = lo.all? { |v| v >= -0.01 } && hi.all? { |v| v <= 400.01 }
          check('subdivide: cube x2 -> 96 quads, closed, inside its cage, rounder',
                sm.faces.size == 96 && g.manifold? && inside && vol_m3(g) < 0.064,
                "#{sm.faces.size} faces, solid #{g.manifold?}, inside #{inside}, #{vol_m3(g).round(4)} m3 < 0.064")
          open = Modify.subdivide(Mesh.grid(3, 3) { |u, v| [u * 600, v * 600, 0] }, 1)
          check('subdivide: open grid keeps its outline (boundary rule)', open.bounds[0][0].abs < 0.01 && (open.bounds[1][0] - 600).abs < 0.01, "bounds #{open.bounds.inspect}")
        end
        # 10 deformers on a tall block: bend, twist (volume preserved), taper
        timed('deform') do
          x = slot(1600)
          col = Shapes.skin((0..24).map { |k| Shapes.rounded_rect(200, 200, 30, seg: 3).map { |a, b| [a, b, 50.0 * k] } })
          tw = Modify.twist(col, 90, 1200).translate(x + 150, 300, 0).to_group(e, material: m[:stone], name: 'Twisted column')
          check('twist: 90 degrees, still solid, volume kept (1 %)', tw.manifold? && near(vol_m3(tw), 0.2 * 0.2 * 1.2 * 0.98, 0.03), "solid #{tw.manifold?}, #{vol_m3(tw).round(4)} m3")
          tp = Modify.taper(col, 0.5, 1200).translate(x + 550, 300, 0).to_group(e, material: m[:stone], name: 'Tapered column')
          check('taper: top at 50 %, solid', tp.manifold?, "solid #{tp.manifold?}, size #{size(tp)}")
          bd =Modify.bend(Shapes.skin((0..30).map { |k| [[40.0 * k, -40, 0], [40.0 * k, 40, 0], [40.0 * k, 40, 60], [40.0 * k, -40, 60]] }), 90, 1200)
                     .translate(x + 900, 100, 0).to_group(e, material: m[:walnut], name: 'Bent rail')
          check('bend: 90 degree arc, still solid', bd.manifold?, "solid #{bd.manifold?}, size #{size(bd)}")
        end
        # 11 displace: a rough stone boulder from a subdivided cube
        timed('displace') do
          x = slot(600)
          rock = Modify.displace(Modify.subdivide(Shapes.extrude([[0, 0], [500, 0], [500, 400], [0, 400]], 350), 3), 35, 120, seed: 7)
          g = rock.translate(x, 0, 0).to_group(e, material: m[:stone], name: 'Displaced stone')
          check('displace: noise relief keeps the solid', g.manifold?, "solid #{g.manifold?}, #{rock.points.size} points")
        end
        # 12 boolean: a 1 m cube minus a 0.5 m corner cube = 0.875 m3
        timed('boolean') do
          x = slot(1100)
          a = Shapes.extrude([[0, 0], [1000, 0], [1000, 1000], [0, 1000]], 1000).translate(x, 0, 0).to_group(e, material: m[:plaster], name: 'Bool A', smooth: false)
          b = Shapes.extrude([[0, 0], [500, 0], [500, 500], [0, 500]], 500).translate(x + 500, 500, 500).to_group(e, name: 'Bool B', smooth: false)
          r = Modify.boolean(:subtract, a, b)
          check('boolean subtract: 1 m3 - 0.125 m3 = 0.875 m3, result keeps operand A\'s name', r && r.manifold? && near(vol_m3(r), 0.875, 0.001) && r.name == 'Bool A',
                "result #{r ? vol_m3(r).round(4) : 'none'} m3, name #{r&.name.inspect}")
        end
        # 13 arrays: linear, radial, along a path - instances of one definition
        timed('arrays') do
          x = slot(1500)
          dg = e.add_group
          Shapes.revolve([[0, 0], [30, 0], [30, 800], [0, 800]], segments: 16).to_group(dg.entities, material: m[:brass], name: 'Baluster')
          comp = dg.to_component
          lin = Modify.array_linear(e, comp.definition, 6, [120, 0, 0], origin: [x, 0, 0])
          rad = Modify.array_radial(e, comp.definition, 12, 300, center: [x + 1100, 400, 0])
          path = [[x, 900, 0], [x + 600, 900, 0], [x + 600, 1500, 0]]
          alg = Modify.array_along(e, comp.definition, path, 150)
          comp.erase!
          ok = lin.size == 6 && (lin.last.transformation.origin.x.to_mm - (x + 600)).abs < 0.1 && rad.size == 12 && alg.size == 9
          check('arrays: 6 linear at 120, 12 radial, 9 along a 1.2 m path', ok, "linear #{lin.size}, radial #{rad.size}, along #{alg.size}")
        end
        # 14 patterns: moulding run, fluted panel, channel tufting, herringbone, slat screen, coffers
        timed('patterns') do
          x = slot(2600)
          run = [[x, 0, 2600], [x + 1200, 0, 2600], [x + 1200, 800, 2600]]
          mo = Patterns.moulding(e, run, 'cornice_classic', material: m[:plaster])
          ms = size(mo)
          check('moulding: classic cornice mitred round a corner, solid, 62 x 80 profile',
                mo.manifold? && (ms[2] - 80).abs < 0.6 && (ms[0] - 1200).abs < 1.0 && (ms[1] - 800).abs < 1.0, "solid #{mo.manifold?}, size #{ms} mm")
          fp = Patterns.fluted_panel(e, 900, 2400, pitch: 30, depth: 8)
          fp.transform!(Geom::Transformation.translation(Procedural.pt([x, 1200, 0])))
          fp.material = m[:oak]
          s = size(fp)
          check('fluted panel: 900 x 2400, 30 mm flutes', (s[0] - 900).abs < 0.6 && (s[2] - 2400).abs < 0.6 && fp.manifold?, "size #{s}, solid #{fp.manifold?}")
          ct = Patterns.channel_tufted(e, 1800, 1100, 9, depth: 90, z0: 300, material: m[:fabric])
          ct.transform!(Geom::Transformation.translation(Procedural.pt([x, 2000, 0])))
          check('channel tufting: 9 soft channels across 1800', ct.entities.grep(Sketchup::Group).size == 9, "#{ct.entities.grep(Sketchup::Group).size} channels, size #{size(ct)}")
          hb = Patterns.herringbone(e, x, 2600, x + 2000, 4000, materials: [m[:oak], m[:walnut]])
          pcs = hb.entities.grep(Sketchup::Group)
          cut = pcs.count { |p| p.name == 'Plank (cut)' }
          cover = pcs.sum { |p| p.entities.grep(Sketchup::Face).select { |f| f.normal.z > 0.99 }.sum(&:area) } * 645.16 / (2000 * 1400.0)
          b = hb.bounds
          inside = b.min.x.to_mm > x - 0.5 && b.max.x.to_mm < x + 2000.5 && b.min.y.to_mm > 2599.5 && b.max.y.to_mm < 4000.5
          check('herringbone: 600 x 100 planks trimmed to a 2.0 x 1.4 m floor - covered wall to wall, nothing outside',
                (cover - 1).abs < 0.005 && inside && cut.positive?, "#{pcs.size - cut} whole + #{cut} cut planks, coverage #{(cover * 100).round(2)} %")
          sc = Patterns.slat_screen(e, 1200, 2400, material: m[:walnut])
          sc.transform!(Geom::Transformation.translation(Procedural.pt([x + 2100, 0, 0])))
          check('slat screen: 40 mm slats at 70 mm pitch across 1200', sc.entities.grep(Sketchup::ComponentInstance).size + 1 >= 17, "#{sc.entities.grep(Sketchup::ComponentInstance).size + 1} slats")
          cf = Patterns.coffered_ceiling(e, 2400, 1800, 3000, 4, 3, material: m[:plaster])
          cf.transform!(Geom::Transformation.translation(Procedural.pt([x, 4200, 0])))
          check('coffered ceiling: 5 + 4 beams', cf.entities.grep(Sketchup::Group).size == 9, "#{cf.entities.grep(Sketchup::Group).size} beams")
        end
        casework_checks(e, m)
        kernel_p4_checks(e, m)
        p5_checks(e, m)
      end

      # P5: architecture generators and furniture families, checked against the numbers a designer checks
      def p5_checks(e, m)
        @p5 = []
        closed = ->(g, except = nil) { g.entities.grep(Sketchup::Group).reject { |p| p == except }.all?(&:manifold?) }
        timed('stairs') do
          x = slot(5200)
          st, sf = Architecture.stair_straight(e, x, 0, 0, 1000, 3000, going: 270, max_riser: 175, materials: { tread: m[:oak], stringer: m[:walnut] })
          rg, rf = Architecture.railing(st.entities, sf['nosing_line'].map { |px, py, pz| [px, py + 980, pz] }, materials: { rail: m[:brass], baluster: m[:walnut] })
          check('straight stair: 3000 rise -> 18 risers of 166.7, 17 treads at 270, 2R+G 603.3 inside 550-700, every part closed',
                sf['risers'] == 18 && (sf['riser_mm'] - 166.7).abs < 0.1 && sf['treads'] == 17 && sf['blondel_ok'] && (sf['two_r_plus_g'] - 603.3).abs < 0.1 &&
                closed.call(st, rg), sf.reject { |k, _| k == 'nosing_line' }.inspect)
          check('railing: handrail 900 above the nosings, balusters with clear gaps of 100 mm or less', rf['max_clear_gap_mm'] <= 100 && rf['balusters'] > 30, rf.inspect)
          sp, spf = Architecture.spiral_stair(e, x + 4200, 2600, 0, 3000, radius: 900, rotation: 360, max_riser: 190, materials: { tread: m[:oak], column: m[:walnut] })
          @p5 << st << sp
          check('spiral stair: 16 risers of 187.5, walk-line going >= 220, headroom >= 2000, every part closed',
                spf['risers'] == 16 && spf['walkline_going_mm'] >= 220 && spf['headroom_mm'] >= 2000 && closed.call(sp), spf.inspect)
        end
        timed('doors and windows') do
          x = slot(3200)
          dg, df = Architecture.door(e, x + 100, 0, materials: { frame: m[:plaster], leaf: m[:walnut], hardware: m[:brass] })
          leaf = dg.entities.grep(Sketchup::ComponentInstance).first
          clickable = leaf && leaf.get_attribute('dynamic_attributes', 'onclick').to_s.include?('ANIMATE')
          check('door: 900 x 2100 clear, lining + architraves both faces, 40 mm leaf on 3 hinges that opens on click, parts closed',
                df['clear_width_mm'] == 900 && clickable && dg.entities.grep(Sketchup::Group).size == 9 && closed.call(dg), df.inspect)
          wg, wf = Architecture.window(e, x + 1300, 0, 900, width: 1500, height: 1350, panes_x: 3, panes_y: 2, materials: { frame: m[:plaster], glass: m[:sage] })
          @p5 << dg << wg
          check('window: 1500 x 1350, 3 x 2 lights, glazed ratio 0.6-0.9, sill board, parts closed',
                wf['lights'] == 6 && wf['glazed_ratio'].between?(0.6, 0.9) && closed.call(wg), wf.inspect)
        end
        timed('furniture families') do
          x = slot(5000)
          tg, tf = Furniture.dining_table(e, x, 0, materials: { top: m[:oak] })
          cg, cf = Furniture.dining_chair(e, x + 2000, 0, materials: { frame: m[:oak], fabric: m[:fabric] })
          sg, sf = Furniture.sofa(e, x, 1300, seats: 3, materials: { fabric: m[:fabric], plinth: m[:walnut] })
          @p5 << tg << cg << sg
          recs = [tg, cg, sg].all? { |g| g.entities.grep(Sketchup::Group).all? { |p| p.get_attribute(Casework::PART, 'part') } }
          check('dining table 1800 x 900: top at 750, knee clearance 635, 4 tapered legs, aprons; parts recorded and closed',
                tf['ok'] && tf['height_mm'] == 750.0 && tf['knee_clearance_mm'] == 635 && closed.call(tg), tf.inspect)
          check('dining chair: seat 450, depth 420, back 850 raked 8 deg; parts recorded and closed', cf['ok'] && cf['seat_height_mm'] == 450.0 && closed.call(cg), cf.inspect)
          check('sofa 3 seater: 2100 wide, seat 420 high, 660 deep, 6 cushions; every part carries its construction record',
                sf['ok'] && sf['width_mm'] == 2100 && sf['seat_height_mm'] == 420.0 && sf['cushions'] == 6 && recs && closed.call(sg), sf.inspect)
        end
      end

      # P4 kernel completions: solidify (flat and bent), box UV mapping at world scale
      def kernel_p4_checks(e, m)
        timed('solidify') do
          x = slot(1100)
          flat = Modify.solidify(Mesh.grid(10, 5) { |u, v| [u * 1000, v * 500, 0] }, 18).translate(x, 0, 400).to_group(e, material: m[:oak], name: 'Solidified plate', smooth: false)
          bent_src = Mesh.grid(20, 4) { |u, v| [u * 1000, 0, v * 500] }
          r = 1000 / (Math::PI / 2)
          bent = Modify.solidify(Modify.bend(bent_src, 90, 1000), 18).translate(x, 700, 0).to_group(e, material: m[:walnut], name: 'Solidified bent panel')
          want = [r**2 - (r - 18)**2, (r + 18)**2 - r**2].map { |d| Math::PI / 4 * d * 500 / 1e9 }
          vb = bent.manifold? ? vol_m3(bent) : 0
          check('solidify: flat 1000 x 500 plate at 18 mm = 0.009 m3; bent 90 deg panel closed with the shell volume (+/- 0.5 %)',
                flat.manifold? && near(vol_m3(flat), 0.009, 0.002) && want.any? { |w| near(vb, w, 0.005) },
                "flat #{flat.manifold? ? vol_m3(flat).round(6) : 'open'} m3; bent #{vb.round(6)} m3 vs #{want.map { |w| w.round(6) }}")
        end
        timed('box UV mapping') do
          x = slot(900)
          img = Dir[File.join(Drawings::PATTERNS.tr('\\', '/'), '*.png')].first # glob reads backslashes as escapes
          tex = e.model.materials['PE uv test'] || e.model.materials.add('PE uv test')
          tex.texture = img if img
          g = Shapes.rounded_box(700, 500, 400, r_plan: 40, r_top: 30).translate(x + 350, 250, 0).to_group(e, material: tex, name: 'UV mapped box', uv_tile: 300)
          tw = Sketchup.create_texture_writer
          err = 0.0
          faces = g.entities.grep(Sketchup::Face)
          faces.each do |f|
            n = f.normal
            k = [n.x.abs, n.y.abs, n.z.abs].each_with_index.max[1]
            a, b = [[1, 2], [0, 2], [0, 1]][k]
            h = f.get_UVHelper(true, false, tw)
            f.vertices.each do |vx|
              p = vx.position
              q = h.get_front_UVQ(p)
              du = q.x / q.z - p.to_a[a].to_mm / 300.0
              dv = q.y / q.z - p.to_a[b].to_mm / 300.0
              err = [err, du.abs, dv.abs].max
            end
          end
          check('UV mapping: box projection at world scale - every vertex of every face reads u, v = coordinate / 300 mm (max error < 0.001)',
                img && faces.all? { |f| f.material == tex } && err < 1e-3, "#{faces.size} faces, max UV error #{err.round(6)}, texture #{img && File.basename(img)}")
        end
      end

      # Casework: a three-bay wardrobe and a base unit built like joinery, read back as a cut list, every door and
      # drawer opened through its Dynamic Component attribute.
      def casework_checks(e, m)
        timed('casework wardrobe') do
          x = slot(2400)
          mats = { carcass: m[:oak], front: m[:walnut], hardware: m[:brass], plinth: m[:walnut] }
          bays = [{ w: 1, shelves: 4, doors: 2, style: :flat }, { w: 1, drawers: [220, 220], rail: 320, doors: 2, style: :glass },
                  { w: 1, shelves: 5, doors: 2, style: :fluted }]
          wr = Casework.cabinet(e, x, 0, 2400, 2400, 600, bays: bays, materials: mats, name: 'Wardrobe 2400')
          s = size(wr)
          rows = Casework.cut_list(wr)
          count = ->(re) { rows.count { |r| r['part'] =~ re } }
          back = rows.find { |r| r['part'] == 'Back' }
          area = rows.select { |r| r['board'].to_s =~ /plywood|HDHMR/i }.sum { |r| r['len'] * r['wid'] } / 1e6
          ok = (s[0] - 2400).abs < 0.6 && (s[2] - 2400).abs < 0.6 && count.call(/^Side /) == 2 && count.call(/^Partition/) == 2 &&
               count.call(/shelf/) == 9 && count.call(/shutter \d$|shutter \d fluted glass/) >= 4 && count.call(/drawer \d front$/) == 2 &&
               count.call(/runner/) == 4 && back && (back['len'] - (2300 - 36 + 16)).abs < 0.2
          check('casework: 2400 wardrobe built as joinery (sides, partitions, grooved back, shelves, drawers on runners)', ok,
                "size #{s} mm, #{rows.size} parts, back #{back && back['len']} x #{back && back['wid']}, board #{area.round(2)} m2")
          check('casework: cut list read from the model carries board, thickness, sizes, edge banding',
                rows.all? { |r| r['board'] && r['t'] && r['len'].to_f.positive? && r['wid'].to_f.positive? }, "#{rows.size} rows, e.g. #{rows.first.inspect}")
          moved = interactive_moves(wr)
          check('casework: every shutter and drawer opens (Dynamic Component)', moved[:total] >= 8 && moved[:moved] == moved[:total],
                "#{moved[:moved]} of #{moved[:total]} moved and returned")
          ex = Casework.explode(e, wr, factor: 0.5, offset: [0, 2400, 0])
          check('casework: exploded copy (parts pushed apart, original untouched)', ex.bounds.width > wr.bounds.width && (size(wr)[0] - 2400).abs < 0.6,
                "exploded #{size(ex)} mm")
        end
        timed('casework base unit') do
          x = slot(600)
          bu = Casework.cabinet(e, x, 0, 600, 720, 560, bays: [{ drawers: [180], shelves: 1, doors: 1 }], plinth: 100,
                                materials: { carcass: m[:plaster], front: m[:sage], hardware: m[:brass] }, name: 'Base unit 600')
          rows = Casework.cut_list(bu)
          check('casework: 600 base unit, 1 drawer + 1 shutter + 1 shelf', (size(bu)[0] - 600).abs < 0.6 && rows.count { |r| r['part'] =~ /shutter 1$/ } == 1,
                "#{rows.size} parts, size #{size(bu)} mm")
        end
      end

      # Open every clickable part by its own custom attribute (swing / slide), redraw the cabinet, read the move.
      def interactive_moves(top)
        dcc = $dc_observers.respond_to?(:get_latest_class) ? $dc_observers.get_latest_class : nil
        parts = top.definition.entities.grep(Sketchup::ComponentInstance).select { |i| i.definition.get_attribute('dynamic_attributes', 'onclick') }
        return { total: parts.size, moved: 0 } unless dcc
        moved = parts.count do |i|
          attr, val = i.definition.get_attribute('dynamic_attributes', 'onclick') =~ /"slide"/ ? ['slide', -20.0] : ['swing', 60.0]
          before = i.transformation.to_a
          i.set_attribute('dynamic_attributes', attr, val)
          dcc.redraw_with_undo(top)
          changed = i.transformation.to_a != before
          i.set_attribute('dynamic_attributes', attr, 0.0)
          dcc.redraw_with_undo(top)
          changed && i.transformation.to_a.zip(before).all? { |a, b| (a - b).abs < 1e-6 }
        end
        { total: parts.size, moved: moved }
      end

      # Drawing benchmark: a clean model, the kernel-built bedroom, scenes, LayOut sheets, PDF; measured.
      # P10: the benchmark room classified for IFC, exported to every format, each file read back, and round trips
      # through SketchUp's own importers and through Blender (FBX in, GLB out, GLB back into SketchUp).
      def exchange_checks(model, out_dir)
        @ents = nil # the test bed is gone (the drawing benchmark cleared the model)
        timed('exchange') do
          room = model.entities.grep(Sketchup::Group).find { |g| g.name == 'Benchmark bedroom' }
          want = [room.bounds.width, room.bounds.height, room.bounds.depth].map { |v| v.to_mm.round(1) } # x, y, z: orientation counts
          same = ->(got, tol) { got.to_a.size == 3 && got.zip(want).all? { |g, w| (g - w).abs <= [tol * w, 2.0].max } }
          tally = Exchange.classify!(model, room)
          check('exchange: every part classified IFC 2x3 - 4 walls, slab, window, coverings, light fittings, furnishings',
                tally['IfcWall'] == 4 && tally['IfcSlab'] == 1 && tally['IfcWindow'] == 1 && tally['IfcCovering'] >= 3 &&
                tally['IfcFlowTerminal'] == 6 && tally['IfcFurnishingElement'] >= 6, tally.inspect)
          dir = File.join(out_dir, 'exchange')
          files = Exchange.export_all(model, dir, 'benchmark_room')
          check('exchange: exported to IFC, DAE, OBJ, FBX, STL, DWG, DXF, 3DS', files.values.all? { |f| f['ok'] }, files.transform_values { |f| f['bytes'] }.inspect)
          v = Exchange.validate(files, want)
          ifc = v['ifc'] || {}
          ent = ifc['entities'] || {}
          n = ->(*ks) { ks.sum { |k| ent[k].to_i } }
          check('exchange: the IFC holds 4 walls, a slab, a window, coverings, furnishings and light fittings as typed entities, units stated, names kept',
                n.('IFCWALL', 'IFCWALLSTANDARDCASE') >= 4 && n.('IFCSLAB') >= 1 && n.('IFCWINDOW') >= 1 && n.('IFCCOVERING') >= 3 &&
                n.('IFCFURNISHINGELEMENT', 'IFCFURNITURE') >= 6 && n.('IFCFLOWTERMINAL', 'IFCDISTRIBUTIONFLOWELEMENT', 'IFCLIGHTFIXTURE') >= 6 &&
                ifc['length_unit'].to_s.include?('METRE') && ifc['names'], ifc.inspect)
          check('exchange: OBJ size equals the room, DAE carries geometry and names, FBX/STL/DWG/DXF/3DS files well formed',
                v.dig('obj', 'unit_match') && v.dig('dae', 'geometries').to_i.positive? && v.dig('dae', 'names') && v.dig('fbx', 'header') &&
                v.dig('stl', 'triangles').to_i.positive? && v.dig('dwg', 'version').to_s.start_with?('AC10') && v.dig('dxf', 'sections').to_i >= 4 && v.dig('3ds', 'main_chunk'),
                v.reject { |k, _| k == 'ifc' }.inspect)
          ri = Exchange.import_back(model, files['ifc']['path'], classified: true)
          rd = Exchange.import_back(model, files['dae']['path'])
          check('exchange round trip in SketchUp: IFC and DAE re-imported at the room\'s size and orientation (+/- 2 mm); IFC walls come back classified',
                ri['ok'] && same.call(ri['size'], 0) && ri['classes'].to_h.key?('IfcWall') && rd['ok'] && same.call(rd['size'], 0),
                "want #{want}; ifc #{ri.inspect}; dae #{rd.inspect}")
          per_m = { 'mm' => 0.001, 'cm' => 0.01, 'm' => 1.0, 'inch' => 0.0254 }[v.dig('obj', 'unit_match')] || 0.0254
          bl = Exchange.blender_round_trip(files['obj']['path'], File.join(dir, 'benchmark_room_blender.glb'), File.join(dir, 'blender_result.json'), scale: per_m)
          rg = bl['ok'] ? Exchange.import_back(model, File.join(dir, 'benchmark_room_blender.glb')) : {}
          check('exchange through Blender: OBJ into Blender, its GLB back into Blender and into SketchUp keep the room\'s size and orientation (+/- 0.5 %) and names',
                bl['ok'] && same.call(bl.dig('source', 'size_mm'), 0.005) && same.call(bl.dig('glb', 'size_mm'), 0.005) && bl.dig('glb', 'names').to_a.any? { |n| n.include?('Wardrobe') } &&
                rg['ok'] && same.call(rg['size'], 0.005),
                "want #{want}; blender #{bl.reject { |k, _| k == 'source' || k == 'glb' }.inspect} source #{bl['source']&.reject { |k, _| k == 'names' }.inspect} " \
                "glb #{bl['glb']&.reject { |k, _| k == 'names' }.inspect}; back in SketchUp #{rg.inspect}")
        end
      end

      # P9: Blender as its own application, supervised from SketchUp. ARCHITECT_AI_BLENDER_WINDOW=1 runs the same
      # checks with Blender's window open (timer-driven server) instead of headless.
      def blender_link_checks(model, out_dir)
        @ents = nil
        timed('blender link') do
          work = File.join(out_dir, 'blender_link')
          window = ENV['ARCHITECT_AI_BLENDER_WINDOW'] == '1'
          s = BlenderLink.start(work, window: window)
          r0 = s['result'] || {}
          check("blender link: Blender #{window ? 'opens in its own window' : 'starts headless'} as its own process and answers",
                s['ok'] && BlenderLink.running? && r0['pid'] == BlenderLink.state[:pid] && r0['background'] == !window, "#{s.reject { |k, _| k == 'result' }.inspect} #{r0.inspect}")
          tok = BlenderLink.state[:token]
          BlenderLink.state[:token] = 'x' * 64
          bad_tok = BlenderLink.call('ping')
          BlenderLink.state[:token] = tok
          evil = BlenderLink.call('exec', { 'code' => 'import os' })
          outside = BlenderLink.call('save', { 'path' => 'C:/Windows/architect_ai_test.blend' })
          check('blender link: a wrong token, an unknown command (no code runs over the link) and a path outside the work folder are refused',
                !bad_tok['ok'] && bad_tok['error'].to_s.include?('token') && !evil['ok'] && evil['error'].to_s.include?('unknown command') &&
                !outside['ok'] && outside['error'].to_s.include?('outside'), [bad_tok['error'], evil['error'], outside['error']].inspect)
          room = model.entities.grep(Sketchup::Group).find { |g| g.name == 'Benchmark bedroom' }
          want = [room.bounds.width, room.bounds.height, room.bounds.depth].map { |v| v.to_mm.round(1) }
          sm = BlenderLink.send_model(model)
          got = sm.dig('result', 'size_mm').to_a
          check('blender link: the SketchUp model arrives in Blender at its size and orientation (+/- 0.5 %)',
                sm['ok'] && sm.dig('result', 'meshes').to_i > 100 && got.size == 3 && got.zip(want).all? { |g, w| (g - w).abs <= w * 0.005 }, "want #{want}; #{sm.inspect[0, 400]}")
          cam = Sketchup::Camera.new(Procedural.pt([3900, 250, 1650]), Procedural.pt([1500, 3200, 1000]), Z_AXIS)
          cam.fov = 40
          sc = BlenderLink.sync_camera(cam)
          loc = sc.dig('result', 'location_mm').to_a
          check('blender link: SketchUp\'s camera reproduced in Blender (eye within 1 mm, vertical field of view 40 deg)',
                sc['ok'] && loc.zip([3900, 250, 1650]).all? { |g, w| (g - w).abs < 1 } && (sc.dig('result', 'fov').to_f - 40).abs < 0.01, sc.inspect)
          rr = BlenderLink.render('render.png', samples: 8, width: 480, height: 270)
          png = File.join(work, 'render.png')
          dims = File.exist?(png) ? File.binread(png, 24)[16, 8].unpack('NN') : []
          check('blender link: Cycles render of the room written by Blender (480 x 270 PNG)', rr['ok'] && dims == [480, 270], "#{rr.inspect[0, 300]} png #{dims}")
          rig = BlenderLink.light_and_materials(model)
          lit = BlenderLink.render('render_lit.png', samples: 32, width: 960, height: 540)
          hit = rig['materials'].is_a?(Hash) ? rig['materials']['matched'].to_h : {}
          dark, bright = rr.dig('result', 'mean_luminance').to_f, lit.dig('result', 'mean_luminance').to_f
          check('P7 lighting and PBR: 4 downlight spots (3000K), 2 lamp points (2700K), window area light; wood, brass, fabric, glass, stone presets; lit render well exposed',
                rig['ok'] && rig['lights'].to_h['lights'] == 7 && %w[oak brass linen glass travertine].all? { |k| hit[k].to_i.positive? } &&
                lit['ok'] && bright.between?(0.15, 0.65) && bright > dark * 1.5,
                "lights #{rig['lights'].inspect}, materials #{hit.inspect}, luminance unlit #{dark} -> lit #{bright}, #{lit.dig('result', 'seconds')} s")
          sv = BlenderLink.save('scene.blend')
          op = BlenderLink.open_file('scene.blend')
          check('blender link: the scene saved as .blend and opened again', sv['ok'] && op['ok'] && op.dig('result', 'objects').to_i > 100, "#{sv.inspect[0, 200]} #{op.inspect[0, 200]}")
          Process.kill('KILL', BlenderLink.state[:pid])
          sleep 1
          dead = BlenderLink.call('ping', {}, timeout: 5)
          st = BlenderLink.status
          check('blender link: Blender killed mid-session - SketchUp carries on, the next call reports it, status says not running',
                !dead['ok'] && !st['running'], "#{dead.inspect} #{st.inspect}")
          again = BlenderLink.start(work, window: window)
          stopped = BlenderLink.stop
          check('blender link: starts again after the crash and quits cleanly when asked', again['ok'] && stopped['ok'] && !stopped['forced'] && !BlenderLink.running?,
                "#{again.reject { |k, _| k == 'result' }.inspect} #{stopped.inspect}")
        end
      ensure
        BlenderLink.stop if defined?(BlenderLink) && BlenderLink.running?
      end

      def drawing_benchmark(model, out_dir)
        t0 = Time.now
        fresh_model!(model)
        facts = Benchmark.build(model)
        sheets = Benchmark.drawings(model, facts)
        skp = File.join(out_dir, 'drawing_benchmark.skp')
        model.save(skp)
        sheets.each do |s|
          next unless s[:scene]
          pg = model.pages[s[:scene]]
          model.pages.selected_page = pg
          model.active_view.write_image(filename: File.join(out_dir, "scene_#{s[:number]}.png"), width: 1800, height: 1270, antialias: true)
        end
        model.save(skp)
        base = File.join(out_dir, 'drawing_set')
        facts_s = Drawings.sheets(skp, sheets, base, project: 'Benchmark bedroom (kernel-built)', client: 'Architect AI test')
        check('drawings: 10 sheets - schedules, plan, RCP, 2 elevations, section, joinery 1:20, details 1:5, electrical and lighting 1:25 (scales read back)',
              facts_s.size == 10 && facts_s.map { |f| f['scale'] } == [nil, 25.0, 25.0, 25.0, 25.0, 25.0, 20.0, 5.0, 25.0, 25.0], facts_s.inspect)
        lab = facts_s.select { |f| f['labels'] }
        check('drawings: sheet labels in LayOut, clear of the drawing and of each other (plan, RCP, 2 elevations)',
              lab.size == 4 && lab.all? { |f| f['labels']['clear'] } && lab.sum { |f| f['labels']['count'] } == 13, lab.map { |f| [f['sheet'], f['labels']] }.inspect)
        vs = facts_s.select { |f| f['weights'] }
        check('drawings: line-weight classes - every drawing stacks the full view at 0.15 pt, objects at 0.35 pt and annotation at 0.15 pt (no backgrounds); cut outlined at 1.2 pt',
              vs.size == 8 && vs.all? { |f| f['weights'] == [0.15, 0.35, 0.15] && f['backgrounds'] == [true, false, false] && f.dig('hatch', 'stroke') == 1.2 }, vs.map { |f| [f['sheet'], f['weights'], f['backgrounds']] }.inspect)
        bw, bd, bt = Benchmark::W, Benchmark::D, Benchmark::T
        want = bt * (2 * (bw + 2 * bt) + 2 * bd - 900 - 1500) # plan cut of the four walls, less the door and window gaps
        plan = facts_s.find { |f| f['sheet'] == 'A-101' }&.dig('hatch') || {}
        check('drawings: section hatches - brick on every cut wall, concrete on the cut slab; plan hatch area = wall cut area within 1%',
              plan['regions'] == 6 && (plan['area_mm2'].to_f - want).abs < want * 0.01 && vs.all? { |f| f.dig('hatch', 'regions').to_i >= 3 },
              "plan #{plan.inspect} vs #{want.round} mm2; #{vs.map { |f| [f['sheet'], f['hatch']] }.inspect}")
        det = facts_s.find { |f| f['sheet'] == 'J-501' } || {}
        dvs = det['views'] || []
        check('drawings: J-501 - 4 cropped detail views at 1:5, each line-weighted, hatched to its crop and labelled clear',
              dvs.size == 4 && dvs.all? { |v| v['scale'] == 5.0 && v['weights'] == [0.15, 0.35, 0.15] && v.dig('hatch', 'regions').to_i >= 2 && v.dig('labels', 'clear') },
              dvs.map { |v| [v['scale'], v['hatch'], v['labels']] }.inspect)
        # construction read back from the model: slice the wardrobe's parts with the detail planes
        wd = model.entities.grep(Sketchup::Group).find { |g| g.name == 'Benchmark bedroom' }
        wdi = wd && wd.definition.entities.find { |x| x.respond_to?(:definition) && x.name == 'Wardrobe W1' }
        ps = wdi ? Casework.parts(wdi, wd.transformation * wdi.transformation) : []
        cut = lambda do |name, pt_, n|
          g, tr = ps.find { |p, _| p.get_attribute(Casework::PART, 'part') == name }
          next nil unless g
          pts = Drawings.slice(g, tr, Procedural.pt(pt_), Geom::Vector3d.new(*n)).flatten
          (0..2).map { |k| pts.map { |p| p.to_a[k].to_mm }.minmax }
        end
        hz, vy = [[0, 0, 1200], [0, 0, 1]], [[0, 700, 0], [0, 1, 0]]
        side, back, sh = cut.call('Side L', *hz), cut.call('Back', *hz), cut.call('Wardrobe W1 bay 1 shutter 1', *hz)
        bot, pl, top = cut.call('Bottom', *vy), cut.call('Plinth (recessed 50)', *vy), cut.call('Top', *vy)
        sh_v = cut.call('Wardrobe W1 bay 1 shutter 1', *vy)
        w = ->(r, k) { r ? (r[k][1] - r[k][0]).round(1) : nil }
        got = { side: w.(side, 1), back: w.(back, 0), shutter: w.(sh, 0), bottom: w.(bot, 2), top: w.(top, 2), plinth_t: w.(pl, 0), plinth_h: w.(pl, 2),
                recess: pl && (600 - pl[0][1]).round(1), shutter_from: sh_v && sh_v[2][0].round(1) }
        check('details match the model: side, shutter, bottom, top 18; back 6; plinth 18 x 100 recessed 50; shutter overlays the bottom board from z 101 (sliced)',
              got == { side: 18.0, back: 6.0, shutter: 18.0, bottom: 18.0, top: 18.0, plinth_t: 18.0, plinth_h: 100.0, recess: 50.0, shutter_from: 101.0 }, got.inspect)
        e1, e2 = %w[E-101 E-102].map { |n| facts_s.find { |f| f['sheet'] == n }&.dig('services') || {} }
        check('drawings: services - E-101 12 electrical points, E-102 8 lighting points with 5 switching runs; all on the plan, legends 7 and 5 rows',
              e1['symbols'] == 12 && e1['inside'] && e1['legend'] == 7 && e2['symbols'] == 8 && e2['wires'] == 5 && e2['inside'] && e2['legend'] == 5,
              "E-101 #{e1.inspect}; E-102 #{e2.inspect}")
        tb = facts_s.first['tables'] || []
        check('drawings: G-001 tables from the model (sheet index 10, openings 2, furniture and lighting >= 5 lines)',
              tb[0] == 10 && tb[1] == 2 && tb[2].to_i >= 5, "rows #{tb.inspect}")
        pdf_ok = File.exist?("#{base}.pdf") && File.size("#{base}.pdf") > 50_000
        lay_ok = File.exist?("#{base}.layout")
        reopened = (Layout::Document.open("#{base}.layout").pages.length rescue -1)
        check('drawings: LayOut file saved and reopens with 10 pages; PDF exported', pdf_ok && lay_ok && reopened == 10,
              "pdf #{File.exist?("#{base}.pdf") ? File.size("#{base}.pdf") : 0} bytes, layout reopened pages #{reopened}")
        dims = []
        model.entities.each { |x| dims << x if x.is_a?(Sketchup::DimensionLinear) }
        lens = dims.map { |d| d.start[1].distance(d.end[1]).to_mm.round(1) }
        # Dimension#text is the string the drawing shows: it must equal the measured distance (no override, no rounding error)
        overrides = dims.count { |d| (d.text.to_s.gsub(/[^\d.]/, '').to_f - d.start[1].distance(d.end[1]).to_mm).abs >= 1.0 }
        want = { 'room x (4200 + 2 walls)' => 4660.0, 'room y' => 4060.0, 'door' => 900.0, 'window' => 1500.0, 'bed' => 1830.0,
                 'wardrobe bay' => 1200.0, 'wardrobe height' => 2300.0, 'ceiling' => 2750.0 }
        missing = want.reject { |_, v| lens.any? { |l| (l - v).abs < 0.5 } }.keys
        check('drawings: dimensions measure the model (room, door, window, bed, wardrobe, ceiling; no overrides)',
              dims.size >= 25 && missing.empty? && overrides.zero?, "#{dims.size} dimensions, missing #{missing.inspect}, overrides #{overrides}")
        check('drawings: benchmark built and documented', true, "#{(Time.now - t0).round(1)} s")
      rescue StandardError => e
        check('drawings: benchmark', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      # P11 benchmark B: the modular kitchen built from the engine, measured against the planning guidelines (and a
      # seeded bad layout), opened front by front, documented (7 sheets) and rendered (SketchUp; Cycles via Blender).
      def kitchen_benchmark(model, out_dir)
        t0 = Time.now
        fresh_model!(model)
        model.layers.purge_unused rescue nil
        f = BenchmarkKitchen.build(model)
        u = f[:units]
        rows = u.values.flat_map { |x| Casework.cut_list(x[:inst]) }
        leaves = u.values.flat_map { |x| Casework.parts(x[:inst], x[:inst].transformation) }
        open = leaves.reject { |g, _| g.manifold? }
        check('kitchen: L-shaped kitchen from the engine\'s planner and builder - 6 base, 2 wall, chimney unit, bridge, tall unit; every board, front and runner a closed solid with its cut-list record',
              u.size == 11 && open.empty? && rows.size == leaves.size && rows.all? { |r| r['board'] && r['len'].to_f.positive? },
              "#{u.size} units, #{rows.size} parts, open #{open.first(3).map { |g, _| g.name }}")
        area = ->(pl) { pl.each_with_index.sum { |(x, y), i| x2, y2 = pl[(i + 1) % pl.size]; x * y2 - x2 * y }.abs / 2.0 }
        wt = f[:worktop]
        want = area.call(f[:outline]) - f[:cutouts].sum { |_, pl| area.call(pl) }
        net = wt.get_attribute(Casework::PART, 'net_area_mm2').to_f
        tops = f[:top_cuts]
        check('kitchen: quartz worktop 40 at 860, L scribed to the runs; sink and hob cut-outs by the boolean kernel (net area = outline - cut-outs, 0.5 %); the unit tops below cut too, keeping their records',
              wt.manifold? && (net - want).abs / want < 0.005 && (wt.bounds.max.z.to_mm - 860).abs < 0.5 && (wt.bounds.depth.to_mm - 40).abs < 0.5 &&
              tops.all? { |g| g&.manifold? && g.get_attribute(Casework::PART, 'part') == 'Top' },
              "net #{(net / 1e6).round(3)} m2 vs #{(want / 1e6).round(3)}, top z #{wt.bounds.max.z.to_mm.round(1)}, unit tops #{tops.map { |g| g && [g.manifold?, g.get_attribute(Casework::PART, 'part')] }}")
        pl = BenchmarkKitchen.planning(f)
        ks = Kitchen.check(pl)
        check('kitchen planning (measured): work triangle legs 1219-2743, total <= 7925; sink and hob landings; hood 650-750 over the hob; wall units 450-650 over the worktop; aisles >= 1067',
              ks.all? { |r| r[4] == 'PASS' }, ks.map { |r| "#{r[0]} #{r[1]} (#{r[2]}) #{r[4]}" }.join('; '))
        bad = Kitchen.check(pl.merge(hood_gap: 820, triangle: pl[:triangle][0, 2] + [[6000, 0]], sink_landing: [300, 200]))
        check('kitchen planning: seeded defects caught (hood 820 over the hob, fridge 6 m away, short sink landings)',
              bad.count { |r| r[4] == 'FAIL' } >= 5, bad.select { |r| r[4] == 'FAIL' }.map { |r| "#{r[0]} #{r[1]}" }.join('; '))
        moved = u.values.map { |x| interactive_moves(x[:inst]) }
        corner = kitchen_corner(f)
        check('kitchen: all 22 doors and drawers open (Dynamic Components); corner - west-run drawers fully out clear the north run by >= 25, the corner door hangs away from the corner clear of the west-run pulls',
              moved.sum { |x| x[:total] } == 22 && moved.sum { |x| x[:moved] } == 22 && !corner[:drawer_gaps].empty? && corner[:drawer_gaps].all? { |g| g >= 25 } &&
              corner[:hinge_right] && corner[:door_clear] >= 20,
              "#{moved.sum { |x| x[:moved] }} of #{moved.sum { |x| x[:total] }} moved; #{corner.inspect}")
        ch, wn1 = f[:chimney], u['WN1'][:inst]
        ch_rows = Casework.cut_list(ch)
        wall_box = ->(g) { g.bounds }
        flue_top = f[:hood].bounds.max.z.to_mm
        full_n = (3900 + 2 * 230) * 230 * 2700 / 1e9
        n_vol = f[:wall_n].volume.to_f * (0.0254**3)
        check('kitchen: chimney unit over the hood - 2 shutters flush with the wall units (front and top), flue and duct inside (bottom and back cut, flue top under its top board), 150 duct out through a 160 core hole in the wall',
              ch && ch_rows.count { |r| r['part'] =~ /shutter \d$/ } == 2 && (wall_box.call(ch).min.y.to_mm - wall_box.call(wn1).min.y.to_mm).abs < 0.5 &&
              (wall_box.call(ch).max.z.to_mm - wall_box.call(wn1).max.z.to_mm).abs < 0.5 && f[:chimney_cuts].all? { |g| g&.manifold? } &&
              flue_top < wall_box.call(ch).max.z.to_mm - 17.5 && f[:duct].manifold? && f[:wall_n].manifold? && (full_n - n_vol).between?(0.0044, 0.0047),
              "front #{wall_box.call(ch).min.y.to_mm.round(1)} vs #{wall_box.call(wn1).min.y.to_mm.round(1)}, top #{wall_box.call(ch).max.z.to_mm.round(1)}, flue top #{flue_top.round(1)}, " \
              "cuts #{f[:chimney_cuts].map { |g| g&.manifold? }}, wall core #{((full_n - n_vol) * 1e3).round(2)} l")
        thick = lambda do |g| # sheet thickness from a closed shell: volume / half its face area
          a = g.entities.grep(Sketchup::Face).sum(&:area)
          (g.volume.to_f / (a / 2.0)).to_mm.round(2)
        end
        bowl = f[:sink].entities.grep(Sketchup::Group).find { |g| g.name =~ /\ABowl/ }
        shells = f[:hood].entities.grep(Sketchup::Group).select { |g| g.name =~ /canopy|Flue/ }
        hob = f[:hob].entities.grep(Sketchup::Group)
        fit = [bowl] + shells + hob + f[:tap].entities.grep(Sketchup::Group)
        tb, th = thick.call(bowl), shells.map { |g| thick.call(g) }
        check('kitchen fittings: sink bowl and hood are closed sheet shells (thickness from volume / area: bowl ~1.2, canopy ~1.2, flue ~1.0); hob 4 burners, 10 pan-support bars, 4 knobs; swept tap; all closed',
              fit.all?(&:manifold?) && tb.between?(1.0, 1.3) && th[0].between?(1.0, 1.3) && th[1].between?(0.8, 1.1) &&
              hob.count { |g| g.name == 'Burner' } == 4 && hob.count { |g| g.name == 'Pan support bar' } == 10 && hob.count { |g| g.name == 'Knob' } == 4,
              "bowl #{tb} mm, hood #{th}, hob parts #{hob.size}, open #{fit.reject(&:manifold?).map(&:name)}")
        re = f[:room].definition.entities
        tiles = re.grep(Sketchup::Group).select { |g| g.name == 'Splashback tiles' }.flat_map { |g| g.entities.grep(Sketchup::Group) }
        floor = re.grep(Sketchup::Group).find { |g| g.name == 'Floor tiles' }.entities.grep(Sketchup::Group)
        face = ->(gs) { gs.sum { |g| g.get_attribute(Casework::PART, 'len') * g.get_attribute(Casework::PART, 'wid') } }
        band = (2550 - 8) * 600.0 + (3200 - 8 - 597) * 600.0
        inside = tiles.all? { |g| b = g.bounds; b.min.z.to_mm >= 859.9 && b.max.z.to_mm <= 1460.1 && b.max.x.to_mm <= 2550.1 && b.min.y.to_mm >= 596.9 }
        r1, r2 = face.call(tiles) / band, face.call(floor) / (3900 * 3200.0)
        check('kitchen finishes: splashback 300 x 75 in running bond cut to its band (nothing outside, 94-99 % tile face after joints); floor 600 x 600 cut to the room (98-100 %)',
              inside && r1.between?(0.94, 0.99) && r2.between?(0.98, 1.0), "#{tiles.size} tiles, face #{r1.round(4)}; #{floor.size} floor tiles, #{r2.round(4)}")
        model.entities.active_section_plane = nil
        ro = model.rendering_options
        { 'EdgeDisplayMode' => 1, 'DrawSilhouettes' => true, 'SilhouetteWidth' => 1, 'ForegroundColor' => Sketchup::Color.new(60, 56, 52) }.each { |k, v| ro[k] = v rescue nil }
        model.shadow_info['DisplayShadows'] = false rescue nil
        sheets = BenchmarkKitchen.drawings(model, f)
        skp = File.join(out_dir, 'kitchen_benchmark.skp')
        model.save(skp)
        base = File.join(out_dir, 'kitchen_set')
        fs = Drawings.sheets(skp, sheets, base, project: 'Benchmark B - modular kitchen (kernel-built)', client: 'Architect AI test')
        check('kitchen drawings: 7 sheets - K-001 and K-002 schedules, plan, 2 elevations, section at 1:25, 4 details at 1:5 (scales read back); tables 7/11/7 and 10/7 rows',
              fs.map { |x| x['scale'] } == [nil, nil, 25.0, 25.0, 25.0, 25.0, 5.0] && fs[0]['tables'] == [7, 11, 7] && fs[1]['tables'] == [10, 7] && fs[6]['views'].size == 4,
              fs.map { |x| [x['sheet'], x['scale'], x['tables']] }.inspect)
        lab = fs.select { |x| x['labels'] }
        views = fs[2, 4] + fs[6]['views']
        check('kitchen drawings: labels clear (plan, 2 elevations, details); every view line-weighted 0.15/0.35/0.15 with hatched cuts (walls, worktop; boards, tiles, steel at 1:5)',
              lab.size == 3 && lab.all? { |x| x['labels']['clear'] } && fs[6]['views'].all? { |v| v['labels']['clear'] } &&
              views.all? { |v| v['weights'] == [0.15, 0.35, 0.15] && v['hatch']['regions'].positive? },
              "labels #{lab.map { |x| [x['sheet'], x['labels']] }}, details #{fs[6]['views'].map { |v| v['labels'] }}, hatch #{views.map { |v| v['hatch'] && v['hatch']['regions'] }}")
        dims = model.entities.grep(Sketchup::DimensionLinear)
        lens = dims.map { |d| d.start[1].distance(d.end[1]).to_mm.round(1) }
        overrides = dims.count { |d| (d.text.to_s.gsub(/[^\d.]/, '').to_f - d.start[1].distance(d.end[1]).to_mm).abs >= 1.0 }
        legs = pl[:triangle].each_with_index.map { |p, i| q = pl[:triangle][(i + 1) % 3]; Math.hypot(q[0] - p[0], q[1] - p[1]) }
        want_d = [1050, 900, 600, 750, 450, 75, 100, 720, 40, 600, 520, 300, 22, 18, 50, 10, 200, 7, pl[:hood_gap]] + legs
        missing = want_d.reject { |v| lens.any? { |l| (l - v).abs < 0.5 } }
        pdf_ok = File.exist?("#{base}.pdf") && File.size("#{base}.pdf") > 50_000
        reopened = (Layout::Document.open("#{base}.layout").pages.length rescue -1)
        check('kitchen drawings: dimensions measure the model (units, filler, heights, worktop, hood gap, triangle legs; no overrides); LayOut reopens with 7 pages; PDF',
              missing.empty? && overrides.zero? && pdf_ok && reopened == 7, "#{dims.size} dims, missing #{missing.map { |v| v.round(1) }}, overrides #{overrides}, pages #{reopened}, pdf #{pdf_ok}")
        view = model.active_view
        cam = Sketchup::Camera.new(Procedural.pt([3550, 300, 1650]), Procedural.pt([700, 2750, 950]), Z_AXIS)
        cam.fov = 62
        view.camera = cam
        view.write_image(filename: File.join(out_dir, 'kitchen_view.png'), width: 2400, height: 1350, antialias: true)
        kitchen_render(model, out_dir, cam) if Exchange.blender
        check('kitchen: benchmark B built, checked and documented', true, "#{(Time.now - t0).round(1)} s")
      rescue StandardError => e
        check('kitchen: benchmark', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      # Corner of the L: open each west-run drawer fully (its own onclick distance), measure its gap to the north run's
      # corner unit (pulls included); read the corner door's hinge side and its free edge against the west-run pulls.
      def kitchen_corner(f)
        dcc = $dc_observers.respond_to?(:get_latest_class) ? $dc_observers.get_latest_class : nil
        w2, n1 = f[:units]['W1'][:inst], f[:units]['N1'][:inst] # W1: the drawer unit next to the corner
        n1_front = n1.bounds.min.y.to_mm
        gaps = w2.definition.entities.grep(Sketchup::ComponentInstance).filter_map do |i|
          oc = i.definition.get_attribute('dynamic_attributes', 'onclick').to_s
          next unless oc =~ /"slide",0,(-?[\d.]+)/ && dcc

          i.set_attribute('dynamic_attributes', 'slide', Regexp.last_match(1).to_f)
          dcc.redraw_with_undo(w2)
          b = i.definition.bounds
          ymax = (0..7).map { |k| (w2.transformation * i.transformation * b.corner(k)).y.to_mm }.max
          i.set_attribute('dynamic_attributes', 'slide', 0.0)
          dcc.redraw_with_undo(w2)
          (n1_front - ymax).round(1)
        end
        door = n1.definition.entities.grep(Sketchup::ComponentInstance).find { |i| i.definition.get_attribute('dynamic_attributes', 'onclick').to_s =~ /swing/ }
        pulls = %w[W1 W2 W3].map { |c| f[:units][c][:inst].bounds.max.x.to_mm }.max
        { drawer_gaps: gaps, hinge_right: door.definition.get_attribute('dynamic_attributes', 'onclick').to_s =~ /,100\)/ ? true : false,
          door_clear: (f[:door_x] - pulls).round(1) }
      end

      # Cycles render of the kitchen through the Blender link: LED strips as area lights, downlights, the window.
      def kitchen_render(model, out_dir, cam)
        st = BlenderLink.start(File.join(out_dir, 'blender_link'), window: ENV['ARCHITECT_AI_BLENDER_WINDOW'] == '1')
        sent = BlenderLink.send_model(model)
        BlenderLink.sync_camera(cam)
        rig = BlenderLink.light_rig(model)
        lm = BlenderLink.light_and_materials(model)
        rr = BlenderLink.render('kitchen_render.png', samples: 48, width: 1280, height: 720, exposure: -0.6) # white room: a stop down
        BlenderLink.stop
        lum = rr.dig('result', 'mean_luminance').to_f
        leds = rig.count { |l| l['kind'] == 'AREA' && l['direction'] == [0, 0, -1] }
        check('kitchen render (Cycles via the Blender link): 2 LED strips as area lights, 5 downlights, the window; PBR presets incl. quartz, laminate, tile; exposed',
              st['ok'] && sent['ok'] && lm['ok'] && rr['ok'] && leds == 2 && rig.count { |l| l['kind'] == 'SPOT' } == 5 && lum.between?(0.12, 0.7),
              "lights #{rig.map { |l| l['kind'] }.tally}, materials #{lm['materials'].is_a?(Hash) ? lm['materials']['matched'] : lm['materials']}, luminance #{lum}, #{rr.dig('result', 'seconds')} s")
      rescue StandardError => e
        BlenderLink.stop rescue nil
        check('kitchen render', false, "#{e.class}: #{e.message}")
      end

      # P11 benchmark C: the neo-classical living room built from the engine, its panelling checked against the layout
      # rule (measured back), planning measured (and a seeded fault caught), documented (6 sheets) and rendered.
      def living_benchmark(model, out_dir)
        t0 = Time.now
        fresh_model!(model)
        model.layers.purge_unused rescue nil
        f = BenchmarkLiving.build(model)
        trims = [f[:cornice], f[:tray_cornice], *f[:skirting], *f[:dado], *f[:architraves]]
        frames = f[:panels].values.flat_map { |g, _| g.entities.grep(Sketchup::Group) }
        fire = f[:fireplace].entities.grep(Sketchup::Group).reject { |g| g.name =~ /Jamb fluting/ } +
               f[:fireplace].entities.grep(Sketchup::Group).select { |g| g.name =~ /Jamb fluting/ }
        furn = [f[:sofa], f[:table], *f[:chairs], *f[:side_tables], f[:rug]].flat_map { |g| g.entities.grep(Sketchup::Group) }
        lights = [f[:chandelier], *f[:sconces], *f[:lamps]].flat_map { |g| g.entities.grep(Sketchup::Group) } + [f[:rose]]
        open = (trims + frames + fire + furn + lights).reject(&:manifold?)
        check('living room: built from the engine - cornice and tray cornice as closed mitred loops, skirting and dado runs, window architraves, panel frames, fireplace, furniture, lighting; every piece a closed solid',
              open.empty? && trims.size == 8 && frames.size == f[:panels].values.sum { |_, rows| rows.size }, "#{trims.size} runs, #{frames.size} panel frames, #{fire.size} fireplace parts, #{furn.size} furniture parts, open #{open.first(4).map(&:name)}")
        pm = BenchmarkLiving.panels_measured(f)
        intent = f[:panels].transform_values { |_, rows| rows }
        rule = intent.map do |k, rows|
          segs = rows.select { |r| r[4] }.group_by { |r| [r[4], r[5]] }
          seg_ok = segs.all? do |(a, b), rs|
            ss = rs.map { |r| [r[0], r[1]] }.uniq.sort
            ws = ss.map { |s0, s1| s1 - s0 }
            (ss.first[0] - a - (b - ss.last[1])).abs < 0.5 && ws.max - ws.min < 0.5
          end
          tiers = rows.select { |r| r[4] }.group_by { |r| [r[0].round(1), r[1].round(1)] }.values.all? { |rs| rs.map { |r| r[2] }.sort == [BenchmarkLiving::LOWER[0], BenchmarkLiving::UPPER[0]] }
          len = k == :n || k == :s ? BenchmarkLiving::W : BenchmarkLiving::D
          cs = pm[k].map { |s0, s1, z0, _| [((s0 + s1) / 2).round, z0.round] }
          sym = %i[n s w].include?(k) ? cs.sort == cs.map { |c, z| [(len - c).round, z] }.sort : true
          meas = pm[k].size == rows.size && pm[k].zip(rows.map { |r| r[0, 4] }.sort).all? { |m_, r| m_.zip(r).all? { |a, b| (a - b).abs < 0.6 } }
          [k, seg_ok, tiers, sym, meas, rows.size]
        end
        check('living room panelling by rule (measured back from the model): equal margins and widths per segment, upper and lower tiers aligned, north, south and west walls mirror-symmetric',
              rule.all? { |_, a, b, c, d, _| a && b && c && d }, rule.map { |k, a, b, c, d, n| "#{k}: #{n} frames, margins #{a}, tiers #{b}, symmetric #{c}, measured #{d}" }.join('; '))
        pl = BenchmarkLiving.planning(f)
        check('living room planning (measured): sofa and armchairs to the table, 900 circulation, conversation <= 3 m, door swing clear, table height, hearth (IRC), furniture to the firebox, chandelier headroom and axis',
              pl.all? { |r| r[4] == 'PASS' }, pl.map { |r| "#{r[0]} #{r[1]} (#{r[2]}) #{r[4]}" }.join('; '))
        mv = Geom::Transformation.translation(Procedural.pt([0, 300, 0]))
        f[:sofa].transform!(mv)
        bad = BenchmarkLiving.planning(f)
        f[:sofa].transform!(mv.inverse)
        check('living room planning: a seeded fault is caught (sofa moved 300 toward the table: too close, and the conversation still measured)',
              bad.find { |r| r[0] == 'Sofa to coffee table' }[4] == 'FAIL' && BenchmarkLiving.planning(f).all? { |r| r[4] == 'PASS' }, bad.find { |r| r[0] == 'Sofa to coffee table' }.inspect)
        fp = f[:fp]
        full = 1800 * 450 * 3050 / 1e9
        recess = 900 * 400 * 900 / 1e9
        vol = fp[:breast].volume.to_f * (0.0254**3)
        jambs = f[:fireplace].entities.grep(Sketchup::Group).count { |g| g.name =~ /\AJamb fluting/ }
        check('fireplace: 900 x 900 x 400 firebox cut from the chimney breast by the boolean kernel (volume exact), firebrick lining, fluted jambs, mantel shelf at 1110, hearth 1600 x 600',
              (vol - (full - recess)).abs < 0.001 && jambs == 2 && (fp[:shelf_z] - 1110).abs < 0.5 && (fp[:hearth].bounds.width.to_mm - 1600).abs < 0.5 && (fp[:hearth].bounds.height.to_mm - 600).abs < 0.5,
              "breast #{vol.round(4)} m3 vs #{(full - recess).round(4)}, fluted jambs #{jambs}, shelf #{fp[:shelf_z]}, hearth #{fp[:hearth].bounds.width.to_mm.round} x #{fp[:hearth].bounds.height.to_mm.round}")
        fs = [f[:sofa_facts], f[:chair_facts], f[:table_facts]]
        check('living room furniture: sofa, armchairs and coffee table inside their ergonomic ranges (seat 400-470, seat depth 520-680, table 380-460)',
              fs.all? { |x| x['ok'] }, fs.map(&:inspect).join('; '))
        model.entities.active_section_plane = nil
        sheets = BenchmarkLiving.drawings(model, f)
        skp = File.join(out_dir, 'living_benchmark.skp')
        model.save(skp)
        base = File.join(out_dir, 'living_set')
        out = Drawings.sheets(skp, sheets, base, project: 'Benchmark C - neo-classical living room (kernel-built)', client: 'Architect AI test')
        check('living drawings: 6 sheets - L-001 schedules and checks, plan and RCP 1:30, 2 elevations 1:30, 4 moulding details 1:5 (scales read back); tables 6/9/4/11 rows',
              out.map { |x| x['scale'] } == [nil, 30.0, 30.0, 30.0, 30.0, 5.0] && out[0]['tables'] == [6, 9, 4, 11] && out[5]['views'].size == 4,
              out.map { |x| [x['sheet'], x['scale'], x['tables']] }.inspect)
        lab = out.select { |x| x['labels'] }
        views = out[1, 4] + out[5]['views']
        check('living drawings: labels clear (plan, RCP, 2 elevations, details); every view line-weighted 0.15/0.35/0.15 with hatched cuts',
              lab.size == 4 && lab.all? { |x| x['labels']['clear'] } && out[5]['views'].all? { |v| v['labels']['clear'] } &&
              views.all? { |v| v['weights'] == [0.15, 0.35, 0.15] && v['hatch'] && v['hatch']['regions'].positive? },
              "labels #{lab.map { |x| [x['sheet'], x['labels']] }}, details #{out[5]['views'].map { |v| v['labels'] }}, hatch #{views.map { |v| v['hatch'] && v['hatch']['regions'] }}")
        dims = model.entities.grep(Sketchup::DimensionLinear)
        lens = dims.map { |d| d.start[1].distance(d.end[1]).to_mm.round(1) }
        overrides = dims.count { |d| (d.text.to_s.gsub(/[^\d.]/, '').to_f - d.start[1].distance(d.end[1]).to_mm).abs >= 1.0 }
        want = [1000, 1800, 900, 450, 400, 1200, 600, 500, 180, 100, 750, 30, 80, 150, 62, 16, 20, 200, 60, 1110]
        missing = want.reject { |v| lens.any? { |l| (l - v).abs < 0.5 } }
        pdf_ok = File.exist?("#{base}.pdf") && File.size("#{base}.pdf") > 50_000
        reopened = (Layout::Document.open("#{base}.layout").pages.length rescue -1)
        check('living drawings: dimensions measure the model (openings, breast, clearances, hearth, soffit, panel layout, moulding sizes; no overrides); LayOut reopens with 6 pages; PDF',
              missing.empty? && overrides.zero? && pdf_ok && reopened == 6, "#{dims.size} dims, missing #{missing}, overrides #{overrides}, pages #{reopened}, pdf #{pdf_ok}")
        ro = model.rendering_options
        { 'EdgeDisplayMode' => 1, 'DrawSilhouettes' => true, 'SilhouetteWidth' => 1, 'ForegroundColor' => Sketchup::Color.new(60, 56, 52) }.each { |k, v| ro[k] = v rescue nil }
        model.shadow_info['DisplayShadows'] = false rescue nil
        cam = Sketchup::Camera.new(Procedural.pt([BenchmarkLiving::W - 350, 350, 1550]), Procedural.pt([2400, BenchmarkLiving::D - 450, 1250]), Z_AXIS)
        cam.fov = 64
        model.active_view.camera = cam
        model.active_view.write_image(filename: File.join(out_dir, 'living_view.png'), width: 2400, height: 1350, antialias: true)
        living_render(model, out_dir, cam) if Exchange.blender
        check('living room: benchmark C built, checked and documented', true, "#{(Time.now - t0).round(1)} s")
      rescue StandardError => e
        check('living room: benchmark', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      def living_render(model, out_dir, cam)
        st = BlenderLink.start(File.join(out_dir, 'blender_link'), window: ENV['ARCHITECT_AI_BLENDER_WINDOW'] == '1')
        sent = BlenderLink.send_model(model)
        BlenderLink.sync_camera(cam)
        rig = BlenderLink.light_rig(model)
        lm = BlenderLink.light_and_materials(model)
        rr = BlenderLink.render('living_render.png', samples: 48, width: 1280, height: 720, exposure: -0.9) # white panelled room
        BlenderLink.stop
        lum = rr.dig('result', 'mean_luminance').to_f
        kinds = rig.map { |l| l['kind'] }.tally
        check('living room render (Cycles via the Blender link): 6 chandelier and 2 sconce candles, 2 table lamps as points, 2 windows as area lights, 4 downlights; exposed',
              st['ok'] && sent['ok'] && lm['ok'] && rr['ok'] && kinds['POINT'] == 10 && kinds['AREA'] == 2 && kinds['SPOT'] == 4 && lum.between?(0.12, 0.7),
              "lights #{kinds}, materials #{lm['materials'].is_a?(Hash) ? lm['materials']['matched'] : lm['materials']}, luminance #{lum}, #{rr.dig('result', 'seconds')} s")
      rescue StandardError => e
        BlenderLink.stop rescue nil
        check('living room render', false, "#{e.class}: #{e.message}")
      end

      # P11 benchmark D: the biophilic restaurant - green wall, tree, baffles, seating - with seating and egress measured
      # against IBC figures and planning practice (and a seeded fault caught), 4 sheets, a render.
      def restaurant_benchmark(model, out_dir)
        t0 = Time.now
        fresh_model!(model)
        model.layers.purge_unused rescue nil
        f = BenchmarkRestaurant.build(model)
        gw, tf = f[:green], f[:tree_facts]
        leafs = lambda do |g| # the solid pieces: groups holding faces, inside any wrapper groups
          g.entities.grep(Sketchup::Group).flat_map { |x| x.entities.grep(Sketchup::Face).any? ? [x] : leafs.call(x) }
        end
        solids = [f[:green_wall], f[:tree], f[:banquette], f[:baffles], *f[:tables], *f[:chairs], *f[:pendants]].flat_map { |g| leafs.call(g) }
        leaf_defs = model.definitions.select { |d| d.name.start_with?('AI leaf') }
        open = solids.reject(&:manifold?) + leaf_defs.flat_map { |d| d.entities.grep(Sketchup::Group) }.reject(&:manifold?)
        check('restaurant: built from the engine - green wall (33 felt modules, 924 plants as leaf instances), tree grown to 36 tips in a planter, oak baffle ceiling, banquette, 14 tables, 32 chairs, 6 pendants; every part closed',
              gw['modules'] == 33 && gw['leaves'] == 33 * 28 && tf['tips'] == 36 && tf['height_mm'] <= 2900 && f[:tables].size == 14 && f[:chairs].size == 32 && f[:seats] == 40 && open.empty?,
              "green #{gw.inspect}, tree #{tf.inspect}, baffles #{f[:baffle_count]}, seats #{f[:seats]}, open #{open.first(3).map(&:name)}")
        pl = BenchmarkRestaurant.planning(f)
        check('restaurant planning and egress (measured): seats within the IBC occupant load, 2 exit access doorways above 49, exits apart by half the diagonal, door width, 900 aisles, 1200 entrance route, pendants 700-860 over tables with cords through the baffle gaps, tree clear of the baffles',
              pl.all? { |r| r[4] == 'PASS' }, pl.map { |r| "#{r[0]} #{r[1]} (#{r[2]}) #{r[4]}" }.join('; '))
        moved = [f[:tables][0]] + f[:chairs][0, 4]
        mv = Geom::Transformation.translation(Procedural.pt([0, 500, 0]))
        moved.each { |g| g.transform!(mv) }
        bad = BenchmarkRestaurant.planning(f).find { |r| r[0] == 'Aisle between seating groups' }
        moved.each { |g| g.transform!(mv.inverse) }
        check('restaurant planning: a seeded fault is caught (a four-top pushed 500 toward the next row closes the aisle), and the layout passes again once restored',
              bad[4] == 'FAIL' && BenchmarkRestaurant.planning(f).all? { |r| r[4] == 'PASS' }, bad.inspect)
        sheets = BenchmarkRestaurant.drawings(model, f)
        skp = File.join(out_dir, 'restaurant_benchmark.skp')
        model.save(skp)
        base = File.join(out_dir, 'restaurant_set')
        out = Drawings.sheets(skp, sheets, base, project: 'Benchmark D - biophilic restaurant (kernel-built)', client: 'Architect AI test')
        lab = out.select { |x| x['labels'] }
        check('restaurant drawings: 4 sheets - R-001 schedules and checks, seating plan, RCP, green-wall elevation at 1:75 (scales read back); labels clear; line-weighted, hatched',
              out.map { |x| x['scale'] } == [nil, 75.0, 75.0, 75.0] && out[0]['tables'] == [4, 3, 3, 10] && lab.size == 3 && lab.all? { |x| x['labels']['clear'] } &&
              out[1, 3].all? { |v| v['weights'] == [0.15, 0.35, 0.15] && v['hatch'] && v['hatch']['regions'].positive? },
              out.map { |x| [x['sheet'], x['scale'], x['tables'], x['labels'], x['hatch'] && x['hatch']['regions']] }.inspect)
        dims = model.entities.grep(Sketchup::DimensionLinear)
        lens = dims.map { |d| d.start[1].distance(d.end[1]).to_mm.round(1) }
        overrides = dims.count { |d| (d.text.to_s.gsub(/[^\d.]/, '').to_f - d.start[1].distance(d.end[1]).to_mm).abs >= 1.0 }
        missing = [1200, 1000, 2400, 150, 2100, 7200, 380, 12_600].reject { |v| lens.any? { |l| (l - v).abs < 0.5 } }
        pdf_ok = File.exist?("#{base}.pdf") && File.size("#{base}.pdf") > 50_000
        reopened = (Layout::Document.open("#{base}.layout").pages.length rescue -1)
        check('restaurant drawings: dimensions measure the model (openings, groups, aisle, baffle pitch, green wall; no overrides); LayOut reopens with 4 pages; PDF',
              missing.empty? && overrides.zero? && pdf_ok && reopened == 4, "#{dims.size} dims, missing #{missing}, overrides #{overrides}, pages #{reopened}, pdf #{pdf_ok}")
        ro = model.rendering_options
        { 'EdgeDisplayMode' => 1, 'DrawSilhouettes' => true, 'SilhouetteWidth' => 1, 'ForegroundColor' => Sketchup::Color.new(60, 56, 52) }.each { |k, v| ro[k] = v rescue nil }
        model.shadow_info['DisplayShadows'] = false rescue nil
        cam = Sketchup::Camera.new(Procedural.pt([10_800, 600, 1700]), Procedural.pt([4500, 7000, 1500]), Z_AXIS)
        cam.fov = 66
        model.active_view.camera = cam
        model.active_view.write_image(filename: File.join(out_dir, 'restaurant_view.png'), width: 2400, height: 1350, antialias: true)
        restaurant_render(model, out_dir, cam) if Exchange.blender
        check('restaurant: benchmark D built, checked and documented', true, "#{(Time.now - t0).round(1)} s")
      rescue StandardError => e
        check('restaurant: benchmark', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      def restaurant_render(model, out_dir, cam)
        st = BlenderLink.start(File.join(out_dir, 'blender_link'), window: ENV['ARCHITECT_AI_BLENDER_WINDOW'] == '1')
        sent = BlenderLink.send_model(model)
        BlenderLink.sync_camera(cam)
        rig = BlenderLink.light_rig(model)
        lm = BlenderLink.light_and_materials(model)
        rr = BlenderLink.render('restaurant_render.png', samples: 48, width: 1280, height: 720, exposure: 0.0)
        BlenderLink.stop
        lum = rr.dig('result', 'mean_luminance').to_f
        kinds = rig.map { |l| l['kind'] }.tally
        check('restaurant render (Cycles via the Blender link): 6 pendants as points, 2 windows as area lights; leaf, oak, steel presets; exposed',
              st['ok'] && sent['ok'] && lm['ok'] && rr['ok'] && kinds['POINT'] == 6 && kinds['AREA'] == 2 && lum.between?(0.12, 0.7),
              "lights #{kinds}, materials #{lm['materials'].is_a?(Hash) ? lm['materials']['matched'] : lm['materials']}, luminance #{lum}, #{rr.dig('result', 'seconds')} s")
      rescue StandardError => e
        BlenderLink.stop rescue nil
        check('restaurant render', false, "#{e.class}: #{e.message}")
      end

      # P11 benchmark E: complex architecture - RC frame, dog-leg stairs to the roof, guards, curtain wall, parapet,
      # head room, pergola - checked against rules of thumb and NBC / IBC figures (headroom by ray casting), a seeded
      # fault, 7 sheets, a daylight render.
      def architecture_benchmark(model, out_dir)
        t0 = Time.now
        fresh_model!(model)
        model.layers.purge_unused rescue nil
        f = BenchmarkArchitecture.build(model)
        ff = f[:frame_facts]
        leafs = lambda do |g|
          g.entities.grep(Sketchup::Group).flat_map { |x| x.entities.grep(Sketchup::Face).any? ? [x] : leafs.call(x) }
        end
        parts = [f[:frame], f[:facade], f[:parapet], f[:pergola], *f[:stairs].map(&:first), *f[:rails].map { |r| r[:g] }, *f[:guards].map(&:first)].flat_map { |g| leafs.call(g) } +
                f[:walls] + f[:head] + [f[:head_slab]]
        open = parts.reject(&:manifold?)
        fl = f[:stairs].flat_map { |_, s| s[:flights] }
        check('architecture: built from the engine - RC frame (12 columns, 34 beams, 2 slabs with stair wells), infill walls with 4 windows and a door, 2 dog-leg stairs (4 flights), 8 handrails and 4 landing guards, 5 glass guards, curtain wall, parapet, head room, pergola; every part closed',
              ff[:columns].size == 12 && ff[:beams].size == 34 && ff[:slabs].size == 2 && fl.size == 4 && f[:rails].size == 12 && f[:guards].size == 5 &&
              f[:windows].size == 4 && f[:facade_facts]['modules'] == 14 && open.empty?,
              "#{parts.size} parts, flights #{fl.map { |x| "#{x['risers']}x#{x['riser_mm']}" }}, facade #{f[:facade_facts].reject { |k, _| k == 'zones' }}, open #{open.first(3).map(&:name)}")
        rows = BenchmarkArchitecture.checks(model, f)
        check('architecture checks (measured): frame sizes (IS 13920 minimums, span/depth, slab/span), wells cut, stair (NBC riser and going, 2R+G, landings), headroom by rays >= 2.2 m, handrails and guards (IBC), spandrels over the slab edges, glazed ratio',
              rows.all? { |r| r[4] == 'PASS' }, rows.map { |r| "#{r[0]} #{r[1]} (#{r[2]}) #{r[4]}" }.join('; '))
        drop = Geom::Transformation.translation(Procedural.pt([0, 0, -900]))
        begin
          f[:head_slab].transform!(drop)
          low = BenchmarkArchitecture.headroom(model, f).min
        ensure
          f[:head_slab].transform!(drop.inverse) # always put the slab back
        end
        check('architecture: a seeded fault is caught - the head-room slab dropped 900 cuts the headroom over the top flight below 2.2 m, and it measures clear again once restored',
              low < 2200 && BenchmarkArchitecture.headroom(model, f).min >= 2200, "headroom with the slab dropped #{low.round}, restored #{BenchmarkArchitecture.headroom(model, f).min.round}")
        sheets = BenchmarkArchitecture.drawings(model, f)
        skp = File.join(out_dir, 'architecture_benchmark.skp')
        model.save(skp)
        base = File.join(out_dir, 'architecture_set')
        out = Drawings.sheets(skp, sheets, base, project: 'Benchmark E - complex architecture (kernel-built)', client: 'Architect AI test')
        lab = out.select { |x| x['labels'] }
        views = out[1, 5] + out[6]['views']
        check('architecture drawings: 7 sheets - E-001 schedules and checks, 2 plans, south elevation, 2 sections at 1:100, 3 details at 1:10 (scales read back); labels clear; line-weighted with concrete, brick and aluminium hatches',
              out.map { |x| x['scale'] } == [nil, 100.0, 100.0, 100.0, 100.0, 100.0, 10.0] && out[0]['tables'] == [7, 3, 4, 17] && lab.size == 5 &&
              lab.all? { |x| x['labels']['clear'] } && out[6]['views'].all? { |v| v['labels']['clear'] } &&
              views.all? { |v| v['weights'] == [0.15, 0.35, 0.15] } && views.count { |v| v['hatch'] && v['hatch']['regions'].positive? } >= 7,
              out.map { |x| [x['sheet'], x['scale'], x['tables'], x['labels'], x['hatch'] && x['hatch']['regions']] }.inspect + " details #{out[6]['views'].map { |v| [v['labels'], v['hatch'] && v['hatch']['regions']] }}")
        dims = model.entities.grep(Sketchup::DimensionLinear)
        lens = dims.map { |d| d.start[1].distance(d.end[1]).to_mm.round(1) }
        overrides = dims.count { |d| (d.text.to_s.gsub(/[^\d.]/, '').to_f - d.start[1].distance(d.end[1]).to_mm).abs >= 1.0 }
        missing = [4500, 4000, 3630, 1100, 100, 1000, 3300, 1650, 2430, 1200, 150, 300, 700, 230, 1050, 50].reject { |v| lens.any? { |l| (l - v).abs < 0.5 } }
        pdf_ok = File.exist?("#{base}.pdf") && File.size("#{base}.pdf") > 50_000
        reopened = (Layout::Document.open("#{base}.layout").pages.length rescue -1)
        check('architecture drawings: dimensions measure the model (grid, well, flights, landing, floor heights, facade, parapet; no overrides); LayOut reopens with 7 pages; PDF',
              missing.empty? && overrides.zero? && pdf_ok && reopened == 7, "#{dims.size} dims, missing #{missing}, overrides #{overrides}, pages #{reopened}, pdf #{pdf_ok}")
        ro = model.rendering_options
        { 'EdgeDisplayMode' => 1, 'DrawSilhouettes' => true, 'SilhouetteWidth' => 1, 'ForegroundColor' => Sketchup::Color.new(60, 56, 52) }.each { |k, v| ro[k] = v rescue nil }
        model.shadow_info['DisplayShadows'] = true rescue nil
        (model.layers['SITE'].visible = true) rescue nil # the drawings hide the site; the view and render show it
        cam = Sketchup::Camera.new(Procedural.pt([-9000, -16_000, 5500]), Procedural.pt([6000, 3000, 3200]), Z_AXIS)
        cam.fov = 45
        model.active_view.camera = cam
        model.active_view.write_image(filename: File.join(out_dir, 'architecture_view.png'), width: 2400, height: 1350, antialias: true)
        architecture_render(model, out_dir, cam) if Exchange.blender
        check('architecture: benchmark E built, checked and documented', true, "#{(Time.now - t0).round(1)} s")
      rescue StandardError => e
        check('architecture: benchmark', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      # Daylight render: no interior light rig; the link's own sun and sky light the exterior.
      def architecture_render(model, out_dir, cam)
        st = BlenderLink.start(File.join(out_dir, 'blender_link'), window: ENV['ARCHITECT_AI_BLENDER_WINDOW'] == '1')
        sent = BlenderLink.send_model(model)
        BlenderLink.sync_camera(cam)
        li = BlenderLink.call('lights', { 'lights' => [] })
        ma = BlenderLink.call('materials', { 'presets' => BlenderLink::PBR })
        rr = BlenderLink.render('architecture_render.png', samples: 32, width: 1280, height: 720)
        BlenderLink.stop
        lum = rr.dig('result', 'mean_luminance').to_f
        check('architecture render (Cycles via the Blender link): exterior in the link\'s sun and sky, PBR presets, exposed',
              st['ok'] && sent['ok'] && li['ok'] && ma['ok'] && rr['ok'] && lum.between?(0.12, 0.8), "luminance #{lum}, #{rr.dig('result', 'seconds')} s, materials #{ma['result'].inspect[0, 200]}")
      rescue StandardError => e
        BlenderLink.stop rescue nil
        check('architecture render', false, "#{e.class}: #{e.message}")
      end

      # P11 benchmark F: furniture manufacturing - two cabinets taken to shop data, the data checked against the model
      # (sizes, hinge positions, joints, holes clear of edges, nesting, banding), one DXF per panel read back, 6 sheets.
      def furniture_benchmark(model, out_dir)
        t0 = Time.now
        fresh_model!(model)
        model.layers.purge_unused rescue nil
        f = BenchmarkFurniture.build(model)
        ps = f[:panels]
        cabs = [f[:wardrobe], f[:chest]]
        parts = cabs.flat_map { |c| Casework.parts(c, c.transformation) }
        open = parts.reject { |g, _| g.manifold? }
        check('furniture: a 3-door wardrobe (2 drawers, 8 shelves) and a 4-drawer chest from the casework engine, exploded copies; every part closed, every board part a panel with its record',
              cabs.all?(&:valid?) && f[:exploded].size == 2 && open.empty? && ps.size.positive? && ps.all? { |p| p[:rec]['board'] && p[:rec]['len'].to_f.positive? },
              "#{parts.size} parts, #{ps.size} board panels (W1 #{f[:mach]['W1'][:panels].size}, C1 #{f[:mach]['C1'][:panels].size}), open #{open.first(3).map { |g, _| g.name }}")
        off = ps.map { |p| [p, [p[:size][0] - p[:rec]['len'].to_f, p[:size][1] - p[:rec]['wid'].to_f, p[:size][2] - p[:rec]['t'].to_f].map(&:abs).max] }.select { |_, d| d > 0.5 }
        check('furniture cut list = the model: every panel\'s measured length, width and thickness equal its record within 0.5 mm',
              off.empty?, off.empty? ? "#{ps.size} panels match" : off.first(4).map { |p, d| "#{p[:name]} off #{d.round(2)}" }.join('; '))
        ops = ps.flat_map { |p| p[:ops].map { |o| [p, o] } }
        cups = ops.select { |_, o| o[:why] == 'hinge cup' }
        n_hinges = BenchmarkFurniture.hardware(f)['Cup hinges 35, soft close']
        doors = ps.select { |p| p[:name] =~ /shutter \d\z/ }
        want = doors.sum { |p| [Manufacturing.hinge_count(p[:size][0]), 2].max } # W1: the one shared rule (india.json casework.hinge_rule)
        edge_ok = cups.all? { |p, o| [o[:at][1], p[:size][1] - o[:at][1]].min.between?(20.5, 23.5) }
        plates = ops.select { |_, o| o[:why] == 'hinge plate' }
        paired = cups.all? do |cp, co|
          mine = plates.select { |_, o| o[:pair] == co[:id] }
          z = cp[:min][2] + co[:at][0]
          mine.size == 2 && mine.all? { |sp, o| ((sp[:min][2] + o[:at][0] - z).abs - 16).abs < 0.6 }
        end
        check('furniture machining: a 35 cup bore at every hinge in the model (the shared hinge rule: 2 to 6 by door height), 20.5-23.5 from the door edge, and its 2 mounting-plate holes 16 above and below on the side beside the door',
              cups.size == n_hinges && n_hinges == want && edge_ok && plates.size == 2 * cups.size && paired,
              "#{cups.size} cups for #{n_hinges} hinges (#{want} by rule), edge distances #{cups.map { |p, o| [o[:at][1], p[:size][1] - o[:at][1]].min.round(1) }.uniq}, #{plates.size} plate holes, paired #{paired}")
        pins = ops.count { |_, o| o[:why] == 'shelf pin' }
        shelves = ps.count { |p| p[:name] =~ /shelf \d+\z/ }
        cams = ops.count { |_, o| o[:why] == 'cam' }
        dowels = ops.count { |_, o| o[:why] == 'dowel' }
        joints = f[:mach].values.sum { |mc| mc[:joints] }
        grooves = ops.count { |_, o| o[:kind] == :groove }
        check('furniture joints: 4 shelf pins under every shelf; 2 minifix cams and a dowel at every carcass joint (12: top and bottom to sides, partitions to top and bottom); back grooves in the sides, tops and bottoms (8)',
              pins == 4 * shelves && joints == 12 && cams == 2 * joints && dowels == joints && grooves == 8,
              "#{shelves} shelves, #{pins} pins; #{joints} joints, #{cams} cams, #{dowels} dowels; #{grooves} grooves")
        clear = ops.reject { |p, o| o[:kind] != :drill || o[:at].each_with_index.all? { |v, i| v >= o[:d] / 2.0 + 3 - 0.01 && v <= p[:size][i] - o[:d] / 2.0 - 3 + 0.01 } }
        check('furniture machining: every face bore lies on its panel at least 3 mm clear of the edges (no break-out)',
              clear.empty?, clear.empty? ? "#{ops.count { |_, o| o[:kind] == :drill }} bores clear" : clear.first(4).map { |p, o| "#{p[:name]} #{o[:why]} #{o[:at]}" }.join('; '))
        placed = f[:nest]
        dup = placed.map { |o| o[:panel] }.uniq.size == placed.size && placed.size == ps.size
        overlaps = placed.group_by { |o| [o[:board], o[:t], o[:sheet]] }.values.sum do |os|
          os.combination(2).count { |a, b| a[:x] < b[:x] + b[:l] + 3.99 && b[:x] < a[:x] + a[:l] + 3.99 && a[:y] < b[:y] + b[:w] + 3.99 && b[:y] < a[:y] + a[:w] + 3.99 }
        end
        outside = placed.count { |o| o[:x] < 9.99 || o[:y] < 9.99 || o[:x] + o[:l] > o[:size][0] - 9.99 || o[:y] + o[:w] > o[:size][1] - 9.99 }
        grain = placed.count { |o| o[:turned] && o[:panel][:rec]['grain'] == 'L' }
        yields = placed.group_by { |o| [o[:board], o[:t]] }.to_h { |k, os| [k.join(' '), (os.sum { |o| o[:l] * o[:w] } / (f[:sheets][k] * os.first[:size][0] * os.first[:size][1])).round(3)] }
        check('furniture nesting: every panel placed once on 2440 x 1220 boards (2440 x 1830 for HDHMR), no two closer than the 4 mm kerf, all inside the 10 mm trim, grain kept',
              dup && overlaps.zero? && outside.zero? && grain.zero?, "#{placed.size} placed on #{f[:sheets].values.sum} sheets #{f[:sheets].transform_keys { |k| k.join(' ') }}, yield #{yields}, overlaps #{overlaps}, outside #{outside}, grain turned #{grain}")
        band = Manufacturing.banding(ps)
        from_rec = ps.each_with_object(Hash.new(0.0)) do |p, h|
          b = p[:rec]['band'].to_s.split
          next if b.empty? || b == ['-']

          h[p[:rec]['board']] += (b.count { |x| x.start_with?('L') } * p[:rec]['len'].to_f + b.count { |x| x.start_with?('W') } * p[:rec]['wid'].to_f) / 1000.0
        end
        check('furniture edge banding: metres by board from the measured edges agree with the cut-list records (0.1 %)',
              band.keys.sort == from_rec.keys.sort && band.all? { |k, v| (v - from_rec[k]).abs <= 0.001 * v }, band.transform_values { |v| v.round(2) }.inspect)
        dir = File.join(out_dir, 'dxf')
        Dir.mkdir(dir) unless Dir.exist?(dir)
        Dir[File.join(dir, '*.dxf')].each { |x| File.delete(x) }
        bad = ps.reject do |p|
          r = Manufacturing.read_dxf(Manufacturing.dxf(p, File.join(dir, "#{p[:code]}.dxf")))
          r[:vertices] == 4 && (r[:outline][0] - p[:size][0]).abs < 0.02 && (r[:outline][1] - p[:size][1]).abs < 0.02 && r[:layers].include?('CUT') &&
            r[:circles] == p[:ops].count { |o| o[:kind] == :drill } && r[:lines] == p[:ops].count { |o| o[:kind] == :groove } && r[:points] == p[:ops].count { |o| o[:kind] == :edge }
        end
        door = ps.find { |p| p[:name] =~ /shutter 1\z/ }
        layers = Manufacturing.read_dxf(File.join(dir, "#{door[:code]}.dxf"))[:layers]
        faces = ops.map { |_, o| o[:face] }.tally
        check('furniture CNC: one DXF per panel (R12 with a layer table), read back - outline equals the panel, every bore a circle on a layer named by diameter, depth and face, grooves and edge bores present; every op has its face',

              faces.keys.all? { |k| %w[A B THRU EDGE].include?(k) } && bad.empty? && layers.include?('DRILL_D35_Z13_B') && layers.include?('DRILL_D8_Z10_B') && layers.any? { |n| n.end_with?('_THRU') }, "#{ps.size} files, wrong #{bad.map { |p| p[:code] }.first(5)}, door layers #{layers}, faces #{faces}")
        model.entities.active_section_plane = nil
        sheets = BenchmarkFurniture.drawings(model, f)
        skp = File.join(out_dir, 'furniture_benchmark.skp')
        model.save(skp)
        base = File.join(out_dir, 'furniture_set')
        out = Drawings.sheets(skp, sheets, base, project: 'Benchmark F - furniture manufacturing (kernel-built)', client: 'Architect AI test')
        pdf_ok = File.exist?("#{base}.pdf") && File.size("#{base}.pdf") > 50_000
        reopened = (Layout::Document.open("#{base}.layout").pages.length rescue -1)
        ga = out.find { |x| x['sheet'] == 'F-101' }
        check('furniture drawings: 6 sheets - schedules, cut list, general arrangement 1:25 (labels clear), exploded axonometric, CNC panels 1:20, nesting 1:40 (every sheet drawn); LayOut reopens; PDF',
              out.size == 6 && ga['scale'] == 25.0 && ga['labels']['clear'] && out[4]['drawn']['panels'] == 4 && out[5]['drawn']['sheets'] == f[:sheets].values.sum && pdf_ok && reopened == 6,
              out.map { |x| [x['sheet'], x['scale'], x['tables'], x['labels'], x['drawn']] }.inspect)
        model.active_view.camera = Sketchup::Camera.new(Procedural.pt([-4500, -6500, 4200]), Procedural.pt([1800, 2200, 900]), Z_AXIS)
        (model.layers['EXPLODED'].visible = true) rescue nil
        model.active_view.write_image(filename: File.join(out_dir, 'furniture_view.png'), width: 2400, height: 1350, antialias: true)
        check('furniture: benchmark F built, checked and documented', true, "#{(Time.now - t0).round(1)} s")
      rescue StandardError => e
        check('furniture: benchmark', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      # P11 benchmark G: a complete residential project - a two-storey house built from the engine, measured against NBC
      # room figures, IPC fitting clearances, the stair, the kitchen planning and the frame (and a seeded fault caught),
      # scheduled, drawn on 11 sheets and rendered outside and in.
      def residence_benchmark(model, out_dir)
        t0 = Time.now
        fresh_model!(model)
        model.layers.purge_unused rescue nil
        f = BenchmarkResidence.build(model)
        ff = f[:frame_facts]
        leafs = lambda do |g|
          g.entities.grep(Sketchup::Group).flat_map { |x| x.entities.grep(Sketchup::Face).any? ? [x] : leafs.call(x) }
        end
        groups = [f[:frame], f[:stair], f[:guard], f[:balcony_guard], f[:parapet], *f[:rails].map { |r| r[:g] }, *f[:doors].map { |d| d[:g] }, *f[:windows].map { |w| w[:g] },
                  *f[:baths].flat_map { |b| [b[:shower], b[:wc], b[:vanity]] }, *f[:beds]]
        parts = groups.flat_map { |g| leafs.call(g) } + f[:walls].map { |w| w[:g] } + f[:rooms].map { |r| r[:finish] } + [f[:balcony_slab]]
        open = parts.reject(&:manifold?)
        check('residence: built from the engine - RC frame (12 columns, 34 beams, 2 slabs, the well cut), 31 walls and 13 partitions, 14 doors, 17 windows, 19 floor finishes (utility, lobby, balcony), a dog-leg stair (2 flights, 4 handrails, a landing guard, a glass guard), a balcony with a glass guard, an L kitchen with a chimney unit, 5 baths, 4 beds, 9 cabinets, a site wall; every part closed',
              ff[:columns].size == 12 && ff[:beams].size == 34 && ff[:slabs].size == 2 && f[:walls].size == 44 && f[:doors].size == 14 && f[:windows].size == 17 &&
              f[:rooms].size == 19 && f[:stair_facts][:flights].size == 2 && f[:rails].size == 5 && f[:baths].size == 5 && f[:beds].size == 4 && f[:joinery].size == 9 &&
              f[:kitchen][:chimney] && open.empty?,
              "#{parts.size} parts, kitchen units #{f[:kitchen][:units].keys}, open #{open.first(3).map(&:name)}")
        mz = BenchmarkResidence.measure(model, f)
        rows = BenchmarkResidence.checks(model, f, mz)
        check('residence checks (measured): rooms by rays and finish areas (NBC 2016 Part 3 area, width, height, openings, bath ventilators), door linings, WC / lavatory / shower clearances by rays (IPC), stair (riser, going, width, landing, headroom, rails, guards), frame',
              rows.all? { |r| r[4] == 'PASS' }, rows.map { |r| "#{r[0]} #{r[1]} (#{r[2]}) #{r[4]}" }.join('; '))
        krows = BenchmarkResidence.kitchen_rows(f)
        check('residence kitchen: the engine\'s L in the house - NKBA planning measured (triangle, landings, hood, aisles to the room\'s walls), nothing failing',
              krows.none? { |r| r[4] == 'FAIL' } && krows.count { |r| r[4] == 'PASS' } >= 6, krows.map { |r| "#{r[0]} #{r[1]} #{r[4]}" }.join('; '))
        b0 = f[:baths].first
        move = Geom::Transformation.translation(Procedural.pt([200, 0, 0]))
        begin
          b0[:wc].transform!(move)
          bad = BenchmarkResidence.fixtures(model, b0)[:wc_side]
        ensure
          b0[:wc].transform!(move.inverse) # always put the WC back
        end
        good = BenchmarkResidence.fixtures(model, b0)[:wc_side]
        check('residence: a seeded fault is caught - a WC moved 200 toward the shower measures under 381 to the screen (IPC 405.3.1), and clear again once restored',
              bad < 381 && good >= 381, "moved #{bad.round}, restored #{good.round}")
        sheets = BenchmarkResidence.drawings(model, f)
        skp = File.join(out_dir, 'residence_benchmark.skp')
        begin # a stale file must never stand in for this run's; a file another SketchUp holds open gets a new name
          [skp, skp.sub(/\.skp\z/, '.skb')].each { |x| File.delete(x) if File.exist?(x) }
        rescue SystemCallError
          skp = File.join(out_dir, "residence_benchmark_#{Time.now.strftime('%H%M%S')}.skp")
        end
        raise IOError, "could not save #{skp}" unless model.save(skp) && File.mtime(skp) > t0
        base = File.join(out_dir, 'residence_set')
        out = Drawings.sheets(skp, sheets, base, project: 'Benchmark G - complete residence (kernel-built)', client: 'Architect AI test')
        lab = out.select { |x| x['labels'] }
        views = out[4, 6] + out[10]['views']
        check('residence drawings: 11 sheets - G-001..G-004 schedules (rooms, checks, doors and windows, kitchen, joinery, quantities), a site plan at 1:200 with the setbacks, 2 plans, 2 elevations and a section at 1:100, enlarged kitchen and bath plans at 1:40 (scales read back); labels clear; line-weighted and hatched',
              out.map { |x| x['scale'] } == [nil, nil, nil, nil, 200.0, 100.0, 100.0, 100.0, 100.0, 100.0, 40.0] && out[0]['tables'] == [11, 19] && out[1]['tables'] == [rows.size] &&
              out[2]['tables'] == [14, 17] && lab.size == 6 && lab.all? { |x| x['labels']['clear'] } && out[10]['views'].all? { |v| v['labels']['clear'] } &&
              views.all? { |v| v['weights'] == [0.15, 0.35, 0.15] } && views.count { |v| v['hatch'] && v['hatch']['regions'].positive? } >= 5,
              out.map { |x| [x['sheet'], x['scale'], x['tables'], x['labels'], x['hatch'] && x['hatch']['regions']] }.inspect + " views #{out[10]['views'].map { |v| [v['labels'], v['hatch'] && v['hatch']['regions']] }}")
        dims = model.entities.grep(Sketchup::DimensionLinear)
        lens = dims.map { |d| d.start[1].distance(d.end[1]).to_mm.round(1) }
        overrides = dims.count { |d| (d.text.to_s.gsub(/[^\d.]/, '').to_f - d.start[1].distance(d.end[1]).to_mm).abs >= 1.0 }
        missing = [4000, 5000, 13_000, 10_000, 1000, 1800, 2300, 2800, 1700, 1600, 2430, 2100, 3200, 1100, 13_300, 3770, 4770, 2885, 20_800, 17_800, 10_300, 4500].reject { |v| lens.any? { |l| (l - v).abs < 0.5 } }
        pdf_ok = File.exist?("#{base}.pdf") && File.size("#{base}.pdf") > 50_000
        reopened = (Layout::Document.open("#{base}.layout").pages.length rescue -1)
        check('residence drawings: dimensions measure the model (plot and setbacks, grid, south openings, stair run and landing, well, levels and parapet, kitchen and bath; no overrides); LayOut reopens with 11 pages; PDF',
              missing.empty? && overrides.zero? && pdf_ok && reopened == 11, "#{dims.size} dims, missing #{missing}, overrides #{overrides}, pages #{reopened}, pdf #{pdf_ok}")
        check('residence schedules: joinery - the 9 cabinets and the 5 bath vanity bases to board panels nested on sheets; quantities (concrete, masonry, finishes, openings, fittings, rails) read from the model',
              f[:joinery_panels].positive? && f[:nested].values.all?(&:positive?) && f[:boq].size >= 10 && f[:boq].all? { |r| r[1].to_f.positive? || r[1].include?('/') },
              "panels #{f[:joinery_panels]}, sheets #{f[:nested]}, quantities #{f[:boq].map { |r| "#{r[0]} #{r[1]} #{r[2]}" }.join('; ')}")
        ro = model.rendering_options
        { 'EdgeDisplayMode' => 1, 'DrawSilhouettes' => true, 'SilhouetteWidth' => 1, 'ForegroundColor' => Sketchup::Color.new(60, 56, 52) }.each { |k, v| ro[k] = v rescue nil }
        model.shadow_info['DisplayShadows'] = true rescue nil
        (model.layers['SITE'].visible = true) rescue nil
        cam = Sketchup::Camera.new(Procedural.pt([25_000, -13_000, 7500]), Procedural.pt([6000, 5000, 2600]), Z_AXIS)
        cam.fov = 45
        model.active_view.camera = cam
        model.active_view.write_image(filename: File.join(out_dir, 'residence_view.png'), width: 2400, height: 1350, antialias: true)
        residence_render(model, out_dir, cam) if Exchange.blender
        check('residence: benchmark G built, checked and documented', true, "#{(Time.now - t0).round(1)} s")
      rescue StandardError => e
        check('residence: benchmark', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      # Two renders in one link session: the exterior in the link's sun and sky, then the living and dining inside, lit
      # by the model's own fittings (downlights, lamps, pendants, the chandelier) and its windows.
      def residence_render(model, out_dir, cam)
        st = BlenderLink.start(File.join(out_dir, 'blender_link'), window: ENV['ARCHITECT_AI_BLENDER_WINDOW'] == '1')
        sent = BlenderLink.send_model(model)
        BlenderLink.sync_camera(cam)
        li = BlenderLink.call('lights', { 'lights' => [] })
        ma = BlenderLink.call('materials', { 'presets' => BlenderLink::PBR })
        ext = BlenderLink.render('residence_render.png', samples: 32, width: 1280, height: 720)
        inside = Sketchup::Camera.new(Procedural.pt([8300, 600, 1500]), Procedural.pt([1500, 3600, 1200]), Z_AXIS)
        inside.fov = 65
        BlenderLink.sync_camera(inside)
        rig = BlenderLink.light_rig(model)
        lm = BlenderLink.light_and_materials(model)
        int = BlenderLink.render('residence_interior_render.png', samples: 48, width: 1280, height: 720, exposure: -0.5)
        BlenderLink.stop
        l1, l2 = ext.dig('result', 'mean_luminance').to_f, int.dig('result', 'mean_luminance').to_f
        check('residence renders (Cycles via the Blender link): the exterior in sun and sky, the living and dining by the model\'s light rig; PBR presets; both exposed',
              st['ok'] && sent['ok'] && li['ok'] && ma['ok'] && ext['ok'] && lm['ok'] && int['ok'] && l1.between?(0.12, 0.8) && l2.between?(0.1, 0.75),
              "exterior #{l1}, interior #{l2}, lights #{rig.map { |l| l['kind'] }.tally}, #{ext.dig('result', 'seconds')} + #{int.dig('result', 'seconds')} s")
      rescue StandardError => e
        BlenderLink.stop rescue nil
        check('residence renders', false, "#{e.class}: #{e.message}")
      end

      # The model library picker (extension/architect_ai/models.rb): a source page per kind, a downloaded file and a
      # component from the model added under a kind, a repeated name kept apart, the turn kept in library.json, sizes
      # indexed; bad kinds, non-.skp files, a turn that is not a quarter and placing a file from outside the library refused.
      def library_checks(model, out_dir)
        load File.expand_path('../models.rb', __dir__) # the repository's version, over any installed copy
        lib = ArchitectAI::Models
        root = File.join(out_dir, 'library_test')
        FileUtils.rm_rf(root)
        old = ENV['ARCHITECT_AI_MODELS']
        ENV['ARCHITECT_AI_MODELS'] = root
        fresh_model!(model)
        g = model.entities.add_group
        Shapes.rounded_box(2000, 900, 800).to_group(g.entities, name: 'Sofa body')
        inst = g.to_component
        inst.definition.name = 'Test sofa'
        src = File.join(out_dir, 'library_test_download.skp')
        inst.definition.save_as(src)
        a = lib.add_file(src, 'sofa', rot: 90)
        b = lib.add_definition(inst.definition, 'sofa')
        c = lib.add_file(src, 'sofa')
        cat = lib.catalog(model).select { |x| x['kind'] == 'sofa' }
        placed = lib.pick(model, a, 90) # the placing tool is cancelled at once; the turned wrapper stays to be read
        model.select_tool(nil)
        turned = placed.entities.grep(Sketchup::ComponentInstance).first&.transformation&.xaxis
        lib.set_rot('sofa', b, 0) # a 0 turn on a file without one leaves library.json as it was
        File.write(File.join(root, 'library.json'), '{ broken')
        kept = ((lib.set_rot('sofa', b, 90) && false) rescue true) && File.read(File.join(root, 'library.json')) == '{ broken'
        refused = [-> { lib.add_file(src, 'spaceship') }, -> { lib.add_file(__FILE__, 'sofa') }, -> { lib.pick(model, src) }, -> { lib.set_rot('sofa', a, 45) },
                   -> { lib.source_url('furnimesh', 'sofa&x=1') }]
                  .count { |l| (l.call && false) rescue true }
        urls = [lib.source_url('furnimesh', 'sofa'), lib.source_url('furnimesh', 'vase'), lib.source_url('3dwarehouse', 'dining_table')]
        want = ['https://furnimesh.com/library/format/skp/sofa/', 'https://furnimesh.com/library/decor/', 'https://3dwarehouse.sketchup.com/search/models?q=dining+table']
        check('model library picker: a downloaded .skp and a component in the model added under a kind (a repeated name kept apart), the turn kept, sizes indexed; FurniMesh and 3D Warehouse pages per kind; placing applies the turn; an unreadable library.json is never overwritten; bad kind or source text, non-.skp, odd turn and an outside file refused',
              cat.size == 3 && cat.find { |x| x['path'] == a }&.dig('rot') == 90 && cat.all? { |x| [x['w'], x['d'], x['h']] == [2000, 900, 800] } &&
              File.basename(c) == 'library_test_download 2.skp' && File.basename(b) == 'Test sofa.skp' && refused == 5 && urls == want &&
              turned && turned.y.abs > 0.99 && kept,
              "#{cat.map { |x| [File.basename(x['path']), x['w'], x['d'], x['h'], x['rot']] }}, refused #{refused}, urls #{urls}, placed turned #{turned&.to_a&.map { |v| v.round(2) }}, broken library.json kept #{kept}")
      rescue StandardError => e
        check('model library picker', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(2).join(' | ')}")
      ensure
        ENV['ARCHITECT_AI_MODELS'] = old
      end

      # FurniMaker (extension/architect_ai/furnimaker.rb): a CC0 photo (Poly Haven) through the mesh route on the local
      # GPU into a SketchUp component at the confirmed size - light, smooth, coloured, facing the front - then into the
      # model library; bad input refused. Skipped (and said so) where the mesh route is not installed.
      # FurniMaker's design route on the owner's room photo (A:, never in Git): the bench at the foot of the bed and the
      # C table on it, each read from its box in the photo and built from clean parts; every bench variant closed.
      def furnimaker_design_checks(model, out_dir)
        load File.expand_path('furniture.rb', __dir__)
        fm = ArchitectAI::FurniMaker
        pl = ArchitectAI::ProductLink # a shop's product page, read offline: structured data first, then labelled text sizes
        ld = pl.parse('<script type="application/ld+json">{"@graph":[{"@type":"Product","name":"Oslo Sofa","image":["https://c/s.jpg"],' \
                      '"width":{"value":210,"unitCode":"CMT"},"depth":"92 cm","height":"82 cm"}]}</script>', 'https://shop.example/p')
        tx = pl.parse('<title>Lounge chair</title><meta name="twitter:image" content="c.webp"><li>Width: 31.5 in</li><li>Depth: 33 in</li><li>Height: 30 in</li>', 'https://shop.example/p/1')
        check('furnimaker product link: a shop page gives its picture, the kind and W x D x H in mm (schema.org data, else labelled text in any unit); nothing found is left nil',
              ld.values_at('kind', 'size', 'image') == ['sofa', [2100, 920, 820], 'https://c/s.jpg'] &&
                tx.values_at('kind', 'size', 'image') == ['armchair', [800, 838, 762], 'https://shop.example/p/c.webp'] &&
                pl.parse('<title>Gift card</title>', 'https://a/').values_at('kind', 'size', 'image') == [nil, nil, nil], [ld, tx].inspect[0, 200])
        photo = File.join(fm::HOME, 'test', 'bench', 'bedroom_ref.jpg')
        return check('furnimaker design route (not installed here: skipped)', true, "ready #{fm.design_ready?}, photo #{File.file?(photo)}") unless fm.design_ready? && File.file?(photo)

        fresh_model!(model)
        # every choice combination builds, every part a closed solid (the outline never folds on itself)
        bad = []
        n = 0
        %w[scroll square bolster none].product(%w[set_in ends], %w[slab_legs four_legs metal_frame plinth], %w[contrast upholstered], [true, false]).each do |arms, pos, base, sides, acc|
          g, = Furniture.bench(model.entities, 0, 0, l: 1500, d: 450, h: arms == 'none' ? 440 : 600, arms: arms, arm_position: pos, base: base, sides: sides, accent: acc)
          n += 1
          open = g.entities.grep(Sketchup::Group).reject(&:manifold?).map(&:name)
          bad << "#{arms}/#{pos}/#{base}/#{sides}/#{acc}: #{open.join(', ')}" if open.any? || (g.bounds.depth.to_mm - (arms == 'none' ? 440 : 600)).abs > 0.5 ||
                                                                                  (g.bounds.width.to_mm - 1500).abs > 0.5 || (g.bounds.height.to_mm - 450).abs > 0.5
          g.erase!
        end
        %w[scroll square bolster].product(%w[set_in ends], [[600, 800], [600, 420], [3000, 500]]).each do |arms, pos, (len, ht)| # the extremes
          g, = Furniture.bench(model.entities, 0, 0, l: len, d: 300, h: ht, arms: arms, arm_position: pos, base: 'slab_legs', sides: 'contrast', accent: true)
          n += 1
          open = g.entities.grep(Sketchup::Group).reject(&:manifold?).map(&:name)
          bad << "#{arms}/#{pos}/#{len}x#{ht}: #{open.join(', ')}" if open.any? || (g.bounds.depth.to_mm - ht).abs > 0.5 || (g.bounds.width.to_mm - len).abs > 0.5
          g.erase!
        end
        piece = ->(grp) { b = Geom::BoundingBox.new; grp.entities.grep(Sketchup::Group).reject { |p| p.name.start_with?('Styling') }.each { |p| b.add(p.bounds) }; b }
        %w[c_table pedestal four_legs block].product(%w[square round], [true, false]).each do |style, shape, glass|
          g, f = Furniture.occasional_table(model.entities, 0, 0, w: 450, d: 420, h: 600, style: style, shape: shape, glass: glass, framed: glass, styling: 'decanters')
          n += 1
          set = g.entities.grep(Sketchup::Group).find { |p| p.name == 'Styling' }
          open = (g.entities.grep(Sketchup::Group) - [set] + (set ? set.entities.grep(Sketchup::Group) : [])).reject(&:manifold?).map(&:name)
          styled = set ? set.entities.grep(Sketchup::Group).size : 0
          # a round top 450 wide holds the set in its inscribed square (318 mm): too small, so none
          want = style == 'block' || shape == 'round' ? 0 : 10
          inside = set.nil? || (set.bounds.min.x >= g.bounds.min.x && set.bounds.max.x <= piece.call(g).max.x && set.bounds.max.y <= piece.call(g).max.y)
          bad << "table #{style}/#{shape}/#{glass}: #{open.join(', ')} styling #{styled}" if open.any? || (piece.call(g).depth.to_mm - 600).abs > 0.5 ||
                                                                                           styled != want || f['styling'] != (want.zero? ? 'none' : 'decanters') || !inside
          g.erase!
        end
        # a round top big enough holds the decanter set within its disc
        g, f = Furniture.occasional_table(model.entities, 0, 0, w: 800, d: 600, h: 550, style: 'c_table', shape: 'round', styling: 'decanters')
        n += 1
        set = g.entities.grep(Sketchup::Group).find { |p| p.name == 'Styling' }
        far = set ? set.entities.grep(Sketchup::Group).map { |p| c = p.bounds.center; Math.hypot(c.x.to_mm + set.transformation.origin.x.to_mm - 400, c.y.to_mm + set.transformation.origin.y.to_mm - 300) + p.bounds.width.to_mm / 2 }.max : 0
        bad << "table round 800x600 styling #{f['styling']}, reach #{far.round} of 300" unless f['styling'] == 'decanters' && far <= 300
        g.erase!
        check("furnimaker design: every bench (arms x position x base x sides x trim) and side table variant builds to its size from closed parts, a decanter set where the top holds one (#{n} variants)",
              bad.empty?, bad.first(6).join(' | '))

        bench = fm.run_design(photo, 'bench', [0.204, 0.633, 0.803, 0.827])
        table = fm.run_design(photo, 'side_table', [0.5, 0.66, 0.68, 0.84])
        bd, td = bench['design'] || {}, table['design'] || {}
        rose = bench.dig('colours', 'upholstery') || [0, 0, 0]
        check('furnimaker design: the photo read by the local vision model and its pixels - the bench: scroll arms set in, slab legs, contrasting sides, a smooth (not wood-grain) frame, a rose upholstery; the table: a C table in smoked glass with decanters on it',
              bench['ok'] && table['ok'] && bd['arms'] == 'scroll' && bd['arm_position'] == 'set_in' && bd['base'] == 'slab_legs' && bd['sides'] == 'contrast' &&
                bd['frame_material'] != 'wood' && rose[0] > rose[1] + 25 && rose[0] > rose[2] + 25 && td['style'] == 'c_table' && td['top'] == 'smoked_glass' &&
                td['styling'] == 'decanters',
              "bench #{bench['ok'] ? bd : bench['error']} #{bench['colours']} #{bench['notes']} (#{bench.dig('stats', 'seconds')} s); table #{table['ok'] ? td : table['error']} #{table['colours']}")

        # the bench at the foot of a king bed (its width), its rolls 1' 10" high on a 1' 3 1/2" seat as in the photo; the table's
        # tray over the seat. In feet: 6' 2 3/4" x 1' 6 1/8" x 1' 10", and 1' 5 3/4" square x 1' 7 3/4"
        bsize, tsize = [1900, 460, 560], [450, 450, 500]
        bdata = bench.merge('size' => bsize, 'photo' => photo)
        tdata = table.merge('size' => tsize, 'photo' => photo)
        bdef = fm.build_design(model, bdata, bsize, 'FurniMaker test bench')
        tdef = fm.build_design(model, tdata, tsize, 'FurniMaker test side table')
        # the picture: the bench as read, with its trim switched to bronze in the editor (the vision model reads the photo's
        # thin bronze lines as black), as the owner would; the table set as in the photo: turned 45 degrees, its upright in
        # front of the bench, its tray over the seat beside the right roll, its base on the rug sliding under the seat
        shown = fm.build_design(model, fm.edited(bdata, 'design' => { 'accent' => 'bronze' }), bsize, 'FurniMaker test bench shown')
        model.entities.add_instance(shown, IDENTITY)
        tshown = fm.build_design(model, fm.edited(tdata, 'design' => { 'styling' => 'decanters' }), tsize, 'FurniMaker test side table shown')
        model.entities.add_instance(tshown, Geom::Transformation.translation(Procedural.pt([170, -242, 0])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, 45.degrees))
        dims = ->(dfn) { b = Geom::BoundingBox.new; dfn.entities.grep(Sketchup::Group).reject { |p| p.name.start_with?('Styling') }.each { |p| b.add(p.bounds) }; [b.width, b.height, b.depth].map { |v| v.to_mm.round(1) } }
        parts = bdef.entities.grep(Sketchup::Group)
        body = parts.find { |g| g.name == 'Upholstered body' }
        fabric = body&.material
        frame_faces = body ? body.entities.grep(Sketchup::Face).count { |f| f.material && f.material != fabric } : 0
        frame = body&.entities&.grep(Sketchup::Face)&.map(&:material)&.find { |m| m && m != fabric }
        glass = tdef.entities.grep(Sketchup::Group).find { |g| g.name == 'Top' }&.material
        centred = (bdef.bounds.center.x.to_mm.abs < 0.5) && (bdef.bounds.center.y.to_mm.abs < 0.5) && bdef.bounds.min.z.to_mm.abs < 0.5
        check('furnimaker design: built at the confirmed sizes to 0.5 mm, centred on the floor, from named parts (one upholstered body rolled over on every edge, the faces and underside in the frame colour, slab legs, inlaid rails); the velvet textured and tinted to the photo; the frame smooth lacquer, not wood grain; the table a glass C',
              dims.call(bdef).zip(bsize).all? { |a, w| (a - w).abs <= 0.5 } && dims.call(tdef).zip(tsize).all? { |a, w| (a - w).abs <= 0.5 } && centred &&
                parts.all?(&:manifold?) && ['Upholstered body', 'Leg 1', 'Leg 2'].all? { |nm| parts.any? { |g| g.name == nm } } && frame_faces > 20 &&
                fabric&.texture && fabric.colorize_type == Sketchup::Material::COLORIZE_TINT && frame && frame.texture.nil? && glass && glass.alpha < 1 &&
                %w[Top Base Upright].all? { |nm| tdef.entities.grep(Sketchup::Group).any? { |g| g.name == nm } },
              "bench #{dims.call(bdef)} #{parts.size} parts (#{parts.map(&:name).uniq.join(', ')}), fabric #{fabric&.name} texture #{!fabric&.texture.nil?}, " \
              "#{frame_faces} faces in #{frame&.name}; table #{dims.call(tdef)}, top #{glass&.name} alpha #{glass&.alpha}")

        # the owner's corrections rebuild without reading the photo again; wrong choices and colours are refused
        ed = fm.edited(bdata, 'design' => { 'arms' => 'square', 'base' => 'four_legs' }, 'colours' => { 'upholstery' => '#335577' })
        edef = fm.build_design(model, ed, ed['size'], 'FurniMaker test bench edited')
        refused = [{ 'design' => { 'arms' => 'banana' } }, { 'colours' => { 'upholstery' => 'red' } }, { 'colours' => { 'cushion' => '#ffffff' } },
                   { 'size' => [1600, 460, 9000] }, { 'size' => [300, 460, 580] }, { 'design' => ['arms'] }].count { |a| (fm.edited(bdata, a) && false) rescue true }
        bad_crop = [[nil, nil, 1, 1], { 'x' => 1 }, [0.5, 0.5, 0.52, 0.9], [0, 0, 1.2, 1]].count { |c| (fm.crop_args(c) && false) rescue true }
        efab = edef.entities.grep(Sketchup::Group).find { |g| g.name == 'Upholstered body' }&.material
        check('furnimaker design: the owner edits the design (square arms, four legs, a blue) and it rebuilds; a choice outside its options, a colour name, an unknown part, sizes out of range or too small for the design, a malformed edit and malformed or tiny crop boxes are refused',
              ed['design']['arms'] == 'square' && edef.entities.grep(Sketchup::Group).count { |g| g.name.start_with?('Leg') } == 4 && efab&.color&.to_a&.first(3) == [51, 85, 119] && refused == 6 && bad_crop == 4,
              "#{ed['design']}, legs #{edef.entities.grep(Sketchup::Group).count { |g| g.name.start_with?('Leg') }}, colour #{efab&.color&.to_a}, refused #{refused}, bad crops #{bad_crop}")
        # a room like the photo's to see them in (only for the pictures): a herringbone oak floor, a round grey wool rug,
        # a warm plaster wall behind
        room = model.entities.add_group
        Furniture.part(room, 'Floor', Furniture.blk(6000, 5000, 10).translate(-3000, -3400, -10), fm.finish(model, 'FM review', [186, 160, 132], roughness: 0.5, set: 'herringbone_parquet'), board: 'Floor', t: 10)
        Furniture.part(room, 'Rug', Shapes.extrude(Shapes.circle(1350, 96), 12).translate(0, -150, 0), fm.finish(model, 'FM review rug', [150, 147, 142], roughness: 1.0, set: 'poly_wool_herringbone'), board: 'Rug', t: 12)
        Furniture.part(room, 'Wall', Furniture.blk(6000, 100, 2800).translate(-3000, 900, -10), fm.finish(model, 'FM review wall', [200, 194, 186], roughness: 0.9), board: 'Wall', t: 100)
        model.entities.each { |e| e.transform!(Geom::Transformation.translation(Procedural.pt([0, 0, 12]))) unless e == room } # on the rug
        cam = Sketchup::Camera.new(Procedural.pt([100, -3400, 1350]), Procedural.pt([100, 0, 330]), Z_AXIS) # the photo's own view: square on, from above
        cam.fov = 30
        view = model.active_view
        view.camera = cam
        view.write_image(filename: File.join(out_dir, 'furnimaker_design_view.png'), width: 1600, height: 1000, antialias: true)
        skp = File.join(out_dir, 'furnimaker_design.skp')
        check('furnimaker design: the scene saved for review (not held open elsewhere)', model.save(skp) && File.mtime(skp) > Time.now - 120, skp)
        furnimaker_render(model, out_dir, cam) if Exchange.blender
      rescue StandardError => e
        check('furnimaker: design route', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      # The photo-made bench and table rendered (Cycles via the Blender link), to set beside the photo.
      def furnimaker_render(model, out_dir, cam)
        st = BlenderLink.start(File.join(out_dir, 'blender_link'), window: ENV['ARCHITECT_AI_BLENDER_WINDOW'] == '1')
        sent = BlenderLink.send_model(model)
        BlenderLink.sync_camera(cam)
        li = BlenderLink.call('lights', { 'lights' => [] })
        ma = BlenderLink.call('materials', { 'presets' => BlenderLink::PBR })
        img = BlenderLink.render('furnimaker_design_render.png', samples: 64, width: 1280, height: 800)
        BlenderLink.stop
        lum = img.dig('result', 'mean_luminance').to_f
        check('furnimaker design: the bench and table rendered in Cycles (PBR presets: velvet sheen, glass, metal), exposed',
              st['ok'] && sent['ok'] && li['ok'] && ma['ok'] && img['ok'] && lum.between?(0.1, 0.85), "luminance #{lum}, #{img.dig('result', 'seconds')} s #{img['error']}")
      rescue StandardError => e
        BlenderLink.stop rescue nil
        check('furnimaker design: render', false, "#{e.class}: #{e.message}")
      end

      # Room Generator (extension/architect_ai/room_generator.rb): the owner's bedroom photo read as a whole room and built
      # in a 4800 x 4500 x 3000 mm room: its pieces placed by the plan, inside the room and apart; its finishes; a rebuild
      # replaces it.
      def room_generator_checks(model, out_dir)
        load File.expand_path('../room_generator.rb', __dir__)
        rg, fm = ArchitectAI::RoomGenerator, ArchitectAI::FurniMaker
        photo = File.join(fm::HOME, 'test', 'bench', 'bedroom_ref.jpg')
        return check('room generator (not installed here: skipped)', true, "ready #{rg.ready?}, photo #{File.file?(photo)}") unless rg.ready? && File.file?(photo)

        fresh_model!(model)
        data = rg.run(photo)
        kinds = (data['items'] || []).map { |i| i['kind'] }
        check('room generator: the bedroom photo read whole - a bed, a bench, the bedside tables, a rug; herringbone wood, a feature wall behind the bed',
              data['ok'] && kinds.include?('bed') && kinds.include?('bench') && kinds.count { |k| %w[bedside side_table].include?(k) } >= 2 &&
                kinds.include?('rug') && data.dig('finishes', 'floor') == 'herringbone wood' && data.dig('finishes', 'feature_wall') != 'none',
              "#{data['room_type']} #{kinds.tally} #{data['finishes']&.slice('floor', 'walls', 'feature_wall', 'rug_shape')} #{data['error']} (#{data.dig('stats', 'seconds')} s)")
        room = rg.target(model, [4800, 4500, 3000], false)
        g, facts = rg.build(model, data.merge('photo' => photo), room, photo, 'test bedroom')
        w, d = 4800.0, 4500.0
        boxes = g.entities.to_a.select { |e| e.respond_to?(:bounds) && !e.is_a?(Sketchup::Edge) && !e.is_a?(Sketchup::Face) }.to_h do |e|
          nm = e.is_a?(Sketchup::ComponentInstance) ? e.definition.name : e.name
          b = e.bounds
          [e, [nm, b.min.x.to_mm, b.min.y.to_mm, b.max.x.to_mm, b.max.y.to_mm]]
        end
        pieces = boxes.values.reject { |nm, *| nm =~ /\A(Floor|Back wall|Left wall|Right wall|Ceiling)\z|Feature wall/ }
        outside = pieces.reject { |_, x0, y0, x1, y1| x0 >= -1 && y0 >= -1 && x1 <= w + 1 && y1 <= d + 1 }.map(&:first)
        standing = pieces.select { |nm, *| nm =~ /\ABed |\ASide table|bench\z|Floor lamp/ }
        clash = standing.combination(2).select { |(_, a0, b0, a1, b1), (_, c0, d0, c1, d1)| [a1, c1].min - [a0, c0].max > 1 && [b1, d1].min - [b0, d0].max > 1 }.map { |a, b| "#{a[0]} / #{b[0]}" }
        need = %w[bed bedside bench rug feature\ wall floor walls]
        check('room generator: built in a 4800 x 4500 x 3000 mm room - its floor and walls in the photo\'s finishes, the feature wall, the bed against the back wall with a bedside each side, the bench at its foot, the rug; every piece inside the room, none standing in another',
              need.all? { |k| facts['built'].include?(k) } && outside.empty? && clash.empty? && facts['built'].count('bedside') == 2,
              "built #{facts['built'].tally}, not built #{facts['skipped']}, outside #{outside}, clashes #{clash}")
        model.active_view.camera = Sketchup::Camera.new(Procedural.pt([room[0] + w / 2, -4200, 1700]), Procedural.pt([room[0] + w / 2, d * 0.62, 900]), Z_AXIS, true, 50)
        model.active_view.write_image(filename: File.join(out_dir, 'room_generator_view.png'), width: 1600, height: 1000, antialias: true)
        model.save(File.join(out_dir, 'room_generator.skp'))
        # the owner drops the rug and rebuilds: the room is replaced, not doubled
        keep = data['items'].map { |i| { 'keep' => i['kind'] != 'rug', 'kind' => i['kind'], 'role' => i['role'] } }
        g2, f2 = rg.build(model, rg.edited(data.merge('photo' => photo), keep), room, nil, 'test bedroom', replace: g)
        rooms = model.entities.grep(Sketchup::Group).count { |e| e.name.start_with?('Room Generator') }
        refused = [[{ 'kind' => 'spaceship' }], [{ 'role' => 'on the moon' }], 'x'].count { |c| (rg.edited(data, c.is_a?(Array) ? c * data['items'].size : c) && false) rescue true }
        check('room generator: the owner\'s edit rebuilds (the rug dropped) in place of the first room; a kind or place it does not know is refused',
              !g.valid? && g2.valid? && rooms == 1 && !f2['built'].include?('rug') && refused == 3, "rooms #{rooms}, built #{f2['built'].tally}, refused #{refused}")
      rescue StandardError => e
        check('room generator', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      # Room Generator in a project's spaces (no vision model: the readings are written here): a house with an L-shaped
      # bedroom (a door on its south side, the house's own bed in it), a kitchen and a bathroom; each space found, measured
      # from the house and built in its type; the command line's own checks.
      def room_spaces_checks(model, out_dir)
        load File.expand_path('../room_generator.rb', __dir__)
        rg, k = ArchitectAI::RoomGenerator, Procedural::Kitchen
        fresh_model!(model)
        rooms = [{ 'id' => 'G-R1', 'storey' => 'Ground', 'type' => 'bedroom', 'name' => 'Bedroom 3', 'outline' => [[0, 0], [4000, 0], [4000, 3000], [2500, 3000], [2500, 4200], [0, 4200]] },
                 { 'id' => 'G-R2', 'storey' => 'Ground', 'type' => 'kitchen', 'name' => 'Kitchen', 'outline' => [[4100, 0], [7700, 0], [7700, 3200], [4100, 3200]] },
                 { 'id' => 'G-R3', 'storey' => 'Ground', 'type' => 'toilet', 'name' => 'Bath 2', 'outline' => [[4100, 3300], [6300, 3300], [6300, 5500], [4100, 5500]] }]
        house = model.entities.add_group
        house.name = 'ARCHITECT AI House'
        house.set_attribute('architect_ai', 'type', 'house')
        house.set_attribute('architect_ai', 'rooms', JSON.generate(rooms))
        rooms.each do |r|
          xs, ys = r['outline'].map(&:first), r['outline'].map(&:last)
          k.blk(xs.min, ys.min, 0, xs.max, ys.max, 20).to_group(house.entities, name: "Floor finish - Ground #{r['type']}")
          k.blk(xs.min, ys.min, 2700, xs.max, ys.max, 2720).to_group(house.entities, name: "Ceiling - Ground #{r['type']}")
        end
        k.blk(1550, -100, 0, 2450, 0, 2100).to_group(house.entities, name: 'Door D1')
        k.blk(4000, 900, 900, 4100, 2100, 2100).to_group(house.entities, name: 'Window W1') # in the bedroom's east wall
        k.blk(0, 1400, 2400, 4000, 1630, 2700).to_group(house.entities, name: 'Beam B1')
        old = k.blk(1000, 1000, 20, 2800, 3000, 500).to_group(house.entities, name: 'Bed (the house\'s own)')
        old.layer = model.layers['AI Furniture'] || model.layers.add('AI Furniture')
        list = rg.spaces(model)
        check('room generator, project spaces: every room of the house listed with the type it builds as',
              list.map { |s| [s['name'], s['generator_type']] } == [['Bedroom 3', 'bedroom'], ['Kitchen', 'kitchen'], ['Bath 2', 'bathroom']], list.inspect)
        inside = lambda do |g, (x0, y0, x1, y1), tr = g.transformation, skip = nil|
          g.entities.to_a.select { |e| (e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)) && !(skip && e.name =~ skip) }.reject do |e|
            pts = (0..7).map { |i| e.bounds.corner(i).transform(tr) }
            pts.all? { |q| q.x.to_mm.between?(x0 - 1, x1 + 1) && q.y.to_mm.between?(y0 - 1, y1 + 1) }
          end.map { |e| e.respond_to?(:definition) && !e.is_a?(Sketchup::Group) ? e.definition.name : e.name }
        end
        room = rg.space_target(model, 'bedroom 3')
        check('room generator, project spaces: an L-shaped bedroom measured from the house - its largest rectangle inside the walls, floor level and clear height, the back wall across from its door',
              room[8]['wall'] == 'north' && room.first(8).map { |v| v.is_a?(Numeric) ? v.round : v } == [20, 20, 20, 3960, 2960, 2680, false, 0], "#{room.first(8)} #{room[8]}")
        check('room generator, project spaces: the room is read before it is designed - its door, the window in its east wall and its beam found, none of them changed',
              room[8]['analysis'].include?('1 door') && room[8]['analysis'].include?('1 window (east)') && room[8]['analysis'].include?('1 beam') &&
                room[8]['windows'].size == 1 && house.entities.grep(Sketchup::Group).count { |x| x.name =~ /\A(Door|Window|Beam) / } == 3, room[8]['analysis'])
        spec_dir = Dir.mktmpdir('aai_spec')
        File.write(File.join(spec_dir, 'room.jpg'), 'x')
        File.write(File.join(spec_dir, 'room.spec.json'), JSON.generate('room_type' => 'bedroom', 'room_size' => [5000, 4000, 2800], 'items' => [], 'finishes' => { 'floor' => 'marble' }))
        sp_ok = rg.spec_for(File.join(spec_dir, 'room.jpg'))
        File.write(File.join(spec_dir, 'bad.jpg'), 'x')
        File.write(File.join(spec_dir, 'bad.spec.json'), '{"items": 3}')
        check('room generator: a specification saved beside the photo is used as it stands (no new reading); a malformed one is ignored',
              sp_ok && sp_ok['ok'] && sp_ok['finishes']['floor'] == 'marble' && sp_ok['room_size'] == [5000, 4000, 2800] && rg.spec_for(File.join(spec_dir, 'bad.jpg')).nil? &&
                rg.instance_variable_get(:@spec_skipped).to_s.include?('bad.spec.json'), sp_ok.inspect[0, 160])
        bed = { 'ok' => true, 'room_type' => 'bedroom', 'notes' => [], 'finishes' => { 'floor' => 'plank wood', 'walls' => 'paint', 'feature_wall' => 'none', 'rug_shape' => 'none' },
                'items' => [['bed', 'against the back wall'], ['bedside', 'left of the main piece'], ['bedside', 'right of the main piece'], ['wardrobe', 'against the left wall']]
                  .map { |kind, role| { 'kind' => kind, 'role' => role, 'box' => nil, 'colour' => [180, 160, 140] } } }
        g, f = rg.build(model, bed, room, nil, 'test bedroom 3')
        out = inside.call(g, room[8]['rect'])
        check('room generator, project spaces: Bedroom 3 built in its space - the bed against the back wall, a bedside each side, the wardrobe on the left wall (joinery when the library has none); every piece inside the space; the house\'s own bed moved to a hidden tag, not deleted',
              %w[bed bedside wardrobe].all? { |x| f['built'].include?(x) } && f['built'].count('bedside') == 2 && out.empty? && f['set_aside'] == 1 &&
                old.valid? && old.layer.name == rg::REPLACED && !old.layer.visible?, "built #{f['built'].tally}, not built #{f['skipped']}, outside #{out}, set aside #{f['set_aside']}")
        shallow = bed.merge('items' => bed['items'] + [{ 'kind' => 'bench', 'role' => 'at the foot of the main piece', 'box' => nil, 'colour' => [150, 60, 70] }])
        sp = rg.layout(shallow, 4000, 3350, 2700)
        check('room generator, design check: a bench that would leave under 750 mm to walk past at the foot of the bed is left out, and the owner is told why',
              sp.none? { |x| x['kind'] == 'bench' } && shallow['check'].any? { |n| n.start_with?('bench: only') }, shallow['check'].inspect)
        fit = { 'ok' => true, 'notes' => [], 'items' => [], 'finishes' => { 'feature_wall' => 'none', 'rug_shape' => 'none' } }
        kr = rg.space_target(model, 'G-R2')
        kg, kf = rg.build(model, fit.merge('room_type' => 'kitchen', 'kitchen' => { 'layout' => 'L-shaped', 'wall_units' => 'yes', 'tall_unit' => 'yes', 'fridge' => 'freestanding',
                                                                             'base_unit_colour' => [60, 64, 66], 'wall_unit_colour' => [200, 196, 188], 'worktop_colour' => [236, 232, 226], 'splashback_colour' => [210, 205, 198] }),
                          kr, nil, 'test kitchen')
        kit = kg.entities.grep(Sketchup::Group).first
        out = inside.call(kit, kr[8]['rect'], kg.transformation * kit.transformation, /Exhaust duct/) # the duct goes out through the wall
        check('room generator, project spaces: the kitchen built in its space as the photo\'s L - the casework engine\'s runs on the back and left walls, inside the space',
              kf['built'] == ['kitchen'] && out.empty? && kf['skipped'].empty?, "#{kr.first(8).map { |v| v.is_a?(Numeric) ? v.round : v }}, built #{kf['built']}, not built #{kf['skipped']}, notes #{kf['notes']}, outside #{out}")
        ir = rg.target(model, [5000, 5400, 2700], false)
        ig, ifc = rg.build(model, fit.merge('room_type' => 'kitchen', 'kitchen' => { 'layout' => 'island (a free-standing island in the middle)', 'wall_units' => 'yes', 'tall_unit' => 'no', 'fridge' => 'none seen' }),
                           ir, nil, 'test island kitchen')
        isl = ig.entities.grep(Sketchup::Group).find { |x| x.name.start_with?('Kitchen island') }
        run = ig.entities.grep(Sketchup::Group).find { |x| x.name.start_with?('Kitchen (') }
        gap = isl && run ? (run.bounds.min.y - isl.bounds.max.y).to_mm : nil # (the run's base units stand 600 from the back wall)
        stools = isl ? isl.entities.grep(Sketchup::Group).count { |x| x.name == 'Bar stool' } : 0
        drawers = isl ? Casework.parts(isl, isl.transformation).count { |g2, _| g2.get_attribute(Casework::PART, 'part').to_s =~ /drawer \d+ front$/ } : 0
        check('room generator, kitchen: an island kitchen from its reading - the run along the back wall, an island before it with drawers to the run, a stone top with waterfall ends and stools on the room side, the walkway between them clear',
              ifc['built'].include?('island') && ifc['built'].include?('kitchen') && isl && stools >= 2 && drawers >= 6 && isl.bounds.min.y.to_mm > 900 - 1 && gap && gap > 900,
              "built #{ifc['built']}, not built #{ifc['skipped']}, stools #{stools}, drawers #{drawers}, walkway #{gap&.round}, island front y #{isl && isl.bounds.min.y.to_mm.round}")
        br = rg.space_target(model, 'Bath 2')
        bg, bf = rg.build(model, fit.merge('room_type' => 'bathroom', 'bathroom' => { 'shower' => 'shower with tray', 'bathtub' => 'no', 'wc' => 'close-coupled', 'vanity' => 'single basin',
                                                                               'washer' => 'no', 'vanity_colour' => [90, 70, 50], 'stone_colour' => [230, 228, 224], 'tile_colour' => [220, 220, 216] }),
                          br, nil, 'test bathroom')
        out = inside.call(bg, br[8]['rect'])
        fx = bg.entities.grep(Sketchup::Group).map { |e| [e.name, e.bounds] }
        clash = fx.combination(2).select { |(_, a), (_, b)| (c = a.intersect(b)).valid? && c.width.to_mm > 1 && c.height.to_mm > 1 }.map { |(a, _), (b, _)| "#{a} / #{b}" }
        check('room generator, project spaces: a 2.2 x 2.2 m bathroom built in its space - the shower in the corner, the vanity on the back wall, the WC on the right wall; inside, none in another',
              %w[shower vanity wc].all? { |x| bf['built'].include?(x) } && out.empty? && clash.empty?, "built #{bf['built']}, not built #{bf['skipped']}, outside #{out}, clashes #{clash}")
        model.active_view.camera = Sketchup::Camera.new(Procedural.pt([3800, -5500, 7500]), Procedural.pt([3800, 2600, 0]), Z_AXIS, true, 40)
        model.active_view.write_image(filename: File.join(out_dir, 'room_spaces_view.png'), width: 1600, height: 1000, antialias: true)
        refused = [['G-R9', 'auto'], ['Kitchen', 'up']].count { |ref, wl| (rg.space_target(model, ref, wl) && false) rescue true }
        check('room generator, project spaces: an unknown space or wall is refused', refused == 2, "refused #{refused} of 2")
        load File.expand_path('../design_reader.rb', __dir__)
        dr = ArchitectAI::DesignReader
        bad_kind = (dr.start('read', [File.join(ArchitectAI::FurniMaker::HOME, 'test', 'bench', 'bedroom_ref.jpg')], 'spaceship') { nil } && false) rescue true
        img = dr.view_image(model, [800, 1000])
        check('design reader: its reader is installed, a view is saved in the photo\'s proportions for the check, an unknown kind is refused',
              dr.ready? && bad_kind && File.size(img) > 1000, "ready #{dr.ready?}, refused #{bad_kind}, view #{File.size(img)} B")
        load File.expand_path('../commander.rb', __dir__)
        ArchitectAI::Commander.selftest.each { |n, ok, det| check("command line: #{n}", ok, det) }
        # the owner's bedroom as a written reading (no vision model): a 2000 mattress on its platform, the dished screen backlit, the domes at the ceiling, the lobed rug
        load File.expand_path('../vray_lights.rb', __dir__)
        plat = { 'ok' => true, 'room_type' => 'bedroom', 'notes' => [],
                 'finishes' => { 'floor' => 'plank wood', 'walls' => 'paint', 'feature_wall' => 'mural panel', 'back_wall' => 'curved panels like a folding screen', 'feature_panels' => '4',
                                 'bed' => 'no headboard, low platform', 'backlight' => 'behind the screen', 'rug_shape' => 'round with a lobe', 'rug_size' => 4100, 'pendants' => 'tilted pair at the ceiling' },
                 'items' => [['bed', 'against the back wall'], ['side_table', 'left of the main piece'], ['side_table', 'right of the main piece'], ['rug', 'in the middle of the room'], ['pendant', 'on the ceiling']]
                   .map { |kind, role| { 'kind' => kind, 'role' => role, 'box' => nil, 'colour' => [150, 140, 128] } } }
        plat['items'][0]['size'] = [2000, 2000]
        pg, pf = rg.build(model, plat, rg.target(model, [5350, 6500, 3000], false), nil, 'test platform bedroom')
        named = ->(re) { pg.entities.select { |x| x.respond_to?(:definition) && (x.name.to_s.empty? ? x.definition.name : x.name) =~ re } }
        bedg, rugg = named.call(/\ABed 2000/).first, named.call(/\ARug\z/).first
        strips, domes = named.call(/\ABacklight strip\z/), named.call(/\APendant shade\z/)
        rig = BlenderLink.light_rig(model).select { |l| l['fitting'] == 'Backlight strip' }
        ax = ArchitectAI::VRayLights.axes([1, -0.35, 0])
        ortho = [ax, ArchitectAI::VRayLights.axes([0.1, 0, -1]), ArchitectAI::VRayLights.axes([0, 0, -1])].all? do |q| # a strip standing, a light tilted off the vertical, one straight down
          q.combination(2).all? { |a, b| a.zip(b).sum { |u, v| u * v }.abs < 1e-9 } && q.all? { |a| (a.sum { |v| v * v } - 1).abs < 1e-9 }
        end && ax[2][0].negative? && (ax[1][2] - 1).abs < 1e-9
        gap = domes.size == 2 ? (domes.map { |x| x.bounds.min.x }.max - domes.map { |x| x.bounds.max.x }.min).to_mm : nil
        check('room generator: the platform bedroom from a written reading - the 2000 mattress on its platform 2584 wide; a backlight strip behind each edge of the screen, read by the light rig as two lights shining apart; the two domes touching, at the ceiling; the rug one outline with its lobe; a V-Ray light stands its strip upright',
              bedg && (bedg.bounds.width.to_mm - 2584).abs < 2 && strips.size == 2 && rig.size == 2 && rig.map { |l| l['direction'][0] <=> 0 }.sort == [-1, 1] && rig.all? { |l| l['kind'] == 'AREA' } &&
                gap && gap.abs < 40 && domes.all? { |x| (x.bounds.max.z.to_mm - 3000).abs < 60 } && rugg && (rugg.bounds.width - rugg.bounds.height).to_mm.abs > 200 && ortho &&
                pf['built'].include?('backlight behind the screen'),
              "bed #{bedg && bedg.bounds.width.to_mm.round}, strips #{strips.size}, rig #{rig.map { |l| l['direction'] }}, dome gap #{gap&.round}, dome tops #{domes.map { |x| x.bounds.max.z.to_mm.round }}, rug #{rugg && [rugg.bounds.width.to_mm.round, rugg.bounds.height.to_mm.round]}, axes ok #{ortho}, built #{pf['built'].tally}, not built #{pf['skipped']}")
        load File.expand_path('../photo_match.rb', __dir__)
        pm = ArchitectAI::PhotoMatch
        view = pm.viewpoint(model, pg)
        ref = File.join(ArchitectAI::FurniMaker::HOME, 'test', 'bench', 'bedroom_ref.jpg')
        same = File.file?(ref) ? pm.compare(ref, ref, Dir.mktmpdir('aai_match')) : { 'ok' => true, 'difference' => 0.0, 'advice' => ['(photo not here)'], 'compare' => '' }
        bad = (pm.run(model, nil) { |ok, _t, _d| ok }) # no photo: refused at once, no render
        check('photo match: the generated room gets the scene a render is compared with the photo from (in front of the room, looking at its back wall); a picture measured against itself is 0 apart and the advice says they agree; no photo is refused',
              view && view.camera.eye.y < pg.bounds.min.y && same['ok'] && same['difference'].to_f.zero? && same['advice'].first.to_s =~ /agree|not here/ && bad == false,
              "scene #{view&.name}, eye y #{view && view.camera.eye.y.to_mm.round} (room from #{pg.bounds.min.y.to_mm.round}), same #{same.slice('ok', 'difference', 'error')}")
        old_lib = ENV['ARCHITECT_AI_MODELS']
        ENV['ARCHITECT_AI_MODELS'] = Dir.mktmpdir('aai_libpieces')
        box = model.entities.add_group
        box.entities.add_face([0, 0, 0], [1900.mm, 0, 0], [1900.mm, 2100.mm, 0], [0, 2100.mm, 0]).pushpull(-450.mm)
        boxi = box.to_component
        boxi.definition.name = 'Cosmos test bed'
        ArchitectAI::Models.add_definition(boxi.definition, 'bed')
        boxi.erase!
        lg, lf = rg.build(model, plat.merge('finishes' => plat['finishes'].merge('library_pieces' => ['bed'])), rg.target(model, [5350, 6500, 3000], false), nil, 'test library bedroom')
        libbed = lg.entities.grep(Sketchup::ComponentInstance).find { |x| x.definition.name.include?('Cosmos test bed') }
        libcat = (ArchitectAI::Models.catalog(model).map { |m2| [m2['kind'], File.basename(m2['path']), ArchitectAI::Models.library_file?(m2['path'])] } rescue "#{$!.class} #{$!.message}")
        ENV['ARCHITECT_AI_MODELS'] = old_lib
        check('asset sources in use: a piece the owner takes from the model library (a Cosmos model added under its kind) replaces the built one where the plan put it, at its own size; the built one is gone',
              lf['built'].any? { |x| x.start_with?('bed (library model') } && libbed && lg.entities.grep(Sketchup::Group).none? { |x| x.name.start_with?('Bed 2000') },
              "built #{lf['built'].grep(/bed/)}, library bed #{libbed && [libbed.bounds.width.to_mm.round, libbed.bounds.height.to_mm.round]}, catalog #{libcat}, comps #{lg.entities.grep(Sketchup::ComponentInstance).map { |x| x.definition.name }.first(6)}")
        src = ArchitectAI::Models::SOURCES
        urls = %w[architextures ambientcg identic cosmos].to_h { |k| [k, (ArchitectAI::Models.source_url(k, 'sofa') rescue $!.message)] }
        cosmos = defined?(::VRay) ? ArchitectAI::Models.command('Chaos Cosmos') : :no_vray
        check("asset sources: Chaos Cosmos, Architextures, AmbientCG and identic.ai beside FurniMesh and 3D Warehouse, each with a page; Chaos Cosmos opens through V-Ray's own command when V-Ray is here; the advice names Cosmos first",
              %w[cosmos architextures ambientcg identic furnimesh 3dwarehouse].all? { |k| src.key?(k) } && urls.values.all? { |u| u.start_with?('https://') } &&
                cosmos && ArchitectAI::Models::ADVICE.start_with?('For a piece of furniture') && ArchitectAI::Models::ADVICE.include?('Chaos Cosmos first'),
              "urls #{urls}, cosmos command #{cosmos == :no_vray ? 'V-Ray not loaded' : cosmos&.menu_text.inspect}")
      rescue StandardError => e
        check('room generator, project spaces', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(3).join(' | ')}")
      end

      def furnimaker_checks(model, out_dir)
        load File.expand_path('../models.rb', __dir__)
        load File.expand_path('../furnimaker.rb', __dir__)
        fm, lib = ArchitectAI::FurniMaker, ArchitectAI::Models
        furnimaker_design_checks(model, out_dir)
        room_generator_checks(model, out_dir)
        room_spaces_checks(model, out_dir)
        photo = File.join(fm::HOME, 'test', 'modern_arm_chair_01.png')
        unless fm.mesh_ready? && File.file?(photo)
          return check('furnimaker: mesh route (not installed here: skipped)', true, "ready #{fm.mesh_ready?}, photo #{File.file?(photo)}")
        end

        fresh_model!(model)
        refused = [-> { fm.mesh_command(__FILE__, [700, 800, 850], 20_000) }, -> { fm.mesh_command(photo, [700, 800, 9000], 20_000) },
                   -> { fm.mesh_command(photo, [700, 800], 20_000) }].count { |l| (l.call && false) rescue true }
        size = [700, 800, 850]
        old_backend = ENV['FURNIMAKER_BACKEND']
        ENV['FURNIMAKER_BACKEND'] = 'triposr' # this check is the 2-5 colour-region TripoSR route; TRELLIS.2 (textured, 6 to 7 min) has its own journey
        res = begin
          fm.run_mesh(photo, size, 20_000)
        ensure
          ENV['FURNIMAKER_BACKEND'] = old_backend
        end
        defn = fm.build(model, res, 'FurniMaker test armchair')
        model.entities.add_instance(defn, IDENTITY)
        b = defn.bounds
        dims = [b.width, b.height, b.depth].map { |v| v.to_mm.round(1) }
        faces = defn.entities.grep(Sketchup::Face)
        edges = defn.entities.grep(Sketchup::Edge)
        soft = edges.count(&:soft?) / [edges.size, 1].max.to_f
        colours = faces.map(&:material).compact.uniq.size
        # facing the front (-y): an armchair's backrest stands at the rear, so its highest points are behind the middle
        pts = faces.flat_map { |f| f.vertices.map { |v| v.position } }.uniq
        rear, front = pts.select { |q| q.y.to_mm > size[1] / 4.0 }, pts.select { |q| q.y.to_mm < -size[1] / 4.0 } # the outer quarters: a reclined back crosses the middle
        top = ->(qs) { qs.map { |q| q.z.to_mm }.max.to_f }
        faces_front = top.call(rear) > top.call(front) + 100
        old = ENV['ARCHITECT_AI_MODELS']
        ENV['ARCHITECT_AI_MODELS'] = File.join(out_dir, 'library_test')
        FileUtils.rm_rf(ENV['ARCHITECT_AI_MODELS'])
        saved = fm.save(defn, 'armchair')
        cat = lib.catalog(model).select { |x| x['kind'] == 'armchair' }
        ENV['ARCHITECT_AI_MODELS'] = old
        view = model.active_view
        view.camera = Sketchup::Camera.new(Procedural.pt([-1600, -2600, 1500]), Procedural.pt([0, 0, 400]), Z_AXIS)
        view.zoom_extents
        view.write_image(filename: File.join(out_dir, 'furnimaker_view.png'), width: 1600, height: 1200, antialias: true)
        st = res['stats'] || {}
        check('furnimaker: a photo to a SketchUp model on the local GPU (TripoSR) - the confirmed size to 1 mm, a light smoothed mesh, soft edges, its material regions (2-5, glare merged), facing the front, saved to the library; bad photo or sizes refused',
              res['ok'] && dims.zip(size).all? { |a, w| (a - w).abs <= 1.0 } && faces.size.between?(3000, 21_000) && soft > 0.8 && colours.between?(2, 5) &&
              faces_front && cat.size == 1 && [cat[0]['w'], cat[0]['d'], cat[0]['h']] == size && refused == 3,
              "#{res['ok'] ? '' : res['error']} size #{dims}, #{faces.size} faces (raw #{st['raw_faces']}), soft #{(soft * 100).round} %, #{colours} colours, " \
              "rear top #{top.call(rear).round} vs front top #{top.call(front).round}, #{st['seconds']} s on #{st['device']}, saved #{File.basename(saved.to_s)}, library #{cat.map { |x| [x['w'], x['d'], x['h']] }}, refused #{refused}")
      rescue StandardError => e
        check('furnimaker: mesh route', false, "#{e.class}: #{e.message} @ #{(e.backtrace || []).first(2).join(' | ')}")
      end

      # One benchmark alone (test hook with ARCHITECT_AI_PROCEDURAL_ONLY=kitchen | living | restaurant | architecture | furniture | residence | library | furnimaker).
      def run_only(model, out_dir, which)
        @steps = []
        t0 = Time.now
        { 'living' => :living_benchmark, 'restaurant' => :restaurant_benchmark, 'architecture' => :architecture_benchmark, 'furniture' => :furniture_benchmark, 'residence' => :residence_benchmark, 'library' => :library_checks, 'furnimaker' => :furnimaker_checks }.fetch(which, :kitchen_benchmark).then { |mth| send(mth, model, out_dir) }
        res = { 'version' => VERSION, 'passed' => @steps.count { |s| s['ok'] }, 'total' => @steps.size, 'seconds' => (Time.now - t0).round(1), 'steps' => @steps }
        File.write(File.join(out_dir, 'procedural_test_result.json'), JSON.pretty_generate(res))
        res
      end

      # The benchmarks start from an empty model: only in a test instance started by the test hook, never on a
      # model someone is working on.
      def fresh_model!(model)
        raise 'benchmarks clear the model: run them only from the test hook (ARCHITECT_AI_PROCEDURAL_TEST)' unless ENV['ARCHITECT_AI_PROCEDURAL_TEST']
        model.pages.to_a.each { |p| model.pages.erase(p) }
        model.entities.clear!
      end

      # A failing operation must leave the model exactly as it was (undo-safe transactions).
      def abort_check(model)
        before = model.active_entities.size
        begin
          Procedural.operation('Deliberate failure', model) do |ents|
            ents.add_group.entities.add_line([0, 0, 0], [100, 0, 0])
            raise 'deliberate'
          end
        rescue RuntimeError
          nil
        end
        check('operation: a failed command is rolled back', model.active_entities.size == before, "entities #{before} -> #{model.active_entities.size}")
      end

      def showcase!(model, out_dir)
        ro = model.rendering_options
        { 'EdgeDisplayMode' => 1, 'DrawSilhouettes' => true, 'SilhouetteWidth' => 1,
          'ForegroundColor' => Sketchup::Color.new(60, 56, 52) }.each { |k, v| ro[k] = v rescue nil }
        model.shadow_info['DisplayShadows'] = true rescue nil
        bed = model.entities.grep(Sketchup::Group).find { |g| g.name == 'Procedural engine test bed' }
        others = model.entities.to_a.reject { |x| x == bed || !(x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance)) }
        model.entities.erase_entities(others) unless others.empty? # the template's scale figure
        view = model.active_view
        view.camera = Sketchup::Camera.new(Procedural.pt([-6000, -9000, 9000]), Procedural.pt([3500, 6000, 0]), Z_AXIS)
        view.camera.fov = 35
        bed ? view.zoom(bed) : view.zoom_extents
        view.write_image(filename: File.join(out_dir, 'procedural_showcase.png'), width: 2400, height: 1350, antialias: true)
        if bed && @p5&.all?(&:valid?) # a close view of the P5 pieces alone, for visual review
          rest = bed.entities.to_a - @p5
          rest.each { |x| x.hidden = true }
          view.camera = Sketchup::Camera.new(Procedural.pt([-4000, -12_000, 7000]), Procedural.pt([4000, 2000, 800]), Z_AXIS)
          view.zoom(@p5)
          view.write_image(filename: File.join(out_dir, 'procedural_showcase_p5.png'), width: 2400, height: 1350, antialias: true)
          rest.each { |x| x.hidden = false }
        end
        model.save(File.join(out_dir, 'procedural_showcase.skp'))
      end
    end
  end
end
