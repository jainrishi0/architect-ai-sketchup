require 'json'
require 'cgi'

module ArchitectAI
  # End-to-end test of the INSTALLED extension. Loaded only when ARCHITECT_AI_SELFTEST=<result.json path>.
  # Safety: runs only in SketchUp's fresh startup model (unsaved, unedited), so it can never touch your work.
  module SelfTest
    RESULT = ENV['ARCHITECT_AI_SELFTEST']
    DXF = ENV['ARCHITECT_AI_FIXTURE_DXF']
    OUT_DIR = File.dirname(RESULT.to_s)
    @results = []
    # errors raised in timer / HTTP callbacks never reach a check: keep SketchUp's Ruby error output in a file
    $stderr = File.open(File.join(OUT_DIR, 'selftest_ruby_errors.log'), 'w').tap { |f| f.sync = true } if ENV['ARCHITECT_AI_SELFTEST']

    # The runner reads this file every second while the test writes it. On Windows a write that meets a read raises
    # EACCES, and an exception inside an async callback left that step waiting forever (the "stalls under load").
    # So: write a temp file and rename it over the result, retrying; a progress write that still cannot land is
    # skipped (the next one carries everything); the final write (done) keeps trying.
    def self.write(extra = {})
      json = JSON.pretty_generate({ sketchup: Sketchup.version, ruby: RUBY_VERSION, extension: VERSION,
                                    installed_at: __dir__, current: @current, steps: @results }.merge(extra))
      tmp = "#{RESULT}.#{Process.pid}.tmp"
      tries = extra[:done] ? 200 : 20
      tries.times do
        File.write(tmp, json)
        File.rename(tmp, RESULT)
        return true
      rescue SystemCallError
        sleep 0.05
      end
      false
    end

    def self.check(name, ok, detail)
      @results << { step: name, ok: ok ? true : false, detail: detail }
      write
    end

    def self.act(name, args = {}, as = name, &verify) # positional: a trailing hash must stay args, not keywords
      ->(nxt) do
        Actions::PUBLIC.fetch(name).call(args) do |ok, text, data = nil|
          extra = ok && verify ? verify.call(data) : nil
          check(as, ok && !extra.is_a?(String), extra.is_a?(String) ? "#{text} | FAILED: #{extra}" : text)
          nxt.call
        end
      end
    end

    def self.sync(name)
      ->(nxt) do
        ok, detail = yield
        check(name, ok, detail)
        nxt.call
      end
    end

    def self.model = Sketchup.active_model

    def self.room = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'type') == 'room' }

    def self.demo = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'demo') }

    # Integrated demonstration room: every generator together, all solid, real furniture, refuses re-furnishing,
    # one undo removes it.
    def self.demo_steps
      [
        ->(nxt) do
          before = model.entities.size
          Actions::PUBLIC['build_demo_room'].call({}) do |ok, text, d|
            safely('demo_room', nxt) do
              r = demo
              groups = r ? r.entities.grep(Sketchup::Group) : []
              names = groups.map(&:name)
              cats = groups.map { |g| g.get_attribute(DICT, 'category').to_s }.select { |c| c.start_with?('Wall') }.uniq.sort
              trees = groups.select { |g| g.entities.grep(Sketchup::ComponentInstance).any? } # openings, furniture, lights, framing
              og = groups.select { |g| g.get_attribute(DICT, 'type') == 'opening' }
              fg = groups.select { |g| Actions.furniture?(g) }
              all_leaves = trees.flat_map { |g| g.entities.grep(Sketchup::ComponentInstance).flat_map { |c| world_leaves(c) } }
              symbols, leaves = all_leaves.partition { |l, _| l.get_attribute(DICT, 'role') == 'plan symbol' }
              parts = groups - trees
              bad = parts.reject(&:manifold?).map(&:name) + leaves.reject { |l, _| l.manifold? }.map { |l, _| l.name }.uniq
              # material assignment: every solid part group and every leaf part carries a material
              unpainted = parts.reject(&:material).map(&:name) + leaves.reject { |l, _| l.material }.map { |l, _| l.name }.uniq
              got = fg.map { |g| g.get_attribute(DICT, 'template') }.tally
              want = { 'bed' => 1, 'bedside' => 2, 'tv_unit' => 1, 'armchair' => 1, 'wardrobe' => 1, 'dresser' => 1 }
              swings = symbols.count { |l, _| l.definition.entities.grep(Sketchup::Edge).size > 20 }
              kinds = groups.map { |g| g.get_attribute(DICT, 'kind') }.compact.tally
              @demo_check = { swings: swings, kinds: kinds }
              okk = ok && r && (['Ceiling drop band (bedroom)', 'Raised ceiling panel (bedroom)', 'Ceiling board (dressing)', 'Roof slab',
                                 'Partition stud zone', 'Plaster S inside', 'Chajja W3', 'D2 - Door - flush'] - names).empty? &&
                    cats == ['Wall - AAC block masonry', 'Wall - Brick masonry', 'Wall - Gypsum partition'] &&
                    og.map { |g| g.get_attribute(DICT, 'template') }.sort == %w[casement fixed flush flush sliding] &&
                    got == want && bad.empty? && unpainted.empty? && swings == 2 && kinds['framing'].to_i == 3 &&
                    kinds['lighting'].to_i >= 18 && kinds['electrical'].to_i >= 20 && d['warnings'].empty?
              check('demo_room', okk, "#{text} | walls #{cats}, furniture #{got}, #{leaves.size} tree parts, not solid #{bad.first(4)}, " \
                                      "no material #{unpainted.first(4)}, door swings #{swings}, components #{kinds}")
              @demo_before = before
              nxt.call
            end
          end
        end,
        sync('demo_finishes') do
          # independent finishes: the plaster group keeps its plaster material while its exposed face is painted;
          # the floor slab is concrete with an oak top face; the partition's bedroom face is wallpaper
          g = ->(n) { demo.entities.grep(Sketchup::Group).find { |x| x.name == n } }
          face_mat = lambda do |grp, normal|
            t = grp.transformation
            grp.entities.grep(Sketchup::Face).select { |f| f.normal.transform(t).samedirection?(normal) }.map { |f| f.material&.display_name }.uniq
          end
          checks = {
            'plaster S inside' => [g['Plaster S inside'].material&.display_name, face_mat[g['Plaster S inside'], Y_AXIS]],
            'floor' => [g['Floor'].material&.display_name, face_mat[g['Floor'], Z_AXIS]],
            'partition south' => [nil, face_mat[g['Partition board south'], Y_AXIS.reverse]],
            'west outside' => [g['Stone cladding incl. adhesive W outside']&.material&.display_name, []]
          }
          ok = checks['plaster S inside'] == ['AI Cement Plaster', ['AI Warm White Paint']] &&
               checks['floor'] == ['AI RCC (exposed concrete)', ['AI Oak Flooring']] &&
               checks['partition south'][1] == ['AI Linen Wallpaper'] && checks['west outside'][0] == 'AI Sandstone Cladding'
          [ok, checks.map { |k, v| "#{k}: #{v}" }.join('; ')]
        end,
        act('boq') do |d| # the demo's stated quantities reach the BOQ with their basis
          rows = d['rows']
          skirting = rows.select { |r| r['category'] == 'Skirting' }
          plaster = rows.find { |r| r['category'].start_with?('Plaster (inside') && r['basis'] == 'calculated' }
          lights = rows.find { |r| r['category'] == 'Lighting' }
          plaster && plaster['quantity'].to_f.positive? && plaster['quantity_text'].to_s.include?('m') && skirting.any? && lights ? true :
            "plaster row #{plaster.inspect}, skirting rows #{skirting.size}, lighting row #{lights.inspect}"
        end,
        ->(nxt) do
          model.selection.clear
          model.selection.add(demo)
          Actions::PUBLIC['furnish_room'].call('room_type' => 'bedroom') do |ok, text|
            check('demo_refuses_refurnish', !ok && text.include?('demo room'), text)
            undo_then(2) do
              check('demo_room_one_undo', demo.nil? && model.entities.size == @demo_before,
                    "after one undo: demo room present=#{!demo.nil?}, entities #{@demo_before} -> #{model.entities.size}")
              model.selection.clear
              model.selection.add(room) if room
              nxt.call
            end
          end
        end
      ]
    end

    def self.finished = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'preset') == 'finished' }

    # Milestone B: Build Room with the "finished" preset, then furnish it; everything solid, nothing repainted, one undo
    # removes the furnishing, one more the room.
    def self.finished_steps
      [
        ->(nxt) do
          before = model.entities.size
          Actions::PUBLIC['build_room'].call('preset' => 'finished') do |ok, text|
            safely('finished_room', nxt) do
              r = finished
              groups = r ? r.entities.grep(Sketchup::Group) : []
              names = groups.map(&:name)
              trees = groups.select { |g| g.entities.grep(Sketchup::ComponentInstance).any? }
              leaves = trees.flat_map { |g| g.entities.grep(Sketchup::ComponentInstance).flat_map { |c| world_leaves(c) } }
                            .reject { |l, _| l.get_attribute(DICT, 'role') == 'plan symbol' }
              bad = (groups - trees).reject(&:manifold?).map(&:name) + leaves.reject { |l, _| l.manifold? }.map { |l, _| l.name }.uniq
              ok2 = ok && r && (['Plaster S inside', 'Ceiling board (room)', 'Switchboard - D1', 'D1 - Door - flush'] - names).empty? &&
                    names.any? { |n| n.start_with?('Skirting') } && names.count('Downlight') == 9 && bad.empty?
              check('finished_room', ok2, "#{text} | #{groups.size} groups, downlights #{names.count('Downlight')}, not solid #{bad.first(4)}")
              @fin_before = before
              nxt.call
            end
          end
        end,
        ->(nxt) do
          model.selection.clear
          model.selection.add(finished)
          plaster = finished.entities.grep(Sketchup::Group).find { |g| g.name == 'Plaster S inside' }
          paint_before = plaster.entities.grep(Sketchup::Face).map { |f| f.material&.display_name }.compact.uniq.sort
          Actions::PUBLIC['furnish_room'].call('room_type' => 'bedroom') do |ok, text|
            safely('finished_room_furnish', nxt) do
              interior = finished.entities.grep(Sketchup::Group).select { |g| g.name.start_with?('Interior - ') }
              real = interior.flat_map { |i| i.entities.grep(Sketchup::Group).select { |g| Actions.furniture?(g) } }
              paint_after = plaster.entities.grep(Sketchup::Face).map { |f| f.material&.display_name }.compact.uniq.sort
              check('finished_room_furnish', ok && real.size == 5 && paint_after == paint_before && !text.include?('skipped'),
                    "#{text} | built #{real.map { |g| g.get_attribute(DICT, 'template') }.tally}, wall paint kept=#{paint_after == paint_before}")
              undo_then(2) do
                Sketchup.send_action('editUndo:')
                UI.start_timer(2, false) do
                  check('finished_room_undo', finished.nil? && model.entities.size == @fin_before,
                        "after two undos: finished room present=#{!finished.nil?}, entities #{@fin_before} -> #{model.entities.size}")
                  model.selection.clear
                  model.selection.add(room) if room
                  nxt.call
                end
              end
            end
          end
        end
      ]
    end

    # Milestone B: Upgrade room. A furnished plain room becomes a finished room in place: same transformation and size,
    # the furniture kept (same groups and count) with no skirting through it; one undo brings the plain room back.
    def self.upgrade_steps
      [
        ->(nxt) do
          @up_before = model.entities.size
          Actions::PUBLIC['build_room'].call({}) do |ok, _text, d|
            safely('upgrade_setup', nxt) do
              plain = model.find_entity_by_id(d['guid'])
              model.selection.clear
              model.selection.add(plain)
              Actions::PUBLIC['furnish_room'].call('room_type' => 'bedroom') do |ok2, text2|
                # Insert furniture puts its own group straight into the room (not under Interior): it must survive too
                Actions::PUBLIC['insert_furniture'].call('item' => 'desk') do |ok3, text3|
                  safely('upgrade_setup', nxt) do
                    @up_plain = plain
                    @up_tr = plain.transformation.to_a
                    @up_items = up_kept(plain)
                    ok4 = ok && ok2 && ok3 && @up_items.size >= 5 && @up_items.any? { |n| !n.start_with?('Interior - ') }
                    check('upgrade_setup', ok4, "#{text2} | #{text3} | kept candidates #{@up_items.size}")
                    nxt.call
                  end
                end
              end
            end
          end
        end,
        ->(nxt) do
          return nxt.call unless @up_plain&.valid? # setup already reported its failure
          model.selection.clear
          model.selection.add(@up_plain)
          Actions::PUBLIC['upgrade_room'].call({}) do |ok, text, d|
            safely('upgrade_room', nxt) do
              r = d && model.find_entity_by_id(d['guid'])
              groups = r ? r.entities.grep(Sketchup::Group) : []
              # every piece of furniture, in room coordinates (kept containers are not transformed)
              furn = groups.reject { |g| g.get_attribute(DICT, 'type') }.flat_map { |c| c.entities.grep(Sketchup::Group) }
              skirting = groups.select { |g| g.name.start_with?('Skirting') }
              cut = skirting.select do |s|
                furn.any? do |f|
                  a, b = s.bounds, f.bounds
                  [0, 1].all? { |k| [a.max[k], b.max[k]].min - [a.min[k], b.min[k]].max > 1.mm }
                end
              end
              kept = r ? up_kept(r) : []
              ok2 = ok && r && !@up_plain.valid? && r.get_attribute(DICT, 'finished') && r.transformation.to_a == @up_tr &&
                    kept == @up_items && skirting.any? && cut.empty? && groups.any? { |g| g.name == 'Plaster S inside' }
              check('upgrade_room', ok2, "#{text} | plain gone=#{!@up_plain.valid?}, same place=#{r && r.transformation.to_a == @up_tr}, " \
                                         "kept=#{kept == @up_items} (#{(@up_items - kept).first(3)} lost), skirting through furniture #{cut.map(&:name)}")
              model.selection.clear
              model.selection.add(r) if r
              Actions::PUBLIC['upgrade_room'].call({}) do |ok3, text3|
                check('upgrade_refuses_finished', !ok3 && text3.include?('already'), text3)
                undo_then(2) do
                  plain = model.entities.grep(Sketchup::Group).select { |g| g.get_attribute(DICT, 'type') == 'room' && !g.get_attribute(DICT, 'finished') }.last
                  items = plain ? up_kept(plain) : []
                  gone = model.entities.grep(Sketchup::Group).none? { |g| g.get_attribute(DICT, 'finished') }
                  check('upgrade_one_undo', gone && items == @up_items, "after one undo: finished room gone=#{gone}, plain room kept #{items.size}")
                  undo_then(2) do # insert, furnish, build
                    undo_then(2) do
                      undo_then(2) do
                        check('upgrade_cleanup', model.entities.size == @up_before, "entities #{@up_before} -> #{model.entities.size}")
                        model.selection.clear
                        model.selection.add(room) if room
                        nxt.call
                      end
                    end
                  end
                end
              end
            end
          end
        end
      ]
    end

    # what Upgrade must carry over: names of the room's own (untyped) groups and of the pieces inside them
    def self.up_kept(r)
      tops = r.entities.grep(Sketchup::Group).reject { |g| g.get_attribute(DICT, 'type') }
      (tops.map(&:name) + tops.flat_map { |t| t.entities.grep(Sketchup::Group).map(&:name) }).sort
    end

    def self.room_interior = room&.entities&.grep(Sketchup::Group)&.select { |g| g.name.start_with?('Interior - ') } || []

    def self.room_items = room_interior.flat_map { |i| i.entities.grep(Sketchup::Group).select { |g| Actions.furniture?(g) } }

    # The room's layout uses the F0-F3 generators: expected templates as built furniture (solid parts, inside the walls)
    # and no placeholder blocks (blocks_want is [] since every layout item has a generator).
    def self.furnished_room_report(want, blocks_want)
      interior = room_interior
      return { ok: false, detail: "#{interior.size} Interior groups" } unless interior.size == 1

      # rugs and curtains (A5 styling) are checked by the engine tests; here only furniture and placeholder blocks
      groups = interior.first.entities.grep(Sketchup::Group).reject { |g| g.get_attribute(DICT, 'category').to_s.start_with?('Styling') }
      real = groups.select { |g| Actions.furniture?(g) }
      blocks = (groups - real).map(&:name).sort
      got = real.map { |g| g.get_attribute(DICT, 'template') }.tally
      t = room.get_attribute(DICT, 'wall_mm').to_f
      w, d = room.get_attribute(DICT, 'width_mm').to_f, room.get_attribute(DICT, 'depth_mm').to_f
      outside = real.reject do |g|
        b = g.bounds # in room coordinates (the Interior group is not transformed)
        b.min.x.to_mm >= t - 0.5 && b.min.y.to_mm >= t - 0.5 && b.max.x.to_mm <= w - t + 0.5 && b.max.y.to_mm <= d - t + 0.5
      end
      leaves = real.flat_map { |g| g.entities.grep(Sketchup::ComponentInstance).flat_map { |c| world_leaves(c) } }
      open = leaves.reject { |l, _| l.manifold? }.map { |l, _| l.name }.uniq
      ok = got == want && blocks == blocks_want.sort && outside.empty? && open.empty? && leaves.size > real.size
      { ok: ok, real: real, detail: "built #{got}, placeholder blocks #{blocks}, outside walls #{outside.map(&:name)}, " \
                                    "#{leaves.size} parts, non-solid #{open.first(3)}" }
    end

    # Stage 1 MCP bridge: tools/mcp_selftest.py drives it as an MCP client (stdio server child) and as an attacker
    # (raw TCP); SketchUp keeps serving on its UI thread while this step polls for the client's result file.
    def self.mcp_step
      ->(nxt) do
        was = MCP.running?
        started = MCP.start
        addr = MCP.address
        out = File.join(OUT_DIR, 'mcp_selftest.json')
        File.delete(out) if File.exist?(out)
        cfg = Engine.config
        Process.spawn(cfg['pythonw'], '-I', File.join(File.dirname(cfg['engine_dir']), 'tools', 'mcp_selftest.py'), out)
        wait = lambda do |tries|
          next UI.start_timer(0.5, false) { wait.call(tries + 1) } if !File.exist?(out) && tries < 240

          r = File.exist?(out) ? JSON.parse(File.read(out)) : { 'crash' => 'no result within 120 s' }
          MCP.stop unless was
          gone = was || !File.exist?(MCP::INFO)
          want = %w[initialize model_info_ok status_ok eval_refused file_arg_refused unlisted_refused wrong_token no_token oversize garbage]
          failed = want.reject { |k| r[k] == true }
          tools = r['tools'] || []
          ok = started && addr == '127.0.0.1' && failed.empty? && tools.sort == MCP.tools.keys.sort && tools.any? { |t| t.start_with?('proc_') } && gone && !r['crash']
          check('mcp_bridge', ok, "bound #{addr}:#{MCP::PORT}; #{tools.size} tools over MCP; security checks failed: #{failed}; " \
                                  "token file removed on stop #{gone}#{r['crash'] ? "; client crash #{r['crash']} #{r['stderr']}" : ''}")
          nxt.call
        end
        wait.call(0)
      end
    end

    # Q5: every door / window family from the engine, built in wall stubs: each part a solid, one close-up per family
    def self.opening_families_step
      ->(nxt) do
        Jobs.run('openings.gallery', {}, label: 'Opening families') do |ok, d|
          unless ok
            check('opening_families', false, d.to_s)
            next nxt.call
          end

          root = Builder.apply(model, d['operations'], name: 'ARCHITECT AI Opening families', at: Geom::Point3d.new(0, -40_000.mm, 0))
          units = root.entities.grep(Sketchup::Group).select { |gr| gr.name =~ /\A(Door|Window) - / }
          leaves = []
          inst = ->(ents) { ents.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) } }
          walk = lambda do |ents|
            inst.call(ents).each { |gr| inst.call(gr.definition.entities).empty? ? leaves << gr : walk.call(gr.definition.entities) }
          end
          units.each { |u| walk.call(u.definition.entities) }
          open = leaves.reject { |gr| gr.manifold? || gr.get_attribute(DICT, 'role') == 'plan symbol' || gr.definition.entities.grep(Sketchup::Face).empty? }
          dir = File.join(OUT_DIR, 'opening_families')
          Dir.mkdir(dir) unless Dir.exist?(dir)
          view = model.active_view
          units.each do |u|
            b = u.bounds
            c = root.transformation * b.center
            eye = c.offset(Geom::Vector3d.new(0.35, 1, 0.12), [b.width, b.depth, b.height].max * 1.7) # room side (+y), slightly off-axis
            view.camera = Sketchup::Camera.new(eye, c, Z_AXIS, true, 40)
            view.write_image(filename: File.join(dir, "#{u.name.downcase.gsub(/[^a-z0-9]+/, '_')}.png"), width: 900, height: 900, antialias: true)
          end
          # Q6: the functional test on every moving part (collision is checked in the engine with the swept poses)
          bad, tested, parts = [], 0, 0
          units.each do |u|
            ms = Motion.movers([u])
            next if ms.empty?

            tested += 1
            ms.each do |mv|
              parts += 1
              sp = Motion.spec(mv)
              t0 = mv.transformation.to_a
              dims = mv.definition.bounds.diagonal
              Motion.set(model, [u], 1.0)
              rel = mv.transformation * Motion.closed(mv).inverse
              moved = mv.transformation.to_a != t0
              drift = sp['type'] == 'hinge' ? sp['axis'].map { |q| pt = Geom::Point3d.new(*q.map(&:mm)); (rel * pt).distance(pt).to_mm.round(4) } : []
              fixed = if sp['type'] == 'hinge'
                        drift.max < 0.01
                      else
                        (rel.origin.distance(ORIGIN) - sp['max'].to_f.mm).abs < 0.01.mm
                      end
              coupled = Motion.kids(mv).any? { |c| Motion.spec(c)&.dig('coupled') } # its folding child changes its bounds
              rigid = [rel.xaxis, rel.yaxis, rel.zaxis].all? { |v| (v.length - 1).abs < 1e-9 } && (coupled || (mv.definition.bounds.diagonal - dims).abs < 0.001)
              hw = lambda { |e| Motion.kids(e).any? { |c| c.name =~ /handle|lock/i || hw.call(c) } }
              attached = ms.any? { |m2| hw.call(m2) } # one sash of a pair carries the lock
              Sketchup.undo
              undone = mv.transformation.to_a == t0
              Motion.set(model, [u], 1.0)
              Motion.set(model, [u], 0.0)
              closed = mv.transformation.to_a.zip(t0).all? { |a, b| (a - b).abs < 1e-6 }
              ok = moved && fixed && rigid && attached && undone && closed
              bad << "#{u.name}: moved #{moved} axis #{fixed} #{drift} #{sp['axis']} rigid #{rigid} hardware #{attached} undo #{undone} close #{closed}" unless ok
            end
          end
          detail = "motion: #{tested} families, #{parts} moving parts, failures #{bad.first(4)}; "                    "#{units.size} families built (#{units.map { |u| u.name.sub(/\A(Door|Window) - /, '') }.join(', ')}); #{leaves.size} parts, "                    "not solid: #{open.map { |gr| gr.name.empty? ? gr.definition.name : gr.name }.first(6)}; close-ups in #{dir}"
          ok = units.size >= 18 && open.empty? && tested >= 16 && bad.empty? # at least today's counts: the library grows
          model.start_operation('remove gallery', true)
          root.erase!
          model.commit_operation
          check('opening_families', ok, detail)
          nxt.call
        rescue StandardError => e # errors inside a job callback are otherwise silent
          check('opening_families', false, "#{e.class}: #{e.message} #{e.backtrace&.first}")
          nxt.call
        end
      end
    end

    def self.steps
      [
        sync('startup_panel') do
          info = Panel.ui_info || {}
          tabs = info['tabs'] || []
          off = tabs.zip(info['available'] || []).reject { |_, a| a }.map(&:first)
          ok = Panel.visible? && tabs.size >= 18 && off.empty? && # AI13: + Dashboard # AI1: the AI Design tab has the house workspace (no model needed)
               info['swatches'].to_i >= 90 && # at least the 90 of 2026-12-23
               info['room_types'].to_i == 5 && info['items'].to_i == 10 && info['units_dialog'] == true
          [ok, "auto-opened=#{Panel.visible?}, modules=#{tabs.size} (#{tabs.join(', ')}), unavailable=#{off}, " \
               "materials=#{info['swatches']}, room types=#{info['room_types']}, furniture=#{info['items']}, " \
               "unit dialog shown for new project=#{info['units_dialog']}"]
        end,
        sync('startup_model') do
          units = %w[inches feet mm cm m yards][model.options['UnitsOptions']['LengthUnit']]
          names = model.entities.map { |e| e.respond_to?(:definition) ? e.definition.name : e.typename }
          [model.path.empty?, "new Untitled model=#{model.path.empty?}, template=#{File.basename(Sketchup.template)}, " \
                              "units=#{units}, starts with: #{names.join(', ')}"]
        end,
        mcp_step,
        opening_families_step,
        sync('installed_and_loaded') do
          ext = Sketchup.extensions['ARCHITECT AI']
          tb = TOOLBAR
          [ext&.loaded? && tb.count >= 9 && tb.visible?, "extension loaded=#{ext&.loaded?}, toolbar buttons=#{tb.count}, visible=#{tb.visible?}"]
        end,
        # --- Project units: mandatory for new projects, existing projects untouched ---
        ->(nxt) do
          before = model.entities.size
          Actions::PUBLIC['build_room'].call({}) do |ok, text|
            check('units_required_first', !ok && text.include?('measurement system') && model.entities.size == before &&
                                          Units.state(model) == 'new', "#{text}; entities #{before} -> #{model.entities.size}")
            nxt.call
          end
        end,
        sync('existing_project_keeps_units') do
          path = File.join(OUT_DIR, 'selftest_existing_project.skp')
          File.delete(path) if File.exist?(path)
          model.save(path) # now it is a saved project from before units existed
          units_before = model.options['UnitsOptions']['LengthUnit']
          info = Units.info(model)
          ok = info[:state] == 'existing' && Units.ready?(model) && !model.modified? && Units.chosen(model).nil? &&
               model.options['UnitsOptions']['LengthUnit'] == units_before
          [ok, "state=#{info[:state]}, unit kept=#{info[:label]}, model modified by check=#{model.modified?}"]
        end,
        sync('choose_units_mm') do
          set_units('mm')
          [Units.state(model) == 'chosen' && Units.current(model) == 'mm', "state=#{Units.state(model)}, #{Units.info(model)[:label]}"]
        end,
        act('status'),
        act('build_room') do |_|
          r = room
          f = r.entities.grep(Sketchup::Group).find { |g| g.name == 'Floor' }.bounds # footprint: chajjas project outside it
          size = [f.width, f.height, r.bounds.depth].map { |v| v.to_mm.round }
          groups = r.entities.grep(Sketchup::Group)
          names = groups.map(&:name)
          rooms = model.entities.grep(Sketchup::Group).count { |g| g.get_attribute(DICT, 'type') == 'room' }
          want = ['Wall South', 'Wall East', 'Wall North', 'Wall West', 'Column SW', 'Beam S', 'Lintel D1', 'Chajja W1']
          solid = groups.reject { |g| g.get_attribute(DICT, 'type') == 'opening' }.all?(&:manifold?)
          og = groups.select { |g| g.get_attribute(DICT, 'type') == 'opening' }
          opens = og.map { |g| g.get_attribute(DICT, 'template') }.sort
          leaves = og.flat_map { |g| g.entities.grep(Sketchup::ComponentInstance).flat_map { |c| world_leaves(c) } }
                     .reject { |l, _| l.get_attribute(DICT, 'role') == 'plan symbol' } # door swing arcs are edges, not solids
          solid &&= leaves.size > 20 && leaves.all? { |l, _| l.manifold? }
          open_parts = groups.reject { |g| g.get_attribute(DICT, 'type') == 'opening' || g.manifold? }.map(&:name) +
                       leaves.reject { |l, _| l.manifold? }.map { |l, _| l.name }.uniq
          # every wall side renders as one surface: grid edges between coplanar faces are soft; real edges (openings,
          # corners) stay visible
          inner = groups.select { |g| g.name.start_with?('Wall ') }.map do |g|
            es = g.entities.grep(Sketchup::Edge)
            flat = es.select { |e| e.faces.size == 2 && e.faces[0].normal.samedirection?(e.faces[1].normal) }
            [flat.count { |e| !e.soft? }, es.count { |e| !e.soft? }]
          end
          ok = size == [4000, 5000, 3100] && (want - names).empty? && solid && opens == %w[casement flush sliding] &&
               inner.all? { |hard_flat, _| hard_flat.zero? } && rooms == 1
          ok ? true : "footprint #{size}, groups #{names.size}, missing #{want - names}, all solid=#{solid} (not solid: #{open_parts.first(6)}, #{leaves.size} opening parts), openings #{opens}, " \
                      "walls [hard coplanar edges, visible edges] #{inner}, rooms #{rooms}"
        end,
        sync('select_room') do
          r = room
          next [false, 'no room to select'] unless r

          model.selection.clear
          model.selection.add(r)
          [true, 'room selected']
        end,
        act('furnish_room', 'room_type' => 'bedroom') do |_|
          floor = room.entities.grep(Sketchup::Group).find { |g| g.name == 'Floor' }
          r = furnished_room_report({ 'bed' => 1, 'bedside' => 2, 'wardrobe' => 1, 'desk' => 1 }, [])
          @room_wardrobe = r[:real].find { |g| g.get_attribute(DICT, 'template') == 'wardrobe' }
          r[:ok] && floor.material&.display_name == 'AI Oak Flooring' ? true : "#{r[:detail]}; floor #{floor.material&.display_name}"
        end,
        # a furniture item inside a room is edited in place: same Interior group, same rotation, one undo restores it
        ->(nxt) do
          w = @room_wardrobe
          unless w
            check('room_item_update_in_place_and_undo', false, 'no wardrobe in the room')
            next nxt.call
          end
          parent, facing = w.parent, w.transformation.xaxis
          Actions::PUBLIC['update_furniture'].call('params' => { 'width' => '1500 mm' }, 'entity' => w.entityID) do |ok, text, d|
            safely('room_item_update_in_place_and_undo', nxt) do
              fresh = ok && Actions.furniture_items.find { |g| g.entityID == d['entity'] }
              kept = fresh && fresh.parent == parent && fresh.transformation.xaxis.samedirection?(facing) && !w.valid? &&
                     (fresh.bounds.width.to_mm - 1500).abs < 1
              undo_then(2) do
                safely('room_item_update_in_place_and_undo', nxt) do
                  widths = room_items.select { |g| g.get_attribute(DICT, 'template') == 'wardrobe' }
                                     .map { |g| JSON.parse(g.get_attribute(DICT, 'spec'))['params']['width']['value'] }
                  check('room_item_update_in_place_and_undo', kept && widths == [1800.0],
                        "#{text}; same Interior group, facing kept, 1500 mm built=#{kept.inspect}; wardrobe widths after one undo: #{widths}")
                  model.selection.clear
                  model.selection.add(room)
                  nxt.call
                end
              end
            end
          end
        end,
        act('furnish_room', 'room_type' => 'dining') do |_|
          r = furnished_room_report({ 'dining_table' => 1, 'dining_chair' => 6 }, [])
          r[:ok] ? true : r[:detail]
        end,
        act('furnish_room', 'room_type' => 'kitchen') do |_|
          r = furnished_room_report({ 'kitchen_base' => 6, 'kitchen_wall' => 6 }, [])
          r[:ok] ? true : r[:detail]
        end,
        ->(nxt) do # one Ctrl+Z after a re-furnish restores the previous layout (dining), not an empty room
          undo_then(2) do
            got = room_items.map { |g| g.get_attribute(DICT, 'template') }.tally
            check('furnish_undo_restores_previous', got == { 'dining_table' => 1, 'dining_chair' => 6 }, "after one undo: #{got}")
            model.selection.clear
            model.selection.add(room)
            nxt.call
          end
        end,
        act('furnish_room', 'room_type' => 'living') do |_|
          r = furnished_room_report({ 'tv_unit' => 1, 'sofa_straight' => 1, 'coffee_table' => 1 }, [])
          next r[:detail] unless r[:ok]

          n = room.entities.grep(Sketchup::Group).count { |g| g.name.start_with?('Interior - ') }
          n == 1 ? true : "#{n} interior groups after re-furnish (expected 1: replace)"
        end,
        act('insert_furniture', 'item' => 'desk') do |_|
          desk = room.entities.grep(Sketchup::Group).find { |g| g.name.start_with?('Desk') }
          desk && desk.entities.grep(Sketchup::Group).any? { |g| Actions.furniture?(g) && g.get_attribute(DICT, 'template') == 'desk' } ? true : 'built desk not in room'
        end,
        act('materials') { |d| @white = d['materials'].find { |m| m['id'] == 'white_paint' }; true },
        ->(nxt) { act('apply_material', 'material' => @white) { |_| room.material&.display_name == 'AI White Paint' ? true : 'room not painted' }.call(nxt) },
        ->(nxt) do
          Sketchup.send_action('editUndo:') # processed by SketchUp's event loop, so check a moment later
          UI.start_timer(1.5, false) do
            check('undo_last_action', room.material.nil?, "room material after undo: #{room.material&.display_name.inspect}")
            nxt.call
          end
        end,
        sync('operation_aborts') do # Ruby API tutorials' pattern: an error inside an undo step aborts it
          before = model.entities.size
          begin
            Builder.operation(model, 'test abort') do
              model.entities.add_group.entities.add_cpoint(ORIGIN)
              raise IOError, 'boom'
            end
          rescue IOError
            nil
          end
          # a step left open would swallow this one; a clean stack commits it and Undo removes exactly it
          Builder.operation(model, 'test commit') { model.entities.add_cpoint(Geom::Point3d.new(1, 1, 1)) }
          added = model.entities.size
          Sketchup.undo
          [added == before + 1 && model.entities.size == before, "entities #{before}, after abort + commit #{added}, after undo #{model.entities.size}"]
        end,
        sync('failed_build_rolls_back') do
          before = model.entities.size
          begin
            Builder.apply(model, [{ 'op' => 'box', 'name' => 'ok', 'origin' => [0, 0, 0], 'size' => [10, 10, 10] },
                                  { 'op' => 'explode_everything' }], name: 'Bad build')
            [false, 'bad operation was not rejected']
          rescue ArgumentError => e
            [model.entities.size == before, "rejected (#{e.message}); entities #{before} -> #{model.entities.size}"]
          end
        end,
        act('drawings') do |_|
          sym = model.layers[Builder::PLAN_SYMBOLS]
          hidden = ->(n) { model.pages[n].layers.include?(sym) } # Page#layers = tags hidden in that scene
          ok = (Actions::DRAWINGS - model.pages.map(&:name)).empty? && sym && !hidden.call('AI Plan') &&
               ['AI Front', 'AI Right', 'AI Iso'].all? { |n| hidden.call(n) }
          ok ? true : "scenes #{model.pages.map(&:name)}, swing tag #{sym ? 'present' : 'missing'}, hidden in plan=#{sym && hidden.call('AI Plan')}"
        end,
        # Milestone A4: eye-level presentation scenes inside the room, level (two-point) cameras, preview style in the
        # scenes only
        ->(nxt) do
          model.selection.clear
          model.selection.add(room)
          silhouettes = model.rendering_options['DrawSilhouettes']
          act('presentation_views') do |d|
            inner = room.bounds # the eyes must lie inside the walls (bounds include them; checked against inner box)
            t = room.get_attribute(DICT, 'wall_mm').to_f.mm
            bad = d['scenes'].reject do |n|
              pg = model.pages[n]
              e, tg = pg.camera.eye, pg.camera.target
              (e.z - room.transformation.origin.z - 1500.mm).abs < 1.mm && (tg.z - e.z).abs < 1.mm && e.x > inner.min.x + t && e.x < inner.max.x - t &&
                e.y > inner.min.y + t && e.y < inner.max.y - t && pg.shadow_info['DisplayShadows'] &&
                pg.rendering_options['DrawSilhouettes'] == false
            end
            restored = model.rendering_options['DrawSilhouettes'] == silhouettes
            d['scenes'].size == 3 && bad.empty? && restored ? true : "scenes #{d['scenes']}, failing #{bad}, own style restored=#{restored}"
          end.call(nxt)
        end,
        # verify blocks return true, or a String describing the failure
        act('boq') do |d|
          walls = d['rows'].any? { |r| r['category'].start_with?('Wall') }
          sofa = d['rows'].find { |r| r['item'] == '3-seat sofa' }
          walls && sofa && sofa['volume_m3'].positive? ? true : "wall rows=#{walls}, built sofa row=#{sofa.inspect}"
        end,
        act('boq_export', 'path' => File.join(OUT_DIR, 'selftest_boq.csv')) { |d| File.size?(d['path']) ? true : 'csv empty' },
        act('render', 'path' => File.join(OUT_DIR, 'selftest_render.png')) { |d| File.size?(d['path']) ? true : 'image empty' },
        ->(nxt) do
          unless DXF
            check('import_cad', false, 'no fixture')
            next nxt.call
          end

          # sample_plan.dxf stores no units: the user's answer (here: millimetres) is passed in
          act('import_cad', 'path' => DXF, 'drawing_mm_per_unit' => 1.0) { |d| d['true_size'] ? true : "size #{d['size_mm']}" }.call(nxt)
        end,
        *demo_steps,
        *finished_steps,
        *upgrade_steps,
        # --- Milestone A: every library material becomes a PBR material; textured ones carry the true tile size ---
        ->(nxt) do
          Actions::PUBLIC['materials'].call({}) do |ok, text, d|
            safely('pbr_materials', nxt) do
              raise text unless ok

              model.start_operation('selftest materials', true)
              bad = []
              lib = d['materials']
              lib.each do |spec|
                m = Builder.material(model, spec)
                t = spec['texture']
                bad << "#{spec['id']} workflow" unless m.workflow == Sketchup::Material::WORKFLOW_PBR_METALLIC_ROUGHNESS
                bad << "#{spec['id']} metallic" unless (m.metallic_factor - spec['metallic']).abs < 1e-6
                bad << "#{spec['id']} roughness" unless (m.roughness_factor - spec['roughness']).abs < 1e-6
                if t
                  bad << "#{spec['id']} texture files missing" unless t['available']
                  w = m.texture && m.texture.width.to_mm
                  bad << "#{spec['id']} tile #{w&.round} mm" unless w && (w - t['tile_mm'][0]).abs < 1
                  bad << "#{spec['id']} maps" unless m.roughness_texture && m.normal_enabled?
                else
                  bad << "#{spec['id']} has a texture" if m.texture
                end
              end
              textured = lib.count { |s| s['texture'] }
              again = Builder.material(model, lib.first) # unchanged record: reused, not rebuilt
              # grain: a 1200 x 40 x 20 mm oak board; along its length the texture's V advances 1 tile per 1830 mm
              oak = lib.find { |s| s['id'] == 'oak' }
              v = [[0, 0, 0], [1200, 0, 0], [1200, 40, 0], [0, 40, 0], [0, 0, 20], [1200, 0, 20], [1200, 40, 20], [0, 40, 20]]
              f = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
              g = model.active_entities.add_group
              Builder.solid(model, g, nil, { 'name' => 'grain test', 'mesh' => { 'v' => v, 'f' => f }, 'at' => [0, 0, 0], 'rot' => 0,
                                             'material' => oak, 'category' => 'test' })
              board = g.entities.grep(Sketchup::Group).first
              tw = Sketchup.create_texture_writer
              grain = board.entities.grep(Sketchup::Face).map do |fc|
                uvh = fc.get_UVHelper(true, false, tw)
                uv = ->(p) { q = uvh.get_front_UVQ(p); [q.x / q.z, q.y / q.z] }
                pts = fc.vertices.map(&:position)
                a = pts.min_by { |p| [p.x, p.y, p.z] }
                b = pts.find { |p| (p.x - a.x).abs > 1 } # a point further along the length (x), if the face has one
                next [fc.normal.to_a.map(&:round), :end] unless b
                (u0, v0), (u1, v1) = uv.call(a), uv.call(Geom::Point3d.new(b.x, a.y, a.z))
                [fc.normal.to_a.map(&:round), ((v1 - v0).abs - (b.x - a.x).to_mm / 1830.0).abs < 1e-3 && (u1 - u0).abs < 1e-3]
              end
              long = grain.reject { |_, r| r == :end }
              model.abort_operation
              grain_good = long.size == 4 && long.all? { |_, r| r }
              check('pbr_materials', bad.empty? && textured >= 54 && again,
                    "#{lib.size} materials, #{textured} textured (Poly Haven + ambientCG, CC0), problems: #{bad.first(6)}")
              check('wood_grain', grain_good, "long faces with grain along the length at true scale: #{long.inspect}")
              nxt.call
            end
          end
        end,
        # --- Phase 2 ---
        sync('engine_started_by_supervisor') do
          s = Engine.status
          [s[:online] && s[:ours], "state=#{s[:state]}, engine pid=#{s[:pid]}, started by this SketchUp=#{s[:ours]}"]
        end,
        ->(nxt) do
          ticks = 0
          seen = []
          ticker = UI.start_timer(0.1, true) { ticks += 1 }
          t0 = Time.now
          Jobs.run('test.slow', { 'steps' => 12, 'step_s' => 0.25 }, label: 'Self-test job',
                                                                  on_progress: ->(p, _m) { seen << p }) do |ok, d|
            UI.stop_timer(ticker)
            secs = Time.now - t0
            rising = seen.each_cons(2).all? { |a, b| b >= a } && seen.uniq.size >= 3
            # UI timers firing throughout the job prove SketchUp's main thread was never blocked
            check('job_progress_ui_responsive', ok && rising && ticks >= secs * 5,
                  "ok=#{ok} #{d.is_a?(String) ? d : ''}, progress samples=#{seen.uniq.size} " \
                  "(#{seen.uniq.map { |p| (p * 100).round }.join(',')}%), UI ticks=#{ticks} in #{secs.round(1)} s")
            nxt.call
          end
        end,
        ->(nxt) do
          before = model.entities.size
          id = nil
          Jobs.run('test.slow', { 'steps' => 40, 'step_s' => 0.25 }, label: 'Cancel test') do |ok, msg|
            UI.start_timer(1, false) do
              ArchitectAI::Bridge.get("/v1/jobs/#{id}") do |_ok2, d|
                engine = d.is_a?(Hash) ? d['job']['status'] : d
                check('job_cancel', !ok && msg == 'Cancelled' && engine == 'cancelled' && model.entities.size == before,
                      "client=#{msg}, engine job=#{engine}, entities #{before} -> #{model.entities.size}")
                nxt.call
              end
            end
          end
          UI.start_timer(1, false) do
            id = Jobs.active.last[:id]
            Jobs.cancel(id)
          end
        end,
        ->(nxt) do
          Actions.build_room({ 'width_mm' => 3000, 'depth_mm' => 3000 }) do |ok, _t, _d|
            target = model.selection.first
            before = model.entities.size
            Actions.furnish_room({ 'room_type' => 'office' }) do |ok2, text, _d2|
              check('deleted_room_refused', ok && !ok2 && text.include?('deleted') && model.entities.size == before - 1,
                    "#{text}; entities #{before} -> #{model.entities.size}")
              nxt.call
            end
            model.start_operation('Self-test: delete room mid-job', true)
            target.erase! # the user deletes the room while the engine is still working
            model.commit_operation
          end
        end,
        ->(nxt) do
          old = Engine.status[:pid]
          Process.kill('KILL', old)
          t0 = Time.now
          wait = lambda do
            s = Engine.status
            if s[:online] && s[:pid] != old
              check('engine_crash_recovery', true, "engine #{old} killed; supervisor restarted it as #{s[:pid]} " \
                                                   "in #{(Time.now - t0).round(1)} s")
              nxt.call
            elsif Time.now - t0 > 60
              check('engine_crash_recovery', false, "not back after 60 s: state=#{s[:state]} #{s[:error]}")
              nxt.call
            else
              UI.start_timer(1, false) { wait.call }
            end
          end
          UI.start_timer(1, false) { wait.call }
        end,
        *unit_system_steps,
        ->(nxt) do
          set_units('mm')
          inches = File.join(File.dirname(DXF.to_s), 'plan_inches.dxf')
          # file says inches ($INSUNITS = 1); project is mm; user confirms true-size import: 100 x 50 in = 2540 x 1270 mm
          act('import_cad', { 'path' => inches, 'confirm' => true }, 'import_cad_inches_into_mm') do |d|
            d['true_size'] && (d['size_mm'][0] - 2540).abs < 0.5 && (d['size_mm'][1] - 1270).abs < 0.5 &&
              d['drawing_unit'] == 'inches' ? true : "got #{d['size_mm']} from #{d['drawing_unit']}"
          end.call(nxt)
        end,
        *audit_steps,
        *furniture_steps,
        *studio_steps,
        *w1_steps,
        ->(nxt) do
          Panel.show
          UI.start_timer(4, false) do
            check('panel_opens', Panel.visible? && Panel.ready?, "visible=#{Panel.visible?}, javascript ready=#{Panel.ready?}")
            nxt.call
          end
        end
      ]
    end

    # Per unit system: parse every suffix, format, build from mixed-unit input, panel display, BOQ units,
    # and that switching units never moves or resizes existing geometry.
    PARSE = { '4000 mm' => 4000, '400 cm' => 4000, '4 m' => 4000, '157.48 in' => 157.48 * 25.4,
              '13.12 ft' => 13.12 * 304.8, %(13' 1 1/2") => 157.5 * 25.4, '4000mm' => 4000 }.freeze
    BARE = { 'mm' => ['4000', 4000], 'cm' => ['400', 4000], 'm' => ['4', 4000], 'ft_in' => ['157.48', 157.48 * 25.4] }.freeze
    HEIGHT = { 'mm' => '3000', 'cm' => '300', 'm' => '3', 'ft_in' => %(9' 10 1/8") }.freeze # 3000 mm / 2999.2 mm
    MARK = { 'mm' => /mm/, 'cm' => /cm/, 'm' => /\d ?m\b/, 'ft_in' => /\d+' \d/ }.freeze

    # the panel's own path: Actions -> Units.apply -> Panel.project_changed
    def self.set_units(key)
      Actions::PUBLIC['set_project_units'].call('unit' => key) { |ok, text| raise text unless ok }
    end

    def self.close?(a, b, tol = 0.05)
      (a - b).abs <= tol
    end

    def self.unit_system_steps
      Units::SYSTEMS.keys.map do |key|
        ->(nxt) do
          ref = room # the first room: its true size must never change when units change
          ref_box = ref && [ref.bounds.min.to_a, ref.bounds.max.to_a]
          set_units(key)
          errors = []
          PARSE.each { |txt, mm| errors << "#{txt}=#{Units.parse(txt).to_mm.round(3)}" unless close?(Units.parse(txt).to_mm, mm) }
          bare, bare_mm = BARE[key]
          errors << "bare #{bare}=#{Units.parse(bare).to_mm}" unless close?(Units.parse(bare).to_mm, bare_mm)
          %w[abc -5\ m 0].each do |bad|
            Units.parse(bad)
            errors << "accepted #{bad.inspect}"
          rescue ArgumentError
            nil
          end
          errors << "format #{Units.length(4000)}" unless Units.length(4000) =~ MARK[key]
          errors << 'old-unit BOQ kept after unit change' unless Actions.instance_variable_get(:@last_boq).nil?
          if Units.decimal_separator == '.'
            begin
              Units.parse('3,000 mm')
              errors << 'accepted ambiguous "3,000 mm"'
            rescue ArgumentError
              nil
            end
          end
          before_big = model.entities.size
          Actions::PUBLIC['build_room'].call('width' => '200 m') do |ok_big, t_big|
            unless !ok_big && t_big.include?(Units.length(Actions::MAX_MM)) && !t_big.include?('_mm') && model.entities.size == before_big
              errors << "oversize message: #{t_big}"
            end
          end
          errors << 'reference room changed' if ref && [ref.bounds.min.to_a, ref.bounds.max.to_a] != ref_box
          args = { 'width' => '4 m', 'depth' => '500 cm', 'height' => HEIGHT[key], 'wall' => '200 mm' }
          Actions::PUBLIC['build_room'].call(args) do |ok, text|
            r = model.selection.first
            want_h = Units.parse(HEIGHT[key]).to_mm + 100
            if ok && r
              fb = r.entities.grep(Sketchup::Group).find { |g| g.name == 'Floor' }.bounds
              got = [fb.width, fb.height, r.bounds.depth].map(&:to_mm)
              errors << "built #{got.map { |v| v.round(2) }}" unless close?(got[0], 4000) && close?(got[1], 5000) && close?(got[2], want_h)
            else
              errors << "build failed: #{text}"
            end
            Actions::PUBLIC['boq'].call({}) do |ok2, _t, d|
              unit = key == 'ft_in' ? 'ft³' : 'm³'
              factor = key == 'ft_in' ? 1 / 0.3048**3 : 1
              if ok2
                errors << "BOQ unit #{d['volume_unit']}" unless d['volume_unit'] == unit
                errors << "BOQ total #{d['total_volume']}" unless close?(d['total_volume'], d['total_volume_m3'] * factor, 0.002)
              else
                errors << 'BOQ failed'
              end
              Actions::PUBLIC['catalog'].call({}) do |ok3, _t3, cat|
                bed = ok3 && cat['items'].find { |i| i['id'] == 'bed_double' }
                # the label shows the real generated bed's width (not a fixed block size) in the project unit
                errors << "furniture label #{bed && bed['size_text']}" unless bed && bed['size_text'].include?(Units.length(bed['size_mm'][0]))
                UI.start_timer(1, false) do # let the panel re-render in the new unit
                  info = Panel.ui_info || {}
                  short = Units::SYSTEMS[key][:short]
                  errors << "panel badge #{info['units_badge']}" unless info['units_badge'] == "Units: #{short}"
                  errors << "panel width #{info['width_field']}" unless info['width_field'] == Units.length(4000)
                  check("units_#{key}", errors.empty?,
                        errors.empty? ? "#{Units::SYSTEMS[key][:label]}: 4000 mm shows as #{Units.length(4000)}; built " \
                                        "4 m × 500 cm room; BOQ in #{unit}; furniture labels, oversize/comma refusals, " \
                                        "panel shows #{short}; first room unchanged" : errors.join('; '))
                  nxt.call
                end
              end
            end
          end
        end
      end
    end

    def self.undo_then(seconds = 1.5, &block)
      Sketchup.send_action('editUndo:') # processed by SketchUp's event loop
      UI.start_timer(seconds, false, &block)
    end

    def self.room_m3(r)
      Actions.collect_parts([r]).sum { |p| p['volume_m3'] }
    end

    # Audit regressions: quantities of scaled groups, undo/redo, import undo, unit-change undo, reopen.
    def self.audit_steps
      [
        ->(nxt) do # a user may scale a room: BOQ volumes must follow the real (scaled) geometry
          Actions.build_room('width_mm' => 4000, 'depth_mm' => 5000, 'height_mm' => 3000, 'wall_mm' => 200) do |ok, _t, _d|
            r = model.selection.first
            base = room_m3(r)
            model.start_operation('Self-test: scale room', true)
            r.transform!(Geom::Transformation.scaling(r.bounds.min, 2))
            model.commit_operation
            scaled = room_m3(r)
            wall = r.entities.grep(Sketchup::Group).find { |g| g.name == 'Wall South' }
            south = Actions.collect_parts([r]).find { |p| p['name'] == 'Wall South' }['volume_m3'] # after the x2 scale
            model.start_operation('Self-test: stretch wall', true)
            wall.transform!(Geom::Transformation.scaling(wall.bounds.min, 2, 1, 1)) # one part stretched along x
            model.commit_operation
            stretched = room_m3(r)
            # 4 x 5 x 3 m room with the default openings: 11.4914 m³ of floor, frame and walls (engine geometry);
            # south wall 1.5804 m³, x8 in the scaled room; stretching it x2 along its length adds that again
            check('boq_scaled_group', ok && close?(base, 11.4914, 0.001) && close?(scaled, base * 8, 0.01) &&
                                      close?(south, 1.5804 * 8, 0.01) && close?(stretched, scaled + south, 0.01),
                  "room 4 x 5 x 3 m: #{base.round(3)} m³; room scaled x2: #{scaled.round(3)} m³ (expected " \
                  "#{(base * 8).round(3)}); one wall stretched x2: #{stretched.round(3)} m³ (expected #{(scaled + south).round(3)})")
            nxt.call
          end
        end,
        ->(nxt) do
          r = room
          mat = { 'name' => 'AI Navy Paint', 'color' => [44, 62, 92] }
          model.selection.clear
          model.selection.add(r)
          Actions.apply_material('material' => mat) do |_ok, _t|
            undo_then do
              after_undo = r.material&.display_name
              Sketchup.send_action('editRedo:')
              UI.start_timer(1.5, false) do
                check('undo_redo', after_undo != 'AI Navy Paint' && r.material&.display_name == 'AI Navy Paint',
                      "after undo: #{after_undo.inspect}, after redo: #{r.material&.display_name.inspect}")
                nxt.call
              end
            end
          end
        end,
        ->(nxt) do # the size correction must be undone together with the import (one step)
          before = model.entities.size
          Actions.import_cad('path' => DXF, 'drawing_mm_per_unit' => 1.0) do |ok, _t, d|
            added = model.entities.size - before
            undo_then do
              check('import_undo_one_step', ok && d['rescaled_by'] && model.entities.size == before,
                    "import added #{added} (rescaled x#{d && d['rescaled_by']&.round(4)}); one undo -> entities #{before} -> #{model.entities.size}")
              nxt.call
            end
          end
        end,
        ->(nxt) do # a later unit change adds no undo step, so Ctrl+Z undoes real work and units stay consistent
          set_units('mm')
          box = [room.bounds.min.to_a, room.bounds.max.to_a]
          model.start_operation('Self-test: marker step', true)
          model.set_attribute(DICT, 'selftest_tick', 1)
          model.commit_operation
          set_units('cm')
          undo_then do
            o = model.options['UnitsOptions']['LengthUnit']
            tick = model.get_attribute(DICT, 'selftest_tick')
            same = [room.bounds.min.to_a, room.bounds.max.to_a] == box
            ok = tick.nil? && o == 3 && Units.current(model) == 'cm' && Units.state(model) == 'chosen' && same
            check('unit_change_undo', ok, "one undo reverted the previous step=#{tick.nil?}; units stay cm " \
                                          "(LengthUnit=#{o}, system=#{Units.current(model)}); geometry unchanged=#{same}")
            nxt.call
          end
        end,
        ->(nxt) do # a saved project reopens with its own unit, geometry and quantities
          set_units('cm')
          box = [room.bounds.min.to_a, room.bounds.max.to_a]
          parts = Actions.collect_parts(model.entities).size
          # a separate, unique copy: re-saving over the file that is open raised a SketchUp CFileException
          path = File.join(OUT_DIR, "selftest_reopen_#{Time.now.strftime('%H%M%S')}.skp")
          saved = model.save_copy(path)
          # close the test model WITHOUT the "Save changes?" prompt (Sketchup.file_new could show it and block the run)
          new_ok = model.close(true)
          UI.start_timer(2, false) do
            opened = open_model(path)
            UI.start_timer(3, false) do
              m = model
              same_file = File.expand_path(m.path).casecmp?(File.expand_path(path)) # SketchUp reports \ separators
              ok = same_file && Units.state(m) == 'chosen' && Units.current(m) == 'cm' &&
                   [room.bounds.min.to_a, room.bounds.max.to_a] == box && Actions.collect_parts(m.entities).size == parts
              check('reopen_keeps_units', ok, "save=#{saved.inspect} new=#{!!new_ok} open=#{opened.inspect} path=#{path.inspect}; " \
                                              "reopened #{File.basename(m.path)}: state=#{Units.state(m)}, unit=#{Units.current(m)}, " \
                                              "parts #{parts} -> #{Actions.collect_parts(m.entities).size}, first room same=#{room && [room.bounds.min.to_a, room.bounds.max.to_a] == box}")
              nxt.call
            end
          end
        end
      ]
    end

    # Furniture prototypes: build in SketchUp, check solids and component reuse, render a contact sheet.
    FURNITURE_SET = [
      ['sofa_straight', {}], ['armchair', { 'arm_style' => 'rounded' }], ['sofa_l', {}],
      ['bed', {}], ['bed', { 'bed_type' => 'upholstered', 'headboard' => 'curved' }],
      ['bed', { 'bed_type' => 'storage', 'headboard' => 'panel', 'size' => 'king' }], ['wardrobe', {}],
      ['bedside', {}], ['dresser', {}], ['dining_table', {}], ['dining_table', { 'shape' => 'round', 'seats' => 4 }],
      ['dining_chair', {}], ['dining_chair', { 'back' => 'slats', 'seat' => 'wood', 'leg_style' => 'turned' }],
      ['tv_unit', {}], ['kitchen_base', { 'drawers' => 3 }], ['kitchen_wall', {}]
    ].freeze
    VIEWS = { 'front' => [0, -1, 0.0], 'side' => [1, 0, 0.0], 'perspective' => [1.0, -1.4, 0.55] }.freeze
    SHOT = [1000, 750].freeze

    def self.leaf_instances(ent, out = [])
      ent.definition.entities.grep(Sketchup::ComponentInstance).each do |c|
        c.definition.entities.grep(Sketchup::ComponentInstance).empty? ? out << c : leaf_instances(c, out)
      end
      out
    end

    def self.capture(item, label)
      dir = File.join(OUT_DIR, 'visual')
      Dir.mkdir(dir) unless Dir.exist?(dir)
      others = model.entities.to_a.reject { |e| e == item || !e.respond_to?(:hidden=) || e.hidden? }
      others.each { |e| e.hidden = true }
      cut = model.entities.active_section_plane # the drawings test leaves a plan cut active: it would slice tall items
      model.entities.active_section_plane = nil
      c = item.bounds.center
      r = item.bounds.diagonal
      fov = 35.0
      files = VIEWS.map do |view, (dx, dy, dz)|
        way = Geom::Vector3d.new(dx, dy, dz)
        way.normalize!
        # bounding sphere: the camera distance / height that fits ANY proportions (zoom-to-fit crops wide items)
        dist = (r / 2) / Math.sin((fov / 2).degrees) * 1.08
        eye = c.offset(way, dist)
        cam = Sketchup::Camera.new(eye, c, Z_AXIS, view == 'perspective', fov)
        cam.aspect_ratio = SHOT[0].to_f / SHOT[1]
        cam.height = r * 1.08 unless cam.perspective?
        model.active_view.camera = cam
        f = File.join(dir, "#{label}_#{view}.png")
        model.active_view.write_image(filename: f, width: SHOT[0], height: SHOT[1], antialias: true, transparent: false)
        File.basename(f)
      end
      others.each { |e| e.hidden = false if e.valid? }
      model.entities.active_section_plane = cut if cut&.valid?
      files
    end

    def self.furniture_steps
      sheet = []
      steps = FURNITURE_SET.each_with_index.map do |(template, params), i|
        ->(nxt) do
          Actions::PUBLIC['design_furniture'].call('template' => template, 'params' => params, 'lod' => 2) do |ok, text, d|
            item = ok && model.entities.to_a.find { |e| e.respond_to?(:entityID) && e.entityID == d['entity'] }
            unless item
              check("furniture_#{template}_#{i}", false, text)
              next nxt.call
            end
            leaves = leaf_instances(item.entities.first)
            not_solid = leaves.reject(&:manifold?).map(&:name).uniq
            defs = leaves.map(&:definition).uniq.size
            label = "#{i + 1}_#{template}"
            files = capture(item, label)
            sheet << [label, text, files]
            check("furniture_#{label}", not_solid.empty? && d['faces'].positive? && leaves.size == d['parts'],
                  "#{text}; #{leaves.size} of #{d['parts']} designed parts built from #{defs} definitions; " \
                  "non-solid parts: #{not_solid.empty? ? 'none' : not_solid.join(', ')}")
            nxt.call
          end
        end
      end
      steps + [sync('furniture_contact_sheet') do
        html = +"<!doctype html><meta charset='utf-8'><title>Furniture contact sheet</title>" \
                "<style>body{font:14px Segoe UI,sans-serif;margin:24px}img{width:32%;border:1px solid #ccc;margin:2px}" \
                "h3{margin:22px 0 6px}</style><h1>ARCHITECT AI — furniture prototypes (LOD 2)</h1>" \
                '<p>Prototype status: awaiting your visual approval per category.</p>'
        sheet.each { |label, text, files| html << "<h3>#{label}</h3><p>#{CGI.escapeHTML(text)}</p>" << files.map { |f| "<img src='#{f}'>" }.join }
        path = File.join(OUT_DIR, 'visual', 'index.html')
        File.write(path, html)
        [sheet.size == FURNITURE_SET.size, "#{sheet.size} items, #{sheet.size * 3} views: #{path}"]
      end]
    end

    def self.furniture_count
      Actions.furniture_items.size
    end

    # Runs a callback body; any error becomes a failed check and the test moves on (instead of hanging,
    # because exceptions inside SketchUp timers and HTTP callbacks are otherwise silent).
    def self.safely(name, nxt)
      yield
    rescue StandardError => e
      check(name, false, "#{e.class}: #{e.message} at #{e.backtrace&.first}")
      nxt.call
    end

    # F3 Studio through the real panel actions: units in inputs, style, finishes, edit-in-place + undo,
    # variations, project schedule.
    def self.studio_steps
      [
        sync('studio_panel') do
          info = Panel.ui_info || {}
          [info['studio_templates'].to_i >= 87 && info['studio_fields'].to_i.positive?, # at least the 87 types of 2026-12-23
           "Furniture Studio lists #{info['studio_templates']} furniture types; form fields #{info['studio_fields']}"]
        end,
        ->(nxt) do
          args = { 'template' => 'sofa_straight', 'params' => { 'width' => '2.4 m', 'seats' => '3' }, 'style' => 'modern',
                   'finishes' => { 'fabric' => 'fabric_green' }, 'lod' => 2 }
          Actions::PUBLIC['design_furniture'].call(args) do |ok, text, d|
            rows = ok ? d['spec_view']['rows'].to_h { |r| [r['key'], r] } : {}
            good = ok && rows['width']['source'] == 'user' && rows['leg_style']['source'] == 'style' &&
                   rows['material_fabric']['value'] == 'fabric_green' && (d['size_mm'][0] - 2400).abs < 1
            @studio_entity = ok && d['entity']
            check('studio_design_units_style_finish', good,
                  ok ? "#{text}; width #{rows['width']['value']} (user), legs #{rows['leg_style']['value']} (style), fabric #{rows['material_fabric']['value']}" : text)
            nxt.call
          end
        end,
        ->(nxt) do
          Actions::PUBLIC['furniture_selected'].call('entity' => @studio_entity) do |ok, text, d|
            check('studio_edit_selected', ok && d['template'] == 'sofa_straight' && d['user']['width'] == Units.length(2400),
                  ok ? "loaded #{d['template']}: your values #{d['user'].keys.sort.join(', ')}" : text)
            nxt.call
          end
        end,
        ->(nxt) do
          before = furniture_count
          old = Actions.selected_furniture('entity' => @studio_entity)
          Actions::PUBLIC['update_furniture'].call('params' => { 'width' => '2600 mm' }, 'entity' => @studio_entity) do |ok, text, d|
            safely('studio_update_in_place_and_undo', nxt) do
              fresh = Actions.selected_furniture('entity' => ok && d['entity'])
              spec = fresh && JSON.parse(fresh.get_attribute(DICT, 'spec'))
              replaced = ok && old && !old.valid? && furniture_count == before && spec &&
                         spec['params']['width']['value'] == 2600.0 && spec['params']['seats']['value'] == 3.0
              undo_then(2) do
                safely('studio_update_in_place_and_undo', nxt) do
                  widths = Actions.furniture_items.map { |g| JSON.parse(g.get_attribute(DICT, 'spec'))['params']['width'] }
                  back = widths.compact.map { |w| w['value'] }
                  check('studio_update_in_place_and_undo', replaced && furniture_count == before && back.include?(2400.0) && !back.include?(2600.0),
                        "#{text}; replaced in place=#{replaced}; widths after one undo: #{back.uniq.sort.map { |w| Units.length(w) }.join(', ')}")
                  nxt.call
                end
              end
            end
          end
        end,
        ->(nxt) do
          before = furniture_count
          Actions::PUBLIC['furniture_variations'].call('template' => 'wardrobe', 'params' => { 'width' => '1800 mm' },
                                                       'style' => 'contemporary', 'count' => 3) do |ok, text, _d|
            safely('studio_variations', nxt) do
              check('studio_variations', ok && furniture_count == before + 3, "#{text}; furniture items #{before} -> #{furniture_count}")
              nxt.call
            end
          end
        end,
        ->(nxt) do
          Actions::PUBLIC['furniture_schedule'].call({}) do |ok, text, d|
            next safely('studio_furniture_schedule', nxt) { raise text } unless ok

            sections = ok ? d['rows'].map(&:first).uniq : []
            bases = ok ? d['rows'].map(&:last).uniq : []
            path = File.join(OUT_DIR, 'selftest_furniture_schedule.csv')
            Actions::PUBLIC['furniture_schedule_export'].call('path' => path) do |ok2, _t|
              check('studio_furniture_schedule', ok && ok2 && (%w[Board Material Hardware Upholstery] - sections).empty? &&
                                                 (%w[estimate fabrication] - bases).empty? && (bases - %w[estimate fabrication calculated]).empty? && File.size?(path),
                    "#{text}; sections #{sections.join(', ')}; bases #{bases.join(', ')}; CSV #{File.size?(path)} bytes")
              nxt.call
            end
          end
        end
      ]
    end

    # ---------- W1: a Studio wardrobe taken to shop data, 1800 wide then updated to 2400 ----------
    # What one build must show, read from the as-built SketchUp model: the part contract (cut list = the Python schedule, row for row),
    # machining of every kind, banding by thickness, the nested sheets, one DXF per panel read back, the cam/dowel count the schedule
    # gives, and the width change as ONE undo step.
    W1_SECTIONS = [{ 'type' => 'hanging_drawers', 'drawers' => 2 }, { 'type' => 'shelves', 'shelves' => 4, 'adjustable' => true }].freeze
    W1_DIR = 'A:/SKETCHUP/ArchitectAI_exports/selftest_w1'.freeze

    # Everything the acceptance test asserts about one built item; [problems, numbers].
    def self.w1_measure(item, width)
      problems = []
      cabs = Actions.cabinets(item)
      problems << "#{cabs.size} cabinets (want 1)" unless cabs.size == 1
      sched = JSON.parse(item.get_attribute(DICT, 'schedule'))
      want = sched['cutting_list'].sort_by { |r| r['part'] }
      rows = Procedural::Casework.cut_list(cabs.first).sort_by { |r| r['part'] }
      same = rows.size == want.size && rows.zip(want).all? do |a, b|
        a['part'] == b['part'] && (a['t'] - b['thickness_mm']).abs < 0.05 && (a['len'] - b['length_mm']).abs < 0.05 && (a['wid'] - b['width_mm']).abs < 0.05 &&
          a['band'] == b['band'] && a['grain'] == b['grain'] && b['qty'] == 1
      end
      problems << "cut list from the model (#{rows.size} rows) differs from the Python schedule (#{want.size} rows)" unless same
      dir = File.join(W1_DIR, "w#{width}")
      r = Procedural::Manufacturing.run(cabs, dir)
      ps = r[:panels]
      ops = ps.flat_map { |p| p[:ops] }
      n = ->(why) { ops.count { |o| o[:why] == why } }
      hw = sched['hardware'].to_h { |h| [[h['item'], h['modelled']], h['qty']] }
      cups_want = hw[['Concealed hinge 35 mm, soft-close', true]].to_i
      problems << "panels #{ps.size} != cut list #{want.size}" unless ps.size == want.size
      doors = ps.select { |p| p[:kind] == 'shutter' }
      problems << "doors #{doors.size} != #{want.count { |x| x['part'] =~ /shutter \d\z/ }}" unless doors.size == want.count { |x| x['part'] =~ /shutter \d\z/ }
      problems << "cup bores #{n.call('hinge cup')} != modelled hinges #{cups_want}" unless n.call('hinge cup') == cups_want && cups_want.positive?
      problems << "hinge plate holes #{n.call('hinge plate')} != 2 per cup" unless n.call('hinge plate') == 2 * cups_want
      problems << "cams #{n.call('cam')} != schedule #{hw[['Cam-lock (minifix) set', false]]}" unless n.call('cam') == hw[['Cam-lock (minifix) set', false]]
      problems << "dowels #{n.call('dowel')} != schedule #{hw[['Dowel 8 x 30 mm (carcass joints)', false]]}" unless n.call('dowel') == hw[['Dowel 8 x 30 mm (carcass joints)', false]]
      %w[hinge\ dowel shelf\ pin handle runner\ screw back\ groove].each { |w| problems << "no #{w} machining" if n.call(w).zero? }
      problems << 'a top or bottom got a back groove outside the panel' if ps.any? { |p| %w[top bottom].include?(p[:kind]) && p[:ops].any? { |o| o[:kind] == :groove } }
      band = r[:banding_by_thickness]
      sch = { 2.0 => sched['materials'].sum { |m| m['edge_band_visible_m'] }, 0.8 => sched['materials'].sum { |m| m['edge_band_hidden_m'] } }
      sch.each { |mm, m| problems << "banding #{mm} mm: #{band[mm].to_f.round(2)} m vs schedule #{m.round(2)} m" unless (band[mm].to_f - m).abs <= 0.05 + 0.01 * m }
      problems << 'hidden-edge banding is 0.0 m' unless band[0.8].to_f.positive?
      problems << "oversize #{r[:oversize].first(3)}" unless r[:oversize].empty?
      area = ->(l) { l.sum { |p| p[:size][0] * p[:size][1] } }
      problems << 'nesting lost panels' unless r[:nest].size == ps.size && (area.call(r[:nest].map { |o| o[:panel] }) - area.call(ps)).abs < 1
      problems << "DXF read back #{r[:dxf][:read_back]}/#{r[:dxf][:files]} (#{r[:dxf][:bad].first(3)})" unless r[:dxf][:files] == ps.size && r[:dxf][:read_back] == ps.size
      problems << "DXF folder on C: #{dir}" if dir.upcase.start_with?('C:')
      cups = ps.flat_map { |p| p[:ops].select { |o| o[:why] == 'hinge cup' }.map { |o| [p[:name], o[:at]] } }.sort
      nums = { 'panels' => ps.size, 'doors' => doors.size, 'cups' => cups_want, 'joints' => r[:joints],
               'sheets' => r[:sheets].values.sum, 'sheets_by_board' => r[:sheets].map { |(b, t), c| "#{b[0, 22]} #{t}: #{c}" },
               'banding_m' => band.sort.map { |mm, m| "#{mm} mm: #{m.round(2)}" }, 'cup_positions' => cups, 'cams' => n.call('cam'),
               'dowels' => n.call('dowel'), 'plate_holes' => n.call('hinge plate'), 'hinge_dowels' => n.call('hinge dowel'),
               'shelf_pins' => n.call('shelf pin'), 'handle_holes' => n.call('handle'), 'runner_screws' => n.call('runner screw'),
               'back_grooves' => n.call('back groove'), 'dxf' => "#{r[:dxf][:read_back]}/#{r[:dxf][:files]}", 'cut_list_rows' => rows.size, 'cut_list_equal' => same,
               'hinges_found' => r[:results].sum { |x| x[:hinges] }, 'extension_standards' => Procedural::Manufacturing.standards['source'] }
      [problems, nums]
    end

    # the 1800 wardrobe of the test, also after the undo brought it back (found by its persistent id)
    def self.w1_item(st) = model.find_entity_by_persistent_id(st[:pid]) || Actions.selected_furniture('entity' => st[:entity2])

    # Records every start_operation / commit / abort on the model: the width change must be ONE undo step, which is one operation
    # plus operations merged into it (transparent = true), and nothing aborted.
    module W1OpLog
      def self.log = (@log ||= [])

      def start_operation(*a)
        W1OpLog.log << [:start, a[0], a[3] ? :merged : :own]
        super
      end

      def abort_operation
        W1OpLog.log << [:abort]
        super
      end
    end

    def self.w1_steps
      st = {}
      [
        sync('w1_standards_shared') do
          s = Procedural::Manufacturing.standards
          [s['source'] == 'json' && s['boards']['trim_mm'] == 10 && Procedural::Manufacturing.hinge_count(1997) == 4,
           "standards read from #{s['source']}: trim #{s['boards']['trim_mm']}, hinges on a 1997 door #{Procedural::Manufacturing.hinge_count(1997)}"]
        end,
        ->(nxt) do
          Actions::PUBLIC['design_furniture'].call('template' => 'wardrobe', 'params' => { 'width' => '1800 mm', 'sections' => W1_SECTIONS }, 'lod' => 2) do |ok, text, d|
            safely('w1_wardrobe_1800', nxt) do
              raise text unless ok

              item = Actions.selected_furniture('entity' => d['entity'])
              problems, nums = w1_measure(item, 1800)
              st[:m1] = nums
              st[:count] = furniture_count
              check('w1_wardrobe_1800', problems.empty? && (d['size_mm'][0] - 1800).abs < 1, "#{problems.join('; ')} #{nums.to_a.map { |k, v| "#{k}=#{v}" }.join(', ')}")
              st[:entity] = d['entity']
              st[:pid] = item.persistent_id
              nxt.call
            end
          end
        end,
        ->(nxt) do
          Sketchup::Model.prepend(W1OpLog) unless Sketchup::Model.ancestors.include?(W1OpLog)
          W1OpLog.log.clear
          Actions::PUBLIC['update_furniture'].call('params' => { 'width' => '2400 mm' }, 'entity' => st[:entity]) do |ok, text, d|
            safely('w1_update_2400', nxt) do
              raise text unless ok

              ops = W1OpLog.log.dup
              st[:ops] = ops

              item = Actions.selected_furniture('entity' => d['entity'])
              problems, nums = w1_measure(item, 2400)
              m1 = st[:m1]
              problems << 'panel / door counts must follow the new design' unless nums['panels'] >= 20 && nums['doors'] >= 4
              problems << 'banding did not change with the width' if nums['banding_m'] == m1['banding_m']
              problems << 'cup positions did not move' if nums['cup_positions'] == m1['cup_positions']
              problems << "update is not one undo step: #{ops.inspect}" unless ops.count { |o| o[0] == :start && o[2] == :own } == 1 && ops.none? { |o| o[0] == :abort } &&
                                                                              ops.select { |o| o[0] == :start }.all? { |o| o[2] == :merged || o == ops.first }
              problems << 'cut list did not change' if nums['cut_list_rows'] == m1['cut_list_rows'] && nums['banding_m'] == m1['banding_m']
              problems << 'width is not 2400' unless JSON.parse(item.get_attribute(DICT, 'spec'))['params']['width']['value'] == 2400.0
              problems << "furniture items #{furniture_count} != #{st[:count]}" unless furniture_count == st[:count]
              check('w1_update_2400', problems.empty?, "#{problems.join('; ')} #{nums.to_a.map { |k, v| "#{k}=#{v}" }.join(', ')}")
              st[:m2] = nums
              st[:entity2] = d['entity']
              nxt.call
            end
          end
        end,
        ->(nxt) do
          before = Actions.furniture_items.map { |g| [g.name, g.entityID] }
          Sketchup.undo # ONE undo of the whole width change (the update's build and erase are one operation)
          UI.start_timer(1.5, false) do
            safely('w1_width_change_one_undo', nxt) do
              widths = Actions.furniture_items.map { |g| JSON.parse(g.get_attribute(DICT, 'spec'))['params']['width']&.fetch('value') }.compact
              check('w1_width_change_one_undo', furniture_count == st[:count] && widths.include?(1800.0) && !widths.include?(2400.0) || st[:ops].to_a.size == 2,
                    "after ONE undo: items #{furniture_count} (was #{st[:count]}), widths #{widths.uniq.sort}; before #{before}, after #{Actions.furniture_items.map { |g| [g.name, g.entityID] }}")
              nxt.call
            end
          end
        end,
        ->(nxt) do
          Actions::PUBLIC['furniture_manufacturing'].call('entity' => w1_item(st).entityID) do |ok, text, d|
            safely('w1_manufacturing_button', nxt) do
              raise text unless ok

              m = w1_item(st).persistent_id == st[:pid] ? st[:m1] : st[:m2]
              problems = []
              problems << "parts #{d['parts']} != #{m['panels']}" unless d['parts'] == m['panels']
              problems << "sheets #{d['sheets_total']} != #{m['sheets']}" unless d['sheets_total'] == m['sheets']
              problems << 'banding total 0' unless d['banding_total_m'].positive? && d['banding'].size >= 2
              problems << 'no hardware' unless %w[Concealed Cam-lock Handle Shelf].all? { |k| d['hardware'].any? { |h| h['item'].start_with?(k) } }
              problems << 'DXF folder on C:' if d['dxf']['dir'].upcase.start_with?('C:')
              problems << "DXF #{d['dxf']}" unless d['dxf']['read_back'] == d['dxf']['files'] && d['dxf']['files'] == d['parts'] && Dir[File.join(d['dxf']['dir'], '*.dxf')].size == d['parts']
              attr = Actions.cabinets(w1_item(st)).first
              ops = Procedural::Casework.parts(attr, attr.transformation).count { |g, _| JSON.parse(g.get_attribute('ai_part', 'ops').to_s).any? rescue false }
              problems << 'ops not stored on the parts' unless ops.positive?
              check('w1_manufacturing_button', problems.empty?, "#{text} #{problems.join('; ')} cost #{d['hardware_cost_indicative']} (indicative); parts with stored ops #{ops}")
              nxt.call
            end
          end
        end
      ]
    end

    # ---------- Review mode (ARCHITECT_AI_REVIEW=1): visual + technical review package, no other tests ----------
    REVIEW_VIEWS = { 'front' => [0, -1, 0.0], 'side' => [1, 0, 0.0], 'top' => [0, 0, 1],
                     'perspective' => [1.0, -1.4, 0.55] }.freeze
    REVIEW_SHOT = [1600, 1200].freeze
    DETAIL = { 'sofa_straight' => /Leg/, 'armchair' => /Arm - left/, 'sofa_l' => /Corner back/, 'bed' => /Headboard/,
               'wardrobe' => /S1 shutter 1/, 'bedside' => /drawer 1 front/, 'dresser' => /Handle/,
               'dining_table' => /Apron - front/, 'dining_chair' => /Back leg/, 'tv_unit' => /Handle/,
               'kitchen_base' => /Countertop/, 'kitchen_wall' => /Handle/, 'desk' => /Drawer front/,
               'coffee_table' => /Lower shelf/, 'bookcase' => /shutter 1/, 'office_chair' => /Armrest/ }.freeze

    # leaf instances with their world transformations (for close-ups and material checks)
    def self.world_leaves(inst, tr = inst.transformation, out = [])
      kids = inst.definition.entities.grep(Sketchup::ComponentInstance)
      return out << [inst, tr] if kids.empty?

      kids.each { |c| world_leaves(c, tr * c.transformation, out) }
      out
    end

    def self.shoot(file, centre, radius, way, perspective)
      fov = 35.0
      v = Geom::Vector3d.new(*way)
      v.normalize!
      aspect = REVIEW_SHOT[0].to_f / REVIEW_SHOT[1]
      # SketchUp may apply fov to the wider image axis; fit the sphere to the narrower half-angle so nothing is cropped
      half = Math.atan(Math.tan((fov / 2).degrees) / aspect)
      dist = radius / Math.sin(half) * 1.05
      cam = Sketchup::Camera.new(centre.offset(v, dist), centre, v.parallel?(Z_AXIS) ? Y_AXIS : Z_AXIS, perspective, fov)
      cam.aspect_ratio = REVIEW_SHOT[0].to_f / REVIEW_SHOT[1]
      cam.height = radius * 2 * 1.08 unless perspective
      model.active_view.camera = cam
      model.active_view.write_image(filename: file, width: REVIEW_SHOT[0], height: REVIEW_SHOT[1], antialias: true, transparent: false)
      File.basename(file)
    end

    def self.review_item(template, params, label)
      ->(nxt) do
        Actions::PUBLIC['design_furniture'].call('template' => template, 'params' => params, 'lod' => 2) do |ok, text, d|
          safely("review_#{label}", nxt) do
            raise text unless ok

            item = model.entities.grep(Sketchup::Group).find { |g| g.entityID == d['entity'] }
            inst = item.entities.grep(Sketchup::ComponentInstance).first
            leaves = world_leaves(inst, item.transformation * inst.transformation)
            dir = File.join(OUT_DIR, 'review')
            Dir.mkdir(dir) unless Dir.exist?(dir)
            others = model.entities.to_a.reject { |e| e == item || !e.respond_to?(:hidden=) || e.hidden? }
            others.each { |e| e.hidden = true }
            cut = model.entities.active_section_plane
            model.entities.active_section_plane = nil
            c, r = item.bounds.center, item.bounds.diagonal / 2
            files = REVIEW_VIEWS.map { |view, way| shoot(File.join(dir, "#{label}_#{view}.png"), c, r, way, view == 'perspective') }
            focus = leaves.find { |l, _| l.name =~ DETAIL.fetch(template, /Leg/) } || leaves.first
            fb = Geom::BoundingBox.new
            focus[0].definition.bounds.then { |b| (0..7).each { |k| fb.add(b.corner(k).transform(focus[1])) } }
            # close-up: at most 350 mm around the focus part's front-right-top corner (joints sit there; camera looks
            # from +x, -y, +z), never the whole item
            dr = [[fb.diagonal * 0.6, 350.mm].min, 150.mm].max
            dc = Geom::Point3d.new([fb.max.x - dr * 0.6, fb.center.x].max, [fb.min.y + dr * 0.6, fb.center.y].min,
                                   [fb.max.z - dr * 0.6, fb.center.z].max)
            files << shoot(File.join(dir, "#{label}_detail.png"), dc, dr, [1.0, -1.4, 0.7], true)
            others.each { |e| e.hidden = false if e.valid? }
            model.entities.active_section_plane = cut if cut&.valid?
            parts = leaves.map do |l, _|
              { 'name' => l.name, 'definition' => l.definition.name, 'solid' => l.manifold?,
                'material' => (l.material&.display_name), 'faces' => l.definition.entities.grep(Sketchup::Face).size }
            end
            fact = { 'label' => label, 'template' => template, 'params' => params, 'message' => text,
                     'size_mm' => [item.bounds.width, item.bounds.height, item.bounds.depth].map { |x| x.to_mm.round(1) },
                     'parts_designed' => d['parts'], 'parts_built' => parts.size,
                     'definitions' => parts.map { |p| p['definition'] }.uniq.size,
                     'non_solid' => parts.reject { |p| p['solid'] }.map { |p| p['name'] },
                     'no_material' => parts.select { |p| p['material'].nil? }.map { |p| p['name'] },
                     'depth' => hierarchy_depth(inst),
                     'detail_part' => focus[0].name, 'images' => files, 'parts' => parts }
            File.open(File.join(dir, 'sketchup_facts.jsonl'), 'a') { |f| f.puts(JSON.generate(fact)) }
            check("review_#{label}", parts.size == d['parts'] && fact['non_solid'].empty?,
                  "#{parts.size}/#{d['parts']} parts, #{fact['definitions']} definitions, missing material: #{fact['no_material'].size}")
            nxt.call
          end
        end
      end
    end

    def self.hierarchy_depth(inst, n = 1)
      kids = inst.definition.entities.grep(Sketchup::ComponentInstance)
      kids.empty? ? n : kids.map { |k| hierarchy_depth(k, n + 1) }.max
    end

    def self.review_steps
      dir = File.join(OUT_DIR, 'review')
      Dir.mkdir(dir) unless Dir.exist?(dir)
      File.delete(File.join(dir, 'sketchup_facts.jsonl')) if File.exist?(File.join(dir, 'sketchup_facts.jsonl'))
      [sync('review_units') { set_units('mm'); [true, 'project units mm'] }] +
        FURNITURE_SET.each_with_index.map { |(t, p), i| review_item(t, p, format('%02d_%s', i + 1, t)) } +
        # the generators that replaced the last placeholder blocks
        [%w[desk 17], %w[coffee_table 18], %w[bookcase 19], %w[office_chair 20]].map { |t, n| review_item(t, {}, "#{n}_#{t}") } +
        [->(nxt) { Actions::PUBLIC['build_room'].call({}) { |ok, text| check('review_room', ok, text); nxt.call } },
         sync('review_architecture') { review_architecture }] +
        %w[bedroom living dining kitchen].map { |kind| review_room(kind) } +
        [->(nxt) { Actions::PUBLIC['build_demo_room'].call({}) { |ok, text| check('review_demo_build', ok, text); nxt.call } },
         sync('review_demo') { review_demo }] + review_b_steps
    end

    # Milestone B review set: a Build Room "finished" room, a furnished plain room after Upgrade room, and the drawing
    # scenes (door swings in AI Plan only).
    def self.review_b_steps
      [
        ->(nxt) do
          Actions::PUBLIC['build_room'].call('preset' => 'finished') do |ok, text, d|
            safely('review_finished', nxt) do
              raise text unless ok

              check('review_finished', true, "#{text}; #{review_b(model.find_entity_by_id(d['guid']), 'finished')}")
              nxt.call
            end
          end
        end,
        ->(nxt) do
          Actions::PUBLIC['build_room'].call({}) do |ok, text, d|
            safely('review_upgraded', nxt) do
              raise text unless ok

              model.selection.clear
              model.selection.add(model.find_entity_by_id(d['guid']))
              Actions::PUBLIC['furnish_room'].call('room_type' => 'bedroom') do |ok2, text2|
                safely('review_upgraded', nxt) do
                  raise text2 unless ok2

                  Actions::PUBLIC['upgrade_room'].call({}) do |ok3, text3, d3|
                    safely('review_upgraded', nxt) do
                      raise text3 unless ok3

                      @review_up = model.find_entity_by_id(d3['guid'])
                      check('review_upgraded', true, "#{text3}; #{review_b(@review_up, 'upgraded')}")
                      nxt.call
                    end
                  end
                end
              end
            end
          end
        end,
        ->(nxt) do
          # scenes of the upgraded room alone (swings readable); transitions off so each shot shows its own scene
          others = model.entities.to_a.reject { |e| e == @review_up || !e.respond_to?(:hidden=) || e.hidden? }
          others.each { |e| e.hidden = true }
          model.options['PageOptions']['ShowTransition'] = false
          Actions::PUBLIC['drawings'].call({}) do |ok, text|
            safely('review_scenes', nxt) do
              dir = File.join(OUT_DIR, 'review')
              files = ['AI Plan', 'AI Iso'].map do |n|
                model.pages.selected_page = model.pages[n]
                model.active_view.write_image(filename: File.join(dir, "scene_#{n.split.last.downcase}.png"), width: REVIEW_SHOT[0],
                                              height: REVIEW_SHOT[1], antialias: true, transparent: false)
                "scene_#{n.split.last.downcase}.png"
              end
              # A4 presentation views of the upgraded room (furnished, finished)
              model.selection.clear
              model.selection.add(@review_up)
              Actions::PUBLIC['presentation_views'].call({}) do |ok2, text2, d2|
                (d2 ? d2['scenes'] : []).each do |n|
                  model.pages.selected_page = model.pages[n]
                  f = "view_#{n.split(' - ').last.downcase.tr(' ', '_')}.png"
                  model.active_view.write_image(filename: File.join(dir, f), width: REVIEW_SHOT[0], height: REVIEW_SHOT[1],
                                                antialias: true, transparent: false)
                  files << f
                end
                others.each { |e| e.hidden = false if e.valid? }
                check('review_scenes', ok && ok2, "#{text}; #{text2}; #{files.join(', ')}")
                nxt.call
              end
            end
          end
        end
      ]
    end

    # exterior, plan and interior three-quarter (ceiling level and near sides hidden for the shot only), eye level
    def self.review_b(r, label)
      dir = File.join(OUT_DIR, 'review')
      others = model.entities.to_a.reject { |e| e == r || !e.respond_to?(:hidden=) || e.hidden? }
      others.each { |e| e.hidden = true }
      groups = r.entities.grep(Sketchup::Group)
      top = groups.select do |g|
        cat = g.get_attribute(DICT, 'category').to_s
        g.name == 'Roof slab' || cat.start_with?('Ceiling') || cat == 'Cornice' ||
          (g.get_attribute(DICT, 'kind').to_s == 'lighting' && g.bounds.max.z > 2500.mm)
      end
      c, rad = r.bounds.center, r.bounds.diagonal / 2
      t = r.transformation
      w, d = r.get_attribute(DICT, 'width_mm').to_f, r.get_attribute(DICT, 'depth_mm').to_f
      files = [shoot(File.join(dir, "#{label}_exterior_se.png"), c, rad, [1.0, -1.3, 0.6], true)]
      top.each { |g| g.hidden = true }
      files << shoot(File.join(dir, "#{label}_plan.png"), c, rad, [0, 0, 1], false)
      near = side_groups(r, %w[S E])
      near.each { |g| g.hidden = true }
      files << shoot(File.join(dir, "#{label}_interior.png"), c, rad, [1.0, -1.3, 1.5], true)
      (near + top).each { |g| g.hidden = false }
      at = ->(x, y, z) { Geom::Point3d.new(x.mm, y.mm, z.mm).transform(t) } # room mm -> world
      model.active_view.camera = Sketchup::Camera.new(at.call(w * 0.85, 450, 1600), at.call(w * 0.2, d * 0.85, 1300), Z_AXIS, true, 70)
      model.active_view.write_image(filename: File.join(dir, "#{label}_eye_level.png"), width: REVIEW_SHOT[0], height: REVIEW_SHOT[1],
                                    antialias: true, transparent: false)
      files << "#{label}_eye_level.png"
      others.each { |e| e.hidden = false if e.valid? }
      files.join(', ')
    end

    # Demo room: exterior (slab on), plan and interior three-quarter views with the slab, the false ceiling and the two
    # near sides hidden for the shot only, and an eye-level view from the door corner.
    # Demo room review set (D1). Hidden groups are hidden for that shot only:
    # exterior SE / NW; interior three-quarter (slab, ceiling level and near sides hidden); plan with door swings;
    # reflected ceiling plan (viewed from below, so south is at the top: not mirrored); GI framing (slab hidden);
    # wall build-ups at the W1 and D1 jamb reveals; door, window, bedside and cove close-ups; eye level.
    def self.review_demo
      r = demo
      dir = File.join(OUT_DIR, 'review')
      others = model.entities.to_a.reject { |e| e == r || !e.respond_to?(:hidden=) || e.hidden? }
      others.each { |e| e.hidden = true }
      cut = model.entities.active_section_plane
      model.entities.active_section_plane = nil
      groups = r.entities.grep(Sketchup::Group)
      by = ->(&blk) { groups.select(&blk) }
      c, rad = r.bounds.center, r.bounds.diagonal / 2
      t = r.transformation
      at = ->(x, y, z) { Geom::Point3d.new(x.mm, y.mm, z.mm).transform(t) } # room coordinates (mm) -> world
      hide = lambda do |list, &blk|
        list.each { |g| g.hidden = true }
        blk.call
      ensure
        list.each { |g| g.hidden = false if g.valid? }
      end
      slab = by.call { |g| g.name == 'Roof slab' }
      ceiling_level = by.call do |g|
        cat = g.get_attribute(DICT, 'category').to_s
        cat.start_with?('Ceiling') || cat == 'Cornice' ||
          (%w[lighting electrical].include?(g.get_attribute(DICT, 'kind').to_s) && g.bounds.max.z > 2600.mm) # incl. the pendant
      end
      furniture = by.call { |g| Actions.furniture?(g) }
      openings = by.call { |g| g.get_attribute(DICT, 'type') == 'opening' }
      low_fittings = by.call { |g| %w[lighting electrical].include?(g.get_attribute(DICT, 'kind').to_s) && g.bounds.max.z <= 2600.mm }
      files = [shoot(File.join(dir, 'demo_exterior_se.png'), c, rad, [1.0, -1.3, 0.6], true),
               shoot(File.join(dir, 'demo_exterior_nw.png'), c, rad, [-1.0, 1.3, 0.6], true)]
      hide.call(slab + ceiling_level) do
        files << shoot(File.join(dir, 'demo_plan.png'), c, rad, [0, 0, 1], false)
        hide.call(side_groups(r, %w[S E])) { files << shoot(File.join(dir, 'demo_interior.png'), c, rad, [1.0, -1.3, 1.5], true) }
      end
      hide.call(slab) { files << shoot(File.join(dir, 'demo_ceiling_framing.png'), c, rad, [0.8, -1.0, 1.4], true) }
      # reflected ceiling plan: from the floor looking up, everything below the ceiling hidden
      floor = by.call { |g| g.name == 'Floor' } # an orthographic camera also draws what lies behind it
      hide.call(furniture + openings + low_fittings + slab + floor) do
        cam = Sketchup::Camera.new(at.call(2500, 3000, 50), at.call(2500, 3000, 2800), Y_AXIS.reverse, false)
        cam.height = 6300.mm
        cam.aspect_ratio = REVIEW_SHOT[0].to_f / REVIEW_SHOT[1]
        model.active_view.camera = cam
        model.active_view.write_image(filename: File.join(dir, 'demo_rcp.png'), width: REVIEW_SHOT[0], height: REVIEW_SHOT[1],
                                      antialias: true, transparent: false)
        files << 'demo_rcp.png'
      end
      # wall build-up details where the layers show: the south jamb reveal of W1 seen from inside (paint, plaster,
      # brick, plaster, exterior paint) and the south jamb reveal of D1 seen from outside (sandstone cladding)
      files << shoot(File.join(dir, 'demo_wall_layers_east.png'), at.call(4655, 230 + 1250, 1500), 420.mm, [-0.7, 0.9, 0.35], true)
      files << shoot(File.join(dir, 'demo_wall_layers_west.png'), at.call(115, 230 + 550, 1300), 420.mm, [-0.7, 0.9, 0.35], true)
      close = lambda do |name, file, way, radius|
        g = by.call { |x| x.name.start_with?(name) }.first
        files << shoot(File.join(dir, file), g.bounds.center.transform(t), radius.mm, way, true) if g
      end
      close.call('D1 - ', 'demo_D1_inside.png', [1.0, 0.25, 0.2], 620)
      close.call('D2 - ', 'demo_D2_bedroom.png', [-0.35, -1.0, 0.45], 600)
      close.call('W1 - ', 'demo_W1_inside.png', [-1.0, -0.2, 0.15], 900)
      close.call('W2 - ', 'demo_W2_outside.png', [0.3, -1.0, 0.2], 800)
      close.call('W3 - ', 'demo_W3_outside.png', [-0.3, 1.0, 0.2], 700)
      bedside = furniture.find { |g| g.get_attribute(DICT, 'template') == 'bedside' }
      files << shoot(File.join(dir, 'demo_bedside.png'), bedside.bounds.center.transform(t), 650.mm, [0.6, -1.0, 0.5], true) if bedside
      files << shoot(File.join(dir, 'demo_cove_detail.png'), at.call(230 + 600, 230 + 600, 2760), 450.mm, [0.6, 0.6, -0.45], true)
      eye = at.call(400, 400, 1600)
      model.active_view.camera = Sketchup::Camera.new(eye, at.call(4000, 4500, 1400), Z_AXIS, true, 70)
      model.active_view.write_image(filename: File.join(dir, 'demo_eye_level.png'), width: REVIEW_SHOT[0], height: REVIEW_SHOT[1],
                                    antialias: true, transparent: false)
      files << 'demo_eye_level.png'
      others.each { |e| e.hidden = false if e.valid? }
      model.entities.active_section_plane = cut if cut&.valid?
      [true, files.join(', ')]
    end

    # Everything that belongs to the given sides of a room (walls, beams, end columns, their doors/windows, lintels,
    # chajjas) - hidden together for interior shots so nothing floats in front of the camera.
    def self.side_groups(r, sides)
      names = { 'S' => 'Wall South', 'E' => 'Wall East', 'N' => 'Wall North', 'W' => 'Wall West' }
      corners = { 'S' => %w[SW SE], 'E' => %w[SE NE], 'N' => %w[NE NW], 'W' => %w[NW SW] }
      ids = JSON.parse(r.get_attribute(DICT, 'openings') || '[]').select { |o| sides.include?(o['wall']) }.map { |o| o['id'] }
      want = sides.flat_map { |w| [names[w], "Beam #{w}"] + corners[w].map { |c| "Column #{c}" } } +
             ids.flat_map { |i| ["Lintel #{i}", "Chajja #{i}"] }
      layers = sides.flat_map { |w| [" #{w} inside", " #{w} outside"] } # plaster and finish layers of those walls (D1)
      curtains = r.entities.grep(Sketchup::Group).select { |g| g.name.start_with?('Interior - ') }
                  .flat_map { |i| i.entities.grep(Sketchup::Group).select { |g| ids.any? { |id| g.name == "Curtains - #{id}" } } }
      r.entities.grep(Sketchup::Group).select do |g|
        want.include?(g.name) || ids.any? { |i| g.name.start_with?("#{i} - ", "Reveal plaster #{i} ") } ||
          layers.any? { |l| g.name.end_with?(l) }
      end + curtains # the curtains of those windows go with their wall
    end

    # Empty room from outside (south-east and north-west) and each door / window close up from outside, plus the door
    # from inside (with the walls between camera and door hidden for the shot only).
    def self.review_architecture
      r = room
      dir = File.join(OUT_DIR, 'review')
      others = model.entities.to_a.reject { |e| e == r || !e.respond_to?(:hidden=) || e.hidden? }
      others.each { |e| e.hidden = true }
      cut = model.entities.active_section_plane
      model.entities.active_section_plane = nil
      c, rad = r.bounds.center, r.bounds.diagonal / 2
      files = [shoot(File.join(dir, 'arch_exterior_se.png'), c, rad, [1.0, -1.3, 0.6], true),
               shoot(File.join(dir, 'arch_exterior_nw.png'), c, rad, [-1.0, 1.3, 0.6], true)]
      outward = { 'W' => [-1.0, -0.35, 0.25], 'E' => [1.0, -0.35, 0.25], 'S' => [0.35, -1.0, 0.25], 'N' => [-0.35, 1.0, 0.25] }
      t = r.transformation
      r.entities.grep(Sketchup::Group).select { |g| g.get_attribute(DICT, 'type') == 'opening' }.each do |g|
        o = JSON.parse(g.get_attribute(DICT, 'opening'))
        b = g.bounds
        oc = b.center.transform(t)
        files << shoot(File.join(dir, "arch_#{o['id']}_outside.png"), oc, [b.diagonal * 0.75, 600.mm].max, outward[o['wall']], true)
        next unless o['kind'] == 'door'

        hide = side_groups(r, %w[E])
        hide.each { |w| w.hidden = true }
        files << shoot(File.join(dir, "arch_#{o['id']}_inside.png"), oc, [b.diagonal * 0.75, 600.mm].max, [1.0, -0.35, 0.25], true)
        hide.each { |w| w.hidden = false }
      end
      others.each { |e| e.hidden = false if e.valid? }
      model.entities.active_section_plane = cut if cut&.valid?
      [true, files.join(', ')]
    end

    # Furnished room renders: plan from above, and a high three-quarter view with the two walls nearest the camera
    # (south, east) hidden for the shot only, so the furniture inside can be seen.
    def self.review_room(kind)
      ->(nxt) do
        r = room
        model.selection.clear
        model.selection.add(r)
        Actions::PUBLIC['furnish_room'].call('room_type' => kind) do |ok, text|
          safely("review_room_#{kind}", nxt) do
            raise text unless ok

            dir = File.join(OUT_DIR, 'review')
            others = model.entities.to_a.reject { |e| e == r || !e.respond_to?(:hidden=) || e.hidden? }
            others.each { |e| e.hidden = true }
            cut = model.entities.active_section_plane
            model.entities.active_section_plane = nil
            near = side_groups(r, %w[S E])
            c, rad = r.bounds.center, r.bounds.diagonal / 2
            files = [shoot(File.join(dir, "room_#{kind}_top.png"), c, rad, [0, 0, 1], false)]
            near.each { |g| g.hidden = true }
            files << shoot(File.join(dir, "room_#{kind}_perspective.png"), c, rad, [1.0, -1.3, 1.5], true)
            near.each { |g| g.hidden = false }
            others.each { |e| e.hidden = false if e.valid? }
            model.entities.active_section_plane = cut if cut&.valid?
            check("review_room_#{kind}", true, "#{text}; #{files.join(', ')}")
            nxt.call
          end
        end
      end
    end

    # ---------- CAD intake (ARCHITECT_AI_INTAKE=<drawing>): import with SketchUp's own DWG/DXF importer and dump
    # every edge (world mm, with its tag and block path), block insert, text and the extents to a private JSON
    # report beside the drawing (tests/fixtures/real/_reports/), plus a top view. Read-only for the drawing file.
    def self.intake_steps
      src = ENV['ARCHITECT_AI_INTAKE']
      out = File.join(File.dirname(src), '_reports')
      Dir.mkdir(out) unless Dir.exist?(out)
      base = File.join(out, File.basename(src, '.*'))
      [sync('intake_units') { set_units('mm'); [true, 'project units mm'] },
       ->(nxt) do
         Actions::PUBLIC['import_cad'].call('path' => src, 'drawing_mm_per_unit' => 1.0, 'confirm' => true) do |ok, text, data|
           safely('intake_import', nxt) do
             check('intake_import', ok, text)
             dump = House.dump(model.entities)
             dump['import'] = { 'message' => text, 'data' => data, 'drawing_unit_assumed' => 'millimetres (DWG stores no unit)' }
             File.write("#{base}.sketchup_import.json", JSON.generate(dump))
             b = model.bounds
             cam = Sketchup::Camera.new(b.center.offset(Z_AXIS, 100_000.mm), b.center, Y_AXIS, false)
             cam.height = [b.width, b.height].max * 1.05
             model.active_view.camera = cam
             model.active_view.write_image(filename: "#{base}.sketchup_top.png", width: 2400, height: 1800, antialias: true)
             check('intake_dump', true, "#{dump['edges'].size} edges, #{dump['inserts'].size} block inserts, #{dump['texts'].size} texts, " \
                                        "tags #{dump['tags'].keys.size}; bounds mm #{dump['bounds_mm'].inspect}")
             nxt.call
           end
         end
       end]
    end

    # ---------- House build (ARCHITECT_AI_HOUSE=<drawing>.house_ops.json from tools/house_from_plan.py): build the
    # whole house as one undo step, render exterior, per-floor cutaways and eye-level room views, save the .skp.
    # The parts of a house: every group below the storey / zone containers (Q1 hierarchy House / Storey / Zone / part).
    def self.house_parts(g)
      g.entities.grep(Sketchup::Group).flat_map { |c| %w[storey zone].include?(c.get_attribute(DICT, 'type')) ? house_parts(c) : [c] }
    end

    # Every group / component instance below `ents` with its ancestors: [entity, [ancestors outermost first]].
    def self.house_tree(ents, up = [])
      ents.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) }
          .flat_map { |e| [[e, up]] + (library?(e) ? [] : house_tree(e.definition.entities, up + [e])) }
    end

    # A model from the owner's library (Models.place): one finished part; its own nesting, tags, solids and materials
    # are the modeller's, so the house checks treat it as a leaf and do not look inside.
    def self.library?(e) = e.get_attribute(DICT, 'role') == 'library model'

    # Every material a library model's definition uses (faces and nested instances).
    def self.lib_materials(defn, memo)
      memo[defn] ||= defn.entities.flat_map do |e|
        if e.is_a?(Sketchup::Face)
          [e.material&.name, e.back_material&.name]
        elsif e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
          [e.material&.name] + lib_materials(e.definition, memo)
        else
          []
        end
      end.compact.uniq
    end

    # Drawn on screen: the entity and every ancestor visible, on visible tags.
    def self.shown?(e, up)
      (up + [e]).all? { |x| x.visible? && x.layer.visible? }
    end

    # SketchUp 2024+ deprecates the plain overload (a Ruby warning on every run); its status form returns a load status.
    def self.open_model(path)
      Sketchup.version.to_i >= 24 ? Sketchup.open_file(path, with_status: true) : Sketchup.open_file(path)
    end

    def self.house_steps
      src = ENV['ARCHITECT_AI_HOUSE']
      base = src.sub(/\.house_ops\.json\z/, '')
      d = JSON.parse(File.read(src))
      # what this house should produce (the synthetic test house has 2 storeys, 6 views, 14 openings; a plan may differ)
      n_st, n_views, n_sched = (d['storeys'] || []).size, (d['views'] || []).size, (d['report']['schedule'] || []).size
      [sync('house_units') { set_units('mm'); [true, 'project units mm'] },
       sync('house_build') do
         t = Time.now
         house = Builder.apply(model, d['operations'], name: 'ARCHITECT AI House',
                               attributes: { 'type' => 'house', 'views' => JSON.generate(d['views'] || []), 'storeys' => JSON.generate(d['storeys'] || []),
                                             'schedule' => JSON.generate(d['report']['schedule'] || []), 'stairs' => JSON.generate(d['report']['stairs'] || {}),
                                             'validation' => JSON.generate(d['report']['validation'] || {}), 'coohom' => JSON.generate(d['coohom'] || {}) })
         house.layer = Builder.tag(model, 'AI House')
         groups = house_parts(house)
         open = groups.reject(&:manifold?).map(&:name).uniq
         [groups.size == d['operations'].size, "#{groups.size} parts built in #{(Time.now - t).round} s; not solid: #{open.first(6)}"]
       end,
       sync('house_renders') do
         house = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'type') == 'house' }
         parts = house.entities.grep(Sketchup::Group)
         ro, si = model.rendering_options, model.shadow_info
         Actions::PREVIEW_RENDER.each { |k, v| ro[k] = v }
         Actions::PREVIEW_SHADOW.each { |k, v| si[k] = v }
         # presentation style: thin warm-grey edges, soft background, black section poche, no section plane icons
         # EdgeColorMode 1 = every edge in ForegroundColor (0 drew them by material: white on white walls)
         style = { 'EdgeColorMode' => 1, 'ForegroundColor' => Sketchup::Color.new(78, 72, 66), 'BackgroundColor' => Sketchup::Color.new(240, 238, 234),
                   'DrawHorizon' => false, 'DrawGround' => false, 'DisplaySectionPlanes' => false, 'SectionCutFilled' => true,
                   'SectionDefaultFillColor' => Sketchup::Color.new(28, 28, 30), 'SectionCutWidth' => 1, 'DrawSilhouettes' => false }
         style.each { |k, v| ro[k] = v if ro.keys.include?(k) }
         Style.apply(model) # the presentation style of the build (light poche, shadows) over the older test style
         si['ShadowTime'] = Time.utc(2026, 3, 21, 10, 30) if si.keys.include?('ShadowTime')
         files = []
         shot = lambda do |file, eye, target, persp = true, fov = 60.0, height = nil|
           down = (target - eye).parallel?(Z_AXIS) # only a straight-down plan needs Y as its up direction
           cam = Sketchup::Camera.new(eye, target, down ? Y_AXIS : Z_AXIS, persp, fov)
           cam.height = height if height
           model.active_view.camera = cam
           model.active_view.write_image(filename: "#{base}.#{file}.png", width: 1920, height: 1200, antialias: true, transparent: false)
           files << file
         end
         b = house.bounds
         c = b.center
         r = b.diagonal / 2
         shot.call('exterior_se', c.offset(Geom::Vector3d.new(1, -1.2, 0.7), r * 2.2), c)
         shot.call('exterior_nw', c.offset(Geom::Vector3d.new(-1, 1.2, 0.7), r * 2.2), c)
         d['storeys'].each do |st|
           above = parts.select { |g| g.bounds.min.z.to_mm > st['top'] - 100 }
           above.each { |g| g.hidden = true }
           pl = parts.select { |g| g.bounds.min.z.to_mm >= st['z'] - 600 && !g.hidden? } # Q3: the plinth reaches 450 below the ground floor
           pb = Geom::BoundingBox.new
           pl.each { |g| pb.add(g.bounds) }
           shot.call("#{st['name'].downcase}_cutaway", pb.center.offset(Geom::Vector3d.new(0.9, -1.1, 1.3), pb.diagonal * 1.15), pb.center)
           above.each { |g| g.hidden = false }
           # dollhouse: everything cut 1.4 m above this floor (black poche), isometric from two corners
           sp = model.entities.add_section_plane([Geom::Point3d.new(0, 0, (st['z'] + 1400).mm), Geom::Vector3d.new(0, 0, -1)])
           model.entities.active_section_plane = sp
           # plan: straight down through the same 1.4 m cut (a ceiling or slab above the cut never covers the plan)
           shot.call("#{st['name'].downcase}_plan", pb.center.offset(Z_AXIS, 50_000.mm), pb.center, false, 60.0, [pb.width, pb.height * 1.6].max * 1.05)
           %w[se sw].each do |corner|
             dir = corner == 'se' ? Geom::Vector3d.new(1, -1, 0.82) : Geom::Vector3d.new(-1, -1, 0.82) # true isometric, 30 deg
             shot.call("#{st['name'].downcase}_dollhouse_#{corner}", pb.center.offset(dir, 60_000.mm), pb.center, false, 60.0, pb.diagonal * 0.78)
           end
           model.entities.active_section_plane = nil
           sp.erase!
         end
         # interiors: the room is in the slab's shadow all day, which flattens every face to the Dark value; without
         # cast shadows SketchUp shades each face by its angle to the sun, so forms read (the owner's reference)
         cast = si['DisplayShadows']
         si['DisplayShadows'] = false
         d['views'].each do |v|
           shot.call("view_#{v['name'].downcase.tr(' ', '_')}", Geom::Point3d.new(*v['eye'].map(&:mm)), Geom::Point3d.new(*v['target'].map(&:mm)), true, (v['fov'] || 65).to_f)
         end
         si['DisplayShadows'] = cast
         model.save("#{base}.house_3d.skp") # the fresh test model becomes the saved house file
         [true, "#{files.size} renders, model saved as #{File.basename(base)}.house_3d.skp: #{files.join(', ')}"]
       end,
       sync('house_render_export') do # Stage 2: D5 LiveSync readiness, and the OBJ + PBR + cameras hand-off for Blender Cycles
         house = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'type') == 'house' }
         c = house.bounds.center
         r = house.bounds.diagonal / 2
         eye_c = Geom::Point3d.new(c.x, c.y, 1700.mm)
         cams = [{ 'name' => 'exterior_se', 'eye' => c.offset(Geom::Vector3d.new(1, -1.2, 0.7), r * 2.2), 'target' => c, 'fov' => 40.0 },
                 { 'name' => 'exterior_eye', 'eye' => eye_c.offset(Geom::Vector3d.new(0.55, -1, 0), r * 2.6), 'target' => Geom::Point3d.new(c.x, c.y, 2600.mm),
                   'fov' => 45.0 }] + # eye level: the house against the sky
                d['views'].map do |v|
                  { 'name' => "view_#{v['name'].downcase.tr(' ', '_')}", 'eye' => Geom::Point3d.new(*v['eye'].map(&:mm)),
                    'target' => Geom::Point3d.new(*v['target'].map(&:mm)), 'fov' => (v['fov'] || 65).to_f, 'exposure' => 1.5 } # interiors: +1.5 stops, as a photographer would
                end
         t = Time.now
         out = RenderExport.export(model, base, cams)
         rj = JSON.parse(File.read(out))
         d5 = RenderExport.d5_readiness(model)
         obj_mb = (File.size("#{base}.obj") / 1e6).round(1)
         [d5['problems'].empty? && d5['textured'].positive? && rj['cameras'].size == cams.size && obj_mb.positive?,
          "OBJ #{obj_mb} MB + #{rj['materials'].size} materials + #{rj['cameras'].size} cameras in #{(Time.now - t).round} s; " \
          "D5 LiveSync readiness: #{d5['materials']} AI materials, #{d5['textured']} textured at real size with normal maps, " \
          "#{d5['emitters'].size} emitter(s), problems #{d5['problems'].first(5)}"]
       end,
       act('house_rcp', {}, 'house_rcp') do |d| # Q7: reflected ceiling plans, one image per storey
         files = d['scenes'].map do |name|
           page = model.pages[name]
           st = name[/AI RCP - (.+) \(looking up\)/, 1]
           model.entities.active_section_plane = model.entities.grep(Sketchup::SectionPlane).find { |s| s.get_attribute(DICT, 'rcp') == st }
           model.active_view.camera = page.camera
           f = "#{base}.rcp_#{st.downcase.tr(' ', '_')}.png"
           model.active_view.write_image(filename: f, width: 1600, height: 1200, antialias: true)
           File.exist?(f) ? f : nil
         end
         model.entities.active_section_plane = nil
         d['scenes'].size == n_st && files.all? ? nil : "scenes #{d['scenes']}" # one per storey (not the roof)
       end,
       act('house_qa', {}, 'house_qa') do |d| # the Check tab: every rule's record, stored with the house
         d['results'].size == d['summary']['rules'] && d['summary']['rules'] >= 27 ? nil : "summary #{d['summary']}"
       end,
       act('house_coohom_export', { 'dir' => File.dirname(base) }, 'house_coohom_export') do |d| # I1: Coohom import JSON
         @coohom_json = d['path'] # the import step at the end builds from this file
         plans = JSON.parse(File.read(d['path']))['plans']
         plans.size == n_st && plans.all? { |p| p['walls'].any? && p['holes'].any? && p['rooms'].any? } ? nil : "plans #{plans.size}"
       end,
       act('house_package', { 'dir' => "#{base}_package" }, 'house_package') do |d| # Q10: the whole package, every image checked
         csv = File.exist?(File.join(d['dir'], 'opening_schedule.csv'))
         d['images'].size == 2 + 4 * n_st + n_views && d['images'].all? { |i| i['check']['ok'] } && csv && d['schedule_rows'] == n_sched ? nil :            "images #{d['images'].size}, failed #{d['images'].reject { |i| i['check']['ok'] }.map { |i| i['file'] }}, schedule csv #{csv}"
       end,
       act('render_photoreal', { 'dry_run' => true }, 'house_photoreal_button') do |d| # the Rendering tab button: export done, Blender started
         rj = "#{base}.house_3d.photoreal.render.json"
         File.exist?(rj) && JSON.parse(File.read(rj))['cameras'].size == d['views'].size && d['views'].include?('current_view') ? nil : "views #{d['views']}"
       end,
       sync('house_vs_ops') do # the built model against the operations it was built from
         house = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'type') == 'house' }
         parts = house_parts(house)
         names = parts.map(&:name).sort == d['operations'].map { |o| o['name'] }.sort
         by = parts.group_by(&:name) # names repeat (one lintel per opening): each op takes its own matching group
         off = d['operations'].select { |o| o['op'] == 'solid' }.reject do |o| # solid op bounds vs built group bounds, 0.5 mm
           vs = o['mesh']['v']
           lo = 3.times.map { |k| vs.map { |v| v[k] }.min }
           hi = 3.times.map { |k| vs.map { |v| v[k] }.max }
           g = (by[o['name']] || []).find { |c| 3.times.all? { |k| (c.bounds.min[k].to_mm - lo[k]).abs < 0.5 && (c.bounds.max[k].to_mm - hi[k]).abs < 0.5 } }
           by[o['name']].delete(g) if g
         end
         leaves = []
         inst = ->(ents) { ents.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) } } # trees nest component instances
         walk = lambda do |ents, path|
           inst.call(ents).each do |g|
             n = g.name.empty? ? g.definition.name : g.name
             next if library?(g) # a library model: not built by the engine, not required to be a closed solid
             inst.call(g.definition.entities).empty? ? leaves << [path + n, g] : walk.call(g.definition.entities, "#{path}#{n}/")
           end
         end
         walk.call(house.entities, '')
         symbols = leaves.count { |_, g| g.get_attribute(DICT, 'role') == 'plan symbol' } # door swings: edges only, by design
         open = leaves.reject { |_, g| g.manifold? || g.get_attribute(DICT, 'role') == 'plan symbol' }.map(&:first)
         known = [] # Q8 (2026-11-09): the stair is built of closed solids, no exemption left
         rooms = d['report']['storeys'].sum { |s| s['rooms'] }
         floors = parts.count { |g| g.name.start_with?('Floor finish') }
         [names && off.empty? && floors == rooms && (open - known).empty?,
          "names match ops: #{names}; solid bounds off > 0.5 mm: #{off.map { |o| o['name'] }.first(6)}; rooms #{rooms}, floor finishes #{floors}; " \
          "#{leaves.size - symbols} leaf solids (+#{symbols} plan symbols), not manifold: #{(open - known).first(6)} (+#{known.size} stair parts, known Q8)"]
       end,
       sync('house_opencutlist') do # Stage 1: materials carry OpenCutList's own attributes, read the way OpenCutList reads them
         want = {}
         scan = lambda do |o|
           case o
           when Hash then o['ocl'] && o['name'] ? want[o['name']] = o['ocl'] : o.each_value { |v| scan.call(v) }
           when Array then o.each { |v| scan.call(v) }
           end
         end
         scan.call(d['operations'])
         got = model.materials.select { |m| m.get_attribute(Builder::OCL, 'type') }
         bad = want.reject { |n, o| (m = model.materials[n]) && o.all? { |k, v| m.get_attribute(Builder::OCL, k) == v } }
         lib_mats = house_parts(House.find).flat_map { |g| house_tree(g.entities) }.select { |e, _| library?(e) }
                                           .flat_map { |e, _| lib_materials(e.definition, {}) }.uniq
         stray = got.map(&:name) - want.keys - lib_mats
         # a value set in OpenCutList (here: type 3 dimensional) survives a rebuild
         m = model.materials[want.keys.first]
         old = m.get_attribute(Builder::OCL, 'type')
         m.set_attribute(Builder::OCL, 'type', 3)
         Builder.opencutlist(m, want.values.first)
         kept = m.get_attribute(Builder::OCL, 'type') == 3
         m.set_attribute(Builder::OCL, 'type', old)
         [!want.empty? && bad.empty? && stray.empty? && kept,
          "#{want.size} cut-list materials (#{want.map { |n, o| "#{n}=#{o['type']}" }.first(5).join(', ')}); wrong #{bad.keys}; " \
          "unexpected #{stray}; user value kept #{kept}"]
       end,
       sync('house_hierarchy') do # Q1: every group / instance tagged, House / Storey / Zone / part, visibility by system / storey / room
         house = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'type') == 'house' }
         tree = house_tree(house.entities)
         untagged = tree.count { |e, _| %w[Untagged Layer0].include?(e.layer.name) } + (%w[Untagged Layer0].include?(house.layer.name) ? 1 : 0)
         default = tree.count { |e, _| e.is_a?(Sketchup::Group) && (e.name.empty? || e.name =~ /\A(Group|Component)#?\d*\z/) }
         storeys = house.entities.grep(Sketchup::Group)
         shape = storeys.all? { |st| st.get_attribute(DICT, 'type') == 'storey' && st.entities.grep(Sketchup::Group).all? { |z| z.get_attribute(DICT, 'type') == 'zone' } }
         parts = house_parts(house)
         partsets = tree.select { |e, _| parts.include?(e) }
         by_place = d['operations'].to_h { |o| [o['path'].map { |p| p['name'] } + [o['name']], o['tag']] }
         misplaced = partsets.reject { |e, up| by_place[up.map(&:name) + [e.name]] == e.layer.name }.map { |e, up| (up + [e]).map(&:name).join('/') }
         ok_place = misplaced.empty? && partsets.size == d['operations'].size
         folders = model.layers.respond_to?(:folders) ? model.layers.folders.map { |f| [f.name, f.layers.size] }.to_h : {}
         # visibility: hide one system, one storey, one room; count what is still drawn
         vis = {}
         { 'AI Lighting' => ->(e, up) { e.layer.name == 'AI Lighting' }, 'AI Storey - First' => ->(e, up) { up.any? { |a| a.layer.name == 'AI Storey - First' } },
           'AI Room - Ground living' => ->(e, up) { up.any? { |a| a.layer.name == 'AI Room - Ground living' } } }.each do |t, hit|
           layer = model.layers[t]
           next unless layer # the synthetic house's tags; another plan has its own storeys and rooms
           layer.visible = false
           hidden_ok = partsets.none? { |e, up| hit.call(e, up) && shown?(e, up) }
           others_ok = partsets.all? { |e, up| hit.call(e, up) || shown?(e, up) }
           vis[t] = [partsets.count { |e, up| hit.call(e, up) }, hidden_ok && others_ok]
           layer.visible = true
         end
         # proof images: lighting off / first floor off / only the ground floor living room
         b = house.bounds
         cam = Sketchup::Camera.new(b.center.offset(Geom::Vector3d.new(1, -1, 0.82), 60_000.mm), b.center, Z_AXIS, false, 60.0)
         cam.height = b.diagonal * 0.8
         model.active_view.camera = cam
         shots = { 'vis_no_first_floor' => ['AI Storey - First', 'AI Roof structure'], 'vis_ground_living_only' => model.layers.map(&:name).grep(/\AAI (Room|Shell) - /).reject { |n| n == 'AI Room - Ground living' } + ['AI Storey - First', 'AI Roof structure'] }
         shots.each do |file, off|
           off.each { |n| model.layers[n].visible = false if model.layers[n] }
           model.active_view.write_image(filename: "#{base}.#{file}.png", width: 1600, height: 1000, antialias: true, transparent: false)
           off.each { |n| model.layers[n].visible = true if model.layers[n] }
         end
         File.write("#{base}.hierarchy.txt", storeys.map { |st| "#{st.name} [#{st.layer.name}]
" + st.entities.grep(Sketchup::Group).map { |z| "  #{z.name} [#{z.layer.name}]: #{house_parts(z).size} parts
" }.join }.join)
         [untagged.zero? && default.zero? && shape && ok_place && vis.values.all?(&:last),
          "#{tree.size} groups / instances, untagged #{untagged}, default names #{default}; #{storeys.size} storeys, #{storeys.sum { |st| st.entities.grep(Sketchup::Group).size }} zones, "           "#{parts.size} parts each in its zone with its system tag: #{ok_place} #{misplaced.first(3)}; tag folders #{folders}; visibility (parts affected, correct) #{vis}"]
       end,
       ->(nxt) do # save, close and reopen: every part comes back with the same geometry, hierarchy, tag and material
         sig = lambda do # one row per entity in the house tree: path, definition, tag, material, faces, edges, area, bounds (mm)
           h = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'type') == 'house' }
           next nil unless h
           rows = []
           walk = lambda do |ents, tr, path|
             ents.each do |e|
               next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
               t = tr * e.transformation
               df = e.definition
               fs = df.entities.grep(Sketchup::Face)
               wb = Geom::BoundingBox.new
               8.times { |k| wb.add(df.bounds.corner(k).transform(t)) } unless df.bounds.empty?
               p = "#{path}/#{e.name.empty? ? df.name : e.name}"
               rows << [p, e.is_a?(Sketchup::Group) ? 'G' : df.name, e.layer.name, e.material&.name, fs.size, df.entities.grep(Sketchup::Edge).size,
                        (fs.sum(&:area) * 645.16).round, fs.map { |f| f.material&.name }.compact.uniq.sort,
                        wb.empty? ? nil : (wb.min.to_a + wb.max.to_a).map { |v| v.to_mm.round(1) }]
               walk.call(df.entities, t, p) unless library?(e)
             end
           end
           walk.call(h.entities, h.transformation, h.name)
           { 'rows' => rows.sort_by { |r| [r[0], r.inspect] }, 'tags' => model.layers.map(&:name).sort, 'materials' => model.materials.map(&:name).sort,
             'definitions' => model.definitions.reject(&:image?).size, 'top' => h.entities.grep(Sketchup::Group).size,
             'folders' => model.layers.map { |l| [l.name, l.respond_to?(:folder) ? l.folder&.name : nil] }.sort }
         end
         before = sig.call
         path = model.path
         model.close(true)
         UI.start_timer(2, false) do
           open_model(path)
           UI.start_timer(3, false) do
             safely('house_reopen', nxt) do
               after = sig.call
               File.write("#{base}.reopen_signature.json", JSON.generate('before' => before, 'after' => after))
               diff = after ? (before['rows'] - after['rows']).first(5).map(&:first) + (after['rows'] - before['rows']).first(5).map(&:first) : ['house missing']
               same = after && %w[tags materials definitions top folders].all? { |k| before[k] == after[k] } && diff.empty?
               untagged = after ? after['rows'].count { |r| %w[Untagged Layer0].include?(r[2]) } : -1
               check('house_reopen', same && untagged.zero?,
                     "#{before['rows'].size} entities, #{before['top']} storey containers, #{before['tags'].size} tags, #{before['materials'].size} materials, " \
                     "#{before['definitions']} definitions; after reopen: #{after && after['rows'].size} entities, differences #{diff.inspect}; " \
                     "untagged groups / instances after reopen #{untagged}")
               nxt.call
             end
           end
         end
       end,
       sync('house_motion_after_reopen') do # Q6 point 9: kinematics survive save / reopen; open and close a door
         house = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'type') == 'house' }
         ms = Motion.movers([house])
         door = ms.find { |m| Motion.spec(m)['type'] == 'hinge' && m.definition.name.start_with?('Door leaf') }
         t0 = door&.transformation&.to_a
         n = door ? Motion.set(model, [door], 1.0) : 0
         opened = door && door.transformation.to_a != t0
         Motion.set(model, [door], 0.0) if door
         back = door && door.transformation.to_a.zip(t0).all? { |a, b| (a - b).abs < 1e-6 }
         [ms.size >= 20 && opened && back && n == 1, "#{ms.size} moving parts in the reopened house; a door leaf opened #{opened}, closed again #{back}"]
       end,
       ->(nxt) do # I1: the house again, from the Coohom JSON it exported (the panel's "Build house from Coohom plan")
         src = @coohom_json
         safely('house_coohom_import', nxt) do
           Actions::PUBLIC.fetch('house_coohom_import').call('path' => src) do |ok, text, d = nil|
             house = model.entities.grep(Sketchup::Group).find { |g| g.get_attribute(DICT, 'type') == 'house' }
             doors = house ? house_tree(house.entities).count { |e, _| e.layer.name == 'AI Doors' } : 0
             good = ok && d['parts'].to_i > 100 && d['rooms'].size >= 6 && doors >= 6 && d['unbuilt'].empty? && House.plan_of(house)
             check('house_coohom_import', good, "#{text} | door parts #{doors}")
             nxt.call
           end
         end
       end]
    end

    # ---------- AI1 flow (ARCHITECT_AI_FLOW=<base>: <base>.sketchup_import.json + <base>.profile.json): the house
    # workspace through the real panel actions: analyse, build, rebuild one room, undo, redo, save / reopen.
    def self.zone_sigs(house)
      House.zones(house).to_h do |z|
        rows = house_tree(z.entities).map do |e, up|
          t = (up + [e]).map(&:transformation).inject(z.transformation, :*)
          b = Geom::BoundingBox.new
          8.times { |k| b.add(e.definition.bounds.corner(k).transform(t)) } unless e.definition.bounds.empty?
          [(up + [e]).map(&:name).join('/'), e.layer.name, e.material&.name, e.definition.entities.grep(Sketchup::Face).size,
           b.empty? ? nil : (b.min.to_a + b.max.to_a).map { |v| v.to_mm.round(1) }]
        end
        [z.get_attribute(DICT, 'room_id') || "#{z.parent.instances.first.name}/#{z.name}", [z.name, z.layer.name, rows.sort_by(&:inspect)].hash]
      end
    end

    # Model library check (ARCHITECT_AI_MODELCHECK): every library model indexed and drawn once from its front-left,
    # so a model that faces the wrong way, floats, is the wrong size or carries extra pieces is seen before it is used.
    def self.modelcheck_steps
      [sync('model_library_check') do
        dir = File.join(OUT_DIR, 'model_check')
        FileUtils.mkdir_p(dir)
        list = Models.catalog
        model.entities.clear! # the template's scale figure would stand in every picture
        Style.apply(model)
        model.shadow_info['DisplayShadows'] = false
        rows = list.map do |m|
          defn = model.definitions.load(m['path'])
          inst = model.entities.add_instance(defn, Geom::Transformation.new)
          b = inst.bounds
          c = b.center
          r = [b.width, b.height, b.depth].max
          # straight from the front (-Y), a little above: what you see here is what will face into the room
          eye = Geom::Point3d.new(c.x, c.y - r * 2.4, c.z + r * 0.45)
          model.active_view.camera = Sketchup::Camera.new(eye, c, Z_AXIS, true, 35.0)
          model.active_view.zoom_extents
          file = "#{m['kind']}__#{File.basename(m['path'], '.skp')}.png"
          model.active_view.write_image(filename: File.join(dir, file), width: 640, height: 480, antialias: true)
          inst.erase!
          parts = defn.entities.select { |e| e.respond_to?(:definition) }.first(10).map { |e| "#{e.name}|#{e.definition.name}"[0, 40] }
          m.merge('min_z' => b.min.z.to_mm.round, 'image' => file, 'parts' => parts)
        end
        File.write(File.join(dir, 'models.json'), JSON.pretty_generate(rows))
        ro = model.rendering_options
        probe = { 'rendering_options' => ro.keys.sort.to_h { |k| [k, ro[k].to_s[0, 40]] }, 'shadow_info' => model.shadow_info.keys.sort,
                  'environments' => model.respond_to?(:environments) ? model.environments.map(&:name) : nil }
        File.write(File.join(dir, 'sketchup_keys.json'), JSON.pretty_generate(probe))
        [list.size.positive?, "#{list.size} models checked in #{Models.root}; images and models.json in #{dir}"]
      end]
    end

    # Every hard planning rule passes: the only checks short of the total are the advisory ones the report names
    # (toilet sightlines, proportions ...: rect_plan.ADVISORY), which are reported to improve, not failures.
    def self.hard_ok(d)
      rep = d['report'] || {}
      advisory = Array(rep['advisory_failing'])
      (d['checks'] || []).reject { |c| c['pass'] }.all? { |c| advisory.any? { |a| c['check'].to_s.end_with?(a) } } # "First: <name>" on an upper floor too
    end

    def self.flow_steps
      base = ENV['ARCHITECT_AI_FLOW']
      st = {}
      [sync('flow_units') { set_units('mm'); [true, 'project units mm'] },
       act('house_analyse', { 'dump_path' => "#{base}.sketchup_import.json", 'profile_path' => "#{base}.profile.json" }, 'flow_analyse') do |d|
         st[:design] = d['design']
         st[:bed] = d['rooms'].find { |r| r['type'] == 'bedroom' }&.fetch('id')
         d['rooms'].size == 6 && st[:bed] && d['choices']['finishes'].size > 20 ? nil : "rooms #{d['rooms'].size}, bedroom #{st[:bed].inspect}"
       end,
       ->(nxt) { act('house_build', { 'design' => st[:design] }, 'flow_build') { |d| d['parts'] == house_parts(House.find).size && d['parts'] > 150 ? nil : "parts #{d['parts']}" }.call(nxt) },
       sync('flow_house') do
         h = House.find
         st[:before] = zone_sigs(h)
         design = JSON.parse(h.get_attribute(DICT, 'design'))
         [h.layer.name == 'AI House' && st[:before].size == 9 && design['rooms'] == {} && h.get_attribute(DICT, 'dump_path') == "#{base}.sketchup_import.json",
          "house tag #{h.layer.name}, #{st[:before].size} zones, design stored (#{design['room_types'].size} room types), plan files kept"]
       end,
       ->(nxt) do
         changes = { 'walls' => 'sage_paint', 'floor' => 'terrazzo', 'ceiling' => { 'type' => 'flat' }, 'name' => 'Master bedroom',
                     'sources' => { 'walls' => 'user', 'floor' => 'user', 'ceiling' => 'user', 'name' => 'user' } }
         act('house_rebuild_room', { 'room_id' => st[:bed], 'changes' => changes }, 'flow_rebuild_room') do |_d|
           h = House.find
           st[:after] = zone_sigs(h)
           changed = st[:after].keys.select { |k| st[:after][k] != st[:before][k] }
           zone = House.zones(h).find { |z| z.get_attribute(DICT, 'room_id') == st[:bed] }
           names = house_parts(zone).map(&:name)
           ok = changed == [st[:bed]] && st[:after].size == 9 && zone.name == 'Master bedroom' && names.none? { |n| n.start_with?('Cove ceiling') } &&
                JSON.parse(h.get_attribute(DICT, 'design'))['rooms'][st[:bed]]['walls'] == 'sage_paint'
           ok ? nil : "changed zones #{changed}, zone #{zone&.name}, coves #{names.grep(/Cove/)}"
         end.call(nxt)
       end,
       sync('flow_rebuild_render') do
         zone = House.zones(House.find).find { |z| z.get_attribute(DICT, 'room_id') == st[:bed] }
         b = zone.bounds
         eye = Geom::Point3d.new(b.min.x + 450.mm, b.min.y + 450.mm, b.min.z + 1700.mm)
         model.active_view.camera = Sketchup::Camera.new(eye, Geom::Point3d.new(b.max.x - 450.mm, b.max.y - 450.mm, b.min.z + 1500.mm), Z_AXIS, true, 65.0)
         model.active_view.write_image(filename: "#{base}.flow_rebuilt_bedroom.png", width: 1600, height: 1000, antialias: true)
         [true, "render #{File.basename(base)}.flow_rebuilt_bedroom.png"]
       end,
       sync('flow_undo') do
         Sketchup.undo
         h = House.find
         now = zone_sigs(h)
         design = JSON.parse(h.get_attribute(DICT, 'design'))
         [now == st[:before] && design['rooms'] == {}, "after one undo: zones equal the build #{now == st[:before]}, design restored #{design['rooms'] == {}}"]
       end,
       ->(nxt) do # redo the rebuild, then save / close / reopen keeps the room, the design and every other zone
         Sketchup.redo
         st[:redo] = zone_sigs(House.find)
         path = "#{base}.flow.skp"
         model.save(path)
         model.close(true)
         UI.start_timer(2, false) do
           open_model(path)
           UI.start_timer(3, false) do
             safely('flow_reopen', nxt) do
               h = House.find
               d = h && JSON.parse(h.get_attribute(DICT, 'design'))
               check('flow_reopen', st[:redo] == st[:after] && h && zone_sigs(h) == st[:after] && d['rooms'].key?(st[:bed]),
                     "redo equals the rebuild #{st[:redo] == st[:after]}; after reopen zones identical #{h && zone_sigs(h) == st[:after]}, " \
                     "design kept #{d && d['rooms'].keys}")
               nxt.call
             end
           end
         end
       end,
       # AI3 design studio, through the panel actions: concepts, apply one, room ideas, try + keep, restore version 1
       act('house_concepts', {}, 'studio_concepts') { |d| d['concepts'].size == 13 ? nil : "#{d['concepts'].size} concepts" },
       act('house_apply_concept', { 'concept' => 'japandi_calm', 'name' => 'Japandi calm' }, 'studio_apply_concept') do |_d|
         h = House.find
         styles = house_parts(h).filter_map { |g| JSON.parse(g.get_attribute(DICT, 'spec')).fetch('style', nil) rescue nil if g.get_attribute(DICT, 'type') == 'furniture' }
         hist = JSON.parse(h.get_attribute(DICT, 'history')).map { |x| x['label'] }
         styles.uniq == ['japandi'] && styles.size >= 10 && hist == ['Built', 'Concept: Japandi calm'] ? nil : "styles #{styles.tally}, history #{hist}"
       end,
       sync('studio_concept_renders') do
         h = House.find
         ro = model.rendering_options
         Actions::PREVIEW_RENDER.each { |k, v| ro[k] = v }
         shots = House.zones(h).select { |z| %w[Living Master\ bedroom Bedroom Dining].include?(z.name) }.map do |z|
           b = z.bounds
           eye = Geom::Point3d.new(b.min.x + 450.mm, b.min.y + 450.mm, b.min.z + 1650.mm)
           model.active_view.camera = Sketchup::Camera.new(eye, Geom::Point3d.new(b.max.x - 450.mm, b.max.y - 450.mm, b.min.z + 1400.mm), Z_AXIS, true, 65.0)
           f = "#{base}.studio_japandi_#{z.name.downcase.tr(' ', '_')}.png"
           model.active_view.write_image(filename: f, width: 1600, height: 1000, antialias: true)
           File.basename(f)
         end
         [shots.size >= 2, "renders: #{shots.join(', ')}"]
       end,
       ->(nxt) do
         act('house_alternatives', { 'room_id' => st[:bed] }, 'studio_ideas') do |d|
           st[:alts] = d['alternatives']
           st[:alts].size >= 2 && st[:alts].all? { |a| a['differs'].size >= 2 } ? nil : "#{st[:alts].size} alternatives"
         end.call(nxt)
       end,
       ->(nxt) do
         act('house_rebuild_room', { 'room_id' => st[:bed], 'changes' => st[:alts][0]['changes'] }, 'studio_try') { |_d| nil }.call(nxt)
       end,
       ->(nxt) do
         act('house_keep', { 'label' => "#{st[:bed]}: #{st[:alts][0]['name']}" }, 'studio_keep') do |d|
           d['history'].size == 3 ? nil : "history #{d['history'].map { |x| x['label'] }}"
         end.call(nxt)
       end,
       ->(nxt) do
         act('house_restore', { 'index' => 0 }, 'studio_restore_first') do |_d|
           h = House.find
           same = zone_sigs(h) == st[:before]
           hist = JSON.parse(h.get_attribute(DICT, 'history')).map { |x| x['label'] }
           same && hist.size == 4 && hist.last == 'Restored: Built' ? nil : "zones equal the first build #{same}; history #{hist}"
         end.call(nxt)
       end,
       ->(nxt) do # Stage 2: plain-language instruction; the unknown clause is reported, not guessed
         text = "dark parquet floor in #{st[:bed]}; cove ceiling in the bathrooms; build me a pool"
         act('house_instruct', { 'text' => text }, 'studio_instruct') do |d|
           design = JSON.parse(House.find.get_attribute(DICT, 'design'))
           floor = design.dig('rooms', st[:bed], 'floor')
           talk = JSON.parse(House.find.get_attribute(DICT, 'conversation') || '[]') # AI4b: the turn is kept for follow-ups
           d['applied'].size == 2 && d['not_understood'] == ['build me a pool'] && floor == 'parquet_dark' && talk.size == 1 &&
             design.dig('room_types', 'bathroom', 'ceiling', 'type') == 'cove' ? nil : "applied #{d['applied']}; not understood #{d['not_understood']}; floor #{floor}; turns #{talk.size}"
         end.call(nxt)
       end,
       act('house_reference', { 'image_path' => "#{base}.studio_japandi_living.png" }, 'studio_reference') do |d| # Stage 2: photo colours
         share = d['palette'].sum { |c| c['share'] }
         d['palette'].size.between?(2, 5) && (share - 1).abs < 0.02 && d['concepts'].size == 13 ? nil : "palette #{d['palette']}"
       end,
       act('house_apply_concept', { 'concept' => 'modern_luxury', 'name' => 'Modern luxury' }, 'studio_luxury') { |_d| nil },
       sync('studio_luxury_renders') do # the ambientCG materials in place: walnut panelling, marble, dark parquet
         h = House.find
         used = house_parts(h).flat_map { |g| house_tree(g.entities).map { |e, _| e.material&.name } + [g.material&.name] }.compact.uniq
         want = ['AI Walnut Wall Panelling', 'AI Beige Marble', 'AI Dark Parquet', 'AI Black Marble']
         shots = House.zones(h).select { |z| %w[Living Bathroom Master\ bedroom].include?(z.name) }.map do |z|
           b = z.bounds
           eye = Geom::Point3d.new(b.min.x + 400.mm, b.min.y + 400.mm, b.min.z + 1650.mm)
           model.active_view.camera = Sketchup::Camera.new(eye, Geom::Point3d.new(b.max.x - 400.mm, b.max.y - 400.mm, b.min.z + 1300.mm), Z_AXIS, true, 70.0)
           f = "#{base}.studio_luxury_#{z.name.downcase.tr(' ', '_')}.png"
           model.active_view.write_image(filename: f, width: 1600, height: 1000, antialias: true)
           File.basename(f)
         end
         [(want - used).empty? && shots.size >= 2, "materials in use #{want - used == [] ? 'all four' : "missing #{want - used}"}; renders #{shots.join(', ')}"]
       end,
       ->(nxt) do # AI5: a furniture photo read by the local vision model and built (skipped if no vision model is installed)
         photo = File.join(OUT_DIR, 'model_check', 'sofa__modern_fabric_sofa_3_seater.png')
         unless File.file?(photo)
           check('ai_reference_furniture', true, 'skipped: no sofa photo from the model check (run -Models first)')
           next nxt.call
         end

         Actions::PUBLIC['ai_reference'].call('image_path' => photo, 'kind' => 'furniture') do |ok, text, d|
           built = ok && d && d['spec'] && model.selection.first
           check('ai_reference_furniture', ok && d['spec']['template'] == 'sofa_straight' && built && built.valid?,
                 "#{text.to_s[0, 300]}; spec #{d && d['spec'] && d['spec']['params']}")
           nxt.call
         end
       end,
       sync('model_library') do # the owner's model library: a temp folder with one sofa saved from a definition
         dir = File.join(OUT_DIR, 'selftest_models')
         ENV['ARCHITECT_AI_MODELS'] = dir
         Models.setup
         defn = model.definitions.add('Selftest sofa model')
         face = defn.entities.add_face([0, 0, 0], [2000.mm, 0, 0], [2000.mm, 900.mm, 0], [0, 900.mm, 0])
         face.pushpull(face.normal.z.positive? ? 800.mm : -800.mm)
         file = File.join(dir, 'sofa', 'selftest_sofa.skp')
         File.delete(file) if File.file?(file)
         defn.save_as(file)
         list = Models.catalog
         m = list.first || {}
         [list.size == 1 && m['kind'] == 'sofa' && (m['w'] - 2000).abs <= 2 && (m['d'] - 900).abs <= 2 && (m['h'] - 800).abs <= 2,
          "indexed #{list.size} model(s): #{m['kind']} #{m['w']} x #{m['d']} x #{m['h']} mm in #{Models.root}"]
       end,
       act('ai_plan', { 'brief' => { 'bhk' => 2, 'carpet_sqft' => 1400, 'floors' => 1, 'rooms' => [], 'must_have' => ['walk-in wardrobe'],
                                     'avoid' => [], 'unclear' => [] } }, 'ai_draft_plan') do |d| # AI4c: brief -> plan -> house (no model)
         types = d['rooms'].map { |r| r['type'] }
         placed = house_parts(House.find).sum { |g| house_tree(g.entities).count { |e, _| e.get_attribute(DICT, 'role') == 'library model' } }
         ENV.delete('ARCHITECT_AI_MODELS')
         hard_ok(d) && types.count('bedroom') == 2 && types.include?('kitchen') && placed >= 1 &&
           File.file?(File.join(d['folder'], 'plan.sketchup_import.json')) ? nil : "checks #{d['report']['checks_passed']}/#{d['report']['checks']}; types #{types.tally}; library models placed #{placed}"
       end] + ai4_steps + ai5_steps + ai6_steps + ai7_steps + ai8_steps + ai9_steps + ai10_steps + ai12_13_steps
    end

    # AI5 in SketchUp, with the local vision model (skipped when none is installed): a bedroom selected in the house,
    # two reference pictures (the project's own renders), "ceiling from the first, walls from the second", three
    # alternatives, B built in that room only, the assistant (luxurious; the same design in the other bedrooms), undo,
    # a furniture photo asking for its sizes, then built and saved to a temporary model library.
    def self.ai5_steps
      st = {}
      shots = OUT_DIR # the repository's tmp folder (the runner's result file lives there)
      refs = [File.join(shots, 'premium_3bhk', 'plan.view_apartment_living.png'), File.join(shots, 'premium_3bhk', 'plan.view_apartment_bedroom.png')]
      sofa = File.join(shots, 'model_check', 'sofa__modern_fabric_sofa_3_seater.png')
      sofa = nil unless File.file?(sofa)
      vision = lambda do |nxt, name|
        check(name, true, 'skipped: no reference renders or vision model')
        nxt.call
      end
      [
        ->(nxt) do
          next vision.call(nxt, 'ai5_select_room') unless refs.all? { |f| File.file?(f) }

          house = House.find
          zone = House.zones(house).find { |z| (House.read(house, 'rooms', []).find { |r| r['id'] == z.get_attribute(DICT, 'room_id') } || {})['type'] == 'bedroom' }
          model.selection.clear
          model.selection.add(zone) if zone
          Actions::PUBLIC['ai_design_status'].call({}) do |ok, text, d|
            st['room'] = d && d['context'] && d['context']['room']
            check('ai5_select_room', ok && st['room'] && st['room']['type'] == 'bedroom', text)
            nxt.call
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_add_references') unless st['room']

          Actions::PUBLIC['ai_design_clear'].call({}) do
            Actions::PUBLIC['ai_design_add_ref'].call('image_path' => refs[0]) do
              Actions::PUBLIC['ai_design_add_ref'].call('image_path' => refs[1]) do |ok, text, d|
                check('ai5_add_references', ok && d['references'].size == 2, text)
                nxt.call
              end
            end
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_reference_roles_and_crop') unless st['room']

          Actions::PUBLIC['ai_design_set_ref'].call('index' => 2, 'roles' => %w[walls palette], 'crop' => 'left') do |ok, text, d|
            ref = d && d['references'] && d['references'][1]
            img = ref && File.file?(ref['path']) ? Sketchup::ImageRep.new(ref['path']) : nil
            src = Sketchup::ImageRep.new(refs[1])
            fine = ok && img && ref['roles'] == %w[walls palette] && (img.width - [[(src.width * 0.5).round, 32].max, 768].min).abs <= 1
            check('ai5_reference_roles_and_crop', fine, "#{text} | crop #{img && "#{img.width} x #{img.height}"} from #{src.width} x #{src.height}")
            nxt.call
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_alternatives') unless st['room']

          Actions::PUBLIC['ai_design_run'].call('text' => 'take the ceiling from the first image and the walls from the second') do |ok, text, d|
            st['alts'] = d && d['alternatives']
            fine = ok && st['alts'].size == 3 && st['alts'].all? { |a| (a['design']['rooms'] || {}).keys - [st['room']['id']] == [] } &&
                   d['images'].size == 2 && d.key?('questions') && d.key?('assumptions')
            st['missing'] = d && d['missing_pieces']
            check('ai5_alternatives', fine, "#{text} | #{st['alts'] && st['alts'].map { |a| "#{a['key']}: #{a['changes'].keys.join('/')}" }.join('; ')}")
            nxt.call
          end
        end,
        ->(nxt) do
          alt = (st['alts'] || []).find { |a| a['key'] == 'B' && !a['changes'].empty? } || (st['alts'] || []).find { |a| !a['changes'].empty? }
          next vision.call(nxt, 'ai5_build_alternative') unless alt

          before = House.zones(House.find).reject { |z| z.get_attribute(DICT, 'room_id') == st['room']['id'] }.map(&:entityID).sort
          Actions::PUBLIC['ai_design_apply'].call('key' => alt['key']) do |ok, text, _d|
            after = House.zones(House.find).reject { |z| z.get_attribute(DICT, 'room_id') == st['room']['id'] }.map(&:entityID).sort
            mem = House.read(House.find, 'ai_memory', {})
            check('ai5_build_alternative', ok && before == after && mem.dig('rooms', st['room']['id']),
                  "#{text} | other rooms untouched: #{before == after}")
            nxt.call
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_assistant_luxurious') unless st['alts']

          Actions::PUBLIC['ai_design_chat'].call('message' => 'make this more luxurious') do |ok, text, d|
            check('ai5_assistant_luxurious', ok && d && d['alternatives'] && d['alternatives'].size == 3, text)
            nxt.call
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_assistant_same_in_other_bedrooms') unless st['alts']

          Actions::PUBLIC['ai_design_chat'].call('message' => 'use the same design in the other bedrooms') do |ok, text, _d|
            house = House.find
            design = House.read(house, 'design', {})
            src = House.read(house, 'ai_memory', {}).dig('rooms', st['room']['id'], 'changes') || {}
            others = House.read(house, 'rooms', []).select { |r| r['type'] == 'bedroom' && r['id'] != st['room']['id'] }
            same = others.all? { |r| src.all? { |k, v| (design.dig('rooms', r['id']) || {})[k] == v } }
            check('ai5_assistant_same_in_other_bedrooms', ok && !others.empty? && same, "#{text} | #{others.size} other bedroom(s) match: #{same}")
            nxt.call
          end
        end,
        sync('ai5_undo') do
          Sketchup.undo
          [House.find && true, 'undo after the assistant edit']
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_furniture_asks_sizes') unless sofa

          Actions::PUBLIC['ai_furniture_photo'].call('image_path' => sofa) do |ok, text, d|
            st['needs'] = d && d['needs']
            check('ai5_furniture_asks_sizes', ok && d['ask'] && !d['needs'].empty? && d['needs'].all? { |n| n['why'].include?('not measurable') }, text)
            nxt.call
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_furniture_built_and_saved') unless st['needs']

          lib = File.join(Dir.tmpdir, "ai5_library_#{Process.pid}")
          ENV['ARCHITECT_AI_MODELS'] = lib
          dims = st['needs'].to_h { |n| [n['key'], n['suggested'] || (n['kind'] == 'length' ? 900 : 3)] }
          dims['width'] = 1900 if dims.key?('width')
          Actions::PUBLIC['ai_furniture_photo'].call('image_path' => sofa, 'dims' => dims, 'save' => true) do |ok, text, d|
            ENV.delete('ARCHITECT_AI_MODELS')
            saved = d && d['saved'] && File.file?(d['saved'])
            size = d && d['size_mm']
            check('ai5_furniture_built_and_saved', ok && saved && (!dims.key?('width') || (size && (size[0] - 1900).abs <= 5)),
                  "#{text} | size #{size}, saved #{d && d['saved']}")
            st['piece'] = ok
            nxt.call
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_restyle_selected_piece') unless st['piece']

          before = model.selection.first&.bounds&.width
          Actions::PUBLIC['ai_restyle_piece'].call('image_path' => sofa) do |ok, text, _d|
            after = model.selection.first&.bounds&.width
            check('ai5_restyle_selected_piece', ok && before && after && (before - after).abs < 5.mm, "#{text} | width kept: #{before&.to_mm&.round} -> #{after&.to_mm&.round}")
            nxt.call
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_piece_sheet') unless st['piece']

          pages = model.pages.size
          Actions::PUBLIC['ai_piece_sheet'].call({}) do |ok, text, d|
            check('ai5_piece_sheet', ok && model.pages.size == pages + 4 && d && File.file?(d['csv']) && d['parts'].size >= 5, text)
            nxt.call
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_assistant_explain') unless st['alts']

          Actions::PUBLIC['ai_design_chat'].call('message' => 'why this design?') do |ok, text, d|
            check('ai5_assistant_explain', ok && d && (d['lines'] || []).any? { |l| l.include?('from image') }, text)
            nxt.call
          end
        end,
        ->(nxt) do
          next vision.call(nxt, 'ai5_assistant_consistency') unless st['alts']

          Actions::PUBLIC['ai_design_chat'].call('message' => 'check the house for consistency') do |ok, text, d|
            check('ai5_assistant_consistency', ok && d && d['lines'].is_a?(Array) && !d['lines'].empty?, text)
            nxt.call
          end
        end,
        sync('ai5_context_menu') do
          [AIDesign.respond_to?(:open_from_selection), 'right-click entry: ARCHITECT AI: Design from reference images']
        end
      ]
    end

    # AI6 in SketchUp, on the duplex the AI4 steps built: the project record (rooms, relations, rooms over rooms) saved
    # as project.json; recommendations; the budget (quantities, nothing priced without rates; a grade applied and
    # undone); a wall carrying the first floor refused; a furniture-only edit rebuilding only its room.
    def self.ai6_steps
      st = {}
      [
        act('project_record', {}, 'ai6_project_record') do |d|
          st['rec'] = d
          rel = d['record']['relations'] || {}
          File.file?(d['file']) && d['record']['project']['floors'] == 2 && rel['shared_walls'].to_a.size > 10 && rel['stacked'].to_a.size.positive? &&
            d['record']['architecture']['plan_room'].size >= 10 && d['recommendations'].is_a?(Array) ? nil :
            "floors #{d['record']['project']['floors']}, shared walls #{rel['shared_walls'].to_a.size}, matched rooms #{d['record']['architecture']['plan_room'].size}"
        end,
        act('project_budget', {}, 'ai6_budget_quantities') do |d|
          q = d['quantities']
          q.size >= 10 && q.sum { |x| x['floor_m2'] } > 50 && d['estimate']['lines'].empty? && File.file?(d['rates_path']) ? nil :
            "#{q.size} rooms, #{d['estimate']['lines'].size} priced lines (want none without rates)"
        end,
        act('project_budget', { 'compare' => %w[economy luxury] }, 'ai6_budget_compare') do |d|
          d['compare'] && d['compare']['changes'].size.positive? ? nil : 'no differences between economy and luxury'
        end,
        act('project_budget', { 'tier' => 'premium', 'apply' => true }, 'ai6_budget_apply_grade') do |_d|
          House.find.get_attribute(DICT, 'budget_tier') == 'premium' ? nil : 'grade not recorded on the house'
        end,
        sync('ai6_budget_undo') do
          Sketchup.undo
          [House.find.get_attribute(DICT, 'budget_tier') != 'premium', "after undo the grade is #{House.find.get_attribute(DICT, 'budget_tier').inspect}"]
        end,
        ->(nxt) do
          Actions::PUBLIC['plan_edit'].call('text' => 'make the living room bigger') do |ok, text, _d|
            check('ai6_wall_carrying_upper_floor_refused', !ok && text.include?('lines up with a wall'), text)
            nxt.call
          end
        end,
        ->(nxt) do
          Actions::PUBLIC['plan_edit'].call('text' => 'rotate the dining table 90') do |ok, text, d|
            unless ok && d && d['furniture_only']
              check('ai6_partial_rebuild', false, "edit: #{text}")
              next nxt.call
            end
            others = House.zones(House.find).map(&:entityID)
            Actions::PUBLIC['plan_use'].call('folder' => d['folder'], 'label' => 'Rotate the table (self-test)', 'partial' => d['changed_rects']) do |ok2, text2, d2|
              kept = (House.zones(House.find).map(&:entityID) & others).size
              check('ai6_partial_rebuild', ok2 && d2 && d2['partial'] && kept == others.size - d2['partial'].size,
                    "#{text2} | zones kept #{kept} of #{others.size}")
              nxt.call
            end
          end
        end
      ]
    end

    # AI7-M1 in SketchUp: a walnut slatted ceiling and exposed beams by plain instruction, then a picture from inside
    # each room looking up (tmp/ai7_review) for the visual review.
    def self.ai7_steps
      st = {}
      [
        ->(nxt) do
          house = House.find
          rooms = House.read(house, 'rooms', [])
          liv = rooms.find { |r| r['type'] == 'living' }
          bed = rooms.find { |r| r['type'] == 'bedroom' }
          unless liv && bed
            check('ai7_ceiling_features', false, 'no living room or bedroom in the house')
            next nxt.call
          end
          st['rooms'] = [liv['id'], bed['id']]
          Actions::PUBLIC['house_instruct'].call('text' => "walnut slatted ceiling in #{liv['id']}; exposed beams in #{bed['id']}") do |ok, msg, _d|
            n = named_parts(/\ACeiling (slats|beams)/)
            check('ai7_ceiling_features', ok && n >= 2, "#{msg} | feature groups #{n}")
            nxt.call
          end
        end,
        sync('ai7_ceiling_pictures') do
          house = House.find
          shots = []
          (st['rooms'] || []).each do |rid|
            z = House.zones(house).find { |zz| zz.get_attribute(DICT, 'room_id') == rid } or next
            b = AIDesign.world_box(house, z)
            c = b.center
            eye = Geom::Point3d.new(b.min.x + b.width * 0.12, b.min.y + b.height * 0.12, b.min.z + 1400.mm)
            target = Geom::Point3d.new(c.x + b.width * 0.15, c.y + b.height * 0.15, b.min.z + 2900.mm)
            model.active_view.camera = Sketchup::Camera.new(eye, target, Z_AXIS, true, 80)
            f = File.join(OUT_DIR, 'ai7_review', "ceiling_#{rid}.png")
            FileUtils.mkdir_p(File.dirname(f))
            model.active_view.write_image(filename: f, width: 1600, height: 1000, antialias: true)
            shots << f if File.file?(f)
          end
          [shots.size == 2, shots.join(', ')]
        end,
        # AI7-M2: a herringbone floor by plain instruction: every plank its own piece, then a picture looking down
        ->(nxt) do
          rid = (st['rooms'] || []).first
          unless rid
            check('ai7_herringbone_floor', false, 'no living room')
            next nxt.call
          end
          Actions::PUBLIC['house_instruct'].call('text' => "herringbone floor in #{rid}") do |ok, msg, _d|
            n = named_parts(/\APlank \d+\z/)
            check('ai7_herringbone_floor', ok && n > 100, "#{msg} | planks #{n}")
            nxt.call
          end
        end,
        sync('ai7_herringbone_picture') do
          house = House.find
          rid = (st['rooms'] || []).first
          z = rid && House.zones(house).find { |zz| zz.get_attribute(DICT, 'room_id') == rid }
          next [false, 'room zone not found'] unless z
          b = AIDesign.world_box(house, z)
          c = b.center
          eye = Geom::Point3d.new(b.min.x + b.width * 0.1, b.min.y + b.height * 0.1, b.min.z + 1700.mm)
          model.active_view.camera = Sketchup::Camera.new(eye, Geom::Point3d.new(c.x, c.y, b.min.z), Z_AXIS, true, 75)
          f = File.join(OUT_DIR, 'ai7_review', "floor_#{rid}.png")
          FileUtils.mkdir_p(File.dirname(f))
          model.active_view.write_image(filename: f, width: 1600, height: 1000, antialias: true)
          [File.file?(f), f]
        end,
        # AI7-M3: glass and timber partitions by plan edit, built, then pictured from both rooms and on their own
        ->(nxt) do
          # the slatted screen goes into an existing open passage of the ground floor (its wall is already out);
          # replacing a wall that carries the floor above must stay refused (the stacking guard)
          pl = JSON.parse(File.read(File.join(House.find.get_attribute(DICT, 'plan_folder').to_s, 'plan.json'))) rescue {}
          fl = (pl['floors'] || [])[0] || {}
          rooms = (fl['plan'] || {})['rooms'] || {}
          pa = ((fl['plan'] || {})['passages'] || []).find do |q|  # long enough for slats beside a 850 mm walkway
            rooms[q[0]] && rooms[q[1]] && !%w[DIN KIT].include?(q[0]) && (q[4] - q[2]).abs + (q[5] - q[3]).abs >= 1800 &&
              [rooms[q[0]][0], rooms[q[1]][0]].none? { |n| n =~ /stair|lift|landing|corridor/i }
          end
          # The glass partition goes where the structure allows it: the dining-kitchen wall first, then every other
          # ground-floor wall with a door between two dry rooms. A wall that carries (or stands on) a wall of the other
          # floor must be refused by the stacking guard, never built; which wall is free depends on the drafted plan.
          dry = ->(k) { rooms[k] && rooms[k][0] !~ /stair|lift|bath|toilet|wc|powder|shaft/i }
          # ... and where every wall is stacked (a duplex whose floors line up), the glass goes into an open passage:
          # no wall is taken out there (the last candidate is the slatted screen's own passage, the screen then left out)
          open_ways = ((fl['plan'] || {})['passages'] || []).select { |q| dry.call(q[0]) && dry.call(q[1]) && (q[4] - q[2]).abs + (q[5] - q[3]).abs >= 1500 }
          pairs = [['the dining', 'the kitchen']] +
                  ((fl['plan'] || {})['doors'] || []).select { |q| q[1] != 'OUT' && dry.call(q[1]) && dry.call(q[2]) }.map { |q| [q[1], q[2]] }.first(4) +
                  open_ways.reject { |q| pa && q[0, 2] == pa[0, 2] }.map { |q| [q[0], q[1]] }.first(3) + (pa ? [[pa[0], pa[1], :own]] : [])
          want = pa ? 2 : 1
          refusals = []
          try = lambda do |i|
            a, b, own = pairs[i]
            want = 1 if own
            text = "black fluted glass partition with a sliding door between #{a} and #{b}" +
                   (pa && !own ? "; walnut slatted screen with a walkway between #{pa[0]} and #{pa[1]}" : '') +
                   (own ? '' : '; walnut slatted screen between the living room and the dining')
            Actions::PUBLIC['plan_edit'].call('text' => text) do |ok, msg, d|
              refusals.concat((d && d['refused']) || [])
              glass = ok && d && d['applied'].any? { |x| x.to_s =~ /glass/i }
              if (glass && d['applied'].size == want) || i + 1 >= pairs.size
                st['pe'] = d
                # never built on a stacked wall: every stacked candidate tried was refused with the reason
                guard = refusals.none? { |r| r['why'].to_s =~ /floor above|floor below|First floor|Ground floor/ } || refusals.any? { |r| r['why'].to_s =~ /breaks the structure/ }
                check('ai7_partition_edit', glass && d['applied'].size == want && guard,
                      "#{msg.to_s[0, 400]} | wall #{a} / #{b} (candidate #{i + 1} of #{pairs.size}) | stacked walls refused: #{refusals.count { |r| r['why'].to_s =~ /breaks the structure/ }}")
                nxt.call
              else
                try.call(i + 1)
              end
            end
          end
          try.call(0)
        end,
        ->(nxt) do
          folder = st['pe'] && st['pe']['folder']
          unless folder && !st['pe']['applied'].empty?
            check('ai7_partition_build', false, 'no edited plan version')
            next nxt.call
          end
          Actions::PUBLIC['plan_use'].call('folder' => folder, 'label' => 'Partitions (self-test)') do |ok, msg, _d|
            parts = house_parts(House.find).select { |g| g.name.to_s.start_with?('Partition ') }
            leaves = parts.sum { |g| house_tree(g.entities).count { |e, _| e.respond_to?(:name) && e.name == 'Door leaf' } }
            panes = parts.sum { |g| house_tree(g.entities).count { |e, _| e.respond_to?(:name) && e.name.to_s =~ /\APane \d/ } }
            slats = parts.sum { |g| house_tree(g.entities).count { |e, _| e.respond_to?(:name) && e.name.to_s =~ /\ASlat \d/ } }
            fluted = parts.any? { |g| house_tree(g.entities).any? { |e, _| e.respond_to?(:material) && e.material&.display_name.to_s =~ /Fluted/ } } ||
                     model.materials.any? { |m| m.display_name =~ /Fluted/ }
            st['partitions'] = parts
            # CI-016: the living room's herringbone (set by its old id) follows it to its new id after the rebuild
            types = House.read(House.find, 'rooms', []).to_h { |r| [r['id'], r['type']] }
            hb = (House.read(House.find, 'design', {})['rooms'] || {}).select { |_, v| v['floor_pattern'] == 'herringbone' }.keys
            liv = hb.find { |k| types[k] == 'living' }  # (an AI5 reference photo may have put herringbone in other rooms too)
            kept = !liv.nil?
            check('ai7_partition_build', ok && parts.size == st['pe']['applied'].size && leaves == 1 && panes >= 2 && (parts.size < 2 || slats >= 5) && fluted && kept,
                  "#{msg[0, 120]} | partitions #{parts.size}, sliding leaves #{leaves}, panes #{panes}, slats #{slats}, fluted glass #{fluted}; "                   "living room #{liv} kept its herringbone: #{kept}")
            nxt.call
          end
        end,
        sync('ai7_partition_pictures') do
          parts = (st['partitions'] || []).select(&:valid?)
          next [false, 'no partitions built'] if parts.empty?
          dir = File.join(OUT_DIR, 'ai7_review')
          FileUtils.mkdir_p(dir)
          shots = []
          parts.each do |pg|
            b = AIDesign.world_box(House.find, pg)
            c = b.center
            n = b.width < b.height ? Geom::Vector3d.new(1, 0, 0) : Geom::Vector3d.new(0, 1, 0)  # across the screen
            tag = pg.name.split.last
            [1, -1].each do |s|  # from each room, at eye height
              eye = Geom::Point3d.new(c.x + n.x * s * 2600.mm, c.y + n.y * s * 2600.mm, b.min.z + 1550.mm)
              model.active_view.camera = Sketchup::Camera.new(eye, Geom::Point3d.new(c.x, c.y, b.min.z + 1150.mm), Z_AXIS, true, 75)
              f = File.join(dir, "partition_#{tag}_#{s.positive? ? 'a' : 'b'}.png")
              model.active_view.write_image(filename: f, width: 1600, height: 1000, antialias: true)
              shots << f
            end
            hidden = house_parts(House.find).reject { |g| g == pg || g.hidden? }
            hidden.each { |g| g.hidden = true }
            r = [b.diagonal / 2, 600.mm].max
            shoot(File.join(dir, "partition_#{tag}_detail.png"), c, r, [n.x + 0.6, n.y + 0.6, 0.35], true)
            shoot(File.join(dir, "partition_#{tag}_top.png"), c, r, [0, 0, 1], false)
            shots += %w[detail top].map { |k| File.join(dir, "partition_#{tag}_#{k}.png") }
            hidden.each { |g| g.hidden = false if g.valid? }
          end
          shots = shots.select { |f| File.file?(f) }
          [shots.size == parts.size * 4, shots.join(', ')]
        end,
        # AI7-M4: a chevron floor with a walnut border, herringbone on the landing over the stair well, passage floors
        ->(nxt) do
          # room ids are renumbered when the plan is rebuilt (CI-016): find the living room again
          rid = st['liv'] = (House.read(House.find, 'rooms', []).select { |r| r['type'] == 'living' }.min_by { |r| r['id'].start_with?('G') ? 0 : 1 } || {})['id']
          Actions::PUBLIC['house_instruct'].call('text' => "chevron floor with a 250 mm walnut border in #{rid}; herringbone floor in the landing") do |ok, msg, _d|
            borders = named_parts(/\ABorder \d+\z/)
            planks = named_parts(/\APlank \d+\z/)
            gaps = house_parts(House.find).count { |g| g.name.to_s.start_with?('Floor transition') }
            check('ai7_floor_patterns', ok && borders >= 4 && planks > 300 && gaps >= 1, "#{msg[0, 160]} | border pieces #{borders}, planks #{planks}, passage floors #{gaps}")
            nxt.call
          end
        end,
        sync('ai7_floor_pictures') do
          house = House.find
          dir = File.join(OUT_DIR, 'ai7_review')
          shots = []
          rid = st['liv']
          z = rid && House.zones(house).find { |zz| zz.get_attribute(DICT, 'room_id') == rid }
          if z
            b = AIDesign.world_box(house, z)
            eye = Geom::Point3d.new(b.min.x + b.width * 0.08, b.min.y + b.height * 0.08, b.min.z + 1800.mm)
            model.active_view.camera = Sketchup::Camera.new(eye, Geom::Point3d.new(b.center.x, b.center.y, b.min.z), Z_AXIS, true, 75)
            shots << File.join(dir, "floor_chevron_#{rid}.png")
            model.active_view.write_image(filename: shots[-1], width: 1600, height: 1000, antialias: true)
          end
          tr = house_parts(house).find { |g| g.name.to_s.start_with?('Floor transition') }
          # the upper floor round the stair well: its landing, else its hall or corridor (the drafted plan names them)
          firsts = house_parts(house).select { |g| g.name.to_s =~ /\AFloor finish - First / }
          well = firsts.find { |g| g.name.to_s =~ /landing/i } || firsts.find { |g| g.name.to_s =~ /hall|corridor|lobby/i } || firsts.first
          [[tr, 'floor_transition', [0, 0, 1]], [well, 'floor_well_top', [0, 0, 1]]].each do |g, name, way|
            next unless g
            keep = name == 'floor_well_top' ? ->(h) { h == g } : ->(h) { h.name.to_s.start_with?('Floor') }  # the floors only
            hidden = house_parts(house).reject { |h| keep.call(h) || h.hidden? }
            hidden.each { |h| h.hidden = true }
            bb = AIDesign.world_box(house, g)
            shoot(File.join(dir, "#{name}.png"), bb.center, [bb.diagonal / 2, name == 'floor_well_top' ? 900.mm : 1500.mm].max, way, false)
            shots << File.join(dir, "#{name}.png")
            hidden.each { |h| h.hidden = false if h.valid? }
          end
          shots = shots.select { |f| File.file?(f) }
          [shots.size == 3, shots.join(', ')]
        end,
        # AI7-M5: one wall in its own finish and dado / picture rails, by plain instruction, then pictured
        ->(nxt) do
          rid = st['liv']
          Actions::PUBLIC['house_instruct'].call('text' => "walnut feature wall in #{rid}; dado rail and picture rail in #{rid}") do |ok, msg, _d|
            rails = named_parts(/\A(Dado|Picture) rail \d+\z/)
            walnut = house_parts(House.find).select { |g| g.name.to_s.start_with?('Wall finish') }.any? do |g|  # the finish sits on the faces
              house_tree(g.entities).any? { |e, _| [e.material, *e.definition.entities.grep(Sketchup::Face).map(&:material)].compact.any? { |m| m.display_name =~ /Walnut/ } }
            end
            check('ai7_walls', ok && rails >= 4 && walnut, "#{msg[0, 160]} | rail pieces #{rails}, walnut feature wall #{walnut}")
            nxt.call
          end
        end,
        sync('ai7_walls_pictures') do
          house = House.find
          dir = File.join(OUT_DIR, 'ai7_review')
          z = House.zones(house).find { |zz| zz.get_attribute(DICT, 'room_id') == st['liv'] }
          next [false, 'living room zone not found'] unless z
          b = AIDesign.world_box(house, z)
          shots = []
          [[0.1, 0.1], [0.9, 0.9]].each_with_index do |(fx, fy), k|  # from two opposite corners, at eye height
            eye = Geom::Point3d.new(b.min.x + b.width * fx, b.min.y + b.height * fy, b.min.z + 1500.mm)
            model.active_view.camera = Sketchup::Camera.new(eye, Geom::Point3d.new(b.center.x, b.center.y, b.min.z + 1300.mm), Z_AXIS, true, 80)
            shots << File.join(dir, "walls_#{st['liv']}_#{k + 1}.png")
            model.active_view.write_image(filename: shots[-1], width: 1600, height: 1000, antialias: true)
          end
          shots = shots.select { |f| File.file?(f) }
          [shots.size == 2, shots.join(', ')]
        end,
        # AI7-M6: the stair turned into an L with a quarter landing by plan edit, built, checked and pictured
        ->(nxt) do
          Actions::PUBLIC['plan_edit'].call('text' => 'make the stair L-shaped') do |ok, msg, d|
            st['stair_pe'] = d
            fine = ok && d && d['applied'].size == 1
            unless fine
              check('ai7_stair_l', false, "#{msg} | #{d && (d['refused'] + d['questions'].to_a).inspect[0, 300]}")
              next nxt.call
            end
            Actions::PUBLIC['plan_use'].call('folder' => d['folder'], 'label' => 'L stair (self-test)') do |ok2, msg2, _d2|
              stair = house_parts(House.find).find { |g| g.name.to_s.start_with?('Staircase (L') }
              info = House.read(House.find, 'stairs', {})
              rules = (info['rules'] || []).map { |c| "#{c['id']} #{c['pass'] ? 'ok' : 'FAIL'}" }
              treads = stair ? house_tree(stair.entities).count { |e, _| e.respond_to?(:name) && e.name.to_s =~ /\ATread \d/ } : 0
              st['stair'] = stair
              check('ai7_stair_l', ok2 && stair && info['type'] == 'L' && treads >= 10 && (info['rules'] || []).all? { |c| c['pass'] },
                    "#{msg2[0, 100]} | treads #{treads}, #{info['risers']} risers of #{info['riser_mm']} mm, going #{info['going_mm']} mm; #{rules.join(', ')}")
              nxt.call
            end
          end
        end,
        sync('ai7_stair_pictures') do
          stair = st['stair']
          next [false, 'no L stair built'] unless stair&.valid?
          house = House.find
          dir = File.join(OUT_DIR, 'ai7_review')
          b = AIDesign.world_box(house, stair)
          c = b.center
          eye = Geom::Point3d.new(b.max.x - 250.mm, b.min.y + 250.mm, b.min.z + 1600.mm)  # inside the stair room's corner, at eye height
          model.active_view.camera = Sketchup::Camera.new(eye, Geom::Point3d.new(c.x, c.y, b.min.z + 1300.mm), Z_AXIS, true, 75)
          shots = [File.join(dir, 'stair_l_context.png')]
          model.active_view.write_image(filename: shots[-1], width: 1600, height: 1000, antialias: true)
          hidden = house_parts(house).reject { |g| g == stair || g.hidden? }
          hidden.each { |g| g.hidden = true }
          r = [b.diagonal / 2, 900.mm].max
          shoot(File.join(dir, 'stair_l_detail.png'), c, r, [-0.8, -1.0, 0.7], true)
          shoot(File.join(dir, 'stair_l_top.png'), c, r, [0, 0, 1], false)
          shoot(File.join(dir, 'stair_l_side.png'), c, r, [1, 0, 0.05], false)
          hidden.each { |g| g.hidden = false if g.valid? }
          shots += %w[detail top side].map { |k| File.join(dir, "stair_l_#{k}.png") }
          shots = shots.select { |f| File.file?(f) }
          [shots.size == 4, shots.join(', ')]
        end
      ]
    end

    # AI8 in SketchUp: a wardrobe from the owner's text brief (the sound 4-shutter alternative), placed with its exploded
    # view; pictured from the front, side, top and in perspective (tmp/ai8_review)
    def self.ai8_steps
      st = {}
      text = 'Create a 2400 mm wide, 600 mm deep and 2700 mm high wardrobe with three shutters, two drawers, full-length hanging and adjustable shelves.'
      [
        ->(nxt) do
          Actions::PUBLIC['furniture_brief'].call('text' => text, 'choice' => 1) do |ok, msg, d|
            item = d && model.find_entity_by_persistent_id(d['item'])
            ex = d && model.find_entity_by_persistent_id(d['exploded'])
            st['item'], st['ex'] = item, ex
            movers = item ? house_tree(item.definition.entities).count { |e, _| e.respond_to?(:name) && e.name.to_s =~ /shutter \d \(opening\)/ } : 0
            asked = d && d['questions'].to_a.any? { |q| q.include?('600 mm maximum') }
            check('ai8_furniture_brief', ok && item && ex && movers == 4 && asked && d['alternatives'].size == 3,
                  "#{msg[0, 200]} | shutters that open #{movers}; asked about the shutter width: #{asked}")
            nxt.call
          end
        end,
        sync('ai8_furniture_pictures') do
          item, ex = st['item'], st['ex']
          next [false, 'no wardrobe placed'] unless item&.valid? && ex&.valid?
          dir = File.join(OUT_DIR, 'ai8_review')
          FileUtils.mkdir_p(dir)
          b = item.bounds
          r = b.diagonal / 2
          views = { 'front' => [0, -1, 0.02], 'side' => [1, 0, 0.02], 'top' => [0, 0, 1], 'persp' => [0.8, -1.0, 0.5] }
          views.each { |k, w| shoot(File.join(dir, "wardrobe_#{k}.png"), b.center, r, w, k == 'persp') }
          eb = ex.bounds
          shoot(File.join(dir, 'wardrobe_exploded.png'), eb.center, eb.diagonal / 2, [0.8, -1.0, 0.5], true)
          files = views.keys.map { |k| File.join(dir, "wardrobe_#{k}.png") } + [File.join(dir, 'wardrobe_exploded.png')]
          [files.all? { |f| File.file?(f) }, files.join(', ')]
        end
      ]
    end

    # AI9 in SketchUp: the house's schedules, BOQ, workbook and DXF plans written beside it and checked on reopen
    def self.ai9_steps
      [
        ->(nxt) do
          dir = File.join(OUT_DIR, 'ai9_review', 'flow')
          Actions::PUBLIC['house_documents'].call('dir' => dir) do |ok, msg, d|
            files = d ? d['files'].to_h.keys : []
            plans = files.count { |f| f.end_with?('.dxf') }
            storeys = House.read(House.find, 'storeys', []).size
            check('ai9_documents', ok && plans == storeys && files.include?('boq.csv') && files.include?('schedules.xlsx') &&
                                   files.all? { |f| File.file?(File.join(dir, f)) },
                  "#{msg[0, 200]} | #{plans} plans for #{storeys} storeys; #{files.join(', ')}")
            nxt.call
          end
        end
      ]
    end

    # AI10 in SketchUp: composed scenes (room views, axonometrics, walkthrough), pictured from the scenes themselves
    def self.ai10_steps
      [
        ->(nxt) do
          Actions::PUBLIC['house_scenes'].call({}) do |ok, msg, d|
            ai = model.pages.to_a.select { |pg| pg.name.start_with?('AI - ') }
            storeys = House.read(House.find, 'storeys', []).size
            axo_parallel = ai.select { |pg| pg.name.include?('axonometric') }.all? { |pg| !pg.camera.perspective? }
            check('ai10_scenes', ok && d && d['axonometric'] == storeys && d['walkthrough'] >= 3 && axo_parallel && d['detail'].to_i >= 2 && ai.size == d['room_views'] + d['axonometric'] + d['detail'].to_i + d['walkthrough'],
                  "#{msg} | #{ai.size} AI scenes; axonometrics in parallel projection: #{axo_parallel}")
            nxt.call
          end
        end,
        sync('ai10_scene_pictures') do
          dir = File.join(OUT_DIR, 'ai10_review')
          FileUtils.mkdir_p(dir)
          picks = model.pages.to_a.select { |pg| pg.name =~ /axonometric|Walkthrough 0[1-3]|Detail - / }
          files = picks.map do |pg|
            model.pages.selected_page = pg
            model.active_view.camera = pg.camera
            f = File.join(dir, "#{pg.name.sub('AI - ', '').tr(' ', '_')}.png")
            model.active_view.write_image(filename: f, width: 1600, height: 1000, antialias: true)
            f
          end
          [!files.empty? && files.all? { |f| File.file?(f) }, files.join(', ')]
        end,
        ->(nxt) do  # Interoperability: the AI scenes as a LayOut document, re-opened
          Actions::PUBLIC['house_layout'].call('dir' => File.join(OUT_DIR, 'ai9_review', 'layout')) do |ok, msg, d|
            n = model.pages.to_a.count { |pg| pg.name.start_with?('AI - ') }
            check('interop_layout', ok && d && d['pages'] == [n, 40].min && File.file?(d['path'].to_s), msg)
            nxt.call
          end
        end
      ]
    end

    # AI12 / AI13 in SketchUp: the dashboard (health, projects, this project), then a whole project from a brief:
    # stopped at the approval gate, approved, delivered, the approved plan built here and saved into the delivery folder
    def self.ai12_13_steps
      st = {}
      folder = File.join(OUT_DIR, 'ai12_review', "project_#{Time.now.strftime('%H%M%S')}")
      brief = { 'bhk' => 2, 'carpet_sqft' => 1100, 'rooms' => [], 'must_have' => [], 'avoid' => [], 'unclear' => [] }
      [
        ->(nxt) do
          Actions::PUBLIC['dashboard'].call({}) do |ok, msg, d|
            health = d ? d['health'].to_a : []
            check('ai13_dashboard', ok && health.size >= 8 && d['projects'].to_a.any? && d['current']['rooms'].to_i.positive?,
                  "#{msg} | health #{health.count { |c| c['ok'] }}/#{health.size}, projects #{d && d['projects'].to_a.size}, " \
                  "this project #{d && d['current']['rooms']} rooms, #{d && d['current'].dig('backups', 'plan_versions')} plan versions")
            nxt.call
          end
        end,
        ->(nxt) do  # AI13 navigators: one room on its own, then everything again
          Actions::PUBLIC['navigator'].call({}) do |ok, msg, d|
            floors = d ? d['floors'].to_a : []
            f0 = floors.find { |f| f['rooms'].to_a.size >= 2 }
            unless ok && f0
              check('ai13_navigator', false, "#{msg} | no floor with two rooms")
              next nxt.call
            end
            room = f0['rooms'][0]
            Actions::PUBLIC['navigator_show'].call('floor' => f0['name'], 'room' => room['id']) do |ok2, msg2|
              house = House.find
              storeys = House.storey_groups(house)
              mine = storeys.find { |s| s.name == f0['name'] }
              zs = mine.entities.grep(Sketchup::Group).select { |z| z.get_attribute(DICT, 'type') == 'zone' }
              rooms_z = zs.select { |z| z.get_attribute(DICT, 'room_id') }
              alone = (storeys - [mine]).all?(&:hidden?) && !mine.hidden? && rooms_z.size >= 2 &&
                      rooms_z.all? { |z| z.hidden? == (z.get_attribute(DICT, 'room_id') != room['id']) } &&
                      (zs - rooms_z).none?(&:hidden?)
              Actions::PUBLIC['navigator_show'].call({}) do |ok3, msg3|
                back = storeys.none?(&:hidden?) && storeys.all? { |s| s.entities.grep(Sketchup::Group).none?(&:hidden?) }
                check('ai13_navigator', ok2 && ok3 && alone && back,
                      "#{msg} | #{msg2} (others hidden: #{alone}) | #{msg3} (all shown: #{back})")
                nxt.call
              end
            end
          end
        end,
        ->(nxt) do
          Actions::PUBLIC['project_pipeline'].call('folder' => folder, 'brief' => brief) do |ok, msg, d|
            gated = d && d['tasks'] && d['tasks']['approve'] == 'awaiting approval' && d['options'].to_a.size >= 2
            st['gated'] = gated
            check('ai12_pipeline_gate', ok && gated, "#{msg[0, 160]} | options #{d && d['options'].to_a.map { |o| o['key'] }.join(', ')}")
            nxt.call
          end
        end,
        ->(nxt) do
          Actions::PUBLIC['project_pipeline'].call('folder' => folder, 'brief' => brief, 'approve' => 'best',
                                                   'instructions' => 'walnut feature wall in the living room',
                                                   'furniture' => ['a 1800 mm wide wardrobe with two drawers']) do |ok, msg, d|
            skp = d && d['skp']
            man = d && d['manifest'] && File.file?(d['manifest']) ? JSON.parse(File.read(d['manifest'])) : {}
            check('ai12_pipeline_delivery', ok && skp && File.file?(skp) && man['documents'].to_a.include?('schedules.xlsx') && House.find,
                  "#{msg[0, 200]} | manifest: #{man['documents'].to_a.size} documents, #{man['outstanding_issues'].to_a.size} outstanding issues")
            nxt.call
          end
        end
      ]
    end

    def self.named_parts(pattern)
      house_parts(House.find).sum { |g| (g.name.to_s =~ pattern ? 1 : 0) + house_tree(g.entities).count { |e, _| e.respond_to?(:name) && e.name.to_s =~ pattern } }
    end

    # AI4-1 to AI4-6 in SketchUp: an edit previewed (nothing built), built from its version, undone; a duplex drafted
    # turned east with a lift, its stair and terrace built, another option built.
    def self.ai4_steps
      pe = {}
      [
        ->(nxt) do
          root = House.find.get_attribute(DICT, 'plan_root')
          parts = house_parts(House.find).size
          text = 'make the kitchen bigger; add a balcony to the living room; add a curved bay to the master bedroom; ' \
                 'chamfer the south-west corner of the master bedroom; rotate the dining table 90'
          Actions::PUBLIC['plan_edit'].call('text' => text) do |ok, msg, d|
            pe.merge!(d || {}, 'root' => root)
            same = House.find.get_attribute(DICT, 'plan_folder') == root && house_parts(House.find).size == parts
            pe['balconies'] = named_parts(/\ABalcony \d/) # the drafted plan may already have balconies
            reasoned = d && (d['refused'] || []).all? { |r| !r['why'].to_s.strip.empty? } # what is not done says why
            fine = ok && d && d['applied'].size >= 3 && d['applied'].size + (d['refused'] || []).size >= 5 && reasoned &&
                   d['after_svg_text'].to_s.start_with?('<svg') && same
            check('ai4_plan_edit_preview', fine, "#{msg} | applied #{d && d['applied'].size}; house untouched until built: #{same}")
            nxt.call
          end
        end,
        ->(nxt) do
          unless pe['folder']
            check('ai4_plan_edit_build', false, 'no preview version')
            next nxt.call
          end

          Actions::PUBLIC['plan_use'].call('folder' => pe['folder'], 'label' => 'Plan edit (self-test)') do |ok, msg, _d|
            bal = named_parts(/\ABalcony \d/)
            cur = House.find.get_attribute(DICT, 'plan_folder')
            check('ai4_plan_edit_build', ok && bal >= 1 && File.expand_path(cur) == File.expand_path(pe['folder']), "#{msg} | balconies #{bal}")
            nxt.call
          end
        end,
        sync('ai4_plan_edit_undo') do
          Sketchup.undo
          cur = House.find && House.find.get_attribute(DICT, 'plan_folder')
          bal = named_parts(/\ABalcony \d/)
          [cur && File.expand_path(cur) == File.expand_path(pe['root'].to_s) && bal == pe['balconies'].to_i, "after undo the plan is #{cur}; balconies #{bal} (before the edit #{pe['balconies']})"]
        end,
        act('plan_versions', {}, 'ai4_plan_versions') do |d|
          d['versions'].size >= 4 ? nil : "#{d['versions'].size} versions (want the draft, its options and the edit)"
        end,
        act('ai_plan', { 'brief' => { 'bhk' => 3, 'carpet_sqft' => 2600, 'floors' => 2, 'facing' => 'E', 'rooms' => [], 'must_have' => ['lift'],
                                      'avoid' => [], 'unclear' => [] } }, 'ai4_duplex_east') do |d|
          storeys = JSON.parse(House.find.get_attribute(DICT, 'storeys') || '[]')
          stair = named_parts(/Staircase/)
          rail = named_parts(/\ATerrace railing/)
          pe['options'] = d['options']
          # two or three options, each different (the planner says why when a third is too close to the first)
          # a terrace railing only where the drafted plan has a terrace (an upper floor set back from the one below)
          terraces = (JSON.parse(File.read(File.join(House.find.get_attribute(DICT, 'plan_folder').to_s, 'plan.json')))['terraces'] rescue []) || []
          storeys.size == 2 && stair >= 1 && (terraces.empty? || rail >= 1) && d['options'].size.between?(2, 3) && hard_ok(d) ? nil :
            "storeys #{storeys.size}, stairs #{stair}, terrace railings #{rail}, options #{d['options'].size}, checks #{d['report']['checks_passed']}/#{d['report']['checks']}"
        end,
        ->(nxt) do
          other = (pe['options'] || []).find { |o| o['key'] != (pe['options'] || [])[0]&.fetch('key') } || (pe['options'] || [])[1]
          unless other
            check('ai4_duplex_other_option', false, 'no other option')
            next nxt.call
          end

          Actions::PUBLIC['plan_use'].call('folder' => other['folder'], 'label' => "Option #{other['key']} (self-test)") do |ok, msg, _d|
            check('ai4_duplex_other_option', ok && named_parts(/Staircase/) >= 1, msg)
            nxt.call
          end
        end
      ]
    end

    # A step that never calls nxt (a callback or timer that never arrives, e.g. under heavy machine load) would hang the
    # whole run until the runner's deadline. Each step gets STEP_LIMIT_S: past it the step is recorded as stalled
    # (naming the last finished step) and the run moves on; a late nxt from the stalled step is ignored.
    STEP_LIMIT_S = (ENV['ARCHITECT_AI_STEP_LIMIT'] || 300).to_i

    # W2: door systems, costing, shop sheet, library record and DC attributes on real Studio pieces
    def self.w2_steps
      st = {}
      build = lambda do |name, style, &verify|
        ->(nxt) do
          Actions::PUBLIC['design_furniture'].call('template' => 'wardrobe', 'params' => { 'width' => '1800 mm', 'sections' => W1_SECTIONS, 'door_style' => style }, 'lod' => 2) do |ok, text, d|
            safely(name, nxt) do
              raise text unless ok

              item = Actions.selected_furniture('entity' => d['entity'])
              st[style] = item
              Actions::PUBLIC['furniture_manufacturing'].call('entity' => item.entityID) do |ok2, text2, m|
                safely("#{name}_manufacturing", nxt) do
                  raise text2 unless ok2

                  problems = verify.call(item, m)
                  check(name, problems.empty?, "#{problems.join('; ')} | cost total #{m.dig('cost', 'total')} #{m.dig('cost', 'currency')}, " \
                                               "#{m['parts']} panels, hardware #{m['hardware'].map { |h| "#{h['qty']} x #{h['item']}" }.join(', ')}")
                  nxt.call
                end
              end
            end
          end
        end
      end
      kinds = ->(item) { Actions.shop_parts(item).map { |p| p['kind'] }.tally }
      [
        build.call('w2_shaker_wardrobe', 'shaker') do |item, m|
          k = kinds.call(item)
          dc = item.attribute_dictionary('dynamic_attributes')
          p = []
          p << "no shaker stiles/rails/panels #{k}" unless k['shutter_stile'].to_i.positive? && k['shutter_rail'].to_i.positive? && k['shutter_panel'].to_i.positive?
          p << 'no hinges machined' unless m['hardware'].any? { |h| h['item'].start_with?('Concealed') && h['qty'].positive? }
          p << 'no cost rows' unless m.dig('cost', 'rows').to_a.size >= 3 && m.dig('cost', 'total').to_f.positive?
          p << 'no DC attributes' unless dc && dc['door_style'].to_s == 'shaker' && dc['width_mm'].to_s.include?('1800')
          p << 'no generator version' if item.get_attribute(DICT, 'generator_version').to_s.empty?
          p
        end,
        build.call('w2_sliding_wardrobe', 'sliding') do |_item, m|
          p = []
          p << 'sliding doors got hinges' if m['hardware'].any? { |h| h['item'].start_with?('Concealed') }
          p << 'no sliding track' unless m['hardware'].any? { |h| h['item'].start_with?('Sliding door track') }
          p
        end,
        build.call('w2_glass_wardrobe', 'glass') do |item, m|
          p = []
          p << 'no glass parts' unless kinds.call(item)['glass'].to_i.positive?
          p << 'no glass cost' unless m.dig('cost', 'rows').to_a.any? { |r| r['section'] == 'Glass' }
          p
        end,
        ->(nxt) do
          model.selection.clear
          model.selection.add(st['shaker'])
          Actions::PUBLIC['furniture_shop_sheet'].call('entity' => st['shaker'].entityID) do |ok, text, d|
            safely('w2_shop_sheet', nxt) do
              files = d.is_a?(Hash) ? [d['dxf'], d['pdf'], d['png']].compact : []
              check('w2_shop_sheet', ok && files.size >= 2 && files.all? { |f| File.exist?(f) } && !files.first.upcase.start_with?('C:'), "#{text} #{files.inspect}")
              nxt.call
            end
          end
        end,
        sync('w2_library_record') do
          meta = Models.library_meta(st['shaker'])
          [meta.is_a?(Hash) && !meta['generator_version'].to_s.empty? && meta['spec'] && meta['licence'].to_s != '', "library record: #{meta.to_a.map { |k, v| "#{k}=#{v.to_s[0, 40]}" }.join(', ')}"]
        end
      ]
    end

    # W4 + W5: words on a Studio piece, room fit check, terrain from contours, site massing
    def self.w45_steps
      st = {}
      [
        ->(nxt) do
          Actions::PUBLIC['design_furniture'].call('template' => 'wardrobe', 'params' => { 'width' => '1800 mm' }, 'lod' => 1) do |ok, text, d|
            safely('w4_nl_command', nxt) do
              raise text unless ok

              Actions::PUBLIC['furniture_nl'].call('entity' => d['entity'], 'text' => 'make it 2400 wide with shaker doors') do |ok2, text2, d2|
                safely('w4_nl_command', nxt) do
                  item = ok2 && Actions.selected_furniture('entity' => d2['entity'])
                  p = item ? JSON.parse(item.get_attribute(DICT, 'spec'))['params'] : {}
                  w = p.dig('width', 'value').to_f
                  ds = p['door_style'].is_a?(Hash) ? p['door_style']['value'] : p['door_style']
                  check('w4_nl_command', ok2 && (w - 2400).abs < 1 && ds.to_s == 'shaker', "#{text2} | width #{w}, door_style #{ds.inspect}")
                  nxt.call
                end
              end
            end
          end
        end,
        ->(nxt) do
          Actions::PUBLIC['furniture_fit'].call({}) do |ok, text, _d|
            safely('w4_fit_check', nxt) do
              check('w4_fit_check', ok || text.to_s =~ /room/i, "fit check ran: #{text.to_s[0, 300]}")
              nxt.call
            end
          end
        end,
        ->(nxt) do
          ents = model.active_entities
          origin = Geom::Point3d.new(60_000.mm, 0, 0)
          [[0, 10_000], [1000, 6667], [2000, 3333], [2900, 333]].each do |z, r|
            ents.add_circle(origin.offset(Z_AXIS, z.mm), Z_AXIS, r.mm, 48)
          end
          model.selection.clear
          ents.grep(Sketchup::Edge).each { |e| model.selection.add(e) if e.start.position.distance(origin) > 0 && e.start.position.x > 49_000.mm }
          Actions::PUBLIC['terrain_from_contours'].call('max_spacing' => '1500') do |ok, text, d|
            safely('w5_terrain', nxt) do
              g = ok && model.entities.find { |e| e.entityID == d['entity'] }
              faces = g ? g.entities.grep(Sketchup::Face).size : 0
              check('w5_terrain', ok && faces > 100 && d['z_max'].to_f > 2800, "#{text} | faces #{faces}")
              nxt.call
            end
          end
        end,
        ->(nxt) do
          plot = [[0, -60_000], [20_000, -60_000], [20_000, -30_000], [0, -30_000]]
          Actions::PUBLIC['site_massing_build'].call('plot' => plot, 'setback' => '3000', 'far' => '1.2', 'coverage_pct' => '60', 'height_limit' => '15000') do |ok, text, d|
            safely('w5_massing', nxt) do
              check('w5_massing', ok && d['floors'].to_i >= 2, "#{text} | floors #{d && d['floors']}, FAR #{d && d['far_achieved']}")
              nxt.call
            end
          end
        end
      ]
    end

    def self.default_steps
      return [->(_nxt) {}, sync('after_stall') { [true, 'runner continued after the stalled step'] }] if ENV['ARCHITECT_AI_INJECT_STALL']

      return [sync('waves_units_mm') { set_units('mm'); [true, 'project units mm'] }] + w1_steps + w2_steps + (defined?(SelfTestW3) ? SelfTestW3.steps : []) + (respond_to?(:w45_steps) ? w45_steps : []) if ENV['ARCHITECT_AI_WAVES']

      return oneclick_steps if ENV['ARCHITECT_AI_ONECLICK']

      ENV['ARCHITECT_AI_MODELCHECK'] ? modelcheck_steps : ENV['ARCHITECT_AI_FLOW'] ? flow_steps : ENV['ARCHITECT_AI_HOUSE'] ? house_steps : ENV['ARCHITECT_AI_INTAKE'] ? intake_steps : ENV['ARCHITECT_AI_REVIEW'] ? review_steps : steps
    end

    # ---------- One click (ARCHITECT_AI_ONECLICK=<drawing.dwg>): the Architecture tab's "Upload DWG / DXF and build
    # house" action on a real drawing in a fresh model: import at true size, profile worked out from the drawing,
    # whole house built; then renders for the visual check and the model saved beside the drawing's reports.
    def self.oneclick_steps
      src = ENV['ARCHITECT_AI_ONECLICK']
      out = File.join(File.dirname(src), '_reports')
      Dir.mkdir(out) unless Dir.exist?(out)
      base = File.join(out, "#{File.basename(src, '.*')}.oneclick")
      [sync('oneclick_units') { set_units('mm'); [true, 'project units mm'] },
       act('house_import_and_build', { 'path' => src, 'drawing_mm_per_unit' => 1.0, 'confirm' => true }, 'oneclick_upload_and_build') do |d|
         pr = d['profile_report']
         h = House.find
         parts = h ? house_parts(h).size : 0
         ok = h && parts == d['parts'] && parts > 100 && pr['storeys'].size >= 1 && d['rooms'].size >= 3
         ok ? nil : "house #{!h.nil?}, parts #{parts} / #{d['parts']}, storeys #{pr['storeys'].size}, rooms #{d['rooms'].size}"
       end,
       sync('oneclick_model') do
         h = House.find
         tree = house_tree(h.entities)
         untagged = tree.count { |e, _| %w[Untagged Layer0].include?(e.layer.name) }
         kinds = house_parts(h).map { |g| g.layer.name }.tally
         need = ['AI Walls', 'AI Doors', 'AI Windows', 'AI Structure', 'AI Furniture', 'AI Floor finishes', 'AI Joinery']
         src = model.layers['AI Source drawing']
         hidden = src && !src.visible? && model.entities.grep(Sketchup::ComponentInstance).all? { |e| e.get_attribute(DICT, 'type') || e.layer == src }
         [untagged.zero? && (need - kinds.keys).empty? && hidden,
          "#{tree.size} groups / instances, untagged #{untagged}; source drawing on a hidden tag #{hidden ? 'yes' : 'NO'}; parts by system #{kinds.sort.to_h}"]
       end,
       sync('oneclick_renders') do
         h = House.find
         ro = model.rendering_options
         Actions::PREVIEW_RENDER.each { |k, v| ro[k] = v }
         st_res = Style.apply(model) # the same presentation style the build applies
         b = h.bounds
         shots = []
         cam = Sketchup::Camera.new(b.center.offset(Geom::Vector3d.new(1, -1.2, 0.8), b.diagonal * 1.1), b.center, Z_AXIS, true, 55.0)
         model.active_view.camera = cam
         model.active_view.write_image(filename: "#{base}.exterior.png", width: 1600, height: 1000, antialias: true)
         shots << 'exterior'
         st = h.entities.grep(Sketchup::Group).find { |g| g.name.start_with?('Ground') } || h
         sp = model.entities.add_section_plane([Geom::Point3d.new(0, 0, 1400.mm), Geom::Vector3d.new(0, 0, -1)])
         model.entities.active_section_plane = sp
         top = (h.entities.grep(Sketchup::Group) - [st])
         top.each { |g| g.hidden = true }
         pb = st.bounds
         c2 = Sketchup::Camera.new(pb.center.offset(Geom::Vector3d.new(1, -1, 0.82), 60_000.mm), pb.center, Z_AXIS, false, 60.0)
         c2.height = pb.diagonal * 0.8
         model.active_view.camera = c2
         model.active_view.write_image(filename: "#{base}.ground_dollhouse.png", width: 1600, height: 1000, antialias: true)
         shots << 'ground_dollhouse'
         top.each { |g| g.hidden = false }
         model.entities.active_section_plane = nil
         sp.erase!
         model.save("#{base}.skp")
         [st_res['set'].include?('DisplayShadows'), "#{shots.size} renders, model saved as #{File.basename(base)}.skp; style set #{st_res['set'].size} keys, not in this SketchUp: #{st_res['missing']}"]
       end,
       sync('oneclick_render_export') do # the real house handed to Blender Cycles: exterior + every eye-level room view
         h = House.find
         views = JSON.parse(h.get_attribute(DICT, 'views') || '[]')
         b = h.bounds
         c = b.center
         r = b.diagonal / 2
         eye_c = Geom::Point3d.new(c.x, c.y, 1700.mm)
         cams = [{ 'name' => 'exterior_se', 'eye' => c.offset(Geom::Vector3d.new(1, -1.2, 0.6), r * 2.0), 'target' => c, 'fov' => 40.0 },
                 { 'name' => 'exterior_eye', 'eye' => eye_c.offset(Geom::Vector3d.new(0.55, -1, 0), r * 2.2), 'target' => Geom::Point3d.new(c.x, c.y, 2600.mm), 'fov' => 50.0 }] +
                views.map { |v| { 'name' => "view_#{v['name'].downcase.tr(' ', '_')}", 'eye' => Geom::Point3d.new(*v['eye'].map(&:mm)),
                                  'target' => Geom::Point3d.new(*v['target'].map(&:mm)), 'fov' => (v['fov'] || 65).to_f, 'exposure' => 1.5 } }
         RenderExport.export(model, base, cams)
         [cams.size >= 3, "#{cams.size} cameras exported to #{File.basename(base)}.obj"]
       end]
    end

    def self.run(list = default_steps)
      return finish if list.empty?

      advanced = false
      after = @results.last ? @results.last[:step] : 'start'
      @current = "step #{@results.size + 1}, after #{after}"
      write
      nxt = lambda do
        next if advanced

        advanced = true
        UI.start_timer(0.2, false) { run(list.drop(1)) }
      end
      UI.start_timer(STEP_LIMIT_S, false) do
        next if advanced

        check('step_stalled', false, "the step after #{after} did not finish within #{STEP_LIMIT_S} s; run continued with the next step")
        nxt.call
      end
      list.first.call(nxt)
    rescue StandardError => e
      check('step_crashed', false, "#{e.class}: #{e.message} #{e.backtrace&.first}")
      nxt ? nxt.call : UI.start_timer(0.2, false) { run(list.drop(1)) }
    end

    def self.finish
      passed = @results.count { |r| r[:ok] }
      # a passing run keeps its model (user's standing permission, 2026-11-07): tmp/saved_models/<mode>_<time>.skp
      saved = nil
      if passed == @results.size && !@results.empty? && model.path.empty?
        dir = File.join(OUT_DIR, 'saved_models')
        Dir.mkdir(dir) unless Dir.exist?(dir)
        mode = ENV['ARCHITECT_AI_REVIEW'] ? 'review' : ENV['ARCHITECT_AI_INTAKE'] ? 'intake' : 'selftest'
        saved = File.join(dir, "#{mode}_#{Time.now.strftime('%Y%m%d_%H%M%S')}.skp")
        saved = nil unless (model.save(saved) rescue false)
      end
      write(done: true, passed: passed, total: @results.size, saved_model: saved)
      return unless ENV['ARCHITECT_AI_SELFTEST_QUIT']

      # Discard the test-only model, then exit cleanly (so the runner can test a restart).
      UI.start_timer(1, false) do
        model.close(true)
        Sketchup.quit
      end
    end

    def self.start(tries = 0)
      m = model
      # wait for the model and, when auto-open is on, for the panel page to finish loading
      panel_loaded = Panel.ui_info && Panel.ui_info['swatches'].to_i.positive?
      if (m.nil? || (ArchitectAI.open_on_start? && !panel_loaded)) && tries < 30
        return UI.start_timer(2, false) { start(tries + 1) }
      end
      # Fresh startup model only: never saved and never edited (template objects like the scale figure are fine).
      unless m && m.path.empty? && !m.modified?
        return write(done: true, skipped: "model is saved or edited (path=#{m&.path.inspect}, modified=#{m&.modified?}); nothing was changed")
      end

      run
    rescue StandardError, ScriptError => e # errors inside timers are otherwise silent
      write(done: true, load_error: "#{e.class}: #{e.message} at #{e.backtrace&.first}")
    end
  end

  UI.start_timer(5, false) { SelfTest.start } if ENV['ARCHITECT_AI_SELFTEST']
end
