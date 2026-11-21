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
      polish(model, set, missing)
      { 'set' => set, 'missing' => missing }
    end

    # The viewport finish without any render (owner, 2026-11-16: "always look exact same and professional without
    # renders"): no profile outlines, soft pale edges, soft ambient occlusion, a graded sun, soft curved surfaces and
    # materials graded to the reference palette. Runs last so no earlier variant can bring the black outline back.
    POLISH = { 'DrawSilhouettes' => false, 'SilhouetteWidth' => 1, 'DrawProfilesOnly' => false, 'EdgeColorMode' => 0,
               'ForegroundColor' => Sketchup::Color.new(168, 160, 150),
               'AmbientOcclusion' => true, 'AmbientOcclusionIntensity' => 0.8, 'AmbientOcclusionDistance' => 30.0,
               'AmbientOcclusionMultiplier' => 1.0 }.freeze
    POLISH_SUN = { 'UseSunForAllShading' => true, 'Light' => 58, 'Dark' => 50, 'EdgesCastShadows' => false }.freeze
    # a single room or a piece of furniture sits under its own ceiling: sun shadows would put all of it in shade (flat grey), so
    # its depth comes from face shading and ambient occlusion; a house or building keeps sun shadows
    ROOM_MAX_MM = 12_000
    SOFT_DEG = 20.0
    # rugs, bedding and cushions are drawn as ribs and folds: wider angle so they read as one soft wavy surface
    SOFT_PARTS = /rug|rib|duvet|throw|pillow|cushion|bolster|blanket|boucle|quilt|sheet|mattress/i
    SOFT_PARTS_DEG = 75.0
    BOX_FACES = 12
    SOFT_BUDGET_S = 25
    SOFT_MAX_EDGES = 600_000
    # finish name => tint colour: the texture keeps its grain and tone, the hue is the reference's (greige oak, not red)
    GRADE = { 'AI Dark Parquet' => [128, 108, 88], 'AI Natural Oak' => [182, 154, 120], 'AI Teak' => [150, 118, 84],
              'AI Light Oak Planks' => [190, 166, 134], 'AI Textured White Duvet' => [214, 208, 196],
              # bed linen and velvets in the photo's greige (the library photos are tinted: the tint is the colour)
              'AI Greige Velvet' => [150, 138, 124], 'AI Greige Velvet Tray' => [150, 138, 124], 'AI Deep Greige Velvet' => [140, 128, 114],
              'AI Light Greige Velvet' => [172, 162, 150], 'AI Greige Bolster' => [160, 148, 132], 'AI Crinkled Grey-Beige Duvet' => [196, 188, 176],
              'AI Cream Percale' => [204, 196, 182], 'AI Charcoal Velvet Throw' => [86, 76, 66], 'AI Grey-Beige Jacquard' => [186, 178, 166] }.freeze

    def self.polish(model, set, missing)
      ro, si = model.rendering_options, model.shadow_info
      POLISH.each { |k, v| ro.keys.include?(k) ? (ro[k] = v; set << k) : missing << k }
      POLISH_SUN.each { |k, v| si.keys.include?(k) ? (si[k] = v; set << k) : missing << k }
      # low late-afternoon sun: sloped faces (folds, ribs, cushions) shade from Light to Dark instead of one flat tone
      si['ShadowTime'] = Time.utc(2026, 3, 21, 16, 30) if si.keys.include?('ShadowTime')
      si['DisplayShadows'] = false if si.keys.include?('DisplayShadows')
      set << "soft edges: #{soften(model)}"
      set << "graded materials: #{grade(model)}"
    rescue StandardError => e
      warn "ARCHITECT AI polish: #{e.class}: #{e.message}"
    end

    # Edges between near-coplanar faces become soft + smooth, so curved or padded parts read as one surface instead of
    # facets, and grid lines inside a flat wall vanish. Sharp edges (box corners, joinery > SOFT_DEG) stay.
    def self.soften(model)
      lim = SOFT_DEG.degrees
      n = 0
      seen = {}
      deadline = Time.now + SOFT_BUDGET_S
      walk = lambda do |ents, lm = lim|
        ents.each do |e|
          if e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
            next if e.hidden? || (e.layer && (!e.layer.visible? || e.layer.name =~ /reflection/i)) # the mirror's reflection copy (tens of thousands of faces) is a viewport illusion: not worth a pass
            d = e.respond_to?(:definition) ? e.definition : nil
            next if d && seen[d.object_id]

            seen[d.object_id] = true if d
            soft = ([e.name, e.material && e.material.name, d && d.name].join(' ')) =~ SOFT_PARTS
            walk.call(d ? d.entities : e.entities, soft ? SOFT_PARTS_DEG.degrees : lm)
          end
        end
        faces_n = ents.grep(Sketchup::Face).size
        next if faces_n <= BOX_FACES # a box has only right-angle edges: nothing to soften, and most parts are boxes (the pass took ~140 s on a bedroom)

        edges = ents.grep(Sketchup::Edge)
        sample = edges.first(40)
        next if sample.size >= 20 && sample.count { |x| x.soft? && x.smooth? } >= sample.size * 0.9 # already smooth (the builder marks its soft meshes)
        next if Time.now > deadline # a huge model: the rest keeps its edges (shortcut: ~25 s budget for this cosmetic pass)

        edges.each_with_index do |ed, i|
          break if i % 2000 == 1999 && Time.now > deadline # one huge group (a cloth mesh) must not eat the whole budget

          next if ed.soft? && ed.smooth?
          next unless ed.faces.size == 2
          next if n > SOFT_MAX_EDGES

          f1, f2 = ed.faces
          next unless f1.normal.angle_between(f2.normal) < lm

          ed.soft = true
          ed.smooth = true
          n += 1
        end
      end
      walk.call(model.entities)
      n
    end

    # A dark red-brown parquet scan reads as a dark red floor; the owner's rooms use greige oak planks, so those finishes take
    # the light oak scan (when the model has it) at plank scale, tinted greige. Other graded finishes only change tint.
    FLOOR_FROM = { 'AI Dark Parquet' => 'AI Natural Oak' }.freeze

    # Library scan with real plank joints (9 boards per tile, boards ~195 mm wide, matt greige-brown oak)
    FLOOR_PLANKS = { 'AI Dark Parquet' => true, 'AI Natural Oak' => false }.freeze
    PLANK_TILE_MM = 1750

    def self.plank_file
      rel = 'assets/textures/wood_floor/wood_floor_diff_1k.jpg'
      [File.expand_path("../../../#{rel}", __FILE__), File.join(ENV['ARCHITECT_AI_ASSETS'].to_s, rel)].find { |f| File.file?(f) }
    end

    # plain finishes: warm white ceilings and paint (a grey Dark-level cast on a cool white reads as a grey ceiling)
    COLOR_GRADE = { 'AI Gypsum Board' => [206, 198, 184], 'AI Warm White Paint' => [226, 218, 204], 'AI White Paint' => [230, 224, 212],
                    'AI LED Emitter (assign light in renderer)' => [255, 214, 150], 'AI Opal Glass' => [240, 214, 160], 'AI Light Fitting White' => [250, 232, 196],
                    'AI Polished Bronze' => [108, 88, 68], 'AI Brushed Bronze Gold' => [120, 104, 78] }.freeze

    def self.grade(model)
      n = 0
      COLOR_GRADE.each do |name, rgb|
        m = model.materials[name]
        next unless m && !m.texture

        m.color = Sketchup::Color.new(*rgb)
        n += 1
      end
      GRADE.each do |name, rgb|
        m = model.materials[name]
        next unless m && m.texture
        next if m.get_attribute(Builder::DICT, 'fixed_colour') # a finish whose colour was fitted to a photo (bedroom_furn) keeps it

        planks = FLOOR_PLANKS[name] && plank_file
        donor = model.materials[FLOOR_FROM[name].to_s]
        file = planks || (donor && donor.texture && donor.texture.filename)
        m.texture = [file, (planks ? PLANK_TILE_MM : 1200).mm, (planks ? PLANK_TILE_MM : 1200).mm] if file && File.file?(file)
        m.color = Sketchup::Color.new(*rgb)
        m.colorize_type = Sketchup::Material::COLORIZE_TINT
        n += 1
      end
      model.materials.each do |m|
        if m.name =~ /smoked glass/i then m.color = Sketchup::Color.new(58, 46, 38); m.alpha = 0.55; n += 1 # dark bronze, translucent
        elsif m.name =~ /clear glass|^ai glass/i && m.alpha > 0.4 then m.alpha = 0.3; n += 1
        elsif m.name =~ /mirror/i && m.name !~ /smoked bronze/i
          # the photo's mirrors are smoked warm-grey bronze, not orange/tan: the four bands of a bronze mirror wall differ only slightly
          idx = m.name[/(\d+)\s*$/, 1].to_i
          base = [[120, 109, 97], [112, 102, 91], [128, 116, 104], [116, 106, 95], [122, 111, 99]][idx % 5]
          m.color = Sketchup::Color.new(*base)
          m.alpha = 1.0
          n += 1
        end
      end
      n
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
