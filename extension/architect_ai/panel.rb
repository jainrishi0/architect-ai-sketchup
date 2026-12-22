require 'json'

module ArchitectAI
  # The HtmlDialog panel. JS calls sketchup.action({id, action, args}); Ruby answers App.reply({id, ok, text, data}).
  module Panel
    @dialog = nil
    @ready = false
    @later = [] # scripts asked for before the page said ready (a reopened panel): sent from on_ready

    def self.ready?
      @ready
    end

    def self.dialog
      @dialog ||= create
    end

    def self.visible?
      @dialog&.visible? || false
    end

    def self.show(tab = nil)
      dialog.visible? ? dialog.bring_to_front : dialog.show
      later("App.openTab(#{JSON.generate(tab)})") if tab
    end

    # Runs now when the page is up, else once it says ready (js would drop it).
    def self.later(code)
      @ready && @dialog&.visible? ? js(code) : @later << code
    end

    def self.create
      d = UI::HtmlDialog.new(dialog_title: 'ARCHITECT AI', preferences_key: 'ArchitectAI_Studio',
                             width: 1360, height: 820, min_width: 1000, min_height: 640,
                             resizable: true, scrollable: false, style: UI::HtmlDialog::STYLE_DIALOG)
      d.set_file(File.join(__dir__, 'ui', 'panel.html'))
      d.add_action_callback('ready') { |_ctx, _| on_ready }
      d.add_action_callback('report') { |_ctx, info| @ui_info = (JSON.parse(info) rescue nil) }
      d.add_action_callback('action') { |_ctx, json| dispatch(json) }
      d.set_on_closed { @ready = false }
      d
    end

    # Page loaded (also after a reopen): send version, engine state and any jobs still running.
    def self.on_ready
      @ready = true
      $architect_ai_mark&.call('panel ready')
      js("App.init(#{JSON.generate(version: VERSION)})")
      engine_status(Engine.status)
      project_changed
      Inspector.push_selected rescue nil
      Jobs.active.each { |j| js("App.job(#{JSON.generate(id: j[:id], label: j[:label], status: 'running', progress: 0)})") }
      @later.shift(@later.size).each { |code| js(code) }
    end

    def self.engine_status(status)
      js("App.status(#{JSON.generate(status)})")
    end

    def self.job_update(job, snapshot)
      js("App.job(#{JSON.generate(id: job[:id], label: job[:label], status: snapshot['status'],
                                  progress: snapshot['progress'], message: snapshot['message'])})")
    end

    def self.job_done(job, ok = true) # ok: the panel shows a finished job (wave) or a failed one (red pulse)
      js("App.jobDone(#{JSON.generate(job[:id])}, #{ok ? 'true' : 'false'})")
    end

    def self.ui_info
      @ui_info
    end

    # A different model became active: results computed for the old one (BOQ) are no longer valid.
    def self.model_changed
      Actions.reset
      js('App.modelChanged()')
      project_changed
    end

    # Unit system of the active model; the page asks for it when state is 'new'.
    def self.project_changed
      m = Sketchup.active_model
      js("App.project(#{JSON.generate(Units.info(m).merge(defaults: Actions.room_defaults))})") if m
    end

    def self.dispatch(json)
      msg = JSON.parse(json)
      id = msg['id']
      action = Actions::PUBLIC[msg['action']]
      return reply(id, false, "Unknown action #{msg['action']}") unless action

      Sketchup.status_text = "ARCHITECT AI: #{msg['action'].tr('_', ' ')}…"
      t0 = Process.clock_gettime(Process::CLOCK_MONOTONIC)
      action.call(msg['args'] || {}) do |ok, text, data = nil|
        Sketchup.status_text = ''
        reply(id, ok, text, data)
      end
      held(msg['action'], t0)
    rescue StandardError => e
      reply(id, false, "#{e.class}: #{e.message}")
    end

    SLOW_S = ENV['AAI_PROFILE'] ? 0.05 : 1.0
    # SketchUp's own thread was held this long by one step: written to startup.log, so a freeze can be traced.
    def self.held(what, t0)
      s = Process.clock_gettime(Process::CLOCK_MONOTONIC) - t0
      $architect_ai_mark&.call('slow', format('%s held SketchUp for %.2f s', what, s)) if s >= SLOW_S
    end

    def self.reply(id, ok, text, data = nil)
      js("App.reply(#{JSON.generate(id: id, ok: ok, text: text.to_s, data: data)})")
    end

    def self.js(code)
      @dialog.execute_script(code) if @ready && @dialog&.visible?
    end
  end
end
