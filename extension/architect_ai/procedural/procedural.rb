# Architect AI Procedural Design Engine - loader and menu.
# A native SketchUp engine for procedural geometry (docs/SKETCHUP_PROCEDURAL_ENGINE.md), loaded by ARCHITECT AI.
%w[core mesh shapes modify patterns casework architecture furniture kitchen sanitary neoclassical biophilic structure site manufacturing drawings benchmark benchmark_kitchen benchmark_living benchmark_restaurant benchmark_architecture benchmark_furniture benchmark_residence exchange blender_link tools tests].each { |f| require_relative f }

module ArchitectAI
  module Procedural
    # The engine's commands, as a submenu of ARCHITECT AI's own menu (one menu for the whole extension; main.rb calls it).
    def self.add_menu(menu)
      sub = menu.add_submenu('Procedural engine')
      sub.add_item('Run engine tests (geometry check)') do
        r = Tests.run(Sketchup.active_model, showcase: false)
        UI.messagebox("Procedural engine #{VERSION}: #{r['passed']}/#{r['total']} checks passed.\n\n" +
                      r['steps'].reject { |s| s['ok'] }.map { |s| "FAIL #{s['step']}: #{s['detail']}" }.first(10).join("\n"))
      end
      sub.add_item('Build showcase') { Tests.run(Sketchup.active_model, showcase: true) }
      sub.add_item('Blender window (separate application)...') { BlenderLink.panel }
      site = menu.add_submenu('Site: along selected edges')
      site.add_item('Railing / fence / boundary wall...') { Site.menu_fence }
      site.add_item('Road with kerbs and footpaths...') { Site.menu_road }
      sub
    end
  end
end
