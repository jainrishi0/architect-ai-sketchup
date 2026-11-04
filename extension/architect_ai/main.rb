require 'json'
require_relative 'bridge'
require_relative 'builder'
require_relative 'actions'
require_relative 'panel'

module ArchitectAI
  # Toolbar/menu actions outside the panel report through the status bar, or a message box on failure.
  def self.run_quick(name, args = {})
    Actions::PUBLIC.fetch(name).call(args) do |ok, text, _data|
      Sketchup.status_text = "ARCHITECT AI: #{text}"
      UI.messagebox("ARCHITECT AI\n\n#{text}") unless ok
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

  unless file_loaded?(__FILE__)
    cmds = [
      command('ARCHITECT AI Panel', 'panel', 'Open the ARCHITECT AI design panel') { Panel.show },
      command('Build Room', 'room', 'Build a 4 x 5 m room shell beside your model') { run_quick('build_room') },
      command('Technical Drawings', 'drawings', 'Create plan and elevation scenes') { run_quick('drawings') },
      command('Bill of Quantities', 'boq', 'Calculate quantities in the panel') { Panel.show('boq') },
      command('Render 4K Image', 'render', 'Export the current view as a 4K image') { run_quick('render') }
    ]

    menu = UI.menu('Extensions').add_submenu('ARCHITECT AI')
    toolbar = TOOLBAR = UI::Toolbar.new('ARCHITECT AI')
    cmds.each do |c|
      menu.add_item(c)
      toolbar.add_item(c)
    end
    toolbar.get_last_state == TB_NEVER_SHOWN ? toolbar.show : toolbar.restore # respects a user who hid it

    file_loaded(__FILE__)
  end

  # Automated test hook: only active when the test runner sets this variable.
  require_relative 'selftest' if ENV['ARCHITECT_AI_SELFTEST']
end
