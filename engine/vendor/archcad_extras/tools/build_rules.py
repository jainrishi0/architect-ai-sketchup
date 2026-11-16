"""Builds src/archcad/data/rules.json: the structured rule base from the knowledge files.
Row: (id, topic, statement, value, unit, region, sources, status)
status: checked = automated check in rules.py / design_check; generated = the generator already draws to it;
        reference = stored for lookup and the design assistant, with no geometry to test in our model."""
import json, pathlib

R = [
 # ---- bedroom
 ("bed.side_min", "bedroom", "Clear floor beside the bed on its access side", 600, "mm", "GUIDE", ["555070829", "888893329", "1069840666"], "checked"),
 ("bed.side_rec", "bedroom", "Recommended clear floor beside the bed", 750, "mm", "GUIDE", ["888893329", "1069840666"], "checked"),
 ("bed.twin_gap", "bedroom", "Gap between twin beds", 760, "mm", "INTL-US", ["410761740"], "checked"),
 ("wardrobe.front_min", "bedroom", "Clear floor in front of a wardrobe", 750, "mm", "GUIDE", ["888893329"], "checked"),
 ("wardrobe.front_rec", "bedroom", "Recommended clear floor in front of a wardrobe", 900, "mm", "GUIDE", ["888893329"], "checked"),
 ("wardrobe.depth", "bedroom", "Wardrobe depth, hinged (sliding 50 deeper)", [560, 610], "mm", "IN", ["739935388", "1069840666"], "checked"),
 ("bedroom.width_min", "bedroom", "Least width of a bedroom", 3050, "mm", "IN", ["1069840666", "342865032"], "checked"),
 ("bedroom.secondary_min", "bedroom", "Secondary bedroom recommended minimum 10 x 12 ft", [3050, 3660], "mm", "INTL-US", ["342865032"], "reference"),
 ("bedroom.sizes_in", "bedroom", "Indian bedroom sizes: small 2.7x2.7, medium 3.6x3.6, master 4.8x5.4 m", [[2700, 2700], [3600, 3600], [4800, 5400]], "mm", "IN", ["1006273610"], "reference"),
 ("bedroom.door_min", "bedroom", "Bedroom door leaf width", 800, "mm", "IN", ["239151191", "984134088"], "checked"),
 # ---- living
 ("living.area_min", "living", "Living room without dining, minimum area", 16.7, "m2", "INTL-US", ["342865032"], "checked"),
 ("living.width_min", "living", "Least width of a living room", 3350, "mm", "INTL-US", ["342865032"], "checked"),
 ("living.lane_main", "living", "Main traffic lane from entrance to the seating group", 1015, "mm", "INTL-US", ["666104401"], "reference"),
 ("living.sofa_table", "living", "Passage between sofa and coffee table", 455, "mm", "INTL-US", ["666104401"], "generated"),
 ("living.facing_min", "living", "Facing seats in a conversation group at least this far apart", 1420, "mm", "INTL-US", ["666104401"], "reference"),
 ("living.walkway_min", "living", "Walkway between furniture and a wall", 760, "mm", "INTL-US", ["722047624"], "reference"),
 ("living.tv_distance", "living", "TV viewing distance: 2.5 m general, 3.0 m for 25-40 in, 3.5-4.0 m for 45-55 in", [2500, 3000, 3500], "mm", "GUIDE", ["646327164"], "reference"),
 ("living.sofa_sizes", "living", "Two-seat sofa about 1700, family sofa from 2100", [1700, 2100], "mm", "GUIDE", ["646327164"], "generated"),
 # ---- dining
 ("dining.chair_wall_min", "dining", "Table edge to wall or furniture with a chair and no passage", 760, "mm", "GUIDE", ["888893329", "666104401"], "checked"),
 ("dining.passage_behind", "dining", "Table edge to wall where people pass behind chairs", 915, "mm", "INTL-US", ["555070829", "666104401"], "reference"),
 ("dining.serve_behind", "dining", "Table edge to wall to serve from behind a chair", 1050, "mm", "GUIDE", ["533378296"], "reference"),
 ("dining.per_person", "dining", "Table area per diner 400 x 600; place setting about 660 wide", [400, 600], "mm", "GUIDE", ["646327164", "410761740"], "generated"),
 ("dining.table_height", "dining", "Dining table height", [735, 760], "mm", "INTL", ["1078547568", "410761740", "981199578"], "reference"),
 # ---- kitchen
 ("kitchen.triangle_leg", "kitchen", "Each work-triangle leg", [1200, 2700], "mm", "INTL-US", ["555070829"], "checked"),
 ("kitchen.sink_hob_min", "kitchen", "Worktop between sink and hob", 600, "mm", "GUIDE", ["944666025", "555070829"], "checked"),
 ("kitchen.sink_reach", "kitchen", "Sink no farther than this from hob and from refrigerator", 1830, "mm", "INTL-US", ["1054927488"], "checked"),
 ("kitchen.prep_run", "kitchen", "One continuous preparation counter", 915, "mm", "INTL-US", ["555070829"], "checked"),
 ("kitchen.fridge_landing", "kitchen", "Counter beside the refrigerator's latch side", 380, "mm", "INTL-US", ["555070829"], "reference"),
 ("kitchen.hood_clear", "kitchen", "Hob to underside of hood or unprotected cabinet", [610, 760], "mm", "INTL-US", ["555070829", "342865032"], "checked"),
 ("kitchen.counter_height", "kitchen", "Counter height: India about 850, US 915, Europe 770-920", [850, 915], "mm", "IN/INTL", ["157", "1038972998", "985376621"], "generated"),
 ("kitchen.grid", "kitchen", "Cabinet width grid 300/400/450/600/900", [300, 400, 450, 600, 900], "mm", "INTL-EU", ["1038972998", "1000953604"], "generated"),
 ("kitchen.socket_spacing", "kitchen", "Counter sockets every 1200 and within 600 of a corner or appliance", 1200, "mm", "INTL-US", ["706481726"], "reference"),
 ("kitchen.loft_gap", "kitchen", "Gap between loft shutters and wall-unit shutters", 18, "mm", "IN", ["1006250441"], "reference"),
 ("kitchen.window", "kitchen", "Window at least 10 % of floor area, over sink or hob wall", 0.10, "ratio", "IN", ["1069840666"], "checked"),
 # ---- bathroom
 ("bath.wc_side", "bathroom", "WC centreline to side wall or fixture", 380, "mm", "INTL-US", ["561298583", "965481666"], "checked"),
 ("bath.wc_front", "bathroom", "Clear floor in front of the WC", 530, "mm", "INTL-US", ["561298583"], "checked"),
 ("bath.basin_front", "bathroom", "Clear floor in front of the basin", 530, "mm", "INTL-US", ["1054927488"], "checked"),
 ("bath.shower_min", "bathroom", "Shower enclosure, least side (code minimum 760, recommended 915)", 750, "mm", "INTL-US", ["555070829", "850151955"], "checked"),
 ("bath.wc_shower_gap", "bathroom", "Gap between WC and shower, and shower and basin", 350, "mm", "GUIDE", ["646327164"], "checked"),
 ("bath.door_min", "bathroom", "Bath or toilet door leaf", 700, "mm", "IN", ["984134088", "944666025"], "checked"),
 ("bath.area_min", "bathroom", "Bathroom at least 1.8 m2 (width 1.2); separate WC 1.1 m2 (width 0.9); combined bath and WC 2.8 m2 (width 1.2); height 2.1 m (NBC 2016 Part 3 cl. 12.4.1-12.4.2)", [1.8, 1.1, 2.8], "m2", "IN", ["NBC 2016 Vol 1 (BIS, read 2026-11-11)", "1006273610", "965481666"], "checked"),
 ("bath.basin_height", "bathroom", "Basin rim: Indian counter 815, Europe 850-1050", [815, 850], "mm", "IN", ["1063140586", "1038972998"], "generated"),
 ("bath.shower_valve", "bathroom", "Shower valve 1220-1270, shower head 1980 above floor", [1220, 1980], "mm", "INTL-US", ["1054927488", "1056280890"], "reference"),
 ("bath.waterproof_upturn", "bathroom", "Waterproofing turned up 150 above floor at walls; to 1200 in showers", [150, 1200], "mm", "IN", ["833175506", "982444104"], "generated"),
 ("bath.floor_steps", "bathroom", "Floor steps down from the door: dry area -25, shower -50", [-25, -50], "mm", "IN", ["476017148"], "generated"),
 ("bath.switch_from_shower", "bathroom", "Light switch at least this far from a shower", 1830, "mm", "INTL-US", ["342865032"], "reference"),
 ("bath.accessible", "bathroom", "Accessible toilet: outward door, 1500 turning circle", 1500, "mm", "IN", ["965481666"], "checked"),
 # ---- circulation, doors, stairs
 ("door.main_min", "circulation", "Main entrance door", 915, "mm", "IN", ["239151191"], "checked"),
 ("door.handle_height", "circulation", "Door handle height", 1000, "mm", "INTL", ["976807496"], "reference"),
 ("corridor.doors_open_into", "circulation", "Corridor width where doors open into it", 1400, "mm", "GUIDE", ["646327164"], "reference"),
 ("stair.comfort", "circulation", "2 x riser + going", [550, 700], "mm", "INTL", ["417572784"], "checked"),
 ("stair.riser_max", "circulation", "Riser at most (NBC residential)", 190, "mm", "IN", ["space-planning-principles-india"], "checked"),
 ("stair.tread_min", "circulation", "Tread at least", 250, "mm", "IN", ["space-planning-principles-india"], "checked"),
 ("stair.width_min", "circulation", "Residential stair width", 900, "mm", "IN", ["417572784", "700352513"], "checked"),
 ("stair.headroom", "circulation", "Headroom over a flight", 2030, "mm", "INTL-US", ["700352513", "1076149186"], "checked"),
 ("stair.handrail", "circulation", "Handrail 900-1000 above nosing; guard 1000 where a sill is below 1000", [900, 1000], "mm", "INTL", ["874553541", "944666025"], "reference"),
 ("circulation.share", "circulation", "Circulation share of carpet area: good to 15 %, wasteful above 20 %", [0.15, 0.20], "ratio", "GUIDE", ["small-space-design"], "checked"),
 # ---- furniture
 ("furn.chair_seat", "furniture", "Chair seat height 400-460, depth to 460, back tilt 5-8 deg", [400, 460], "mm", "INTL", ["1078547568", "1000953604"], "reference"),
 ("furn.desk", "furniture", "Desk 720-760 high, 1200x600 minimum, 1600x800 standard", [[1200, 600], [1600, 800]], "mm", "INTL", ["1038972998", "1000953604"], "generated"),
 ("furn.desk_behind", "furniture", "Desk working side to wall or furniture", 1070, "mm", "INTL-US", ["722047624"], "checked"),
 ("furn.beds", "furniture", "Bed widths 915 / 1220 / 1525 / 1830, length about 1980-2060", [915, 1220, 1525, 1830], "mm", "IN", ["2bhk-house-plan-india"], "generated"),
 ("furn.bedside", "furniture", "Bedside table 450-600 wide", [450, 600], "mm", "GUIDE", ["888893329"], "generated"),
 ("furn.wall_gap", "furniture", "Loose furniture stands 50-75 off the wall", [50, 75], "mm", "INTL-US", ["722047624"], "reference"),
 ("furn.module", "furniture", "Carcass module widths 300 / 450 / 600", [300, 450, 600], "mm", "INTL", ["1000953604"], "generated"),
 ("furn.wardrobe_internals", "furniture", "Wardrobe internals: loft 350-500, hanging 950-1700, drawers 150-250, shelves at 300", {"loft": [350, 500], "hang": [950, 1700], "drawer": [150, 250], "shelf": 300}, "mm", "IN", ["739935388", "615652424"], "generated"),
 ("furn.board", "furniture", "Carcass 18 mm board, 4-6 mm back, soft-close hinges; wood moves about 1.6 % across grain", 18, "mm", "IN", ["615652424", "841263076", "1078547568"], "generated"),
 ("furn.tables", "furniture", "Coffee table 300-450 high; side table 300-550; console about 660-760", [300, 450], "mm", "INTL", ["646327164", "1078547568"], "generated"),
 # ---- flooring
 ("floor.start", "flooring", "Tiling starts at the door end with full tiles; cuts at the far walls", None, "", "IN", ["386723225"], "generated"),
 ("floor.threshold", "flooring", "Threshold strip at room transitions, bathroom edges, balconies", None, "", "IN", ["1056219313"], "generated"),
 ("floor.skirting", "flooring", "Skirting 50-100 high (wet utility 300-450)", [50, 100], "mm", "IN", ["1056219313", "1069840666"], "generated"),
 ("floor.wet_fall", "flooring", "Wet floors fall 1-2 % to the trap", [0.01, 0.02], "ratio", "INTL", ["555070829"], "generated"),
 # ---- ceiling
 ("ceil.drop_by_room", "ceiling", "Gypsum drop from the true ceiling by room: living 150, foyer 75-150, bedroom 120, master 150", {"living": 150, "foyer": 100, "sleeping": 120, "master": 150, "dining": 150}, "mm", "IN", ["851165830"], "generated"),
 ("ceil.grid", "ceiling", "Hangers at 1220 max; channels 610 x 1220; perimeter angle", [610, 1220], "mm", "IN", ["971293974", "404364967"], "generated"),
 ("ceil.board", "ceiling", "Board 12.5 mm, screws at 200-230, 8 mm gap at walls, joints taped in three coats", 12.5, "mm", "IN", ["404364967", "382592026"], "generated"),
 ("ceil.services_void", "ceiling", "Void above the ceiling for ducts", [100, 200], "mm", "IN", ["382592026"], "reference"),
 ("ceil.wet_drop", "ceiling", "Bath false ceiling about 400 below the slab soffit", 400, "mm", "IN", ["734070895"], "reference"),
 ("ceil.light_sprinkler", "ceiling", "Lights at least 300 from sprinkler heads", 300, "mm", "INTL", ["953743326"], "reference"),
 # ---- hvac
 ("hvac.cfm_per_ton", "hvac", "Airflow 300-450 cfm per ton", [300, 450], "cfm/ton", "INTL-US", ["58386378", "253990382"], "reference"),
 ("hvac.min_duct", "hvac", "Smallest duct 200 x 150", [200, 150], "mm", "INTL-US", ["23582218"], "reference"),
 ("hvac.flex_max", "hvac", "Flexible duct run at most 1.5 m", 1500, "mm", "INTL-US", ["159039195"], "reference"),
 ("hvac.intake_exhaust", "hvac", "Fresh-air intake at least 7.6-10 m from exhausts", 7600, "mm", "INTL-US", ["125721339", "338391971"], "reference"),
 ("hvac.outdoor_air", "hvac", "Outdoor air 6-15 cfm per occupant", [6, 15], "cfm", "INTL-US", ["37545845"], "reference"),
 ("hvac.split_range", "hvac", "Split units 1.5-25 tons; one split per room in homes, outdoor unit on a ledge on the same wall", None, "", "IN", ["37545845"], "generated"),
 ("hvac.kitchen_makeup", "hvac", "Restaurant make-up air about 25 % over kitchen exhaust, supplied via the dining room", 0.25, "ratio", "INTL-US", ["58386378"], "reference"),
 # ---- plumbing
 ("plumb.soil_stack", "plumbing", "Soil stack 100 dia; waste stack min 75", [100, 75], "mm", "IN", ["825789070"], "generated"),
 ("plumb.trap_seal", "plumbing", "Trap seals at least 50", 50, "mm", "IN", ["825789070", "561298583"], "generated"),
 ("plumb.vents", "plumbing", "Branch vent on soil pipe min 32; on waste two-thirds of branch", 32, "mm", "IN", ["825789070"], "generated"),
 ("plumb.lowest_branch", "plumbing", "Lowest branch above drain invert: 450 (two storeys), else 750", [450, 750], "mm", "IN", ["825789070"], "generated"),
 ("plumb.falls", "plumbing", "Drain falls: 50-75 dia 1:40; 100 dia and over min 1:100", [0.025, 0.01], "ratio", "IN/INTL", ["679464801", "335465846", "338501154"], "generated"),
 ("plumb.wc_roughin", "plumbing", "WC outlet centre 300 from finished back wall", 300, "mm", "INTL-US", ["335571884"], "reference"),
 ("plumb.sewer_load", "plumbing", "Sewers designed for 150 litres per person per day", 150, "l/p/d", "IN", ["825789070"], "reference"),
 ("plumb.vent_above_roof", "plumbing", "Vent pipes 450 above the roof", 450, "mm", "IN", ["1025990084"], "reference"),
 ("plumb.sleeves", "plumbing", "Stack sleeves 50 above floor; wall sleeves packed 150 each end", [50, 150], "mm", "IN", ["335465846", "825789070"], "generated"),
 ("plumb.wet_cluster", "plumbing", "Wet rooms share a stack; baths back to back", None, "", "IN", ["939488546"], "checked"),
 # ---- electrical and lighting
 ("elec.switch_height", "electrical", "Switch board height 1200-1350 to centre is Indian working practice; no BIS clause sets it (IS 732:1989 has none). NBC 2016 Part 8 cl. 7.2.3: in public buildings switches and sockets at 800-1100 for disabled and elderly users; Harmonised Guidelines 2021: control switches 1200, operable controls 600-1200. Europe 900", [1200, 1350], "mm", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)", "Harmonised Guidelines 2021 (MoHUA/DEPwD, read 2026-11-11)", "IS 732:1989 (read, no clause)", "888002124", "637472843", "1011882710"], "generated"),
 ("elec.socket_low", "electrical", "General sockets 300-450 above floor (230 in one firm's practice)", [300, 450], "mm", "IN", ["1069840666", "941104482"], "generated"),
 ("elec.sockets_per_room", "electrical", "4-6 general 5 A sockets round a habitable room", [4, 6], "nos", "IN", ["1069840666"], "checked"),
 ("elec.counter_points", "electrical", "Points 30 above a counter top", 30, "mm", "IN", ["853414671"], "reference"),
 ("elec.ac_point", "electrical", "Split AC and exhaust fan points at about 2440", 2440, "mm", "IN", ["1011882710"], "reference"),
 ("elec.db_height", "electrical", "Distribution board about 1220; 600 clear in front of its door swing", [1220, 600], "mm", "IN", ["1011882710", "353926281"], "reference"),
 ("elec.board_schedule", "electrical", "Each switch board is numbered and scheduled with its switches, modules and height", None, "", "IN", ["636225326", "885499466", "965970976"], "generated"),
 ("light.pendant", "lighting", "Pendant 840-865 above a table (915-1015 under high ceilings)", [840, 865], "mm", "INTL-US", ["624569712"], "reference"),
 ("light.spacing", "lighting", "First row of fittings half a spacing from the wall", 0.5, "ratio", "INTL", ["771259880"], "generated"),
 ("light.switch_loops", "lighting", "Switch layout shows which switch controls which fittings", None, "", "IN", ["480531267"], "generated"),
 ("light.fan_centre", "lighting", "Ceiling fan at the room centre, spots round the drop", None, "", "IN", ["851165830"], "generated"),
 # ---- drafting
 ("draft.plan_cut", "drafting", "Plan cut about 1200 above floor; items above are dashed", 1200, "mm", "INTL", ["291962074", "831967800"], "generated"),
 ("draft.dim_strings", "drafting", "Dimension strings outside in: overall, grid, offsets, openings", None, "", "INTL-US", ["302475735"], "generated"),
 ("draft.marks", "drafting", "Door and window marks keyed to schedules", None, "", "INTL", ["207909211", "881381853"], "generated"),
 ("draft.scales", "drafting", "Plans 1:50 or 1:100, interior elevations 1:20-1:25, details 1:5-1:10", None, "", "INTL", ["902708286", "130206543"], "checked"),
 ("draft.key_plan", "drafting", "Room sheets carry a key plan; plan markers lettered to the elevations", None, "", "IN", ["632610899", "520643216"], "generated"),
 ("draft.ch_tag", "drafting", "Ceiling heights tagged CH +2400 on plans", None, "", "IN", ["1039383247"], "generated"),
 ("draft.levels", "drafting", "Levels at entrance and each floor; plinth 450-600", [450, 600], "mm", "IN", ["942141687", "804976109"], "generated"),
 ("draft.mm_only", "drafting", "Metric plans in millimetres, never centimetres", None, "", "INTL", ["1071853337"], "generated"),
 # ---- structure
 ("str.column_grid", "structure", "Columns 3-6 m apart; G+1 columns 230 x 300", [3000, 6000], "mm", "IN", ["1040517964", "815567721"], "checked"),
 ("str.walls", "structure", "External walls 230, partitions 115-150", [230, 115], "mm", "IN", ["815567721"], "generated"),
 ("str.slab", "structure", "Residential slab 125-150; beam depth about span/12", [125, 150], "mm", "IN", ["479030031", "702851041"], "generated"),
 ("str.cover", "structure", "Clear cover: slab 20, beam 25, column 40, footing 50", {"slab": 20, "beam": 25, "column": 40, "footing": 50}, "mm", "IN", ["373796208", "949417807"], "generated"),
 ("str.parapet", "structure", "Parapet 760-1000 high", [760, 1000], "mm", "IN", ["815567721", "408390620"], "generated"),
 ("str.sunshade", "structure", "Chajja 600 over openings", 600, "mm", "IN", ["591502960"], "generated"),
 ("str.window_sill", "structure", "Window sill 600-900, head aligned with door heads at 2100", [600, 900], "mm", "IN", ["804976109", "1069840666"], "generated"),
 # ---- hospitality and commercial
 ("hotel.room_width", "hospitality", "Guest room width: 3.6 m efficient, 3.4 m tight, 3.0 m minimum", [3600, 3400, 3000], "mm", "INTL", ["471302277"], "checked"),
 ("hotel.lobby_ceiling", "hospitality", "Room ceiling 2.5 m (2.3 min), 2.0 m in the entry lobby for services", [2500, 2300, 2000], "mm", "INTL", ["471302277"], "reference"),
 ("hotel.door", "hospitality", "Guest, public and service doors at least 915", 915, "mm", "INTL", ["1036129935"], "reference"),
 ("hotel.base_room_share", "hospitality", "Base room type 60-75 % of keys", [0.60, 0.75], "ratio", "GUIDE", ["1074361168"], "reference"),
 ("hotel.beds", "hospitality", "Twin 1000x2000, double 1500x2000, queen 1650x2000, king 2000x2000", None, "mm", "INTL", ["471302277"], "reference"),
 ("rest.dining_share", "hospitality", "Dining about 60 % of the floor, kitchen 30-40 %", [0.60, 0.40], "ratio", "GUIDE", ["441571463", "1046686498"], "checked"),
 ("rest.table_spacing", "hospitality", "Square tables 1070 apart (1525 with a service aisle); round banquet tables 1525", [1070, 1525], "mm", "INTL-US", ["190194377", "628866688"], "reference"),
 ("rest.chair_zone", "hospitality", "460 from table edge to chair back", 460, "mm", "INTL-US", ["190194377"], "generated"),
 ("rest.bar", "hospitality", "Bar 510-560 per standing guest; stools 610 apart", [510, 610], "mm", "INTL-US", ["407795265"], "reference"),
 ("office.desk_rows", "commercial", "Desk front to the desk behind 1830 (2135 in paired rows)", [1830, 2135], "mm", "INTL-US", ["797665042"], "reference"),
 ("office.core_depth", "commercial", "Core to window wall about 13.7 m", 13700, "mm", "INTL-US", ["410761740"], "reference"),
 ("office.gradient", "commercial", "Loud to quiet from the entrance; pantry away from cabins", None, "", "GUIDE", ["workplace-and-office-design"], "checked"),
 ("access.clear_floor", "accessibility", "Clear floor space 760 x 1220; route 915; door 815 clear", [760, 1220], "mm", "INTL-US", ["410761740"], "reference"),
 ("access.lift", "accessibility", "Accessible lift car 1100 x 1400 with a 900 door; lifts required at 15 m height", [1100, 1400], "mm", "IN", ["901556723", "688292994"], "reference"),
    ("bath.shower_drop_range", "bathroom", "Shower floor drop below the room floor varies by source: 19, 20, 30, 50, 100; Indian guides 25-40, UK wet rooms 30-50 and no more than 50 (trip hazard)", [19, 100], "mm", "GUIDE", ["1025704148", "705048431", "431706216", "476017148", "574382322", "studiomatrx.org wet-dry-zone-bathroom"], "reference"),
 ("bath.threshold_drop", "bathroom", "Bathroom floor below the adjoining floor at the door: 12-25 (one tile); balcony baths 15-25", [12, 25], "mm", "IN", ["370576736", "792929300", "studiomatrx.org balcony-bathroom-india"], "reference"),
 ("plumb.drain_gradient", "plumbing", "Building drain gradient for 0.75 m/s self-cleansing, half full: 100 dia 1 in 57, 150 dia 1 in 100, 200 dia 1 in 145, 230 dia 1 in 175, 250 dia 1 in 195, 300 dia 1 in 250; flatter only if velocity stays at least 0.61 m/s (IS 1742:1983 cl. 4.6.1.2-4.6.1.3). Philippine sets use 2 percent", {"100": 57, "150": 100, "200": 145, "230": 175, "250": 195, "300": 250, "intl_percent": 2}, "1 in n", "IN", ["IS 1742:1983 (BIS, read 2026-11-11)", "924777137", "463867639"], "reference"),
 ("room.habitable_min", "space", "Habitable room: 9.5 m2 (width 2.4) if the only one; with two rooms one 9.5 m2 and the other at least 7.5 m2 (width 2.1) (NBC 2016 Part 3 cl. 12.2.2)", [9.5, 7.5], "m2", "IN", ["NBC 2016 Vol 1 (BIS, read 2026-11-11)", "815883500"], "checked"),
 ("room.kitchen_min", "space", "Kitchen at least 5.0 m2 (width 1.8) with separate dining; 4.5 m2 with a separate store; kitchen-cum-dining 7.5 m2 (width 2.1); height 2.75 m (NBC 2016 Part 3 cl. 12.3)", 5.0, "m2", "IN", ["NBC 2016 Vol 1 (BIS, read 2026-11-11)"], "checked"),
 ("room.height_min", "space", "Habitable room height 2750 floor to slab soffit (pitched roof average 2750), 2400 under beams and to false ceiling or duct in air-conditioned rooms; kitchen 2750; bath and WC 2100 (NBC 2016 Part 3 cl. 12.2.1, 12.3.1, 12.4.1)", [2750, 2400], "mm", "IN", ["NBC 2016 Vol 1 (BIS, read 2026-11-11)"], "reference"),
 ("fire.refuge", "fire", "Refuge area in buildings above 24 m: at or just above 24 m, then about every 15 m; 0.3 m2 per occupant of the two floors served plus 0.9 m2 wheelchair space per 200 occupants, at least 15 m2; on the periphery, open to air on one side. Apartments with balconies need none up to 60 m, then at 60 m and every 30 m (NBC 2016 Part 4 Annex E, item E-2 d)", [0.3, 15], "m2", "IN", ["NBC 2016 Vol 1 (BIS, read 2026-11-11)", "656515428", "917755957"], "reference"),
 ("access.toilet", "accessibility", "Accessible washroom: public unisex 2200 x 2000, residential 1800 x 2300 or 1500 x 2500, family 3000 x 2200; 1500 turning circle; door clear 900; WC seat 450-480 high with centre 450-480 from wall; transfer space 900 x 1200; L grab bar 750 x 600; grab bars and swing bars at 800 (Harmonised Guidelines 2021 Table 4.1)", [1500, 900], "mm", "IN", ["Harmonised Guidelines 2021 (MoHUA/DEPwD, read 2026-11-11)", "835803831", "705048431"], "reference"),
 ("elec.socket_heights", "electrical", "Ordinary sockets above 200 from floor; wall sockets, phone and TV points may go down to 400 in public buildings; distribution boards not above 1800 (NBC 2016 Part 8 Sec 2 cl. 7.2.3)", {"socket_min": 200, "db_max": 1800}, "mm", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)"], "reference"),
 ("elec.socket_schedule", "electrical", "Recommended sockets per room (6 A / 16 A): bedroom 2-6 / 2, living 2-4 / 2, kitchen 2-8 / 2, dining 2-4 / 2, garage 0 / 1, fridge 1 / 1, each AC 0 / 1, verandah 1 / 0, bathroom 1 / 1 (NBC 2016 Part 8 Sec 2 cl. 7.2.5 note)", {"bedroom": [2, 6, 2], "living": [2, 4, 2], "kitchen": [2, 8, 2], "dining": [2, 4, 2]}, "count", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)"], "reference"),
 ("elec.geyser_switch", "electrical", "Geyser switch or isolator not within 1 m of a shower or bath, preferably outside the bathroom near the door; wet-area circuits on 30 mA RCCB (NBC 2016 Part 8 Sec 2)", 1000, "mm", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)"], "reference"),
 ("room.loft", "space", "Loft: at most 25 percent of the room floor area, clear height under it 2.2 m, loft itself at most 1.5 m high (NBC 2016 Part 3 cl. 12.5)", {"area_ratio": 0.25, "headroom": 2200, "max_height": 1500}, "mixed", "IN", ["NBC 2016 Vol 1 (BIS, read 2026-11-11)"], "reference"),
 ("bath.ventilation", "bathroom", "Bath or WC: one wall on open air or a shaft, window or ventilator at least 0.3 m2 with side 0.3 m; impervious wall finish at least 1 m high; floor sloped to drain; a WC must have a door and must not open straight into a kitchen (NBC 2016 Part 3 cl. 12.4.3-12.4.4)", 0.3, "m2", "IN", ["NBC 2016 Vol 1 (BIS, read 2026-11-11)"], "reference"),
 ("toilet.office_counts", "bathroom", "Office toilets: WC 1 per 25 men and 1 per 15 women or part; wash basin 1 per 25; urinals none up to 6 men, 1 for 7-20, 2 for 21-45, 3 for 46-70, 4 for 71-100, then add 3 percent to 200 and 2.5 percent above; drinking fountain 1 per 100, not inside toilets; cleaner's sink 1 per floor (NBC 2016 Part 9 Sec 2 Table 1; IS 1172:1993 Table 2)", {"wc_men": 25, "wc_women": 15, "basin": 25, "fountain": 100, "urinal": [[6, 0], [20, 1], [45, 2], [70, 3], [100, 4]]}, "persons per fixture", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)", "IS 1172:1993 (BIS, read 2026-11-11)"], "generated"),
 ("toilet.restaurant_counts", "bathroom", "Restaurant guest toilets: men 1 WC per 50 seats up to 200, women 2 per 50 seats, then 1 more each per 100 seats; urinals 1 per 50 men (men taken as two-thirds of guests); a basin for every WC; cleaner's sink 1 per restaurant; staff toilets by the factory-staff scale (NBC 2016 Part 9 Sec 2 Table 10)", {"wc_men_per": 50, "wc_women_per_50": 2, "over_200_per": 100, "urinal_per": 50, "male_share": 0.667}, "seats per fixture", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)"], "generated"),
 ("toilet.shop_counts", "bathroom", "Shops and retail: staff toilets of a single shop as for offices (Table 1); in a shopping building staff WCs by the factory-staff scale and public toilets for shoppers 1 WC and 1 basin per 50 (at least 2) for each sex, urinals 1 per 50, showers 1 per 100 maintenance staff (NBC 2016 Part 9 Sec 2 Table 15 and Note 1)", {"public_wc_per": 50, "public_min": 2, "urinal_per": 50}, "persons per fixture", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)"], "generated"),
 ("toilet.hotel_public_counts", "bathroom", "Hotel public rooms (lobby, banquet, restaurant): men 1 WC per 100 up to 400 then 1 per 250, women 2 per 100 up to 200 then 1 per 100; urinals 1 per 50 men; a basin for every WC; men taken as two-thirds; non-resident staff by the factory-staff scale (NBC 2016 Part 9 Sec 2 Table 9)", {"men_per": 100, "men_upto": 400, "men_over_per": 250, "women_per_100": 2, "women_upto": 200, "women_over_per": 100, "urinal_per": 50, "male_share": 0.667}, "persons per fixture", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)"], "generated"),
 ("toilet.staff_scale", "bathroom", "Staff toilets in shopping buildings, hotels and restaurants: men 1 WC up to 15, 2 for 16-35, 3 for 36-65, 4 for 66-100; women 1 up to 12, 2 for 13-25, 3 for 26-40, 4 for 41-57, 5 for 58-77, 6 for 78-100; basins on the same scale (NBC 2016 Part 9 Sec 2 Tables 9, 10, 15)", {"men": [[15, 1], [35, 2], [65, 3], [100, 4]], "women": [[12, 1], [25, 2], [40, 3], [57, 4], [77, 5], [100, 6]]}, "persons", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)"], "generated"),
 ("fire.occupant_load", "fire", "Occupant load, gross m2 per person: residential 12.5, educational 4, hospital wards 15, outpatients 10, assembly without seats 0.65 (concentrated) or 1.4, fixed seats = seats x 1.2, dining 1.8, mercantile street floor and sales basement 3, upper sales floors 6, mercantile storage 20, business 10, industrial 10, storage 30, hazardous 10 (NBC 2016 Part 4 Table 3)", {"residential": 12.5, "business": 10, "dining": 1.8, "mercantile_street": 3, "mercantile_upper": 6, "assembly": 1.4}, "m2/person", "IN", ["NBC 2016 Vol 1 (BIS, read 2026-11-11)"], "generated"),
 ("san.dwelling_min", "bathroom", "A dwelling with its own conveniences has at least a bathroom with tap and floor trap, a WC with flushing and ablution tap, and a kitchen sink or wash place; with only one WC, bath and WC are better in separate rooms (NBC 2016 Part 9 Sec 2 cl. 4.2.4.1; IS 1172 cl. 5.2.1)", None, "", "IN", ["NBC 2016 Vol 2 (BIS, read 2026-11-11)", "IS 1172:1993 (BIS, read 2026-11-11)"], "reference"),
 ("water.demand", "plumbing", "Water demand: homes 150-200 litres per head per day (135 for LIG and EWS), of which 45 for flushing; offices 45 per head; hostels 135; hotels 180; restaurants 70 per seat; cinemas 15 per seat; day schools 45, boarding schools 135; hospitals 340 per bed up to 100 beds, 450 above (IS 1172:1993 cl. 4.1 and Table 1)", {"home": [150, 200], "home_lig": 135, "flushing": 45, "office": 45, "hotel": 180, "restaurant_seat": 70}, "l/p/d", "IN", ["IS 1172:1993 (BIS, read 2026-11-11)"], "reference"),
 ("room.width_min", "space", "Least room widths: only habitable room 2.4 m, other habitable rooms 2.1 m; kitchen 1.8 m (2.1 m kitchen-cum-dining); bathroom and combined bath-WC 1.2 m; separate WC 0.9 m (NBC 2016 Part 3 cl. 12.2.2, 12.3.2, 12.4.2)", {"habitable_single": 2400, "habitable": 2100, "kitchen": 1800, "kitchen_dining": 2100, "bath": 1200, "wc": 900}, "mm", "IN", ["NBC 2016 Vol 1 (BIS, read 2026-11-11)"], "checked"),
 ("elec.point_heights", "electrical", "Point heights from finished floor in Indian working sets: sockets 455, bedside board 685, counter board bottom 1145, fridge and washing machine 1370, chimney 2060, AC and geyser 2440", {"socket": 455, "bedside": 685, "counter_bottom": 1145, "fridge": 1370, "chimney": 2060, "ac": 2440, "geyser": 2440}, "mm", "IN", ["888002124", "894923941", "637472843"], "reference"),
 ("light.two_fans", "lighting", "A fan room longer than 5000 gets two fans, each on the centre of its half", 5000, "mm", "IN", ["883442772", "889096937"], "generated"),
 ("toilet.public_cubicle", "bathroom", "Public WC cubicle 900-1000 wide x 1200-1500 deep, door 600-800, partitions 1800-2100 with 150 floor gap; urinals at 680-800 centres; basins at about 970 centres", [900, 1500], "mm", "INTL", ["620444879", "842459632", "642176599", "978491253"], "reference"),
 ("wardrobe.loft_zones", "furniture", "Wardrobe internal zones: luggage loft about 600, long garments 1000, long hanging 1700-1820, shelf pitch 300-350, drawers 150-250", {"luggage": 600, "long_garment": 1000, "long_hanging": 1800}, "mm", "IN", ["881682502", "873511985", "556572710"], "reference"),
 ("kitchen.band_heights", "kitchen", "Kitchen elevation bands: plinth 100, carcass 720-750, top 40, backsplash 600, wall units 720-800, then loft to the ceiling", [100, 750, 40, 600, 720], "mm", "IN", ["898683702", "954907415", "784382368", "409980374"], "reference"),
 ("rest.area_ratios", "commercial", "Restaurant programme: 1.5 m2 per diner, kitchen 20 percent of dining, waiting 15 percent, plus 30 percent circulation", {"per_diner": 1.5, "kitchen": 0.20, "waiting": 0.15, "circulation": 0.30}, "ratio", "INTL", ["677218572"], "reference"),
 ("draft.qa_checklist", "drafting", "Interior set check: title block fields, room names and areas, clearances, opening schedule, finish and colour codes, lighting and electrical points, plumbing, special instructions", ["title", "areas", "clearances", "schedules", "finishes", "mep"], "", "IN", ["714392221", "681123866", "542554221"], "reference"),
]

