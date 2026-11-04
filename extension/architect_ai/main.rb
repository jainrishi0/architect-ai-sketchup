require 'json'
require_relative 'bridge'
require_relative 'builder'

module ArchitectAI
  unless file_loaded?(__FILE__)
    menu = UI.menu('Extensions').add_submenu('ARCHITECT AI')

    menu.add_item('Check AI Engine') do
      Bridge.health do |ok, data|
        UI.messagebox(ok ? "AI engine connected (version #{data['version']})." : "AI engine not reachable:\n#{data}")
      end
    end

    menu.add_item('Build Test Room') do
      Bridge.post('/v1/demo/room', {}) do |ok, data|
        ok ? Builder.apply(Sketchup.active_model, data['operations']) : UI.messagebox("Build failed:\n#{data}")
      end
    end

    file_loaded(__FILE__)
  end
end
