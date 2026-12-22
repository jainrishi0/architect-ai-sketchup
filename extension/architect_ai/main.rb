require 'json'
# A file that fails to load is written to load_error.log (SketchUp's own error dialog cannot be read by the test
# runner) and the other files still load: one broken file never takes the whole extension down. The owner is told
# which file failed once SketchUp is up. (tools/build_rbz.py --install checks every file before installing.)
$architect_ai_load_errors = []
# What each step of the launch costs, in %LOCALAPPDATA%\ArchitectAI\startup.log: a slow or failed start can be read there.
$architect_ai_t0 = Process.clock_gettime(Process::CLOCK_MONOTONIC)
$architect_ai_mark = lambda do |event, detail = ''|
  log = File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI', 'startup.log')
  Dir.mkdir(File.dirname(log)) unless Dir.exist?(File.dirname(log))
  File.delete(log) if File.file?(log) && File.size(log) > 200_000
  File.write(log, format("%s %-14s +%6.2f s %s\n", Time.now.strftime('%Y-%m-%d %H:%M:%S'), event,
                         Process.clock_gettime(Process::CLOCK_MONOTONIC) - $architect_ai_t0, detail), mode: 'a')
rescue StandardError
  nil
end
architect_ai_times = {}
%w[hidden_spawn bridge engine jobs units builder models assets style house layers design_nl studio site inspector presets floorplan drawings_ai model_detail model_drawings simulation climate_sheets cad_sheets ai_design workspace render_studio render_ai ai_view_render ai_studio present deck actions panel furnimaker product_link studio3d curved room_generator office_room room_refs design_reader vray_lights photo_match mcp commander ar_export render_export motion package procedural/procedural modelling_tools].each do |f|
  begin
    t = Process.clock_gettime(Process::CLOCK_MONOTONIC)
    require_relative f
    architect_ai_times[f] = Process.clock_gettime(Process::CLOCK_MONOTONIC) - t
  rescue ScriptError, StandardError => e
    log = File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI', 'load_error.log')
    File.write(log, "#{Time.now} #{f}.rb: #{e.class}: #{e.message}\n#{Array(e.backtrace).first(5).join("\n")}\n", mode: 'a') rescue nil
    $architect_ai_load_errors << "#{f}.rb: #{e.class}: #{e.message.lines.first.to_s.strip[0, 200]}"
  end
end
$architect_ai_mark.call('files loaded', "#{architect_ai_times.size} files; slowest: " +
                        architect_ai_times.max_by(6) { |_, s| s }.map { |f, s| format('%s %.2f', f, s) }.join(', '))
unless $architect_ai_load_errors.empty?
  UI.start_timer(3, false) do
    UI.messagebox("ARCHITECT AI: #{$architect_ai_load_errors.size} file(s) did not load; the rest works.\n\n" \
                  "#{$architect_ai_load_errors.join("\n")}\n\nDetails: %LOCALAPPDATA%\\ArchitectAI\\load_error.log")
  end
end

