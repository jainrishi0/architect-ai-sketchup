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
          [model.path.empty?, "new Untitled model=#{model.path.empty?}, template=#{File.basename(Sketchup.template)}, units=#{units}"]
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
          size == [4000, 5000, 3100] && parts == 5 ? true : "size #{size}, parts #{parts}"
        end,
        sync('select_room') { model.selection.clear; model.selection.add(room); [true, 'room selected'] },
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
        ->(nxt) do
          Panel.show
          UI.start_timer(4, false) do
            ready = Panel.instance_variable_get(:@timer)
            check('panel_opens', Panel.visible? && ready, "visible=#{Panel.visible?}, javascript ready=#{!ready.nil?}")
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