# measured and reported, but a shortfall is advice, not a failure: foreign guidance tighter than compact Indian practice
ADVICE = {"living.area_min", "living.width_min", "kitchen.sink_hob_min", "bed.side_rec", "bed.twin_gap", "wardrobe.front_rec",
          "bedroom.width_min", "kitchen.prep_run", "bath.wc_shower_gap", "furn.desk_behind",
          "room.habitable_min", "room.kitchen_min", "room.width_min"}  # recommendations: reported, never a failure
out = {"note": "Structured rule base. Planning guidance from secondary sources; not code compliance. region: IN Indian "
               "practice or standard; INTL / INTL-US / INTL-EU international; GUIDE general design guidance. Sources are "
               "Scribd document IDs or Studio Matrx page slugs (see docs/knowledge).",
       "rules": [dict(zip(("id", "topic", "statement", "value", "unit", "region", "sources", "status"), r)) | ({"enforce": False} if r[0] in ADVICE else {}) for r in R]}
p = pathlib.Path(r"C:\Users\RISHI JAIN\Documents\Codex\architectural-cad-bim-automation\src\archcad\data\rules.json")
p.write_text(json.dumps(out, indent=1), encoding="utf-8")
ids = [r[0] for r in R]
assert len(ids) == len(set(ids))
from collections import Counter
print(len(R), Counter(r[7] for r in R))