module ArchitectAI
  # Toolbar/menu actions outside the panel report through the status bar, or a message box on failure.
  def self.run_quick(name, args = {}, &after)
    Actions::PUBLIC.fetch(name).call(args) do |ok, text, _data|
      Sketchup.status_text = "ARCHITECT AI: #{text}"
      UI.messagebox("ARCHITECT AI\n\n#{text}") unless ok
      after&.call(ok)
    end
  end

  def self.command(title, icon, tip, &block)
    cmd = UI::Command.new(title, &block)
    path = File.join(__dir__, 'icons', "#{icon}.svg")
    cmd.small_icon = cmd.large_icon = path
    cmd.tooltip = title
    cmd.status_bar_text = tip
    cmd
  end

  OPEN_ON_START = 'open_panel_on_start'.freeze
  # SketchUp 2026 always shows its Welcome screen unless started with a file, and Ruby extensions only
  # load after that screen closes. The ARCHITECT AI launcher therefore opens this starter file,
  # and we swap it straight for File > New: a fresh Untitled model from the user's default template.
  STARTER = File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI', 'starter.skp').freeze

  def self.starter_model?(model)
    !model.path.empty? && File.expand_path(model.path).casecmp?(File.expand_path(STARTER))
  end

  def self.open_on_start?
    Sketchup.read_default('ArchitectAI', OPEN_ON_START, true)
  end

  # Runs block once SketchUp has an active model (immediately at startup, or after a template is chosen).
  def self.when_model_ready(tries = 0, &block)
    return block.call if Sketchup.active_model

    UI.start_timer(1, false) { when_model_ready(tries + 1, &block) } if tries < 300
  end

  class AppObserver < Sketchup::AppObserver
    def onNewModel(model)
      Studio.forget_shot
      Inspector.watch(model)
      Panel.model_changed
    end

    def onOpenModel(model)
      Studio.forget_shot
      Inspector.watch(model)
      Panel.model_changed
    end

    def onQuit
      MCP.stop
      Engine.stop_if_ours
    end
  end

  unless file_loaded?(__FILE__)
    cmds = [
      command('ARCHITECT AI Panel', 'panel', 'Open the ARCHITECT AI design panel') { Panel.show },
      command('Build Room', 'room', 'Build a 4 x 5 m room shell beside your model') { run_quick('build_room') },
      command('Technical Drawings', 'drawings', 'Create plan and elevation scenes') { run_quick('drawings') },
      command('Bill of Quantities', 'boq', 'Calculate quantities in the panel') { Panel.show('boq') },
      command('Render 4K Image', 'render', 'Export the current view as a 4K image') { run_quick('render') },
      command('AI Studio', 'render', 'Render, concept, video, model and agent: the local AI tools in one window') { AIStudio.show },
      command('FurniMaker', 'furnimaker', 'Make a SketchUp furniture model from a photo, at its real size, into the model library') { FurniMaker.show },
      command('Room Generator', 'room_generator', 'A photo of a whole room becomes that room, furnished to its plan') { RoomGenerator.show },
      command('Design Reader', 'furnimaker', 'Read every detail of a photo before modelling it, then check the model against it') { DesignReader.show }
    ]

    menu = UI.menu('Extensions').add_submenu('ARCHITECT AI')
    toolbar = TOOLBAR = UI::Toolbar.new('ARCHITECT AI')
    cmds.each do |c|
      menu.add_item(c)
      toolbar.add_item(c)
    end
    toolbar.get_last_state == TB_NEVER_SHOWN ? toolbar.show : toolbar.restore # respects a user who hid it

    draw = menu.add_submenu(%q(Drawings of the model (any model or the selection)))
    draw.add_item(%q(Full set: elevations, sections, plans)) { run_quick(%q(model_drawing_set)) }
    draw.add_item(%q(Four elevations)) { run_quick(%q(model_elevations)) }
    draw.add_item(%q(Section on the selected edge (or through the middle))) { run_quick(%q(model_section)) }
    draw.add_item(%q(Plan at the lowest floor level)) { run_quick(%q(model_plan)) }
    draw.add_separator
    draw.add_item(%q(Section on a line I draw (then pick the side))) { Sketchup.active_model.select_tool(ModelDrawings::LineTool.new(%q(section))) }
    draw.add_item(%q(Elevation from a line I draw (then pick the side))) { Sketchup.active_model.select_tool(ModelDrawings::LineTool.new(%q(elevation))) }
    draw.add_item(%q(Clear the section / elevation marks)) { ModelDrawings.clear_marks }
    menu.add_separator
    startup_item = menu.add_item('Open Panel on Startup') do
      Sketchup.write_default('ArchitectAI', OPEN_ON_START, !open_on_start?)
    end
    menu.set_validation_proc(startup_item) { open_on_start? ? MF_CHECKED : MF_UNCHECKED }
    # MCP bridge for AI assistants: off until the user turns it on (whitelisted ARCHITECT AI actions only, no eval)
    mcp_item = menu.add_item('MCP Bridge (AI assistants)') do
      on = !MCP.running?
      on ? MCP.start : MCP.stop
      Sketchup.write_default('ArchitectAI', MCP::ENABLED, MCP.running?)
      Sketchup.status_text = "ARCHITECT AI: MCP bridge #{MCP.running? ? "on, 127.0.0.1:#{MCP::PORT}" : 'off'}"
    end
    menu.set_validation_proc(mcp_item) { MCP.running? ? MF_CHECKED : MF_UNCHECKED }
    menu.add_item('V-Ray: Render This View by the Room\'s Lights') do # the fittings as V-Ray lights; the picture beside the model
      base = Sketchup.active_model.path.empty? ? File.join(Dir.home, 'Pictures', 'architect_ai') : Sketchup.active_model.path.sub(/\.skp\z/i, '')
      vp = Sketchup.active_model.active_view
      VRayLights.render("#{base}_vray.png", width: 1600, height: (1600.0 * vp.vpheight / vp.vpwidth).round) { |ok, text| ok ? Sketchup.status_text = "ARCHITECT AI: V-Ray picture saved: #{text}" : UI.messagebox(text) }
    end
    menu.add_item('Blender: Render This View by the Room\'s Lights') do # the same room in Cycles, with its images; the picture beside the model
      base = Sketchup.active_model.path.empty? ? File.join(Dir.home, 'Pictures', 'architect_ai') : Sketchup.active_model.path.sub(/\.skp\z/i, '')
      vp = Sketchup.active_model.active_view
      Sketchup.status_text = 'ARCHITECT AI: Blender is rendering (SketchUp waits for it)...'
      r = Procedural::BlenderLink.picture(Sketchup.active_model, "#{base}_blender.png", width: 1600, height: (1600.0 * vp.vpheight / vp.vpwidth).round)
      r['ok'] ? Sketchup.status_text = "ARCHITECT AI: Blender picture saved: #{r['path']}" : UI.messagebox("Blender render: #{r['error']}")
    end
    tries = 0
    vray_timer = UI.start_timer(8, true) { UI.stop_timer(vray_timer) if VRayLights.install || (tries += 1) > 8 } # V-Ray may load after this extension: tried for a minute
    menu.add_separator
    Procedural.add_menu(menu) # the engine's tests and showcase, in this one menu
    MCP.start if MCP.enabled?

    Sketchup.add_observer(AppObserver.new)
    Engine.on_change { |status| Panel.engine_status(status) }
    Engine.start
    $architect_ai_mark.call('setup done')
    # A timer first: it fires only once SketchUp has finished its own start (the other extensions, its window). A panel
    # opened while the files load stays a white window until then (8 to 15 s measured); opened now, its page loads at once.
    started = false
    UI.start_timer(0, false) do
      next if started # SketchUp can fire a one-shot timer again while a dialog opened inside it is up

      started = true
      when_model_ready do
        $architect_ai_mark.call('model ready')
        m = Sketchup.active_model
        Inspector.watch(m)
        if starter_model?(m) && !m.modified?
          Sketchup.file_new
          $architect_ai_mark.call('new model')
        end
        if open_on_start?
          Panel.show
          $architect_ai_mark.call('panel shown')
        end
      end
      # A freeze (the window turns pale and answers nothing) is written to startup.log with its length. The line before it
      # names the ARCHITECT AI step that held SketchUp, when it was one ('slow'); with none, the wait was SketchUp's or the PC's.
      beat = Process.clock_gettime(Process::CLOCK_MONOTONIC) # counted from here: SketchUp's own start is not a freeze
      UI.start_timer(1, true) do
        now = Process.clock_gettime(Process::CLOCK_MONOTONIC)
        $architect_ai_mark.call('stall', format('SketchUp answered nothing for %.1f s', now - beat - 1)) if now - beat > 4
        beat = now
      end
    end

    file_loaded(__FILE__)
  end

  # Automated test hook: only active when the test runner sets this variable.
  if ENV['ARCHITECT_AI_SELFTEST']
    begin
      require_relative 'selftest_w3'
      require_relative 'selftest'
    rescue ScriptError, StandardError => e # report instead of failing silently
      File.write(ENV['ARCHITECT_AI_SELFTEST'], JSON.generate(done: true, steps: [], load_error: "#{e.class}: #{e.message}"))
    end
  end
end
