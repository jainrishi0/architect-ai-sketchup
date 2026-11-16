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
      # thin warm-dark edges, no profiles (the owner's 13 references, 2026-11-10: an un-rendered drawing reads as an
      # illustration: fine lines on textured, softly shaded faces; without lines pale walls and joinery merge)
      'EdgeDisplayMode' => 1, 'EdgeColorMode' => 1, 'ForegroundColor' => Sketchup::Color.new(72, 64, 58),
      'DrawSilhouettes' => false, 'DrawDepthQue' => false, 'ExtendLines' => false, 'DrawLineEnds' => false, 'JitterEdges' => false,
      'SectionCutFilled' => true, 'SectionDefaultFillColor' => Sketchup::Color.new(214, 208, 198),
      'SectionDefaultCutColor' => Sketchup::Color.new(60, 56, 52), 'SectionCutWidth' => 1, 'DisplaySectionPlanes' => false,
      'DrawHorizon' => true, 'DrawGround' => true, 'GroundColor' => Sketchup::Color.new(186, 180, 166), 'GroundTransparency' => 0,
      'SkyColor' => Sketchup::Color.new(200, 218, 234), 'BackgroundColor' => Sketchup::Color.new(238, 236, 232),
      'AmbientOcclusion' => true, 'Texture' => true
    }.freeze
    # Light / Dark: at 85 / 42 off-white walls burnt to pure white (mouldings vanished) and ceilings went grey; a softer
    # sun with a strong ambient keeps panel joints, mouldings and fabric readable inside and out
    SHADOW = { 'DisplayShadows' => true, 'UseSunForAllShading' => true, 'Light' => 38, 'Dark' => 64,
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
      env = environment(model)
      set << "Environment: #{env}" if env
      # the owner's reference look (2026-11-15) over the older settings: white, thin dark edges, soft sun, grey poche
      if defined?(Present)
        pset, pmiss = Present.apply_look(model, 'clean_white')
        set |= pset
        missing = (missing | pmiss) - set
      end
      { 'set' => set, 'missing' => missing }
    end

    # Image-based lighting (SketchUp 2025+): a soft sky environment lights the model and shows in reflections, so
    # photoreal materials (metal, stone, glass) read in the viewport and windows look out on a sky, not a flat colour.
    # Uses an environment SketchUp installed with itself; nothing is downloaded. Returns its name, or nil.
    ENV_NAMES = ['Sky - Cloudy 2K IBL.ske', 'Sky - Mid-day 2K IBL.ske'].freeze

    def self.environment(model)
      return nil unless model.respond_to?(:environments)

      envs = model.environments
      env = envs.find { |e| e.name == 'ARCHITECT AI Sky' }
      unless env
        dirs = Dir.glob('C:/ProgramData/SketchUp/SketchUp 20*/SketchUp/Environments').sort.reverse
        file = ENV_NAMES.flat_map { |n| dirs.map { |d| File.join(d, n) } }.find { |f| File.file?(f) }
        return nil unless file

        env = envs.add('ARCHITECT AI Sky', file)
      end
      env.use_as_skydome = true
      env.use_for_reflections = true
      env.linked_sun = false
      envs.current = env
      env.name
    rescue StandardError => e
      warn "ARCHITECT AI environment: #{e.class}: #{e.message}"
      nil
    end
  end
end
