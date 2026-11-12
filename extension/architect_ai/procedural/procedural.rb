# Architect AI Procedural Design Engine - loader and menu.
# A native SketchUp engine for procedural geometry (docs/SKETCHUP_PROCEDURAL_ENGINE.md), loaded by ARCHITECT AI.
%w[core mesh shapes modify patterns casework architecture furniture kitchen sanitary neoclassical biophilic structure manufacturing drawings benchmark benchmark_kitchen benchmark_living benchmark_restaurant benchmark_architecture benchmark_furniture benchmark_residence exchange blender_link tools tests].each { |f| require_relative f }

module ArchitectAI
  module Procedural
    unless file_loaded?(__FILE__)
      menu = UI.menu('Extensions').add_submenu('Architect AI Procedural Design Engine')
      menu.add_item('Run engine tests (geometry check)') do
        r = Tests.run(Sketchup.active_model, showcase: false)
        UI.messagebox("Procedural engine #{VERSION}: #{r['passed']}/#{r['total']} checks passed.\n\n" +
                      r['steps'].reject { |s| s['ok'] }.map { |s| "FAIL #{s['step']}: #{s['detail']}" }.first(10).join("\n"))
      end
      menu.add_item('Build showcase') { Tests.run(Sketchup.active_model, showcase: true) }
      menu.add_item('Blender window (separate application)...') { BlenderLink.panel }
      file_loaded(__FILE__)
    end
  end
end
