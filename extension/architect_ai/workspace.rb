module ArchitectAI
  # Adaptive workspace: while the owner draws or modifies in SketchUp (a drawing / modify tool is active) the panel
  # shrinks to a slim strip at the screen edge; the strip's button brings the panel back. An option the owner can turn off
  # in the panel (Layout > Slim strip while modelling). The panel tells this file the screen size and its size mode.
  module Workspace
    STRIP_W = 84
    DRAW_TOOLS = /Line|Arc|Circle|Polygon|Rectangle|Freehand|Move|Rotate|PushPull|Scale|Offset|Follow|Erase/i.freeze
    KEY = 'strip_on_tools'.freeze

    def self.enabled? = Sketchup.read_default('ArchitectAI', KEY, false) == true

    class ToolWatch < Sketchup::ToolsObserver
      def onActiveToolChanged(_tools, tool_name, _tool_id)
        Workspace.tool(tool_name.to_s)
      end
    end

    def self.tool(name)
      return unless enabled? && Panel.visible? && @sw.to_i >= 800
      return strip(true) if name.match?(DRAW_TOOLS) && !@strip
    rescue StandardError
      nil
    end

    def self.strip(on)
      d = Panel.dialog
      if on
        @strip = true
        d.set_size(STRIP_W, [@sh.to_i, 600].max)
        d.set_position(@sw.to_i - STRIP_W, 0)
      else
        @strip = false
        Studio.panel_size({ 'mode' => @mode || 'half', 'screen_w' => @sw, 'screen_h' => @sh }) { |_ok, _t, _d| }
      end
      Panel.js("App.strip(#{on})")
    end

    # args: strip true / false (the option), screen_w, screen_h, mode (the panel size mode to come back to), restore true
    def self.action(args, &done)
      @sw = args['screen_w'].to_i if args['screen_w']
      @sh = args['screen_h'].to_i if args['screen_h']
      @mode = args['mode'] if %w[full half compact].include?(args['mode'])
      Sketchup.write_default('ArchitectAI', KEY, args['strip'] == true) if args.key?('strip')
      strip(false) if args['restore'] == true
      watch
      done.call(true, enabled? ? 'The panel shrinks to a strip while you model' : 'The panel stays as it is while you model', 'strip' => enabled?, 'active' => @strip == true)
    end

    def self.watch
      m = Sketchup.active_model
      return if @watched == m.guid

      m.tools.add_observer(ToolWatch.new)
      @watched = m.guid
    end

    module ::ArchitectAI::Actions
      def self.workspace(args, &done) = guard(done) { Workspace.action(args, &done) }
    end
  end
end
