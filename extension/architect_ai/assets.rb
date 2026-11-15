require 'json'
require 'fileutils'
require 'digest'
require 'zlib'
require 'time'
require_relative 'thumb_render'

module ArchitectAI
  # The Assets library: one catalogue of furniture, materials and wall / ceiling treatments, built-in and the owner's
  # own, with rooms, categories, colour families, favourites and thumbnails (the owner, 2026-11-15: every material and
  # every piece of furniture visible, sorted room-wise, with filters; their own materials and .skp files added).
  #
  #   <Models.root>/<kind>/*.skp                    the model library as before (models.rb): the engine uses these
  #   <Models.root>/_assets/models/<category>/*.skp  pieces with no engine kind (sanitary, appliances, unsorted ...)
  #   <Models.root>/_assets/assets.json              names, rooms, categories, favourites, last use
  #   <Models.root>/_assets/thumbs/*.png             thumbnails
  #   <Models.root>/_materials/<category>/           the owner's materials: .skm and the texture image
  #
  # Everything lives in the owner's library folder (A:\SKETCHUP when it exists), never in the repository. Built-in
  # items come from the engine (finishes, furniture templates) and from the design vocabulary (treatments, fixtures).
  module Assets
    ROOMS = %w[living bedroom kids kitchen dining bathroom study hallway prayer entertainment outdoor any].freeze
    FURNITURE_CATS = ['sofa', 'chair', 'bed', 'table', 'wardrobe', 'storage', 'kitchen', 'appliance', 'sanitary', 'plumbing fixture',
                      'light', 'decor', 'plant', 'rug', 'curtain', 'unsorted'].freeze
    MATERIAL_CATS = %w[wood stone tile paint glass metal fabric laminate plaster wallpaper concrete other].freeze
    TREATMENT_CATS = ['feature wall', 'panelling', 'partition', 'ceiling'].freeze
    COLOURS = %w[white grey black beige brown red orange yellow green blue purple pink metallic clear].freeze
    MAX_SKP = 80 * 1024 * 1024
    MAX_IMAGE = 40 * 1024 * 1024
    # the engine's finish categories in this vocabulary
    FINISH_CAT = { 'board' => 'laminate', 'leather' => 'fabric', 'masonry' => 'concrete' }.freeze
    KIND_ROOM = { 'sofa' => 'living', 'armchair' => 'living', 'coffee_table' => 'living', 'side_table' => 'living', 'console' => 'living',
                  'tv_unit' => 'living', 'bed' => 'bedroom', 'bed_single' => 'bedroom', 'bedside' => 'bedroom', 'dining_table' => 'dining',
                  'dining_chair' => 'dining', 'desk' => 'study', 'office_chair' => 'study' ,
                  'dressing_table' => 'bedroom', 'chest_tall' => 'bedroom', 'bed_bench' => 'bedroom', 'wardrobe_sliding' => 'bedroom', 'bed_single_storage' => 'bedroom', 'bed_queen_storage' => 'bedroom', 'bed_king_storage' => 'bedroom', 'bunk_bed' => 'kids', 'crib' => 'kids', 'study_desk_kids' => 'kids', 'toy_storage' => 'kids', 'sofa_sectional' => 'living', 'recliner' => 'living', 'tv_wall_unit' => 'living', 'display_cabinet' => 'living', 'pouf' => 'living', 'nesting_tables' => 'living', 'swing_jhula' => 'living', 'dining_set_4' => 'dining', 'dining_set_6' => 'dining', 'dining_set_8' => 'dining', 'crockery_unit' => 'dining', 'bar_counter' => 'dining', 'bar_stool' => 'dining', 'kitchen_tall' => 'kitchen', 'kitchen_run' => 'kitchen', 'kitchen_island' => 'kitchen', 'breakfast_counter' => 'kitchen', 'vanity_basin' => 'bathroom', 'mirror_cabinet' => 'bathroom', 'shower_partition' => 'bathroom', 'towel_rail' => 'bathroom', 'wc_fitting' => 'bathroom', 'l_desk' => 'study', 'executive_chair' => 'study', 'filing_cabinet' => 'study', 'open_shelf' => 'study', 'shoe_cabinet_seat' => 'hallway', 'console_table' => 'any', 'coat_rack_wall' => 'hallway', 'coat_stand' => 'hallway', 'key_mirror_unit' => 'hallway', 'pooja_unit' => 'prayer', 'pooja_wall_unit' => 'prayer', 'planter_box' => 'outdoor', 'garden_bench' => 'outdoor', 'deck_chair' => 'outdoor', 'patio_umbrella' => 'outdoor', 'bar_unit' => 'entertainment', 'gaming_desk' => 'entertainment', 'pendant' => 'any', 'floor_lamp' => 'any', 'table_lamp' => 'any', 'wall_sconce' => 'any'}.freeze
    KIND_CAT = { 'sofa' => 'sofa', 'armchair' => 'chair', 'bed' => 'bed', 'bed_single' => 'bed', 'bedside' => 'table', 'coffee_table' => 'table',
                 'side_table' => 'table', 'console' => 'table', 'dining_table' => 'table', 'dining_chair' => 'chair', 'desk' => 'table',
                 'office_chair' => 'chair', 'tv_unit' => 'storage', 'bench' => 'chair', 'plant' => 'plant', 'floor_lamp' => 'light',
                 'table_lamp' => 'light', 'pendant' => 'light', 'rug' => 'rug' ,
                 'dressing_table' => 'table', 'chest_tall' => 'storage', 'bed_bench' => 'chair', 'wardrobe_sliding' => 'wardrobe', 'bed_single_storage' => 'bed', 'bed_queen_storage' => 'bed', 'bed_king_storage' => 'bed', 'bunk_bed' => 'bed', 'crib' => 'bed', 'study_desk_kids' => 'table', 'toy_storage' => 'storage', 'sofa_sectional' => 'sofa', 'recliner' => 'chair', 'tv_wall_unit' => 'storage', 'display_cabinet' => 'storage', 'pouf' => 'chair', 'nesting_tables' => 'table', 'swing_jhula' => 'chair', 'dining_set_4' => 'table', 'dining_set_6' => 'table', 'dining_set_8' => 'table', 'crockery_unit' => 'storage', 'bar_counter' => 'table', 'bar_stool' => 'chair', 'kitchen_tall' => 'kitchen', 'kitchen_run' => 'kitchen', 'kitchen_island' => 'kitchen', 'breakfast_counter' => 'table', 'vanity_basin' => 'sanitary', 'mirror_cabinet' => 'storage', 'shower_partition' => 'sanitary', 'towel_rail' => 'sanitary', 'wc_fitting' => 'plumbing fixture', 'l_desk' => 'table', 'executive_chair' => 'chair', 'filing_cabinet' => 'storage', 'open_shelf' => 'storage', 'shoe_cabinet_seat' => 'storage', 'console_table' => 'table', 'coat_rack_wall' => 'storage', 'coat_stand' => 'storage', 'key_mirror_unit' => 'decor', 'pooja_unit' => 'storage', 'pooja_wall_unit' => 'storage', 'planter_box' => 'plant', 'garden_bench' => 'chair', 'deck_chair' => 'chair', 'patio_umbrella' => 'decor', 'bar_unit' => 'storage', 'gaming_desk' => 'table', 'pendant' => 'light', 'floor_lamp' => 'light', 'table_lamp' => 'light', 'wall_sconce' => 'light'}.freeze # every other kind: decor

    # File-name keywords (English and common Hindi-English words), first match wins: [pattern, category, room, engine kind].
    KEYWORDS = [
      [/sofa|couch|settee|sectional|love ?seat|diwan|divan/, 'sofa', 'living', 'sofa'],
      [/arm ?chair|recliner|lounge chair|accent chair/, 'chair', 'living', 'armchair'],
      [/dining table/, 'table', 'dining', 'dining_table'],
      [/dining chair/, 'chair', 'dining', 'dining_chair'],
      [/office chair|study chair|task chair/, 'chair', 'study', 'office_chair'],
      [/coffee table|cent(re|er) table|teapoy/, 'table', 'living', 'coffee_table'],
      [/side table|end table/, 'table', 'living', 'side_table'],
      [/bed ?side|night ?stand/, 'table', 'bedroom', 'bedside'],
      [/console/, 'table', 'living', 'console'],
      [/\bdesk\b|study table|work ?station|computer table/, 'table', 'study', 'desk'],
      [/single bed|bed single|bunk/, 'bed', 'bedroom', 'bed_single'],
      [/\bbed\b|palang|charpai|\bcot\b/, 'bed', 'bedroom', 'bed'],
      [/wardrobe|almirah|almari|closet|cupboard|dresser|chest of drawers/, 'wardrobe', 'bedroom', nil],
      [/\btv\b|television|media unit|entertainment unit/, 'storage', 'living', 'tv_unit'],
      [/kitchen sink|\bsink\b/, 'plumbing fixture', 'kitchen', nil],
      [/\bhob\b|chimney|stove|chulha|cook ?top|\boven\b|microwave|fridge|refrigerator|dish ?washer|purifier/, 'appliance', 'kitchen', nil],
      [/washing machine|\bfan\b|pankha|\bac\b|air ?conditioner|cooler|geyser/, 'appliance', 'any', nil],
      [/\bwc\b|toilet|commode|water closet|urinal|bidet|basin|lavatory|vanity|bath ?tub|jacuzzi/, 'sanitary', 'bathroom', nil],
      [/shower|\btap\b|faucet|mixer|spout|\bnal\b|jet spray|towel (rail|rod|ring)|floor drain|cistern|flush/, 'plumbing fixture', 'bathroom', nil],
      [/kitchen|modular|counter ?top/, 'kitchen', 'kitchen', nil],
      [/book ?case|book ?shel|shelf|shelves|\brack\b|cabinet|sideboard|crockery|shoe/, 'storage', 'any', nil],
      [/pendant|chandelier|jhoomar|hanging light/, 'light', 'any', 'pendant'],
      [/floor lamp/, 'light', 'living', 'floor_lamp'],
      [/\blamp\b/, 'light', 'any', 'table_lamp'],
      [/light|sconce|\bspot\b|\bled\b|batti/, 'light', 'any', nil],
      [/plant|\btree\b|\bpalm\b|bonsai|gamla|paudha|flower/, 'plant', 'any', 'plant'],
      [/\brug\b|carpet|\bdari\b|durrie|\bmat\b/, 'rug', 'any', 'rug'],
      [/curtain|drape|\bblind|parda/, 'curtain', 'any', nil],
      [/mirror|aaina|sheesha/, 'decor', 'any', 'mirror'],
      [/\bart\b|painting|\bframe\b|poster/, 'decor', 'any', 'art'],
      [/\bvase\b/, 'decor', 'any', 'vase'],
      [/\bbooks?\b/, 'decor', 'any', 'books'],
      [/\bbench\b/, 'chair', 'any', 'bench'],
      [/ottoman|pouf|stool|mooda|mudda|chair|kursi/, 'chair', 'any', nil],
      [/table|\bmez\b/, 'table', 'any', nil],
      [/swing|jhoola|jhula|garden|outdoor|patio|parasol/, 'decor', 'outdoor', nil],
      [/mandir|temple|pooja|puja|sculpture|statue|clock|showpiece|decor/, 'decor', 'any', 'decor']
    ].freeze

    # Built-in wall, partition and ceiling treatments: the design vocabulary of the engine (design_spec.py PANELS,
    # wall_feature, rails, ceiling; partitions.py KINDS). `edit` is the room design edit a treatment stands for.
    TREATMENTS = [
      ['panels_neoclassical', 'Neoclassical panelling (dado rail, framed panels)', 'panelling', { 'field' => 'panels', 'value' => 'neoclassical' }],
      ['panels_art_deco', 'Art deco panelling (mouldings, upholstered feature wall)', 'panelling', { 'field' => 'panels', 'value' => 'art_deco' }],
      ['panels_wainscot', 'Wainscot panelling', 'panelling', { 'field' => 'panels', 'value' => 'wainscot' }],
      ['panels_niche', 'Wall niches', 'panelling', { 'field' => 'panels', 'value' => 'niche' }],
      ['rail_dado', 'Dado rail', 'panelling', { 'field' => 'rails', 'value' => { 'dado' => true } }],
      ['rail_picture', 'Picture rail', 'panelling', { 'field' => 'rails', 'value' => { 'picture' => true } }],
      ['wall_feature', 'Feature wall (one wall in its own finish)', 'feature wall', { 'field' => 'wall_feature', 'value' => { 'side' => 'longest', 'finish' => nil } }],
      ['partition_glass', 'Glass partition (framed)', 'partition', nil],
      ['partition_timber', 'Timber partition', 'partition', nil],
      ['partition_slats', 'Slatted screen', 'partition', nil],
      ['ceiling_cove', 'Cove ceiling (lit)', 'ceiling', { 'field' => 'ceiling', 'value' => { 'type' => 'cove', 'width_mm' => 420, 'drop_mm' => 220 } }],
      ['ceiling_flat', 'Flat ceiling', 'ceiling', { 'field' => 'ceiling', 'value' => { 'type' => 'flat' } }]
    ].freeze
    # Fixtures the house build places by its own rules (bathroom plan, lighting design): shown, not placed one by one.
    FIXTURES = [
      ['wc', 'WC', 'sanitary', 'bathroom', nil], ['basin', 'Wash basin', 'sanitary', 'bathroom', nil],
      ['bath', 'Bath', 'sanitary', 'bathroom', nil], ['shower', 'Shower', 'plumbing fixture', 'bathroom', nil],
      ['downlights', 'Downlights (grid)', 'light', 'any', { 'field' => 'lighting', 'value' => { 'downlights' => 'grid' } }],
      ['pendants', 'Pendant light', 'light', 'any', { 'field' => 'lighting', 'value' => { 'pendants' => true } }],
      ['track', 'Track light', 'light', 'any', { 'field' => 'lighting', 'value' => { 'track' => true } }],
      ['wall_lights', 'Wall lights (pair)', 'light', 'any', { 'field' => 'lighting', 'value' => { 'wall_lights' => true } }]
    ].freeze
    TEMPLATE_ROOM = { 'living' => 'living', 'bedroom' => 'bedroom', 'dining' => 'dining', 'kitchen' => 'kitchen', 'office' => 'study' }.freeze

    @builtin = nil
    @specs = {} # built-in finish id => the engine's material record
    def self.spec(id) = @specs.fetch(id) # the engine record of a built-in finish (inspector.rb)

    def self.root = Models.root
    def self.dir = File.join(root, '_assets')
    def self.thumbs = File.join(dir, 'thumbs')
    def self.materials_dir = File.join(root, '_materials')
    def self.store_file = File.join(dir, 'assets.json')

    def self.store
      data = File.file?(store_file) ? JSON.parse(File.read(store_file)) : {}
      data = {} unless data.is_a?(Hash)
      data['items'] = {} unless data['items'].is_a?(Hash)
      data['favourites'] = [] unless data['favourites'].is_a?(Array)
      data['used'] = {} unless data['used'].is_a?(Hash)
      data
    rescue JSON::ParserError
      raise IOError, "#{store_file} is not valid JSON: fix or remove it first"
    end

    def self.save(data)
      FileUtils.mkdir_p(dir)
      tmp = "#{store_file}.tmp"
      File.write(tmp, JSON.pretty_generate(data.merge('v' => 1)))
      File.rename(tmp, store_file) # the old file stays whole until the new one is complete
    end

    def self.now = Time.now.strftime('%Y-%m-%dT%H:%M:%S')
    def self.safe(name) = name.to_s.gsub(/[^\w .()-]/, '_').strip[0, 60]
    def self.url(path) = path && File.file?(path) ? "file:///#{File.expand_path(path).gsub(' ', '%20')}" : nil
    def self.thumb_file(id) = File.join(thumbs, "#{Digest::MD5.hexdigest(id)[0, 16]}.png")

    # A file inside <library>/<sub...>: folders compared on disk (Windows short and long names are one folder).
    def self.inside?(path, *sub)
      path = File.expand_path(path.to_s)
      return false if path.split('/').include?('..')

      top = File.join(root, *sub)
      return false unless Dir.exist?(top)

      d = File.dirname(path)
      d = File.dirname(d) until File.identical?(d, top) || File.dirname(d) == d
      File.identical?(d, top)
    rescue SystemCallError
      false
    end

    # ---- vocabulary -------------------------------------------------------------------------------------------

    # Colour family from rgb: metals and glass by category, low saturation by value, the rest by hue.
    def self.colour_family(rgb, category = nil, alpha = nil)
      return 'metallic' if category == 'metal'
      return 'clear' if category == 'glass' || (alpha && alpha.to_f < 0.9)
      return nil unless rgb.is_a?(Array) && rgb.size >= 3

      r, g, b = rgb.first(3).map { |v| v.to_f / 255 }
      max, min = [r, g, b].max, [r, g, b].min
      v = max
      s = max.zero? ? 0.0 : (max - min) / max
      return v > 0.82 ? 'white' : (v < 0.25 ? 'black' : 'grey') if s < 0.12 || v < 0.12

      d = max - min
      h = if max == r then 60 * (((g - b) / d) % 6)
          elsif max == g then 60 * ((b - r) / d + 2)
          else 60 * ((r - g) / d + 4)
          end
      if h >= 15 && h < 65 # the warm band: beige and brown before orange and yellow
        return 'beige' if s < 0.42 && v > 0.62
        return 'brown' if v < 0.62 || s < 0.42
        return h < 40 ? 'orange' : 'yellow'
      end
      return v < 0.45 && s < 0.75 ? 'brown' : (s < 0.4 && v > 0.75 ? 'pink' : 'red') if h < 15 || h >= 345
      return 'green' if h < 170
      return 'blue' if h < 260
      return 'purple' if h < 300

      'pink'
    end

    # Room, category and engine kind guessed from a name; category "unsorted" when no keyword fits.
    def self.guess(name)
      text = name.to_s.downcase.gsub(/[_\-.,()\d]+/, ' ').squeeze(' ').strip
      hit = KEYWORDS.find { |re, *_| text =~ re }
      hit ? { 'category' => hit[1], 'room' => hit[2], 'kind' => hit[3] } : { 'category' => 'unsorted', 'room' => 'any', 'kind' => nil }
    end

    # Where a piece goes: the owner's room and category where given, else guessed from the name. A category that is an
    # engine kind (or names one: "couch") files the piece under that kind; any other label is kept as the category.
    def self.classify(name, room, category)
      g = guess(name)
      cat = category.to_s.strip.downcase
      unless cat.empty?
        k = cat.tr(' ', '_')
        g = if Models::KINDS.include?(k) then { 'category' => KIND_CAT.fetch(k, 'decor'), 'room' => KIND_ROOM.fetch(k, g['room']), 'kind' => k }
            elsif FURNITURE_CATS.include?(cat) then { 'category' => cat, 'room' => g['room'], 'kind' => g['category'] == cat ? g['kind'] : nil }
            elsif (c = guess(cat))['category'] != 'unsorted' then c.merge('label' => cat)
            else { 'category' => safe(cat)[0, 40], 'room' => g['room'], 'kind' => nil }
            end
      end
      g['room'] = room.to_s if ROOMS.include?(room.to_s)
      g
    end

    # ---- the owner's items ------------------------------------------------------------------------------------

    def self.skp_files
      kinds = Models::KINDS.flat_map { |k| Dir.glob(File.join(root, k, '*.skp')).sort.map { |f| [k, f] } }
      kinds + Dir.glob(File.join(dir, 'models', '*', '*.skp')).sort.map { |f| [nil, f] }
    end

    # A library file's path below the library folder. Dir.glob gives a Windows long name where the folder was set by
    # its short name (RISHIJ~1), so the folders are matched on disk, not by text length.
    def self.rel(path)
      path = File.expand_path(path)
      return path[(root.size + 1)..] if path.start_with?("#{root}/")

      parts = []
      until File.identical?(path, root)
        parts.unshift(File.basename(path))
        up = File.dirname(path)
        raise ArgumentError, "#{parts.join('/')} is not inside the library folder" if up == path

        path = up
      end
      parts.join('/')
    end

    def self.own_furniture(data)
      index = File.file?(f = File.join(root, 'index.json')) ? (JSON.parse(File.read(f)) rescue {}) : {}
      skp_files.map do |kind, path|
        id = "skp:#{rel(path)}"
        m = data['items'][id]
        m = {} unless m.is_a?(Hash)
        c = index.is_a?(Hash) && index[path].is_a?(Hash) ? index[path] : {}
        size = m['size_mm'] || (c['w'] ? [c['w'], c['d'], c['h']] : nil)
        { 'id' => id, 'type' => 'furniture', 'name' => m['name'] || File.basename(path, '.skp'),
          'room' => m['room'] || KIND_ROOM.fetch(kind, 'any'), 'category' => m['category'] || (kind ? KIND_CAT.fetch(kind, 'decor') : File.basename(File.dirname(path))),
          'label' => m['label'], 'kind' => kind, 'colour_family' => nil, 'rgb' => nil, 'size_mm' => size, 'source' => 'mine',
          'thumb' => url(thumb_file(id)), 'added' => m['added'] || File.mtime(path).strftime('%Y-%m-%dT%H:%M:%S'), 'path' => path }
      end
    end

    def self.own_materials(data)
      data['items'].filter_map do |id, m|
        next nil unless id.start_with?('mat:') && m.is_a?(Hash) && !m['name'].to_s.empty?

        { 'id' => id, 'type' => 'material', 'name' => m['name'], 'room' => m['room'] || 'any', 'category' => m['category'], 'label' => m['label'],
          'colour_family' => colour_family(m['rgb'], m['category'], m['alpha']), 'rgb' => m['rgb'], 'size_mm' => m['tile_mm'], 'source' => 'mine',
          'thumb' => url(thumb_file(id)), 'added' => m['added'], 'texture' => m['texture'] && File.join(root, m['texture']) }
      end
    end

    # ---- built-in items ---------------------------------------------------------------------------------------

    # Finishes and furniture templates from the engine (cached for the session), treatments and fixtures from the
    # tables above. Yields (items, error text or nil): with the engine down the tables still list.
    def self.builtin(&blk)
      return blk.call(@builtin, nil) if @builtin

      fixed = TREATMENTS.map do |id, name, cat, edit|
        { 'id' => "trt:#{id}", 'type' => 'treatment', 'name' => name, 'room' => 'any', 'category' => cat, 'colour_family' => nil, 'rgb' => nil,
          'size_mm' => nil, 'source' => 'builtin', 'thumb' => nil, 'added' => nil, 'edit' => edit }
      end
      fixed += FIXTURES.map do |id, name, cat, room, edit|
        { 'id' => "fix:#{id}", 'type' => 'furniture', 'name' => name, 'room' => room, 'category' => cat, 'colour_family' => nil, 'rgb' => nil,
          'size_mm' => nil, 'source' => 'builtin', 'thumb' => nil, 'added' => nil, 'edit' => edit, 'fixture' => true }
      end
      Bridge.get('/v1/materials') do |ok, d|
        mats = ok && d.is_a?(Hash) ? Array(d['materials']).map { |m| finish_item(m) } : []
        Bridge.get('/v1/furniture2/catalog') do |ok2, d2|
          tpls = ok2 && d2.is_a?(Hash) ? Array(d2['templates']).map { |t| template_item(t) } : []
          all = mats + tpls + fixed
          @builtin = all if ok && ok2
          blk.call(all, ok && ok2 ? nil : "AI engine not reached: built-in #{ok ? '' : 'finishes '}#{ok2 ? '' : 'furniture templates '}missing (#{ok ? d2 : d})")
        end
      end
    end

    def self.finish_item(m)
      id = "fin:#{m['id']}"
      @specs[id] = m
      cat = m['category'].to_s.downcase
      cat = FINISH_CAT.fetch(cat, MATERIAL_CATS.include?(cat) ? cat : 'other')
      tex = m['texture']
      direct = tex && tex['available'] && !tex['tint'] && tex['maps'] && tex['maps']['diff'] # the texture image is the picture
      direct = nil unless direct && File.file?(direct)
      { 'id' => id, 'type' => 'material', 'name' => m['name'], 'room' => 'any', 'category' => cat, 'label' => cat == 'other' ? m['category'] : nil,
        'colour_family' => colour_family(m['color'], cat, m['alpha']), 'rgb' => m['color'], 'size_mm' => tex && tex['available'] ? tex['tile_mm'] : nil,
        'source' => 'builtin', 'thumb' => nil, 'added' => nil, 'direct' => direct ? true : false } # its 3D preview comes from thumb_render.rb
    end

    def self.template_item(t)
      id = t['id'].to_s
      room = KIND_ROOM[id] || (ROOMS.include?(t['room'].to_s) ? t['room'].to_s : TEMPLATE_ROOM.fetch(t['category'].to_s.downcase, 'any'))
      cat = KIND_CAT[id] || (FURNITURE_CATS.include?(t['asset_category'].to_s) ? t['asset_category'].to_s : nil) ||
            (room == 'kitchen' ? 'kitchen' : guess(t['name'])['category'])
      { 'id' => "tpl:#{id}", 'type' => 'furniture', 'name' => t['name'], 'room' => room, 'category' => cat, 'styles' => t['styles'],
        'colour_family' => nil, 'rgb' => nil, 'size_mm' => nil, 'source' => 'builtin', 'thumb' => nil, 'added' => nil, 'template' => t['id'] }
    end

    # Every item, with favourites, last use and cached thumbnails filled in. Yields (items, engine error or nil).
    def self.all(&blk)
      data = store
      builtin do |fixed, err|
        items = own_furniture(data) + own_materials(data) + fixed.map(&:dup)
        items.each do |i|
          i['favourite'] = data['favourites'].include?(i['id'])
          i['used'] = data['used'][i['id']]
          i['thumb'] ||= url(thumb_file(i['id']))
        end
        blk.call(items, err, data)
      end
    end

    PUBLIC_KEYS = %w[id type name room category label kind colour_family rgb size_mm source thumb favourite added used].freeze

    def self.facets(items)
      %w[type room category colour_family source].to_h do |k|
        [k, items.map { |i| i[k] }.compact.tally.sort_by { |n, c| [-c, n] }.to_h]
      end
    end

    # ---- actions ----------------------------------------------------------------------------------------------

    def self.list(args, &done)
      all do |items, err, _|
        type = args['type'].to_s
        items = items.select { |i| i['type'] == type } if %w[furniture material treatment].include?(type)
        source = args['source'].to_s
        items = items.select { |i| i['source'] == source } if %w[mine builtin].include?(source)
        items = items.select { |i| i['favourite'] } if args['favourites'] == true
        words = args['search'].to_s.downcase.split
        unless words.empty?
          items = items.select do |i|
            text = i.values_at('name', 'category', 'label', 'room', 'colour_family', 'kind').compact.join(' ').downcase.tr('_', ' ')
            words.all? { |w| text.include?(w) }
          end
        end
        chips = facets(items) # counts before the room / category / colour chips narrow the list
        rooms, cats, cols = %w[room category colour].map { |k| Array(args[k]).map { |v| v.to_s.downcase }.reject(&:empty?) }
        items = items.select { |i| rooms.include?(i['room']) || (i['room'] == 'any' && args['exact_room'] != true) } unless rooms.empty? || rooms == ['all']
        items = items.select { |i| cats.include?(i['category']) || cats.include?(i['label']) || cats.include?(i['kind']) } unless cats.empty?
        items = items.select { |i| cols.include?(i['colour_family']) } unless cols.empty?
        items = case args['sort'].to_s
                when 'recent' then items.sort_by { |i| i['name'].downcase }.sort_by.with_index { |i, n| [(i['used'] || i['added']) ? 0 : 1, n] }.then { |l| l.select { |i| i['used'] || i['added'] }.sort_by { |i| i['used'] || i['added'] }.reverse + l.reject { |i| i['used'] || i['added'] } }
                when 'colour' then items.sort_by { |i| [COLOURS.index(i['colour_family']) || 99, i['rgb'] ? -i['rgb'].sum : 0, i['name'].downcase] }
                when 'size' then items.sort_by { |i| [i['size_mm'] ? 0 : 1, i['size_mm'] ? i['size_mm'].max.to_f : 0, i['name'].downcase] }
                else items.sort_by { |i| [i['name'].downcase, i['id']] }
                end
        total = items.size
        offset = [args['offset'].to_i, 0].max
        limit = args['limit'].to_i.positive? ? [args['limit'].to_i, 500].min : 60
        page = items[offset, limit] || []
        done.call(true, "#{total} item(s)#{err ? ". #{err}" : ''}",
                  { 'items' => page.map { |i| i.slice(*PUBLIC_KEYS) }, 'total' => total, 'offset' => offset, 'limit' => limit, 'facets' => chips,
                    'folder' => root, 'engine_error' => err,
                    'vocabulary' => { 'rooms' => ROOMS, 'furniture' => FURNITURE_CATS, 'material' => MATERIAL_CATS, 'treatment' => TREATMENT_CATS, 'colours' => COLOURS, 'kinds' => Models::KINDS } })
      end
    end

    def self.selected_material(model)
      model.selection.each do |e|
        m = e.respond_to?(:material) && e.material
        m ||= e.respond_to?(:back_material) && e.back_material
        return m if m
      end
      nil
    end

    # A square 8-bit RGB PNG, each pixel from the block (x, y from the top left): no dependencies.
    def self.png(path, size)
      raw = (0...size).map { |y| [0].pack('C') + (0...size).flat_map { |x| yield(x, y) }.pack('C*') }.join
      chunk = ->(t, d) { [d.bytesize].pack('N') + t + d + [Zlib.crc32(t + d)].pack('N') }
      File.binwrite(path, [137, 80, 78, 71, 13, 10, 26, 10].pack('C*') + chunk.call('IHDR'.b, [size, size, 8, 2, 0, 0, 0].pack('N2C5')) +
                          chunk.call('IDAT'.b, Zlib::Deflate.deflate(raw)) + chunk.call('IEND'.b, ''.b))
    end

    def self.solid_png(path, rgb, size = 64)
      px = rgb.first(3).map(&:to_i)
      png(path, size) { px }
    end

    # A material's picture. SketchUp's own thumbnail where it is right; it leaves a tinted texture untinted and writes
    # none for a small image, so those are sampled from the texture itself (tinted as the material shows it); a plain
    # colour that gets no picture is a square of that colour.
    def self.material_thumb(mat, file)
      FileUtils.mkdir_p(thumbs)
      File.delete(file) if File.file?(file)
      good = -> { File.file?(file) && File.size(file).positive? }
      tinted = mat.texture && mat.materialType == 2 # a colourised texture
      (mat.write_thumbnail(file, 128) rescue nil) unless tinted
      if !good.call && mat.texture
        begin
          rep = mat.texture.image_rep(tinted ? true : false)
          png(file, 96) { |x, y| rep.color_at_uv((x + 0.5) / 96, 1 - (y + 0.5) / 96).to_a.first(3) }
        rescue StandardError
          File.delete(file) if File.file?(file)
        end
      end
      solid_png(file, mat.color.to_a) unless good.call
      good.call
    end

    def self.add_material(args, &done)
      model = Sketchup.active_model
      name = args['name'].to_s.strip
      cat = args['category'].to_s.strip.downcase
      raise ArgumentError, 'name: 1 to 60 printable characters' unless name =~ /\A[[:print:]]{1,60}\z/
      raise ArgumentError, "category: one of #{MATERIAL_CATS.join(', ')}" unless MATERIAL_CATS.include?(cat)

      data = store
      taken = data['items'].any? { |id, m| id.start_with?('mat:') && m['category'] == cat && m['name'].to_s.casecmp(name).zero? }
      raise ArgumentError, "a #{cat} material named #{name} is already in the library" if taken

      folder = File.join(materials_dir, cat)
      base = safe(name)
      id = "mat:#{cat}/#{base}"
      raise ArgumentError, "a #{cat} material file named #{base} is already in the library" if data['items'].key?(id)

      from = args['from'].to_s
      image = nil
      if from == 'file'
        image = File.expand_path(args['path'].to_s)
        raise ArgumentError, 'path: choose a .jpg or .png image' unless File.file?(image) && %w[.jpg .jpeg .png].include?(File.extname(image).downcase)
        raise ArgumentError, 'image over 40 MB' if File.size(image) > MAX_IMAGE
      end
      src = case from
            when 'file' then nil
            when 'model' then model.materials[args['material'].to_s] or raise ArgumentError, "no material named #{args['material']} in this model"
            when 'selection' then selected_material(model) or raise ArgumentError, 'select a face, group or component that has a material first'
            else raise ArgumentError, 'from: selection, model or file'
            end
      raise ArgumentError, "files named #{base} are already in #{rel(folder)}: choose another name" unless Dir.glob(File.join(folder, "#{base}.*")).empty?

      FileUtils.mkdir_p(folder)
      meta = { 'name' => name, 'category' => cat, 'added' => now }
      tile = args['tile_mm'].is_a?(Array) && args['tile_mm'].size == 2 && args['tile_mm'].all? { |v| v.to_f.between?(1, 20_000) } ? args['tile_mm'].map(&:to_f) : nil
      tex = nil
      model.start_operation('ARCHITECT AI: library material', true)
      begin
        if image # a temporary material carries the image; the model is left as it was
          tex = "#{base}#{File.extname(image).downcase}"
          FileUtils.cp(image, File.join(folder, tex))
          tile ||= [600.0, 600.0]
          src = model.materials.add(name)
          src.texture = [File.join(folder, tex), tile[0].mm, tile[1].mm]
          raise ArgumentError, 'SketchUp could not read that image' unless src.texture
          meta['texture'] = rel(File.join(folder, tex))
        elsif src.texture
          ext = File.extname(src.texture.filename.to_s).downcase
          ext = '.png' unless %w[.jpg .jpeg .png].include?(ext)
          tex = File.join(folder, "#{base}#{ext}")
          meta['texture'] = rel(tex) if (src.texture.write(tex) rescue false) && File.file?(tex)
          tile ||= [src.texture.width.to_mm.round(1), src.texture.height.to_mm.round(1)]
        end
        rgb = args['colour'].is_a?(Array) && args['colour'].size == 3 ? args['colour'].map { |v| v.to_i.clamp(0, 255) } : src.color.to_a.first(3)
        meta.merge!('rgb' => rgb, 'tile_mm' => meta['texture'] ? tile : nil, 'alpha' => src.alpha.round(2), 'model_name' => src.name)
        skm = File.join(folder, "#{base}.skm")
        meta['skm'] = rel(skm) if (src.save_as(skm) rescue false) && File.file?(skm)
        material_thumb(src, thumb_file(id))
      rescue StandardError
        Dir.glob(File.join(folder, "#{base}.*")).each { |f| File.delete(f) } # only what this call wrote: none was there before
        raise
      ensure
        model.abort_operation # nothing is kept in the model: the temporary material goes, an existing one was only read
      end
      data['items'][id] = meta
      save(data)
      done.call(true, "#{name} added to the library (#{cat})#{meta['skm'] ? '' : '; SketchUp wrote no .skm, the colour and image are kept'}",
                { 'id' => id, 'name' => name, 'category' => cat, 'rgb' => meta['rgb'], 'colour_family' => colour_family(meta['rgb'], cat, meta['alpha']),
                  'thumb' => url(thumb_file(id)), 'skm' => meta['skm'] && File.join(root, meta['skm']), 'texture' => meta['texture'] && File.join(root, meta['texture']) })
    end

    # A library file with the same bytes as `path`, or nil.
    def self.duplicate_of(path)
      size = File.size(path)
      sum = nil
      skp_files.map(&:last).find do |f|
        File.size(f) == size && Digest::MD5.file(f).hexdigest == (sum ||= Digest::MD5.file(path).hexdigest)
      end
    end

    # A free .skp path for a piece with no engine kind.
    def self.free_path(category, name)
      folder = File.join(dir, 'models', safe(category).downcase)
      FileUtils.mkdir_p(folder)
      base = safe(name)
      base = 'model' if base.empty?
      n = 1
      n += 1 while File.exist?(dest = File.join(folder, n == 1 ? "#{base}.skp" : "#{base} #{n}.skp"))
      dest
    end

    def self.check_skp(path)
      return 'not a .skp file' unless File.extname(path).casecmp('.skp').zero?
      return 'file not found' unless File.file?(path)
      return 'already a library file' if inside?(path)
      return "over #{MAX_SKP / 1024 / 1024} MB (#{File.size(path) / 1024 / 1024} MB)" if File.size(path) > MAX_SKP
      return 'empty file' if File.size(path).zero?

      dup = duplicate_of(path)
      dup ? "already in the library as #{rel(dup)}" : nil
    end

    # Copy one .skp into the library (the source stays where it is) and record it. Returns its item fields.
    def self.add_skp(path, where, name, data)
      dest = where['kind'] ? Models.add_file(path, where['kind']) : begin
        d = free_path(where['category'], File.basename(path, '.*'))
        FileUtils.cp(path, d)
        d
      end
      record(dest, where, name, data)
    end

    def self.record(dest, where, name, data, extra = {})
      id = "skp:#{rel(dest)}"
      nm = name.to_s.strip
      data['items'][id] = { 'name' => nm.empty? ? File.basename(dest, '.skp') : nm[0, 60], 'room' => where['room'], 'category' => where['category'],
                            'label' => where['label'], 'added' => now }.merge(extra).compact
      { 'id' => id, 'name' => data['items'][id]['name'], 'room' => where['room'], 'category' => where['category'], 'kind' => where['kind'], 'path' => dest }
    end

    def self.add_furniture(args, &done)
      model = Sketchup.active_model
      data = store
      added, refused = [], []
      if args['from'].to_s == 'selection'
        inst = model.selection.find { |e| e.is_a?(Sketchup::ComponentInstance) || e.is_a?(Sketchup::Group) }
        raise ArgumentError, 'select one component (or group) in the model first' unless inst

        defn = inst.definition
        name = args['name'].to_s.strip.empty? ? defn.name : args['name'].to_s.strip
        raise ArgumentError, 'name: 1 to 60 printable characters' unless name =~ /\A[[:print:]]{1,60}\z/

        where = classify(name, args['room'], args['category'])
        folder = where['kind'] ? File.join(root, where['kind']) : File.join(dir, 'models', safe(where['category']).downcase)
        raise ArgumentError, "#{safe(name)} is already in the library (#{rel(File.join(folder, "#{safe(name)}.skp"))})" if File.exist?(File.join(folder, "#{safe(name)}.skp"))

        old = defn.name
        dest = where['kind'] ? nil : free_path(where['category'], name)
        begin
          defn.name = name if where['kind'] && old != name # Models.add_definition names the file after the definition
          dest ||= Models.add_definition(defn, where['kind'])
          (defn.save_as(dest) or raise IOError, "could not save #{dest}") unless where['kind']
        ensure
          defn.name = old if defn.name != old
        end
        b = defn.bounds
        item = record(dest, where, name, data, 'size_mm' => [b.width, b.height, b.depth].map { |v| v.to_mm.round })
        FileUtils.mkdir_p(thumbs)
        (defn.refresh_thumbnail; defn.save_thumbnail(thumb_file(item['id']))) rescue nil
        added << item.merge('thumb' => url(thumb_file(item['id'])))
      elsif args['from'].to_s == 'files'
        paths = Array(args['paths']).map { |p| File.expand_path(p.to_s) }
        raise ArgumentError, 'paths: one or more .skp files' if paths.empty?
        raise ArgumentError, 'name: only with one file' if paths.size > 1 && !args['name'].to_s.strip.empty?

        paths.each do |p|
          why = check_skp(p)
          next refused << { 'file' => p, 'reason' => why } if why

          added << add_skp(p, classify(args['name'].to_s.strip.empty? ? File.basename(p, '.*') : args['name'], args['room'], args['category']), args['name'], data)
        rescue StandardError => e
          refused << { 'file' => p, 'reason' => "#{e.class}: #{e.message}" }
        end
      else
        raise ArgumentError, 'from: selection or files'
      end
      save(data) unless added.empty?
      text = "#{added.size} added to the library"
      text += "; #{refused.size} refused: #{refused.map { |r| "#{File.basename(r['file'])} (#{r['reason']})" }.join('; ')}" unless refused.empty?
      done.call(!added.empty?, text, { 'added' => added, 'refused' => refused, 'thumbs_pending' => added.count { |a| !a['thumb'] } })
    end

    # Download folders scanned by default: only their own level (a library or project folder below is not walked).
    def self.import_folder(args, &done)
      given = args['folder'].to_s.strip
      folders = given.empty? ? Models::DOWNLOADS.select { |d| Dir.exist?(d) } : [File.expand_path(given)]
      raise ArgumentError, "folder not found: #{given}" unless folders.all? { |d| Dir.exist?(d) }

      dry = args['dry_run'] == true
      data = store
      items, skipped = [], []
      folders.flat_map { |d| Dir.glob(File.join(d, '*.skp')).sort }.uniq.each do |p|
        why = check_skp(p)
        next skipped << { 'file' => p, 'reason' => why } if why

        where = classify(File.basename(p, '.*'), args['room'], args['category'])
        row = { 'file' => p, 'name' => File.basename(p, '.*'), 'room' => where['room'], 'category' => where['category'], 'kind' => where['kind'],
                'unsorted' => where['category'] == 'unsorted' }
        # a default download folder may hold the owner's project models: only recognised names are copied from there
        next items << row.merge('added' => false, 'reason' => 'name not recognised: pass folder or category to add it') if given.empty? && row['unsorted']

        row = row.merge(add_skp(p, where, nil, data)).merge('file' => p, 'added' => true) unless dry
        items << row
      rescue StandardError => e
        skipped << { 'file' => p, 'reason' => "#{e.class}: #{e.message}" }
      end
      n = items.count { |i| i['added'] }
      save(data) if n.positive?
      unsorted = items.select { |i| i['unsorted'] }.map { |i| File.basename(i['file']) }
      text = dry ? "#{items.size} model(s) would be added" : "#{n} model(s) added to the library"
      text += "; unsorted: #{unsorted.join(', ')}" unless unsorted.empty?
      text += "; #{skipped.size} skipped" unless skipped.empty?
      done.call(true, text, { 'dry_run' => dry, 'folders' => folders, 'items' => items, 'unsorted' => unsorted, 'skipped' => skipped, 'added' => n,
                              'thumbs_pending' => n })
    end

    # Previews, a few at a time (thumb_render.rb): a library .skp and a treatment are pictured in a SketchUp studio
    # scene inside an operation that is aborted (the model keeps nothing), within a time budget per call; a material is
    # queued to Blender (its own process) and shows a plain swatch until the 3D preview replaces the file. A preview is
    # kept while its source is unchanged (keys in thumbs/_keys.json); args rebuild: true makes the chosen ones stale.
    # Furniture templates (tpl:) are built from the engine's tree, fixtures (fix:) from small scenes, in the same studio.
    def self.preview_source(i, data)
      if i['path']
        ["#{File.mtime(i['path']).to_i}-#{File.size(i['path'])}", nil]
      elsif i['template'] || i['fixture']
        [i['id'], nil]
      elsif i['type'] == 'treatment'
        ThumbRender::TREATMENTS.include?(i['id'].sub('trt:', '')) ? [i['id'], nil] : nil
      elsif i['type'] == 'material' && i['source'] == 'builtin'
        job = ThumbRender.material_job(@specs.fetch(i['id']))
        [ThumbRender.material_key(job), job]
      elsif i['type'] == 'material'
        m = data['items'][i['id']] || {}
        tex = m['texture'] && File.join(root, m['texture'])
        job = { 'kind' => 'material', 'color' => m['rgb'], 'alpha' => m['alpha'], 'roughness' => 0.55, 'metallic' => 0.0, 'category' => m['category'].to_s,
                'tile_mm' => m['tile_mm'], 'tint' => false, 'maps' => tex && File.file?(tex) ? { 'diff' => tex } : {} }
        [ThumbRender.material_key(job), job]
      end
    end

    # The engine's furniture tree for each template, one job after another (SketchUp stays free between them).
    def self.fetch_trees(tpls, trees = {}, &blk)
      t = tpls.uniq.find { |x| !trees.key?(x) }
      return blk.call(trees) unless t

      Jobs.run('furniture.generate', { 'template' => t, 'params' => {}, 'lod' => 2, 'style' => nil, 'count' => 3 }, label: 'Preview') do |ok, d|
        trees[t] = ok && d.is_a?(Hash) ? d['tree'] : nil
        fetch_trees(tpls, trees, &blk)
      end
    end

    def self.thumbs_build(args, &done)
      model = Sketchup.active_model
      all do |items, _err, data|
        t0 = Time.now
        ids = Array(args['ids']).map(&:to_s)
        keys = ThumbRender.keys
        if args['rebuild'] == true
          (ids.empty? ? keys.keys : ids).each { |k| keys.delete(k) }
          FileUtils.mkdir_p(thumbs)
          File.write(ThumbRender.keys_file, JSON.generate(keys))
        end
        todo = []
        items.each do |i|
          next unless ids.empty? || ids.include?(i['id'])

          src = i['path'] || i['template'] || i['fixture'] || %w[material treatment].include?(i['type']) ? preview_source(i, data) : nil
          next unless src
          next if ThumbRender.current?(i['id'], src[0], thumb_file(i['id']), keys)

          todo << [i, src[0], src[1]]
        end
        limit = args['limit'].to_i.positive? ? [args['limit'].to_i, 40].min : 12
        budget = args['budget_s'].to_f.positive? ? args['budget_s'].to_f : 1.0
        built, failed, left, queued = [], [], [], []
        FileUtils.mkdir_p(thumbs)
        want = todo.first(limit).select { |i, _, _| i['template'] }.map { |i, _, _| i['template'] }
        fetch_trees(want) do |trees|
        unless todo.empty?
          model.start_operation('ARCHITECT AI: asset thumbnails', true)
          begin
            todo.each do |i, key, job|
              break if built.size + failed.size + queued.size >= limit

              file = thumb_file(i['id'])
              begin
                if i['type'] == 'material' && ThumbRender.pending[i['id']]
                  left << i['id'] # Blender has it already
                elsif i['type'] == 'material' && ThumbRender.blender
                  unless File.file?(file) && File.size(file).positive? # a plain swatch now, the 3D preview when Blender is done
                    mt = i['source'] == 'builtin' ? Builder.material(model, @specs.fetch(i['id'])) : own_material(model, data['items'][i['id']])
                    material_thumb(mt, file)
                    built << { 'id' => i['id'], 'thumb' => url(file), 'swatch' => true }
                  end
                  queued << { 'id' => i['id'], 'file' => file, 'key' => key, 'job' => job }
                elsif Time.now - t0 > budget && !built.empty?
                  left << i['id']
                else
                  t1 = Time.now
                  if i['path']
                    defn = model.definitions.load(i['path'])
                    ok = ThumbRender.furniture(model, defn, i['id'], key)
                    b = defn.bounds
                    (data['items'][i['id']] ||= {})['size_mm'] = [b.width, b.height, b.depth].map { |v| v.to_mm.round }
                  elsif i['template']
                    ok = trees[i['template']] ? ThumbRender.template_render(model, i['id'], key, trees[i['template']]) : false
                  elsif i['fixture']
                    ok = ThumbRender.fixture_render(model, i['id'], key)
                  elsif i['type'] == 'treatment'
                    ok = ThumbRender.treatment_render(model, i['id'], key)
                  elsif i['source'] == 'builtin'
                    ok = ThumbRender.material_fallback(model, Builder.material(model, @specs.fetch(i['id'])), i['id'], key)
                  else
                    ok = ThumbRender.material_fallback(model, own_material(model, data['items'][i['id']]), i['id'], key)
                  end
                  ok && File.file?(file) ? built << { 'id' => i['id'], 'thumb' => url(file), 'seconds' => (Time.now - t1).round(2) } : failed << { 'id' => i['id'], 'reason' => 'SketchUp wrote no picture' }
                end
              rescue StandardError => e
                failed << { 'id' => i['id'], 'reason' => "#{e.class}: #{e.message}"[0, 160] }
              end
            end
          ensure
            model.abort_operation
          end
          save(data)
          ThumbRender.enqueue(queued) unless queued.empty?
        end
        none = items.count { |i| !i['thumb'] && !i['path'] && !%w[material treatment].include?(i['type']) }
        handled = (built.map { |x| x['id'] } + queued.map { |x| x['id'] } + failed.map { |x| x['id'] }).uniq
        waiting = todo.count { |i, _, _| !handled.include?(i['id']) && !ThumbRender.pending[i['id']] }
        ThumbRender.drain.each { |d| built << { 'id' => d['id'], 'thumb' => url(d['file']) } unless built.any? { |b| b['id'] == d['id'] && !b['swatch'] } }
        done.call(true, "#{built.size} thumbnail(s) built#{failed.empty? ? '' : ", #{failed.size} failed"}, #{waiting} left, #{ThumbRender.pending.size} rendering in Blender",
                  { 'built' => built, 'failed' => failed, 'remaining' => [waiting, 0].max, 'pending' => ThumbRender.pending.size, 'no_picture' => none,
                    'seconds' => (Time.now - t0).round(2) })
        end
      end
    end

    # The owner's library material in this model: the one already there, else loaded from its .skm, else rebuilt from
    # its image or colour.
    def self.own_material(model, meta)
      mat = model.materials[meta['model_name'].to_s] || model.materials[meta['name'].to_s]
      return mat if mat

      skm = meta['skm'] && File.join(root, meta['skm'])
      return model.materials.load(skm) if skm && File.file?(skm) && inside?(skm, '_materials')

      mat = model.materials.add(meta['name'])
      tex = meta['texture'] && File.join(root, meta['texture'])
      if tex && File.file?(tex) && inside?(tex, '_materials')
        tile = meta['tile_mm'] || [600, 600]
        mat.texture = [tex, tile[0].to_f.mm, tile[1].to_f.mm]
      else
        mat.color = Sketchup::Color.new(*meta['rgb'])
      end
      mat.alpha = meta['alpha'].to_f if meta['alpha'] && meta['alpha'].to_f < 1
      mat
    end

    def self.touch(data, id)
      data['used'][id] = now
      save(data)
    rescue StandardError
      nil # last use is a convenience: a full disk must not fail the use itself
    end

    # Use an item. target: 'selection' (default) or {room_id, area floor | walls | feature_wall, finish}.
    def self.use(args, &done)
      model = Sketchup.active_model
      all do |items, _err, data|
        item = items.find { |i| i['id'] == args['id'].to_s } or next done.call(false, "No asset #{args['id']}")
        target = args['target'].is_a?(Hash) ? args['target'] : {}
        room = target['room_id'].to_s
        touch(data, item['id'])
        if item['type'] == 'material'
          own = item['source'] == 'mine'
          if room.empty? # on the selection, through the existing apply_material action
            next done.call(false, 'Select faces, groups or components first') if model.selection.none? { |e| e.respond_to?(:material=) }

            spec = own ? { 'name' => Builder.operation(model, 'library material') { own_material(model, data['items'][item['id']]) }.name, 'model_material' => true } : @specs.fetch(item['id'])
            next Actions.apply_material({ 'material' => spec }) { |ok, text, _| done.call(ok, text, { 'applied' => ok, 'material' => spec['name'] }) }
          end
          area = %w[floor walls feature_wall].include?(target['area'].to_s) ? target['area'].to_s : 'walls'
          name = own ? Builder.operation(model, 'library material') { own_material(model, data['items'][item['id']]) }.name : item['name']
          edit = own ? { 'room_id' => room, 'field' => 'materials', 'value' => { area => name } } : { 'room_id' => room, 'field' => area == 'feature_wall' ? 'wall_feature' : area,
                                                                                                    'value' => area == 'feature_wall' ? { 'side' => 'longest', 'finish' => item['id'].sub('fin:', '') } : item['id'].sub('fin:', '') }
          done.call(true, "#{item['name']} for the #{area.tr('_', ' ')} of #{room}: a design edit, applied by house_design",
                    { 'edit' => edit, 'call' => { 'action' => 'house_design', 'args' => { 'text' => "#{item['name']} on the #{area.tr('_', ' ')} of #{room}", 'apply' => false } } })
        elsif item['type'] == 'treatment' || item['edit']
          edit = item['edit'] && { 'room_id' => room.empty? ? nil : room }.merge(item['edit'])
          edit['value'] = edit['value'].merge('finish' => target['finish']) if edit && edit['field'] == 'wall_feature' && target['finish']
          if edit
            done.call(true, "#{item['name']}: a design edit#{room.empty? ? ' (give target room_id)' : " for #{room}"}, applied by house_instruct",
                      { 'edit' => edit, 'call' => { 'action' => 'house_instruct', 'args' => { 'text' => "#{item['name'].sub(/ \(.*/, '').downcase} in #{room.empty? ? 'the room' : room}" } } })
          else
            done.call(true, "#{item['name']} is built from the plan (a partition wall of that type); it is not a room design edit",
                      { 'edit' => nil, 'call' => nil, 'partition' => item['id'].sub('trt:partition_', '') })
          end
        elsif item['path'] # the owner's model
          if room.empty?
            rot = (Models.overrides["#{item['kind']}/#{File.basename(item['path'])}"] || {})['rot'].to_i
            Models.pick(model, item['path'], rot)
            done.call(true, 'Click in the model to place it', { 'placing' => true, 'path' => item['path'] })
          elsif item['kind']
            done.call(true, "Library #{item['kind'].tr('_', ' ')} for the room: applied by room_generator_change",
                      { 'call' => { 'action' => 'room_generator_change', 'args' => { 'finishes' => { 'library_pieces' => [item['kind']] } } } })
          else
            done.call(false, "#{item['name']} has no engine kind (#{item['category']}): place it by hand (target selection)")
          end
        elsif item['template']
          done.call(true, "#{item['name']}: built by design_furniture", { 'call' => { 'action' => 'design_furniture', 'args' => { 'template' => item['template'] } } })
        else
          done.call(true, "#{item['name']} is placed by the house build (bathroom plan); it is not placed one by one", { 'call' => nil })
        end
      end
    end

    def self.update(args, &done)
      all do |items, _err, data|
        item = items.find { |i| i['id'] == args['id'].to_s } or next done.call(false, "No asset #{args['id']}")
        if [true, false].include?(args['favourite'])
          args['favourite'] ? data['favourites'] |= [item['id']] : data['favourites'].delete(item['id'])
        end
        edits = args.slice('name', 'room', 'category').reject { |_, v| v.to_s.strip.empty? }
        if item['source'] != 'mine' && (args['remove'] == true || !edits.empty?)
          save(data)
          next done.call(false, 'A built-in item can only be made a favourite')
        end
        if args['remove'] == true
          meta = data['items'][item['id']] || {}
          files = item['path'] ? [item['path']] : [meta['skm'], meta['texture']].compact.map { |f| File.join(root, f) }
          ok = item['path'] ? files.all? { |f| Models.library_file?(f) } : files.all? { |f| inside?(f, '_materials') }
          next done.call(false, 'Not removed: the file is not inside the library folder') unless ok

          thumb = thumb_file(item['id'])
          data['items'].delete(item['id'])
          data['favourites'].delete(item['id'])
          data['used'].delete(item['id'])
          save(data) # the record first: a failed save must not leave a record of deleted files
          (files + [thumb]).each { |f| File.delete(f) if File.file?(f) && inside?(f) }
          next done.call(true, "#{item['name']} removed from the library", { 'removed' => item['id'], 'files' => files })
        end
        meta = item['source'] == 'mine' ? (data['items'][item['id']] ||= {}) : {} # a built-in item reaches here only for its favourite
        if edits['name']
          name = edits['name'].strip
          next done.call(false, 'name: 1 to 60 printable characters') unless name =~ /\A[[:print:]]{1,60}\z/

          clash = items.any? { |i| i['id'] != item['id'] && i['source'] == 'mine' && i['type'] == item['type'] && i['category'] == item['category'] && i['name'].casecmp(name).zero? }
          next done.call(false, "another #{item['category']} is already named #{name}") if clash

          meta['name'] = name
        end
        if edits['room']
          next done.call(false, "room: one of #{ROOMS.join(', ')}") unless ROOMS.include?(edits['room'])

          meta['room'] = edits['room']
        end
        if edits['category']
          cat = edits['category'].strip.downcase
          next done.call(false, "category: one of #{MATERIAL_CATS.join(', ')}") if item['type'] == 'material' && !MATERIAL_CATS.include?(cat)

          meta['category'] = safe(cat)[0, 40] # the label only: the file stays in its folder (its engine kind is unchanged)
        end
        save(data)
        fresh = (own_furniture(data) + own_materials(data)).find { |i| i['id'] == item['id'] } || item
        fresh['favourite'] = data['favourites'].include?(item['id'])
        done.call(true, "#{fresh['name']} updated", { 'item' => fresh.slice(*PUBLIC_KEYS) })
      end
    end
  end
end
