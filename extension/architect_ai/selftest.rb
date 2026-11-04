require 'json'

module ArchitectAI
  # End-to-end test of the INSTALLED extension. Loaded only when ARCHITECT_AI_SELFTEST=<result.json path>.
  # Safety: runs only in SketchUp's fresh startup model (unsaved, unedited), so it can never touch your work.
  module SelfTest
    RESULT = ENV['ARCHITECT_AI_SELFTEST']
    DXF = ENV['ARCHITECT_AI_FIXTURE_DXF']
    OUT_DIR = File.dirname(RESULT.to_s)
    @results = []

    def self.write(extra = {})
      File.write(RESULT, JSON.pretty_generate({ sketchup: Sketchup.version, ruby: RUBY_VERSION, extension: VERSION,
                                                installed_at: __dir__, steps: @results }.merge(extra)))
    end

    def self.check(name, ok, detail)
      @results << { step: name, ok: ok ? true : false, detail: detail }
      write
    end

    def self.act(name, args = {}, &verify)
      ->(nxt) do
        Actions::PUBLIC.fetch(name).call(args) do |ok, text, data = nil|
          extra = ok && verify ? verify.call(data) : nil
          check(name, ok && !extra.is_a?(String), extra.is_a?(String) ? "#{text} | FAILED: #{extra}" : text)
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

    def self.steps
      [
        sync('startup_panel') do
          info = Panel.ui_info || {}
          tabs = info['tabs'] || []
          off = tabs.zip(info['available'] || []).reject { |_, a| a }.map(&:first)
          ok = Panel.visible? && tabs.size == 9 && off == ['AI Design'] && info['swatches'].to_i == 14 &&
               info['room_types'].to_i == 4 && info['items'].to_i == 10
          [ok, "auto-opened=#{Panel.visible?}, modules=#{tabs.size} (#{tabs.join(', ')}), unavailable=#{off}, " \
               "materials=#{info['swatches']}, room types=#{info['room_types']}, furniture=#{info['items']}"]
        end,
        sync('startup_model') do
          units = %w[inches feet mm cm m yards][model.options['UnitsOptions']['LengthUnit']]
          names = model.entities.map { |e| e.respond_to?(:definition) ? e.definition.name : e.typename }
          [model.path.empty?, "new Untitled model=#{model.path.empty?}, template=#{File.basename(Sketchup.template)}, " \
                              "units=#{units}, starts with: #{names.join(', ')}"]
        end,
        sync('installed_and_loaded') do
          ext = Sketchup.extensions['ARCHITECT AI']
          tb = TOOLBAR
          [ext&.loaded? && tb.count == 5 && tb.visible?, "extension loaded=#{ext&.loaded?}, toolbar buttons=#{tb.count}, visible=#{tb.visible?}"]
        end,
        act('status'),
        act('build_room') do |_|
          r = room
          size = [r.bounds.width, r.bounds.height, r.bounds.depth].map { |v| v.to_mm.round }
          parts = r.entities.grep(Sketchup::Group).size
          rooms = model.entities.grep(Sketchup::Group).count { |g| g.get_attribute(DICT, 'type') == 'room' }
          size == [4000, 5000, 3100] && parts == 5 && rooms == 1 ? true : "size #{size}, parts #{parts}, rooms in model #{rooms}"
        end,
        sync('select_room') do
          r = room
          next [false, 'no room to select'] unless r

          model.selection.clear
          model.selection.add(r)
          [true, 'room selected']
        end,
        act('furnish_room', 'room_type' => 'bedroom') do |_|
          interior = room.entities.grep(Sketchup::Group).select { |g| g.name.start_with?('Interior - ') }
          floor = room.entities.grep(Sketchup::Group).find { |g| g.name == 'Floor' }
          ok = interior.size == 1 && interior.first.entities.grep(Sketchup::Group).size == 3 &&
               floor.material&.display_name == 'AI Oak Flooring'
          ok ? true : "interiors #{interior.size}, floor #{floor.material&.display_name}"
        end,
        act('furnish_room', 'room_type' => 'living') do |_|
          n = room.entities.grep(Sketchup::Group).count { |g| g.name.start_with?('Interior - ') }
          n == 1 ? true : "#{n} interior groups after re-furnish (expected 1: replace)"
        end,
        act('insert_furniture', 'item' => 'desk') do |_|
          room.entities.grep(Sketchup::Group).any? { |g| g.name == 'Furniture - Desk' } ? true : 'desk not in room'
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
        act('drawings') { |_| (Actions::DRAWINGS - model.pages.map(&:name)).empty? ? true : 'scenes missing' },
        # verify blocks return true, or a String describing the failure
        act('boq') { |d| d['rows'].any? { |r| r['category'] == 'Wall' } ? true : 'no wall rows' },
        act('boq_export', 'path' => File.join(OUT_DIR, 'selftest_boq.csv')) { |d| File.size?(d['path']) ? true : 'csv empty' },
        act('render', 'path' => File.join(OUT_DIR, 'selftest_render.png')) { |d| File.size?(d['path']) ? true : 'image empty' },
        ->(nxt) { DXF ? act('import_cad', 'path' => DXF).call(nxt) : (check('import_cad', false, 'no fixture'); nxt.call) },
        # --- Phase 2 ---
        sync('engine_started_by_supervisor') do
          s = Engine.status
          spawned = Engine.instance_variable_get(:@spawned_pid)
          [s[:online] && s[:pid] == spawned, "state=#{s[:state]}, engine pid=#{s[:pid]}, started by extension=#{spawned}"]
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
        ->(nxt) do
          Panel.show
          UI.start_timer(4, false) do
            check('panel_opens', Panel.visible? && Panel.ready?, "visible=#{Panel.visible?}, javascript ready=#{Panel.ready?}")
            nxt.call
          end
        end
      ]
    end

    def self.run(list = steps)
      return finish if list.empty?

      list.first.call(-> { UI.start_timer(0.2, false) { run(list.drop(1)) } })
    rescue StandardError => e
      check('step_crashed', false, "#{e.class}: #{e.message} #{e.backtrace&.first}")
      UI.start_timer(0.2, false) { run(list.drop(1)) }
    end

    def self.finish
      write(done: true, passed: @results.count { |r| r[:ok] }, total: @results.size)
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
    end
  end

  UI.start_timer(5, false) { SelfTest.start } if ENV['ARCHITECT_AI_SELFTEST']
end
