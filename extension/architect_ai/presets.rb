# frozen_string_literal: true

require 'json'
require 'digest'
require 'fileutils'
autoload :Find, 'find' # read on first use, not at every SketchUp start

module ArchitectAI
  # Inspiration library: ready room designs (presets). The owner picks a preset and one of the rooms of the built house;
  # that room is designed to look like the preset, fitted to the room as it is built.
  #   text preset (built in): a checked design intent (concept, furniture style, finishes, ceiling, panelling, light) sent
  #     through DesignNL.run, the same path as house_design, with the scope set to the chosen room. No model call: the
  #     intent is given, so the result is the same every time.
  #   photo preset (the owner's image): the Room Generator, as room_refs does for a room photo.
  #   mood board preset (the owner's image): House.reference_ai with target room:<id>.
  # Every path only writes design decisions and rebuilds: walls, windows, doors, beams and columns are never moved, and
  # the structural parts are counted before and after each run to prove it.
  # The owner's images live under <Models.root>/_presets (copies) or stay where they are (registered in place, absolute
  # path only); the index is <Models.root>/_presets/presets.json. Nothing of it is inside the repository.
  module Presets
    KINDS = %w[photo moodboard].freeze
    SOURCES = %w[builtin mine].freeze
    PHOTO = /\.(jpe?g|png|webp|bmp)\z/i.freeze
    MAX_IMAGE = 12 * 1024 * 1024
    MAX_MINE = 600    # presets of the owner, in all
    MAX_LIST = 300    # presets returned by one presets_list
    MAX_ADD = 40      # images in one presets_add
    MAX_FOLDER = 200  # images registered by one presets_import_folder
    MAX_SCAN = 20_000 # folder entries looked at by one presets_import_folder
    MAX_ROOMS = 8     # rooms one image preset runs on (each is a full local AI run)
    # room type guessed from a folder or file name, most specific first ("kids bedroom" is kids, not bedroom)
    GUESS_ORDER = %w[kids prayer balcony bathroom kitchen dining living bedroom office].freeze
    TEXT_LIMIT = 'A text preset sets finishes, ceiling, panelling, lighting and furniture style; the furniture layout and pieces stay as built'

    # room_types: id and label for the screen; types = the engine room types (design_spec.ROOM_TYPES) the preset is made
    # for; match = words in a room name that also make it fit. presets: every concept, style and ask below is checked
    # against the engine by engine/tests/test_presets_builtin.py (nothing unresolved, rejected or unsupported); palette
    # is the colour of the finishes the plan gives (walls, floor, feature wall, ceiling feature), in that order.
    LIBRARY = JSON.parse(<<~'JSON').freeze
      {
       "room_types": [
        {"id": "living", "label": "Living room", "types": ["living"], "match": "living|lounge|drawing|family"},
        {"id": "bedroom", "label": "Bedroom", "types": ["bedroom"], "match": "bed"},
        {"id": "kitchen", "label": "Kitchen", "types": ["kitchen"], "match": "kitchen"},
        {"id": "bathroom", "label": "Bathroom", "types": ["bathroom"], "match": "bath|toilet|washroom|powder"},
        {"id": "dining", "label": "Dining room", "types": ["dining"], "match": "dining"},
        {"id": "kids", "label": "Kids room", "types": ["bedroom"], "match": "kid|child|nursery"},
        {"id": "office", "label": "Home office", "types": ["study"], "match": "office|study"},
        {"id": "balcony", "label": "Balcony", "types": ["room"], "match": "balcon|terrace|verand|sit.?out"},
        {"id": "prayer", "label": "Prayer room", "types": ["room"], "match": "pooja|puja|prayer|mandir|temple"}
       ],
       "presets": [
        {"id": "living_warm_contemporary", "name": "Warm contemporary lounge", "room_type": "living", "style": "contemporary", "concept": "warm_contemporary", "palette": ["#c4c0ba", "#b0885c", "#5c3c28"], "prompt": "Warm contemporary look in this room: walnut panel feature wall, floating raft ceiling, warm light, veneer wall panelling, add an armchair, art and a plant.", "description": "walls microcement; floor herringbone oak parquet; feature wall walnut wall panelling; floating raft ceiling; 2700 K light; contemporary furniture style; veneer wall panelling; armchair, art and plant added", "asks": [{"area": "feature_wall", "phrase": "walnut panel", "action": "set"}, {"area": "ceiling_feature", "phrase": "floating raft", "action": "set"}, {"area": "lighting", "phrase": "warm light", "action": "set"}, {"area": "panels", "phrase": "veneer wall", "action": "set"}, {"area": "furniture", "phrase": "armchair", "action": "add"}, {"area": "decor", "phrase": "art", "action": "add"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "living_japandi_calm", "name": "Japandi calm living", "room_type": "living", "style": "japandi", "concept": "japandi_calm", "palette": ["#ded6c8", "#c4a47c", "#c29e70"], "prompt": "Japandi calm look in this room: light oak plank floor, limewash feature wall, oak slats ceiling, warm dim light, fluted panelling, a pendant, add a plant and a side table.", "description": "walls limewash plaster; floor light oak planks; feature wall limewash plaster; slats ceiling; 2700 K dim light; japandi furniture style; fluted wall panelling; pendant; plant and side table added", "asks": [{"area": "floor", "phrase": "light oak plank", "action": "set"}, {"area": "feature_wall", "phrase": "limewash", "action": "set"}, {"area": "ceiling_feature", "phrase": "oak slats", "action": "set"}, {"area": "lighting", "phrase": "warm dim light", "action": "set"}, {"area": "panels", "phrase": "fluted", "action": "set"}, {"area": "lighting", "phrase": "pendant", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "furniture", "phrase": "side table", "action": "add"}]},
        {"id": "living_modern_luxury", "name": "Modern luxury marble living", "room_type": "living", "style": "contemporary", "concept": "modern_luxury", "palette": ["#5c3c28", "#eceae6", "#28282a"], "prompt": "Modern luxury look in this room: white marble floor, black marble feature wall, cove ceiling, pendant warm white light, wall lights, add an armchair, art and a console.", "description": "chevron floor pattern; stone slab panelling; walls walnut wall panelling; floor statuario marble; feature wall black marble; cove ceiling; 3000 K light; pendants; contemporary furniture style; wall lights; armchair, art and console added", "asks": [{"area": "floor_pattern", "phrase": "chevron", "action": "set"}, {"area": "panels", "phrase": "slab", "action": "set"}, {"area": "floor", "phrase": "white marble", "action": "set"}, {"area": "feature_wall", "phrase": "black marble", "action": "set"}, {"area": "ceiling", "phrase": "cove", "action": "set"}, {"area": "lighting", "phrase": "pendant warm white light", "action": "set"}, {"area": "lighting", "phrase": "wall lights", "action": "set"}, {"area": "furniture", "phrase": "armchair", "action": "add"}, {"area": "decor", "phrase": "art", "action": "add"}, {"area": "furniture", "phrase": "console", "action": "add"}]},
        {"id": "living_industrial_loft", "name": "Industrial loft living", "room_type": "living", "style": "industrial", "concept": "industrial_loft", "palette": ["#b07860", "#aaa8a4"], "prompt": "Industrial loft look in this room: polished concrete floor, exposed brick feature wall, exposed beams ceiling, track lights, pendant lights, add a bookcase, a plant and art.", "description": "lattice shelving wall; walls exposed brick; floor polished concrete; feature wall exposed brick; beams ceiling; track; industrial furniture style; pendants; bookcase, plant and art added", "asks": [{"area": "panels", "phrase": "lattice", "action": "set"}, {"area": "floor", "phrase": "polished concrete", "action": "set"}, {"area": "feature_wall", "phrase": "exposed brick", "action": "set"}, {"area": "ceiling_feature", "phrase": "exposed beams", "action": "set"}, {"area": "lighting", "phrase": "track lights", "action": "set"}, {"area": "lighting", "phrase": "pendant", "action": "set"}, {"area": "furniture", "phrase": "bookcase", "action": "add"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "decor", "phrase": "art", "action": "add"}]},
        {"id": "living_art_deco", "name": "Art Deco panelled salon", "room_type": "living", "style": "neoclassical", "concept": "art_deco_neoclassical", "palette": ["#f2eee4", "#d6c4aa"], "prompt": "Art Deco neoclassical look in this room: herringbone floor pattern, pendant warm white light, add a mirror, art deco panelling, a picture rail, add an armchair and a console.", "description": "coffered ceiling; walls warm white paint; floor beige marble; cove ceiling; niche panelling; 3000 K light; pendants; mirror added; neoclassical furniture style; art deco wall panelling with a picture rail; armchair and console added", "asks": [{"area": "ceiling_feature", "phrase": "coffered", "action": "set"}, {"area": "floor_pattern", "phrase": "herringbone", "action": "set"}, {"area": "lighting", "phrase": "pendant warm white light", "action": "set"}, {"area": "decor", "phrase": "mirror", "action": "add"}, {"area": "panels", "phrase": "art deco", "action": "set"}, {"area": "rails", "phrase": "picture rail", "action": "set"}, {"area": "furniture", "phrase": "armchair", "action": "add"}, {"area": "furniture", "phrase": "console", "action": "add"}]},
        {"id": "bedroom_japandi_rest", "name": "Japandi rest bedroom", "room_type": "bedroom", "style": "japandi", "concept": "japandi_calm", "palette": ["#c6baa8", "#c4a47c"], "prompt": "Japandi calm look in this room: linen wallpaper feature wall, warm dim light, oak slats ceiling, fluted panelling, add a plant and a side table.", "description": "walls linen wallpaper; floor light oak planks; feature wall linen wallpaper; false ceiling; 2700 K dim light; japandi furniture style; oak slats ceiling; fluted wall panelling; plant and side table added", "asks": [{"area": "feature_wall", "phrase": "linen wallpaper", "action": "set"}, {"area": "lighting", "phrase": "warm dim light", "action": "set"}, {"area": "ceiling_feature", "phrase": "oak slats", "action": "set"}, {"area": "panels", "phrase": "fluted", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "furniture", "phrase": "side table", "action": "add"}]},
        {"id": "bedroom_beige_glass", "name": "Beige glass-wardrobe bedroom", "room_type": "bedroom", "style": "contemporary", "concept": "modern_luxury", "palette": ["#c4bcb2", "#60402c", "#d6c8b2"], "prompt": "Beige glass-wardrobe look in this room: beige glass bedroom bed wall, dark oak plank floor, greige paint walls, cove ceiling, warm light.", "description": "beige glass-wardrobe bedroom: lit glass wardrobe with clothes, swirl feature panel, lacquer panel grid with AC, bronze mirror strips, full-height wall mirror, platform bed with stacked headboard, bust and lamp bedsides, boucle bench, ribbed rug, loop pendant and opal globes; walls warm grey paint; floor dark parquet; cove ceiling; 2700 K light", "asks": [{"area": "panels", "phrase": "beige glass bedroom", "action": "set"}, {"area": "floor", "phrase": "dark oak plank", "action": "set"}, {"area": "walls", "phrase": "greige paint", "action": "set"}, {"area": "ceiling", "phrase": "cove", "action": "set"}, {"area": "lighting", "phrase": "warm light", "action": "set"}]},
        {"id": "bedroom_modern_luxury", "name": "Modern luxury suite", "room_type": "bedroom", "style": "contemporary", "concept": "modern_luxury", "palette": ["#c4bcb2", "#60402c", "#5c3c28"], "prompt": "Modern luxury look in this room: walnut panel feature wall, cove ceiling, wall lights warm light, wall lights, add an armchair, art and a mirror.", "description": "chevron floor pattern; upholstered panel wall; walls warm grey paint; floor dark parquet; feature wall walnut wall panelling; cove ceiling; 2700 K light; wall lights; contemporary furniture style; wall lights; armchair, art and mirror added", "asks": [{"area": "floor_pattern", "phrase": "chevron", "action": "set"}, {"area": "panels", "phrase": "upholstered", "action": "set"}, {"area": "feature_wall", "phrase": "walnut panel", "action": "set"}, {"area": "ceiling", "phrase": "cove", "action": "set"}, {"area": "lighting", "phrase": "wall lights warm light", "action": "set"}, {"area": "lighting", "phrase": "wall lights", "action": "set"}, {"area": "furniture", "phrase": "armchair", "action": "add"}, {"area": "decor", "phrase": "art", "action": "add"}, {"area": "decor", "phrase": "mirror", "action": "add"}]},
        {"id": "bedroom_scandi_light", "name": "Scandinavian light bedroom", "room_type": "bedroom", "style": "scandinavian", "concept": "scandinavian_light", "palette": ["#f2eee4", "#c4a47c"], "prompt": "Scandinavian light look in this room: light oak plank floor, warm white walls, add a plant, a light oak feature wall, warm light, add an armchair and art.", "description": "herringbone floor pattern; fluted wall panelling; walls warm white paint; floor light oak planks; flat ceiling; plant added; scandinavian furniture style; feature wall light oak; 2700 K light; armchair and art added", "asks": [{"area": "floor_pattern", "phrase": "herringbone", "action": "set"}, {"area": "panels", "phrase": "fluted", "action": "set"}, {"area": "floor", "phrase": "light oak plank", "action": "set"}, {"area": "walls", "phrase": "warm white", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "feature_wall", "phrase": "light oak", "action": "set"}, {"area": "lighting", "phrase": "warm light", "action": "set"}, {"area": "furniture", "phrase": "armchair", "action": "add"}, {"area": "decor", "phrase": "art", "action": "add"}]},
        {"id": "bedroom_classic_elegance", "name": "Classic panelled bedroom", "room_type": "bedroom", "style": "neoclassical", "concept": "classic_elegance", "palette": ["#c6baa8", "#b0885c"], "prompt": "Classic elegance look in this room: classical panelling, herringbone floor pattern, warm white light, neoclassical panelling with dado and picture rails, add an armchair and a mirror.", "description": "walls linen wallpaper; floor herringbone oak parquet; coffered ceiling; classical panelling; 3000 K light; neoclassical furniture style; neoclassical moulded panelling with dado and picture rails; armchair and mirror added", "asks": [{"area": "ceiling_feature", "phrase": "coffered", "action": "set"}, {"area": "panels", "phrase": "classical", "action": "set"}, {"area": "floor_pattern", "phrase": "herringbone", "action": "set"}, {"area": "lighting", "phrase": "warm white light", "action": "set"}, {"area": "panels", "phrase": "neoclassical", "action": "set"}, {"area": "rails", "phrase": "dado rail", "action": "set"}, {"area": "rails", "phrase": "picture rail", "action": "set"}, {"area": "furniture", "phrase": "armchair", "action": "add"}, {"area": "decor", "phrase": "mirror", "action": "add"}]},
        {"id": "bedroom_biophilic", "name": "Biophilic sage bedroom", "room_type": "bedroom", "style": "japandi", "concept": "biophilic_green", "palette": ["#a3b196", "#be9664"], "prompt": "Biophilic look in this room: sage green walls, natural oak floor, add a plant, a natural oak feature wall, warm light, add art and a side table.", "description": "cove ceiling; built-in glass wardrobe wall; walls sage paint; floor oak flooring; false ceiling; plant added; japandi furniture style; feature wall natural oak; 2700 K light; art and side table added", "asks": [{"area": "ceiling", "phrase": "cove", "action": "set"}, {"area": "panels", "phrase": "glass wardrobe", "action": "set"}, {"area": "walls", "phrase": "sage green", "action": "set"}, {"area": "floor", "phrase": "natural oak", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "feature_wall", "phrase": "natural oak", "action": "set"}, {"area": "lighting", "phrase": "warm light", "action": "set"}, {"area": "decor", "phrase": "art", "action": "add"}, {"area": "furniture", "phrase": "side table", "action": "add"}]},
        {"id": "kitchen_modern_indian", "name": "Modern Indian kitchen", "room_type": "kitchen", "style": "modern", "concept": "modern_indian", "palette": ["#e8e6e2", "#f5f4ee", "#d6c4aa"], "prompt": "Modern Indian look in this room: downlights neutral light, a sage feature wall, pendants, add a plant.", "description": "walls white porcelain tile below, white paint above; floor beige marble; flat ceiling; 4000 K light; downlights; modern furniture style; feature wall sage paint; pendants; plant added", "asks": [{"area": "lighting", "phrase": "downlights neutral light", "action": "set"}, {"area": "feature_wall", "phrase": "sage", "action": "set"}, {"area": "lighting", "phrase": "pendant", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "kitchen_minimalist", "name": "Minimalist white kitchen", "room_type": "kitchen", "style": "modern", "concept": "minimalist_calm", "palette": ["#f5f4ee", "#e8e6e2"], "prompt": "Minimalist look in this room: bright neutral light downlights, a white marble feature wall, add a plant.", "description": "walls white paint; floor white porcelain tile; flat ceiling; 4000 K bright light; downlights; modern furniture style; feature wall white marble; plant added", "asks": [{"area": "lighting", "phrase": "bright neutral light downlights", "action": "set"}, {"area": "feature_wall", "phrase": "white marble", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "kitchen_scandi", "name": "Scandinavian oak kitchen", "room_type": "kitchen", "style": "scandinavian", "concept": "scandinavian_light", "palette": ["#f5f4ee", "#e8e6e2"], "prompt": "Scandinavian light look in this room: pendant warm white light, a light oak feature wall, add a plant and art.", "description": "walls white paint; floor white porcelain tile; flat ceiling; 3000 K light; pendants; scandinavian furniture style; feature wall light oak; plant and art added", "asks": [{"area": "lighting", "phrase": "pendant warm white light", "action": "set"}, {"area": "feature_wall", "phrase": "light oak", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "decor", "phrase": "art", "action": "add"}]},
        {"id": "kitchen_industrial", "name": "Industrial loft kitchen", "room_type": "kitchen", "style": "industrial", "concept": "industrial_loft", "palette": ["#c4c0ba", "#aaa8a4"], "prompt": "Industrial loft look in this room: track and pendant lights, an exposed brick feature wall, exposed beams, add a plant.", "description": "walls microcement; floor polished concrete; flat ceiling; pendants; track; industrial furniture style; feature wall exposed brick; beams ceiling; plant added", "asks": [{"area": "lighting", "phrase": "track and pendant lights", "action": "set"}, {"area": "feature_wall", "phrase": "exposed brick", "action": "set"}, {"area": "ceiling_feature", "phrase": "exposed beams", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "bathroom_japandi_spa", "name": "Japandi spa bathroom", "room_type": "bathroom", "style": "japandi", "concept": "japandi_calm", "palette": ["#d2bea0", "#ded6c8"], "prompt": "Japandi calm look in this room: warm dim light, a travertine feature wall, a false ceiling, add a plant.", "description": "walls travertine below, limewash plaster above; floor travertine; flat ceiling; 2700 K dim light; japandi furniture style; feature wall travertine; false ceiling; plant added", "asks": [{"area": "lighting", "phrase": "warm dim light", "action": "set"}, {"area": "feature_wall", "phrase": "travertine", "action": "set"}, {"area": "ceiling", "phrase": "false", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "bathroom_modern_luxury", "name": "Modern luxury marble bath", "room_type": "bathroom", "style": "contemporary", "concept": "modern_luxury", "palette": ["#28282a", "#c4bcb2", "#d8ccb8"], "prompt": "Modern luxury look in this room: black marble feature wall, warm white light, add a mirror.", "description": "walls black marble below, warm grey paint above; floor beige terrazzo; feature wall black marble; false ceiling; 3000 K light; contemporary furniture style; mirror added", "asks": [{"area": "feature_wall", "phrase": "black marble", "action": "set"}, {"area": "lighting", "phrase": "warm white light", "action": "set"}, {"area": "ceiling", "phrase": "false", "action": "set"}, {"area": "decor", "phrase": "mirror", "action": "add"}]},
        {"id": "bathroom_mediterranean", "name": "Mediterranean sun bathroom", "room_type": "bathroom", "style": "contemporary", "concept": "mediterranean_sun", "palette": ["#cebea6", "#ded6c8"], "prompt": "Mediterranean look in this room: warm light, a terracotta feature wall, a false ceiling, add a plant.", "description": "walls beige porcelain tile below, limewash plaster above; floor beige porcelain tile; flat ceiling; 2700 K light; contemporary furniture style; feature wall terracotta; false ceiling; plant added", "asks": [{"area": "lighting", "phrase": "warm light", "action": "set"}, {"area": "feature_wall", "phrase": "terracotta tile", "action": "set"}, {"area": "ceiling", "phrase": "false", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "bathroom_minimalist", "name": "Minimalist calm bathroom", "room_type": "bathroom", "style": "modern", "concept": "minimalist_calm", "palette": ["#e8e6e2", "#f5f4ee"], "prompt": "Minimalist look in this room: bright neutral light, a white marble feature wall, a false ceiling, add a mirror.", "description": "walls white porcelain tile below, white paint above; floor white porcelain tile; flat ceiling; 4000 K bright light; modern furniture style; feature wall white marble; false ceiling; mirror added", "asks": [{"area": "lighting", "phrase": "bright neutral light", "action": "set"}, {"area": "feature_wall", "phrase": "white marble", "action": "set"}, {"area": "ceiling", "phrase": "false", "action": "set"}, {"area": "decor", "phrase": "mirror", "action": "add"}]},
        {"id": "dining_warm_contemporary", "name": "Warm contemporary dining", "room_type": "dining", "style": "contemporary", "concept": "warm_contemporary", "palette": ["#c4c0ba", "#b0885c", "#5c3c28"], "prompt": "Warm contemporary look in this room: walnut panel feature wall, pendant warm light, add art and a console.", "description": "herringbone floor pattern; floating raft ceiling; veneer wall panelling; walls microcement; floor herringbone oak parquet; feature wall walnut wall panelling; cove ceiling; 2700 K light; pendants; contemporary furniture style; art and console added", "asks": [{"area": "floor_pattern", "phrase": "herringbone", "action": "set"}, {"area": "ceiling_feature", "phrase": "floating raft", "action": "set"}, {"area": "panels", "phrase": "veneer wall", "action": "set"}, {"area": "feature_wall", "phrase": "walnut panel", "action": "set"}, {"area": "lighting", "phrase": "pendant warm light", "action": "set"}, {"area": "decor", "phrase": "art", "action": "add"}, {"area": "furniture", "phrase": "console", "action": "add"}]},
        {"id": "dining_art_deco", "name": "Art Deco dining room", "room_type": "dining", "style": "neoclassical", "concept": "art_deco_neoclassical", "palette": ["#f2eee4", "#d6c4aa"], "prompt": "Art Deco neoclassical look in this room: pendant warm white light, add a mirror, art deco panelling, a picture rail.", "description": "coffered ceiling; walls warm white paint; floor beige marble; cove ceiling; neoclassical panelling; 3000 K light; pendants; mirror added; neoclassical furniture style; art deco wall panelling with a picture rail", "asks": [{"area": "ceiling_feature", "phrase": "coffered", "action": "set"}, {"area": "lighting", "phrase": "pendant warm white light", "action": "set"}, {"area": "decor", "phrase": "mirror", "action": "add"}, {"area": "panels", "phrase": "art deco", "action": "set"}, {"area": "rails", "phrase": "picture rail", "action": "set"}]},
        {"id": "dining_mediterranean", "name": "Mediterranean dining", "room_type": "dining", "style": "contemporary", "concept": "mediterranean_sun", "palette": ["#b2684e", "#d8ccb8"], "prompt": "Mediterranean look in this room: terracotta walls, pendant warm light, a terracotta feature wall, add a plant and art.", "description": "vaulted ceiling; arched niche wall; walls terracotta paint; floor beige terrazzo; flat ceiling; 2700 K light; pendants; contemporary furniture style; feature wall terracotta; plant and art added", "asks": [{"area": "ceiling_feature", "phrase": "curved vault", "action": "set"}, {"area": "panels", "phrase": "arch niche", "action": "set"}, {"area": "walls", "phrase": "terracotta", "action": "set"}, {"area": "lighting", "phrase": "pendant warm light", "action": "set"}, {"area": "feature_wall", "phrase": "terracotta tile", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "decor", "phrase": "art", "action": "add"}]},
        {"id": "dining_transitional", "name": "Transitional dining", "room_type": "dining", "style": "contemporary", "concept": "transitional_classic", "palette": ["#c4bcb2", "#d6c4aa"], "prompt": "Transitional look in this room: wainscot panelling, pendant warm white light, a dado rail, add a mirror and a console.", "description": "walls warm grey paint; floor beige marble; cove ceiling; wainscot panelling; 3000 K light; pendants; contemporary furniture style; dado rail; mirror and console added", "asks": [{"area": "panels", "phrase": "wainscot", "action": "set"}, {"area": "lighting", "phrase": "pendant warm white light", "action": "set"}, {"area": "rails", "phrase": "dado rail", "action": "set"}, {"area": "decor", "phrase": "mirror", "action": "add"}, {"area": "furniture", "phrase": "console", "action": "add"}]},
        {"id": "kids_scandi_sage", "name": "Sage and oak kids room", "room_type": "kids", "style": "scandinavian", "concept": "scandinavian_light", "palette": ["#a3b196", "#c4a47c"], "prompt": "Scandinavian light look in this room: sage green walls, light oak plank floor, bright light, add a plant, a light oak feature wall, add a bookcase and art.", "description": "shelving wall with LED lips; walls sage paint; floor light oak planks; flat ceiling; bright light; plant added; scandinavian furniture style; feature wall light oak; bookcase and art added", "asks": [{"area": "panels", "phrase": "shelving", "action": "set"}, {"area": "walls", "phrase": "sage green", "action": "set"}, {"area": "floor", "phrase": "light oak plank", "action": "set"}, {"area": "lighting", "phrase": "bright light", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "feature_wall", "phrase": "light oak", "action": "set"}, {"area": "furniture", "phrase": "bookcase", "action": "add"}, {"area": "decor", "phrase": "art", "action": "add"}]},
        {"id": "kids_navy_oak", "name": "Navy feature kids room", "room_type": "kids", "style": "contemporary", "concept": "warm_contemporary", "palette": ["#c4bcb2", "#be9664", "#2c3e5c"], "prompt": "Warm contemporary look in this room: navy feature wall, natural oak floor, add a art, add a bookcase and a plant.", "description": "veneer wall panelling; walls warm grey paint; floor oak flooring; feature wall navy paint; cove ceiling; art added; contemporary furniture style; bookcase and plant added", "asks": [{"area": "panels", "phrase": "veneer wall", "action": "set"}, {"area": "feature_wall", "phrase": "navy", "action": "set"}, {"area": "floor", "phrase": "natural oak", "action": "set"}, {"area": "decor", "phrase": "art", "action": "add"}, {"area": "furniture", "phrase": "bookcase", "action": "add"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "kids_sunny", "name": "Sunny Mediterranean kids room", "room_type": "kids", "style": "contemporary", "concept": "mediterranean_sun", "palette": ["#f2eee4", "#c4a47c"], "prompt": "Mediterranean look in this room: warm white walls, add a art, bright light, a terracotta feature wall, add a bookcase and a plant.", "description": "walls warm white paint; floor light oak planks; flat ceiling; bright light; art added; contemporary furniture style; feature wall terracotta; bookcase and plant added", "asks": [{"area": "walls", "phrase": "warm white", "action": "set"}, {"area": "decor", "phrase": "art", "action": "add"}, {"area": "lighting", "phrase": "bright light", "action": "set"}, {"area": "feature_wall", "phrase": "terracotta tile", "action": "set"}, {"area": "furniture", "phrase": "bookcase", "action": "add"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "office_minimalist", "name": "Minimalist focus office", "room_type": "office", "style": "modern", "concept": "minimalist_calm", "palette": ["#f5f4ee", "#e8e6e2"], "prompt": "Minimalist look in this room: bright neutral light downlights, a white marble feature wall, add a bookcase and a plant.", "description": "shelving wall with LED lips; walls white paint; floor white porcelain tile; flat ceiling; 4000 K bright light; downlights; modern furniture style; feature wall white marble; bookcase and plant added", "asks": [{"area": "panels", "phrase": "shelving", "action": "set"}, {"area": "lighting", "phrase": "bright neutral light downlights", "action": "set"}, {"area": "feature_wall", "phrase": "white marble", "action": "set"}, {"area": "furniture", "phrase": "bookcase", "action": "add"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "office_classic", "name": "Classic panelled study", "room_type": "office", "style": "neoclassical", "concept": "classic_elegance", "palette": ["#c6baa8", "#eceae6", "#5c3c28"], "prompt": "Classic elegance look in this room: wainscot panelling, walnut panel feature wall, warm white light, a picture rail, add a bookcase and art.", "description": "walls linen wallpaper; floor statuario marble; feature wall walnut wall panelling; flat ceiling; wainscot panelling; 3000 K light; neoclassical furniture style; picture rail; bookcase and art added", "asks": [{"area": "panels", "phrase": "wainscot", "action": "set"}, {"area": "feature_wall", "phrase": "walnut panel", "action": "set"}, {"area": "lighting", "phrase": "warm white light", "action": "set"}, {"area": "furniture", "phrase": "bookcase", "action": "add"}, {"area": "rails", "phrase": "picture rail", "action": "set"}, {"area": "decor", "phrase": "art", "action": "add"}]},
        {"id": "office_industrial", "name": "Industrial studio office", "room_type": "office", "style": "industrial", "concept": "industrial_loft", "palette": ["#b07860", "#aaa8a4"], "prompt": "Industrial loft look in this room: exposed brick feature wall, track lights, exposed beams, add a bookcase and a plant.", "description": "lattice shelving wall; walls exposed brick; floor polished concrete; feature wall exposed brick; flat ceiling; track; industrial furniture style; beams ceiling; bookcase and plant added", "asks": [{"area": "panels", "phrase": "lattice", "action": "set"}, {"area": "feature_wall", "phrase": "exposed brick", "action": "set"}, {"area": "lighting", "phrase": "track lights", "action": "set"}, {"area": "ceiling_feature", "phrase": "exposed beams", "action": "set"}, {"area": "furniture", "phrase": "bookcase", "action": "add"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "office_japandi", "name": "Japandi quiet study", "room_type": "office", "style": "japandi", "concept": "japandi_calm", "palette": ["#ded6c8", "#c4a47c"], "prompt": "Japandi calm look in this room: light oak plank floor, add a plant, a light oak feature wall, oak slats ceiling, add a bookcase.", "description": "herringbone floor pattern; fluted wall panelling; walls limewash plaster; floor light oak planks; flat ceiling; plant added; japandi furniture style; feature wall light oak; oak slats ceiling; bookcase added", "asks": [{"area": "floor_pattern", "phrase": "herringbone", "action": "set"}, {"area": "panels", "phrase": "fluted", "action": "set"}, {"area": "floor", "phrase": "light oak plank", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "feature_wall", "phrase": "light oak", "action": "set"}, {"area": "ceiling_feature", "phrase": "oak slats", "action": "set"}, {"area": "furniture", "phrase": "bookcase", "action": "add"}]},
        {"id": "balcony_biophilic", "name": "Green garden balcony", "room_type": "balcony", "style": "japandi", "concept": "biophilic_green", "palette": ["#f2eee4", "#c4a880"], "prompt": "Biophilic look in this room: sandstone floor, add a plant, add an armchair and a side table.", "description": "walls warm white paint; floor sandstone cladding; flat ceiling; plant added; japandi furniture style; armchair and side table added", "asks": [{"area": "floor", "phrase": "sandstone", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "furniture", "phrase": "armchair", "action": "add"}, {"area": "furniture", "phrase": "side table", "action": "add"}]},
        {"id": "balcony_mediterranean", "name": "Mediterranean terrace", "room_type": "balcony", "style": "contemporary", "concept": "mediterranean_sun", "palette": ["#f2eee4", "#d2bea0"], "prompt": "Mediterranean look in this room: travertine floor, add a plant, a terracotta feature wall, add an armchair and a side table.", "description": "walls warm white paint; floor travertine; flat ceiling; plant added; contemporary furniture style; feature wall terracotta; armchair and side table added", "asks": [{"area": "floor", "phrase": "travertine", "action": "set"}, {"area": "decor", "phrase": "plant", "action": "add"}, {"area": "feature_wall", "phrase": "terracotta tile", "action": "set"}, {"area": "furniture", "phrase": "armchair", "action": "add"}, {"area": "furniture", "phrase": "side table", "action": "add"}]},
        {"id": "balcony_scandi", "name": "Scandinavian oak deck", "room_type": "balcony", "style": "scandinavian", "concept": "scandinavian_light", "palette": ["#f2eee4", "#c4a47c"], "prompt": "Scandinavian light look in this room: light oak plank floor, warm light, add an armchair, a side table and a plant.", "description": "walls warm white paint; floor light oak planks; flat ceiling; 2700 K light; scandinavian furniture style; armchair, side table and plant added", "asks": [{"area": "floor", "phrase": "light oak plank", "action": "set"}, {"area": "lighting", "phrase": "warm light", "action": "set"}, {"area": "furniture", "phrase": "armchair", "action": "add"}, {"area": "furniture", "phrase": "side table", "action": "add"}, {"area": "decor", "phrase": "plant", "action": "add"}]},
        {"id": "prayer_traditional", "name": "Traditional Indian prayer room", "room_type": "prayer", "style": "neoclassical", "concept": "traditional_indian", "palette": ["#f2eee4", "#eceae6"], "prompt": "Traditional Indian look in this room: white marble floor, warm dim light, niche panelling, a cove ceiling, wall lights.", "description": "walls warm white paint; floor statuario marble; flat ceiling; 2700 K dim light; neoclassical furniture style; niche wall panelling; cove ceiling; wall lights", "asks": [{"area": "floor", "phrase": "white marble", "action": "set"}, {"area": "lighting", "phrase": "warm dim light", "action": "set"}, {"area": "panels", "phrase": "niche", "action": "set"}, {"area": "ceiling", "phrase": "cove", "action": "set"}, {"area": "lighting", "phrase": "wall lights", "action": "set"}]},
        {"id": "prayer_marble_calm", "name": "White marble prayer room", "room_type": "prayer", "style": "modern", "concept": "minimalist_calm", "palette": ["#f2eee4", "#eceae6"], "prompt": "Minimalist look in this room: white marble floor, white marble feature wall, warm light, niche panelling, a cove ceiling.", "description": "walls warm white paint; floor statuario marble; feature wall statuario marble; flat ceiling; 2700 K light; modern furniture style; niche wall panelling; cove ceiling", "asks": [{"area": "floor", "phrase": "white marble", "action": "set"}, {"area": "feature_wall", "phrase": "white marble", "action": "set"}, {"area": "lighting", "phrase": "warm light", "action": "set"}, {"area": "panels", "phrase": "niche", "action": "set"}, {"area": "ceiling", "phrase": "cove", "action": "set"}]},
        {"id": "prayer_teak", "name": "Teak and warm light prayer room", "room_type": "prayer", "style": "modern", "concept": "modern_indian", "palette": ["#f2eee4", "#d6c4aa", "#966437"], "prompt": "Modern Indian look in this room: teak feature wall, warm dim light, niche panelling, a cove ceiling, wall lights.", "description": "walls warm white paint; floor beige marble; feature wall teak; flat ceiling; 2700 K dim light; modern furniture style; niche wall panelling; cove ceiling; wall lights", "asks": [{"area": "feature_wall", "phrase": "teak", "action": "set"}, {"area": "lighting", "phrase": "warm dim light", "action": "set"}, {"area": "panels", "phrase": "niche", "action": "set"}, {"area": "ceiling", "phrase": "cove", "action": "set"}, {"area": "lighting", "phrase": "wall lights", "action": "set"}]}
       ]
      }
    JSON
    TYPES = LIBRARY['room_types']
    BUILTIN = LIBRARY['presets']
    BUSY_MAX = 15 * 60 # seconds: a busy flag older than this belongs to a callback that never came back, and is ignored
    @busy = nil # the time the running apply began

    # Counts the undo steps committed while it is attached to the model (one Room Generator run), so that a
    # rollback never undoes more steps than that run added.
    class Steps < Sketchup::ModelObserver
      def count = @count.to_i

      def onTransactionCommit(_model)
        @count = count + 1
      end
    end

    def self.dir = File.join(Models.root, '_presets')
    def self.index = File.join(dir, 'presets.json')
    def self.type(id) = TYPES.find { |t| t['id'] == id.to_s }
    def self.type_ids = TYPES.map { |t| t['id'] }.join(', ')
    def self.now = Time.now.strftime('%Y-%m-%d %H:%M')
    def self.slash(path) = File.expand_path(path.to_s).tr('\\', '/')
    def self.safe(name) = name.to_s.gsub(/[^\w .()-]/, '_').strip[0, 40]
    def self.pretty(path) = File.basename(path.to_s, '.*').tr('_-', ' ').squeeze(' ').strip[0, 60]
    def self.key(path) = "mine_#{Digest::MD5.hexdigest(slash(path).downcase)[0, 12]}" # Windows paths: case does not matter
    def self.owned?(path) = slash(path).downcase.start_with?("#{slash(dir).downcase}/")
    def self.plural(n, word) = "#{n} #{word}#{'s' unless n == 1}"

    # Why this file cannot be a preset image, or nil when it can.
    def self.image_problem(full)
      if !File.file?(full) then 'file not found'
      elsif full !~ PHOTO then 'not an image (JPG, PNG, WebP, BMP)'
      elsif File.size(full).zero? then 'the file is empty'
      elsif File.size(full) > MAX_IMAGE then "larger than #{MAX_IMAGE / 1024 / 1024} MB"
      end
    end

    # The owner's presets [{id, name, room_type, style, kind, path, in_place, added}]. An index that cannot be read
    # raises (and is left as it is) rather than being taken as empty and overwritten by the next save.
    def self.valid?(i) = i.is_a?(Hash) && i['id'].is_a?(String) && i['path'].is_a?(String) && !type(i['room_type']).nil? && KINDS.include?(i['kind'])
    def self.mine = raw.select { |i| valid?(i) }

    # Every entry of the index as it is written, the ones this version cannot use included: a save writes them back
    # (raw + changes), so nothing the owner or a later version put there is dropped.
    def self.raw
      return [] unless File.file?(index)

      data = begin
        JSON.parse(File.read(index, encoding: 'UTF-8'))
      rescue JSON::ParserError
        nil
      end
      items = data.is_a?(Hash) ? data['items'] : nil
      raise "The preset index #{index} cannot be read (not a preset index); it was left untouched" unless items.is_a?(Array)

      items
    end

    def self.save(items)
      FileUtils.mkdir_p(dir)
      tmp = "#{index}.tmp"
      File.write(tmp, JSON.pretty_generate('version' => 1, 'items' => items), encoding: 'UTF-8')
      File.rename(tmp, index) # written whole, then swapped in: a crash never leaves half an index
    end

    def self.builtin_view(p)
      p.slice('id', 'name', 'room_type', 'style', 'concept', 'palette', 'prompt', 'description').merge('source' => 'builtin', 'kind' => 'text', 'image' => nil,
                                                                                                                'preview' => (Preview.url(p['id']) if defined?(Preview)))
    end

    def self.mine_view(i)
      path = i['path'].to_s
      { 'id' => i['id'], 'name' => i['name'].to_s, 'room_type' => i['room_type'], 'style' => i['style'].to_s, 'source' => 'mine', 'kind' => i['kind'],
        'image' => Assets.url(path), 'prompt' => nil, 'palette' => [], 'description' => i['kind'] == 'photo' ? 'room photo: the room is generated to match it' : 'mood board: its colours, materials and style are applied',
        'path' => path, 'file' => File.basename(path), 'in_place' => i['in_place'] == true, 'exists' => File.file?(path), 'added' => i['added'] }
    end

    def self.all = BUILTIN.map { |p| builtin_view(p) } + mine.map { |i| mine_view(i) }

    # A room {type, name} fits a preset room type by its engine type or by a word in its name.
    def self.fits?(type_id, room)
      t = type(type_id)
      return false unless t

      t['types'].include?(room['type'].to_s) || room['name'].to_s.match?(Regexp.new(t['match'], Regexp::IGNORECASE))
    end

    def self.guess(text)
      GUESS_ORDER.find { |id| text.match?(Regexp.new(type(id)['match'], Regexp::IGNORECASE)) }
    end

    # The rooms of the house in the shape of room_refs_list (empty without a house), each with the preset room types it fits.
    def self.rooms
      out = []
      RoomRefs.list({}) { |ok, _text, d| out = d['rooms'] if ok }
      out.map { |r| r.merge('preset_types' => TYPES.select { |t| fits?(t['id'], r) }.map { |t| t['id'] }) }
    end

    # args: room_type, source (builtin | mine), q (words in the name, style, room type or description); all optional.
    def self.list(args, &done)
      rt = args['room_type'].to_s
      src = args['source'].to_s
      q = args['q'].to_s.strip.downcase[0, 80]
      return done.call(false, "room_type: one of #{type_ids}") unless rt.empty? || type(rt)
      return done.call(false, 'source: builtin or mine') unless src.empty? || SOURCES.include?(src)

      pool = all.select do |p|
        (src.empty? || p['source'] == src) &&
          (q.empty? || [p['name'], p['style'], p['room_type'], p['concept'], p['description'], p['kind'], p['file']].compact.join(' ').downcase.include?(q))
      end
      shown = rt.empty? ? pool : pool.select { |p| p['room_type'] == rt }
      types = TYPES.map { |t| { 'id' => t['id'], 'label' => t['label'], 'count' => pool.count { |p| p['room_type'] == t['id'] } } }
      list = rooms
      more = shown.size > MAX_LIST ? " (the first #{MAX_LIST} shown)" : ''
      done.call(true, "#{plural(shown.size, 'preset')}#{more}; #{plural(list.size, 'room')} in the house",
                'presets' => shown.first(MAX_LIST), 'total' => shown.size, 'room_types' => types, 'rooms' => list, 'house' => !House.find.nil?,
                'kinds' => KINDS, 'max_image_mb' => MAX_IMAGE / 1024 / 1024, 'folder' => dir)
    end

    # args: paths [image files], room_type, kind (photo | moodboard), name, style (a note). The images are COPIED into
    # <Models.root>/_presets/<room_type>/. Without paths the file dialog opens once (one file).
    def self.add(args, &done)
      t = type(args['room_type'])
      return done.call(false, "room_type: one of #{type_ids}") unless t

      kind = args['kind'].to_s
      return done.call(false, "kind: one of #{KINDS.join(', ')}") unless KINDS.include?(kind)

      paths = Array(args['paths']).map(&:to_s).reject(&:empty?)
      picked = paths.empty?
      if picked
        chosen = UI.openpanel(kind == 'photo' ? 'Room photo for the inspiration library' : 'Mood board for the inspiration library', '', 'Images|*.jpg;*.jpeg;*.png;*.webp;*.bmp||')
        return done.call(false, 'No image chosen', 'picked' => true) unless chosen

        paths = [chosen]
      end
      return done.call(false, "At most #{MAX_ADD} images in one call (#{paths.size} given)") if paths.size > MAX_ADD

      kept = raw
      items = kept.select { |i| valid?(i) }
      folder = File.join(dir, t['id'])
      given = args['name'].to_s.strip[0, 60]
      added = []
      refused = []
      paths.each_with_index do |p, n|
        full = slash(p)
        reason = image_problem(full)
        reason ||= "the library already holds #{MAX_MINE} presets (the most)" if items.size >= MAX_MINE
        dest = reason ? nil : File.join(folder, "#{Digest::MD5.file(full).hexdigest[0, 10]}_#{safe(File.basename(full, '.*'))}#{File.extname(full).downcase}")
        reason ||= 'already in the library for this room type' if dest && items.any? { |i| i['id'] == key(dest) }
        if reason
          refused << { 'path' => p, 'reason' => reason }
        else
          FileUtils.mkdir_p(folder)
          FileUtils.cp(full, dest) unless File.file?(dest) # the name carries the content hash: an existing file is this image
          name = if given.empty? then pretty(full)
                 else paths.size > 1 ? "#{given} #{n + 1}" : given
                 end
          item = { 'id' => key(dest), 'name' => name, 'room_type' => t['id'], 'style' => args['style'].to_s.strip[0, 80], 'kind' => kind,
                   'path' => slash(dest), 'in_place' => false, 'added' => now }
          kept << item
          items << item
          added << item
        end
      end
      save(kept) unless added.empty?
      note = refused.empty? ? '' : "; refused: #{refused.map { |r| "#{File.basename(r['path'])} (#{r['reason']})" }.join('; ')}"
      done.call(!added.empty?, "#{plural(added.size, kind == 'photo' ? 'room photo' : 'mood board')} added to #{t['label']} presets#{note}",
                'added' => added.map { |i| mine_view(i) }, 'refused' => refused, 'room_type' => t['id'], 'kind' => kind, 'picked' => picked)
    end

    # args: path (a folder), room_type (else guessed from each folder and file name), kind (else photo; mood board when
    # the name says mood, board, palette or swatch), style. The images are registered where they are: nothing is copied,
    # only their absolute paths go into the private index.
    def self.import_folder(args, &done)
      return done.call(false, 'path: the folder holding the reference images') if args['path'].to_s.strip.empty?

      folder = slash(args['path'])
      return done.call(false, "Not a folder: #{folder}") unless Dir.exist?(folder)

      forced = args['room_type'].to_s
      return done.call(false, "room_type: one of #{type_ids}") unless forced.empty? || type(forced)

      kind = args['kind'].to_s
      return done.call(false, "kind: one of #{KINDS.join(', ')}") unless kind.empty? || KINDS.include?(kind)

      files = []
      seen = 0
      Find.find(folder) do |f|
        seen += 1
        break if seen > MAX_SCAN || files.size > MAX_FOLDER

        files << f.tr('\\', '/') if f =~ PHOTO && File.file?(f)
      end
      cut = files.size > MAX_FOLDER || seen > MAX_SCAN
      kept = raw
      items = kept.select { |i| valid?(i) }
      added = []
      refused = []
      files.first(MAX_FOLDER).each do |full|
        rel = File.basename(folder) + full[folder.size..].to_s
        rt = forced.empty? ? guess(rel) : forced
        reason = image_problem(full)
        reason ||= 'room type not recognised from the folder or file name: pass room_type' unless rt
        reason ||= 'already in the library' if items.any? { |i| i['id'] == key(full) }
        reason ||= "the library already holds #{MAX_MINE} presets (the most)" if items.size >= MAX_MINE
        if reason
          refused << { 'path' => full, 'reason' => reason }
        else
          item = { 'id' => key(full), 'name' => pretty(full), 'room_type' => rt, 'style' => args['style'].to_s.strip[0, 80],
                   'kind' => kind.empty? ? (rel =~ /mood|board|palette|swatch/i ? 'moodboard' : 'photo') : kind,
                   'path' => full, 'in_place' => true, 'added' => now }
          kept << item
          items << item
          added << item
        end
      end
      save(kept) unless added.empty?
      by = added.group_by { |i| i['room_type'] }.map { |k, v| "#{type(k)['label']} #{v.size}" }.join(', ')
      why = refused.group_by { |r| r['reason'] }.map { |k, v| "#{v.size} #{k}" }.join('; ')
      text = "#{plural(added.size, 'image')} registered in place from #{folder}#{by.empty? ? '' : " (#{by})"}"
      text += "; not registered: #{why}" unless refused.empty?
      text += "; the folder holds more: only the first #{MAX_FOLDER} images were looked at" if cut
      done.call(!added.empty?, text, 'added' => added.map { |i| mine_view(i) }, 'refused' => refused.first(50), 'refused_count' => refused.size,
                                     'folder' => folder, 'truncated' => cut, 'in_place' => true)
    end

    # args: id. Only the owner's presets. A copied image (inside _presets) is deleted with its entry; an image that was
    # registered in place is the owner's original and is never deleted.
    def self.remove(args, &done)
      id = args['id'].to_s
      return done.call(false, 'id is needed') if id.empty?
      return done.call(false, 'Built-in presets cannot be removed') if BUILTIN.any? { |p| p['id'] == id }

      stored = raw
      item = stored.find { |i| valid?(i) && i['id'] == id }
      return done.call(false, "No preset #{id}") unless item

      save(stored.reject { |i| i.is_a?(Hash) && i['id'] == id })
      deleted = item['in_place'] != true && owned?(item['path']) && File.file?(item['path'])
      File.delete(item['path']) if deleted
      kept = deleted ? 'its copy in the library was deleted' : "the image file was left where it is (#{item['path']})"
      done.call(true, "#{item['name']} removed from the presets; #{kept}", 'removed' => id, 'file_deleted' => deleted, 'path' => item['path'], 'in_place' => item['in_place'] == true)
    end

    def self.find(id)
      b = BUILTIN.find { |p| p['id'] == id.to_s }
      return b.merge('source' => 'builtin', 'kind' => 'text') if b

      m = mine.find { |i| i['id'] == id.to_s }
      m&.merge('source' => 'mine')
    end

    # The structural parts of the house and where each stands: {part name => the world bounds [x0, x1, y0, y1, z0, z1]
    # (whole mm) of every part of that name, sorted}. The names are those of DesignNL.structure; that one counts names
    # only, this one also shows a part that moved or changed size. Component instances are entered as groups are;
    # furniture and library models (spec / role) are not: a wardrobe "Door" is not structure.
    # shortcut: nesting deeper than 12 levels is not entered, raise it if a house ever nests structure deeper.
    def self.signature(house)
      out = {}
      walk = lambda do |ents, tr, depth|
        ents.each do |e|
          if (e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)) && !e.get_attribute(DICT, 'spec') && !e.get_attribute(DICT, 'role')
            n = e.name.to_s
            t = tr * e.transformation
            if n =~ DesignNL::STRUCTURE && n !~ DesignNL::NOT_STRUCTURE && !n.include?(' - ')
              b = e.definition.bounds
              (out[n] ||= []) << (0..7).map { |i| (t * b.corner(i)).to_a.map { |v| v.to_f.to_mm.round } }.transpose.flat_map(&:minmax)
            end
            walk.call(e.definition.entities, t, depth + 1) if depth < 12
          end
        end
      end
      walk.call(house.entities, house.transformation, 0)
      out.transform_values(&:sort)
    end

    # What tells one build of the house from the next: a rebuild replaces the house group and adds a history entry.
    def self.stamp(house) = [house.entityID, house.get_attribute(DICT, 'history').to_s]

    # Undo at most `steps` undo steps, one at a time, stopping as soon as the structure is as it was (parts0).
    # True when it is; false when it is not (also with no step to undo): the caller says so, it is never assumed.
    def self.rollback(parts0, steps)
      steps.times do
        Sketchup.undo
        house = House.find
        return true if house && signature(house) == parts0
      end
      false
    end

    def self.busy? = !@busy.nil? && Time.now - @busy < BUSY_MAX

    # `done` as a proc that reports once, whatever calls it again, and frees the busy flag as it does (a flag taken
    # over by a later apply is left alone). Sets the busy flag.
    def self.once(done)
      began = @busy = Time.now
      called = false
      proc do |*answer|
        unless called
          called = true
          @busy = nil if @busy.equal?(began)
          done.call(*answer)
        end
      end
    end

    # The checks and the structure of the house now against before: {text, ok, failing, errors, got_worse, structure_changed, structure_parts}.
    def self.qa(qa0, parts0)
      house = House.find
      return { 'text' => 'The house is no longer in the model: nothing could be checked', 'ok' => false } unless house

      qa1 = DesignNL.failing(house)
      got = DesignNL.worse(qa0, qa1)
      parts1 = signature(house)
      moved = (parts0.keys | parts1.keys).reject { |k| parts0[k] == parts1[k] }
      told = moved.first(6).map do |k|
        a = parts0[k].to_a.size
        b = parts1[k].to_a.size
        a == b ? "#{k} moved or resized" : "#{k} #{a} -> #{b}"
      end
      count = parts1.values.sum(&:size)
      errors = qa1.count { |_, r| r['severity'] == 'error' }
      text = "Checks: #{qa1.size} failing (#{plural(errors, 'error')}); #{qa0.size} were failing before. "
      text += got.empty? ? 'None got worse. ' : "Got worse: #{got.map { |id, _, a, b, _| "#{id} #{a} -> #{b}" }.join(', ')} (see Check). "
      text += moved.empty? ? "Structure unchanged (#{count} parts, each where it stood)." : "STRUCTURE CHANGED: #{told.join(', ')}."
      { 'text' => text, 'ok' => moved.empty? && got.none? { |_, sev, *| sev == 'error' }, 'failing' => qa1.keys, 'errors' => errors,
        'got_worse' => got.map(&:first), 'structure_changed' => moved, 'structure_parts' => count }
    end

    # What a design plan could not do, as sentences.
    def self.plan_gaps(plan)
      return [] unless plan.is_a?(Hash)

      Array(plan['unresolved']).map { |u| "#{u['area']} #{u['phrase']}: not in the library (#{u['reason']})" } +
        Array(plan['unsupported']).map { |u| "#{u['area']} #{u['phrase']}: #{u['reason']}" } +
        Array(plan['rejected']).map { |x| "#{x.dig('edit', 'field')} for #{x.dig('edit', 'target')}: refused by the design check (#{x['reason']})" } +
        Array(plan['questions']).map { |x| "open question: #{x}" }
    end

    # A text preset: the same path as house_design (DesignNL.run) with the preset intent, its scope the chosen rooms.
    def self.apply_text(preset, targets, base, apply, &done)
      finish = once(done)
      house = House.find
      qa0 = DesignNL.failing(house)
      parts0 = signature(house)
      mark = stamp(house)
      intent = { 'expressible' => true, 'scope' => targets.map { |r| "room:#{r['id']}" }, 'style' => preset['style'], 'concept' => preset['concept'],
                 'mood' => [], 'variation' => 'none', 'asks' => preset['asks'], 'avoid' => [], 'unclear' => [] }
      DesignNL.run('text' => preset['prompt'], 'intent' => intent, 'apply' => apply, 'room_id' => targets.first['id']) do |ok, text, data|
        plan = data.is_a?(Hash) ? data['plan'] : nil
        rows = plan ? Array(plan['before_after']).map { |r| { 'room_id' => r['id'], 'name' => r['name'], 'changes' => r['changes'] } } : []
        check = ok && apply ? qa(qa0, parts0) : { 'text' => apply ? 'Nothing was changed, so there is nothing to check' : 'Preview: nothing was changed, so there is nothing to check', 'ok' => true }
        unless check['structure_changed'].to_a.empty?
          # the design path undoes a rebuild that changes part counts itself; one that moved or resized a part is undone
          # here, and only when the house was rebuilt by this run (one rebuild is one undo step)
          now = House.find
          back = now && stamp(now) != mark ? rollback(parts0, 1) : false
          check = check.merge('rolled_back' => back)
          ok = false
          text = "#{back ? 'Refused and undone' : 'NOT undone (review the model, Edit > Undo)'}: the rebuild changed structural parts (#{check['structure_changed'].first(6).join(', ')})"
        end
        out = base.merge('applied' => ok && apply ? rows : [], 'planned' => rows, 'not_applied' => plan_gaps(plan), 'notes' => [TEXT_LIMIT], 'qa' => check)
        out['not_applied'] = ["everything: #{text}"] + out['not_applied'] unless ok
        out['new_warnings'] = data['new_warnings'] if data.is_a?(Hash) && data['new_warnings']
        names = targets.map { |r| r['name'] || r['id'] }.join(', ')
        head = if !ok then "#{preset['name']} was not applied to #{names}"
               elsif apply then "#{preset['name']} applied to #{names}"
               else "#{preset['name']} for #{names}: preview, nothing changed yet"
               end
        gaps = out['not_applied'].empty? || !ok ? '' : "\nNot applied: #{out['not_applied'].join('; ')}"
        finish.call(ok ? true : false, "#{head}\n#{text}#{gaps}\n#{out['qa']['text']}\n#{TEXT_LIMIT}.", out)
      end
    rescue StandardError => e
      (finish || done).call(false, "#{e.class}: #{e.message}", base)
    end

    # One room of an image preset, never raising: done.call(ok, text, {applied, not_applied, qa}). The house is found
    # again here (the step before rebuilt it).
    def self.image_step(preset, room, &done)
      house = House.find
      return done.call(false, 'the house is no longer in the model', {}) unless house

      qa0 = DesignNL.failing(house)
      parts0 = signature(house)
      mark = stamp(house)
      photo = preset['kind'] == 'photo'
      model = Sketchup.active_model
      steps = Steps.new
      after = proc do |ok, text, data|
        model.remove_observer(steps) if photo
        check = qa(qa0, parts0)
        good = ok ? true : false
        say = text.to_s
        stop = !check['structure_changed'].to_a.empty?
        if stop # a preset never leaves structure changed: the run is rolled back and no further room is run
          good = false
          what = check['structure_changed'].first(6).join(', ')
          run = photo ? 'Room Generator run' : 'rebuild'
          # a Room Generator run is undone step by step, never more steps than it committed; a mood board is one
          # rebuild, one undo step, undone only when the house was rebuilt by this run
          now = House.find
          n = photo ? steps.count : 0
          n = 1 if !photo && now && stamp(now) != mark
          back = rollback(parts0, n)
          check = check.merge('rolled_back' => back)
          say = if back then "refused and undone: the #{run} changed structural parts (#{what})"
                elsif n.zero? then "structural parts differ (#{what}) but this #{run} added no undo step of its own: NOT undone, review the model"
                else "the #{run} changed structural parts (#{what}) and undoing it (#{plural(n, 'undo step')}) did NOT bring the structure back: review the model, Edit > Undo / Redo"
                end
        end
        d = data.is_a?(Hash) ? data : {}
        done.call(good, say, 'applied' => good ? Array(d['applied']).map(&:to_s) : [], 'not_applied' => Array(d['not_applied']).map(&:to_s), 'qa' => check, 'stop' => stop)
      end
      if photo
        model.add_observer(steps)
        RoomGenerator.generate_action({ 'space' => room['id'], 'photo' => preset['path'] }, &after)
      else
        House.reference_ai({ 'kind' => 'room', 'image_path' => preset['path'], 'target' => "room:#{room['id']}" }, &after)
      end
    rescue StandardError => e
      model.remove_observer(steps) if model && steps
      done.call(false, "#{e.class}: #{e.message}", {})
    end

    # An image preset on each chosen room in turn; one report at the end, a failed room is reported and the rest go on.
    # A room whose run changed structure is rolled back and ends the loop: the rooms after it are not run.
    def self.apply_image(preset, targets, base, &done)
      finish = once(done)
      via = preset['kind'] == 'photo' ? 'room_generator' : 'reference_ai'
      results = []
      halted = nil
      run = lambda do |i|
        if i >= targets.size
          good = results.count { |r| r['ok'] }
          missed = results.flat_map { |r| (r['ok'] ? [] : ["#{r['name']}: not applied - #{r['text']}"]) + r['not_applied'].map { |x| "#{r['name']}: #{x}" } }
          missed += targets.drop(results.size).map { |r| "#{r['name'] || r['id']}: not run - stopped after the structure change in #{halted}" } if halted
          checks = results.map { |r| "#{r['name']}: #{r['qa'] ? r['qa']['text'] : 'not checked'}" }.join(' | ')
          text = "#{preset['name']} (#{preset['kind'] == 'photo' ? 'room photo, Room Generator' : 'mood board, style applied'}): #{good} of #{plural(results.size, 'room')} done. " \
                 "#{results.map { |r| "#{r['name']}: #{r['ok'] ? 'done' : 'FAILED'} - #{r['text']}" }.join(' | ')}"
          text += "\nNot applied: #{missed.join('; ')}" unless missed.empty?
          finish.call(good.positive?, "#{text}\n#{checks}",
                    base.merge('results' => results, 'stopped_at' => halted, 'applied' => results.select { |r| r['ok'] }.map { |r| { 'room_id' => r['room_id'], 'name' => r['name'], 'via' => via, 'applied' => r['applied'] } },
                               'not_applied' => missed, 'notes' => [], 'qa' => { 'text' => checks, 'ok' => results.all? { |r| r['qa'] && r['qa']['ok'] } }))
        else
          room = targets[i]
          called = false
          image_step(preset, room) do |ok, text, extra|
            unless called # a step reports once, whatever happens after it
              called = true
              results << { 'room_id' => room['id'], 'name' => room['name'] || room['id'], 'ok' => ok, 'text' => text, 'via' => via,
                           'applied' => extra['applied'] || [], 'not_applied' => extra['not_applied'] || [], 'qa' => extra['qa'] }
              halted = room['name'] || room['id'] if extra['stop']
              run.call(halted ? targets.size : i + 1)
            end
          end
        end
      end
      run.call(0)
    rescue StandardError => e
      (finish || done).call(false, "#{e.class}: #{e.message}", base)
    end

    # args: id, room_id (one room) or all_of_type: true (every room that fits the preset room type), force: true (apply
    # although the room is of another type), apply: false (preview: a text preset returns its plan, an image preset what
    # would run; nothing changes).
    def self.apply(args, &done)
      return done.call(false, 'A preset is already being applied: wait for it to finish') if busy?

      preset = find(args['id'])
      return done.call(false, args['id'].to_s.empty? ? 'id is needed' : "No preset #{args['id']}") unless preset

      house = House.find
      return done.call(false, 'Build the house first') unless house

      rooms = House.read(house, 'rooms', []).map { |r| r.slice('id', 'name', 'type') }
      label = type(preset['room_type'])['label']
      every = args['all_of_type'] == true
      targets = every ? rooms.select { |r| fits?(preset['room_type'], r) } : rooms.select { |r| r['id'] == args['room_id'].to_s }
      if targets.empty?
        why = if every then "No room in this house fits a #{label} preset"
              else args['room_id'].to_s.empty? ? 'room_id (or all_of_type: true) is needed' : "No room #{args['room_id']} in this house"
              end
        return done.call(false, why)
      end
      wrong = targets.reject { |r| fits?(preset['room_type'], r) }
      forced = args['force'] == true
      view = preset['source'] == 'builtin' ? builtin_view(preset) : mine_view(preset)
      base = { 'preset' => view, 'kind' => preset['kind'], 'rooms' => targets, 'forced' => forced && !wrong.empty?,
               'mismatch' => wrong.map { |r| { 'room_id' => r['id'], 'name' => r['name'], 'type' => r['type'], 'preset_room_type' => preset['room_type'] } } }
      unless wrong.empty? || forced
        r = wrong.first
        return done.call(false, "#{preset['name']} is a #{label} preset and #{r['name'] || r['id']} is a #{r['type']}: not applied. Pass force: true to apply it anyway.", base.merge('needs_force' => true))
      end
      apply = args['apply'] != false
      return apply_text(preset, targets, base.merge('applied_now' => apply), apply, &done) if preset['kind'] == 'text'

      problem = image_problem(slash(preset['path']))
      return done.call(false, "The image of #{preset['name']} cannot be used: #{problem} (#{preset['path']})", base) if problem
      return done.call(false, "#{plural(targets.size, 'room')} fit and each is a full local AI run: at most #{MAX_ROOMS} in one call, apply room by room", base) if targets.size > MAX_ROOMS

      via = preset['kind'] == 'photo' ? 'the Room Generator (the room is generated to match the photo)' : 'the reference reading (colours, materials and style applied to the room)'
      unless apply
        return done.call(true, "Preview, nothing changed: #{preset['name']} would run through #{via} on #{targets.map { |r| r['name'] || r['id'] }.join(', ')}",
                         base.merge('applied_now' => false, 'applied' => [], 'not_applied' => [], 'notes' => [], 'qa' => { 'text' => 'Preview: nothing was changed, so there is nothing to check', 'ok' => true }))
      end
      apply_image(preset, targets, base.merge('applied_now' => true), &done)
    end
  end

  module Actions
    def self.presets_list(args, &done)
      guard(done) { Presets.list(args, &done) }
    end

    def self.presets_add(args, &done)
      guard(done) { Presets.add(args, &done) }
    end

    def self.presets_remove(args, &done)
      guard(done) { Presets.remove(args, &done) }
    end

    def self.presets_import_folder(args, &done)
      guard(done) { Presets.import_folder(args, &done) }
    end

    def self.presets_apply(args, &done)
      guard(done) { Presets.apply(args, &done) }
    end
  end
end

require_relative 'presets_preview'