# the status document: what each rule does in the generator today
LABEL = {"checked": "Checked (measured on every building)", "generated": "Generated (drives what is drawn or placed)",
         "reference": "Reference only (searchable, not yet applied)"}
doc = ["# Rule status", "",
       "Generated by `tools/build_rules.py` from `src/archcad/data/rules.json`. Do not edit by hand.", "",
       "Planning guidance from secondary sources, not code compliance. *Advice* rules are measured and reported but a",
       "shortfall is never a failure. Region: IN Indian practice or standard; INTL, INTL-US, INTL-EU international;",
       "GUIDE general design guidance. Sources are Scribd document IDs or page slugs (see the other files here).", "",
       "| Status | Rules |", "|---|---|"]
doc += [f"| {LABEL[k]} | {n} |" for k, n in Counter(r[7] for r in R).most_common()]
for topic in sorted({r[1] for r in R}):
    doc += ["", f"## {topic.capitalize()}", "", "| Rule | Statement | Value | Region | Status | Sources |", "|---|---|---|---|---|---|"]
    for r in R:
        if r[1] == topic:
            status = r[7] + (" (advice)" if r[0] in ADVICE else "")
            doc.append(f"| `{r[0]}` | {r[2]} | {r[3]} {r[4]} | {r[5]} | {status} | {', '.join(r[6])} |")
(p.parents[3] / "docs" / "knowledge" / "RULE_STATUS.md").write_text("\n".join(doc) + "\n", encoding="utf-8")
