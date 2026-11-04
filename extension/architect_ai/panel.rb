require 'json'

module ArchitectAI
  # The HtmlDialog panel. JS calls sketchup.action({id, action, args}); Ruby answers App.reply({id, ok, text, data}).
  module Panel
    POLL_S = 5
    @dialog = nil
    @timer = nil

    def self.dialog
      @dialog ||= create
    end

    def self.visible?
      @dialog&.visible? || false
    end

    def self.show(tab = nil)
      dialog.visible? ? dialog.bring_to_front : dialog.show
      js("App.openTab(#{JSON.generate(tab)})") if tab
    end

    def self.create
      d = UI::HtmlDialog.new(dialog_title: 'ARCHITECT AI', preferences_key: 'ArchitectAI_Panel',
                             width: 760, height: 620, min_width: 600, min_height: 480,
                             resizable: true, scrollable: false, style: UI::HtmlDialog::STYLE_DIALOG)
      d.set_file(File.join(__dir__, 'ui', 'panel.html'))
      d.add_action_callback('ready') { |_ctx, _| on_ready }
      d.add_action_callback('report') { |_ctx, info| @ui_info = (JSON.parse(info) rescue nil) }
      d.add_action_callback('action') { |_ctx, json| dispatch(json) }
      d.set_on_closed do
        UI.stop_timer(@timer) if @timer
        @timer = nil
      end
      d
    end

    def self.on_ready
      js("App.init(#{JSON.generate(version: VERSION)})")
      poll
      UI.stop_timer(@timer) if @timer
      @timer = UI.start_timer(POLL_S, true) { poll }
    end

    def self.ui_info
      @ui_info
    end

    # A different model became active: results computed for the old one (BOQ) are no longer valid.
    def self.model_changed
      Actions.reset
      js('App.modelChanged()')
      poll if visible?
    end

    def self.poll
      Bridge.get('/health') do |ok, d|
        js("App.status(#{JSON.generate(ok ? { online: true, version: d['version'] } : { online: false, error: d })})")
      end
    end

    def self.dispatch(json)
      msg = JSON.parse(json)
      id = msg['id']
      action = Actions::PUBLIC[msg['action']]
      return reply(id, false, "Unknown action #{msg['action']}") unless action

      Sketchup.status_text = "ARCHITECT AI: #{msg['action'].tr('_', ' ')}…"
      action.call(msg['args'] || {}) do |ok, text, data = nil|
        Sketchup.status_text = ''
        reply(id, ok, text, data)
      end
    rescue StandardError => e
      reply(id, false, "#{e.class}: #{e.message}")
    end

    def self.reply(id, ok, text, data = nil)
      js("App.reply(#{JSON.generate(id: id, ok: ok, text: text.to_s, data: data)})")
    end

    def self.js(code)
      @dialog.execute_script(code) if @dialog&.visible?
    end
  end
end
