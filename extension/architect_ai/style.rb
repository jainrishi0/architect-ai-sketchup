# frozen_string_literal: true

module ArchitectAI
  # The presentation style of a built house in the SketchUp viewport (the owner, 2026-11-10: the model itself looked
  # childish). The template's default draws every edge black with thick profiles and fills section cuts black; a
  # professional working style reads form through light and shadow instead:
  # - no edges (the warm-grey edge colour stays set for anyone who turns edges back on), no profiles, no depth cue;
  # - sun shadows on, used for shading too;
  # - ambient occlusion in the corners where SketchUp offers it (2025+);
  # - a light warm poche on section cuts with a thin dark outline;
  # - sky and ground, so the house stands somewhere.
  # Only keys SketchUp reports are set; apply returns what was set and what this SketchUp lacks.
  module Style
    RENDER = {
      # no edge lines (the owner's reference, 2026-11-10: a draft reads by texture and shadow, like a render)
      'EdgeDisplayMode' => 0, 'EdgeColorMode' => 1, 'ForegroundColor' => Sketchup::Color.new(112, 106, 100),
      'DrawSilhouettes' => false, 'DrawDepthQue' => false, 'ExtendLines' => false, 'DrawLineEnds' => false, 'JitterEdges' => false,
      'SectionCutFilled' => true, 'SectionDefaultFillColor' => Sketchup::Color.new(214, 208, 198),
      'SectionDefaultCutColor' => Sketchup::Color.new(60, 56, 52), 'SectionCutWidth' => 1, 'DisplaySectionPlanes' => false,
      'DrawHorizon' => true, 'DrawGround' => true, 'GroundColor' => Sketchup::Color.new(186, 180, 166), 'GroundTransparency' => 0,
      'SkyColor' => Sketchup::Color.new(200, 218, 234), 'BackgroundColor' => Sketchup::Color.new(238, 236, 232),
      'AmbientOcclusion' => true, 'Texture' => true
    }.freeze
    SHADOW = { 'DisplayShadows' => true, 'UseSunForAllShading' => true, 'Light' => 85, 'Dark' => 42,
               'DisplayOnGroundPlane' => true, 'DisplayOnAllFaces' => true }.freeze

    def self.apply(model)
      ro, si = model.rendering_options, model.shadow_info
      set, missing = [], []
      RENDER.each do |k, v|
        next missing << k unless ro.keys.include?(k)

        ro[k] = v
        set << k
      end
      SHADOW.each do |k, v|
        next missing << k unless si.keys.include?(k)

        si[k] = v
        set << k
      end
      # SketchUp keeps ShadowTime as local time in UTC fields: 10:30 here is 10:30 at the model's location (morning sun)
      si['ShadowTime'] = Time.utc(2026, 3, 21, 10, 30) if si.keys.include?('ShadowTime')
      { 'set' => set, 'missing' => missing }
    end
  end
end
