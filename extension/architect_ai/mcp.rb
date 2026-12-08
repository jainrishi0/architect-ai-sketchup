require 'json'
require 'socket'
require 'securerandom'

module ArchitectAI
  # MCP bridge: lets an AI assistant (Claude Desktop, Claude Code, any MCP client) drive ARCHITECT AI through
  # engine/architect_engine/mcp_stdio.py. Same transport idea as SketchUp MCP2 (MIT): JSON-RPC 2.0 over TCP with a
  # 4-byte big-endian length prefix, served on SketchUp's UI thread by a timer. Own code, and deliberately narrower:
  # - only the whitelisted ARCHITECT AI actions below; there is no eval and no way to run Ruby;
  # - arguments naming files are refused (no reading or writing files the user did not pick);
  # - 127.0.0.1 only, a fresh random token per start (in %LOCALAPPDATA%\ArchitectAI\mcp.json, readable by this user);
  # - off by default: Extensions > ARCHITECT AI > MCP Bridge turns it on.
  module MCP
    PORT = 9877 # SketchUp MCP2 uses 9876, so both can run side by side
    INFO = File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI', 'mcp.json').freeze
    MAX_FRAME = 1 << 20 # 1 MiB: requests are small; anything larger is refused
    ENABLED = 'mcp_bridge'.freeze

    # name => [description, changes the model?]. Everything else, including any eval-like name, is refused.
    TOOLS = {
      'status' => ['Engine and model status', false],
      'project' => ['Project settings (units, preset)', false],
      'materials' => ['Finish library', false],
      'catalog' => ['Room and furniture catalogue', false],
      'furniture_catalog' => ['Furniture generators and their parameters', false],
      'model_info' => ['Read-only summary of the open model: house, storeys, rooms, tags, materials', false],
      'house_concepts' => ['Design concepts available for the house', false],
      'house_history' => ['Version history of the house', false],
      'house_from_drawing' => ['Build the whole house from the DWG / DXF already imported into this model', true],
      'house_apply_concept' => ['Apply a design concept to the house or one room (args: concept, room_id)', true],
      'house_alternatives' => ['Three design alternatives for a room (args: room_id)', true],
      'house_keep' => ['Keep an alternative (args: room_id, design)', true],
      'house_restore' => ['Restore a version from the history (args: index)', true],
      'house_undo' => ['Undo the last house change', true],
      'house_rcp' => ['Reflected ceiling plan scenes, one per floor', true],
      'house_coohom_import' => ['Build the whole house from a Coohom floor-plan JSON file (args: path)', true],
      'house_coohom_export' => ['Save the house plan as Coohom floor-plan import JSON next to the model (nothing is uploaded)', true],
      'house_instruct' => ['Change the design in plain language, e.g. "cove ceiling in the bedrooms; dark parquet floor in G-R1" (args: text, ai: true lets the local model read what fixed phrasing cannot)', true],
      'house_design' => ['A design request in your own words, read by the local AI into checked design changes: "make all bedrooms warm and minimalistic", "natural oak flooring throughout" (args: text, apply: false previews room by room and changes nothing, true rebuilds in one undo step; "give me 3 options" previews alternatives, applied with option: n and the intent of the preview; walls, openings and structure never move)', true],
      'ai_review' => ['Cross-check with every connected AI (the local AIs and each cloud AI under AI connections): each scores the drafted plan or the interior design out of 10 and lists what to fix; approved only when all approve (args: what: plan | design | text, folder for a plan, text for facts)', false],
      'ai_status' => ['Local AI model status (Ollama on this computer): available, installed models, the one in use', false],
      'ai_brief' => ['Read a client brief into a structured form with the local AI, plus its room programme (args: text)', false],
      'models_status' => ['The model library: folder and how many .skp models of each kind it holds', false],
      'models_library' => ['The model library for a kind (args: kind): its models, and the sources to get more - Chaos Cosmos, FurniMesh, 3D Warehouse, Architextures, AmbientCG, identic.ai - with what each is best for (advice)', false],
      'models_source' => ["Open a source for a kind (args: source cosmos|furnimesh|3dwarehouse|architextures|ambientcg|identic, kind): Chaos Cosmos opens in V-Ray's own window, others in their window or the browser", true],
      'models_add' => ['Add the selected component (args: from selection, kind) or a downloaded .skp (from file) to the model library, so the Room Generator uses it for that kind', true],
      'assets_list' => ['The Assets library: furniture, materials and wall / partition / ceiling treatments, built-in and the owner own, with thumbnails and facets (args: type furniture|material|treatment|all, room, category, colour, source mine|builtin|all, search, sort name|recent|colour|size, favourites, limit, offset)', false],
      'assets_add_material' => ['Add a material to the Assets library so it is there in every project (args: name, category wood|stone|tile|paint|glass|metal|fabric|laminate|plaster|wallpaper|concrete|other, from selection|model|file, material for model, path of a jpg/png for file, tile_mm [w, h], colour [r, g, b])', true],
      'assets_add_furniture' => ['Add furniture to the Assets library (args: from selection|files, paths [.skp], room, category, name): copied under its engine kind where one fits, else under its category', true],
      'assets_import_folder' => ['Add every new .skp of a folder to the Assets library, room and category guessed from the file name (args: folder, default the download folders; room, category; dry_run: true only lists); sources are copied, never moved', true],
      'assets_thumbs' => ['Build missing Assets library thumbnails in a small batch (args: ids, group finishes|construction|furniture, rebuild, limit): finishes go to Blender, the rest to the SketchUp studio', true],
      'assets_materials' => ['The material slots and size of an owner piece (args: id): slots with share, replaced_by; base_size_mm, size_mm, limits', false],
      'assets_use' => ['Use an asset (args: id, target selection or {room_id, area floor|walls|feature_wall}): a material is applied to the selection, a library model goes to the place tool, a treatment returns its room design edit', true],
      'assets_update' => ['Change an asset of the owner (args: id, name, room, category, favourite, remove: true deletes its library copy); a built-in one can only be made a favourite; for the owner furniture also size_mm [w, d, h] mm (null keeps one), proportional, reset_size, materials {slot: finish id or null}, reset_materials', true],
      'ai_reference' => ['Read a reference photo with the local vision AI (args: image_path, kind room|furniture, target house|type:<t>|room:<id>): a room photo restyles the house, a furniture photo builds that piece', true],
      'room_refs_list' => ['Every room of the house with its reference images (each a room photo or a mood board) and counts', false],
      'room_refs_add' => ['Attach reference images to a room (args: room_id, kind photo|moodboard, paths [image files]; without paths one file is picked in a dialog): a photo is how the room should look, a mood board gives its colours, materials and style', true],
      'room_refs_remove' => ['Remove a room reference (args: room_id, path; or all: true for every reference of that room)', true],
      'room_refs_generate' => ['Generate rooms from their references (args: room_id, or all: true): mood boards and further photos restyle the room through the house design (local vision AI, house rebuilt), then the first room photo is built by the Room Generator; one report with every image used and every failure', true],
      'ai_plan' => ['Draft a plan (options A-C, one or more floors) from a client brief and build it (args: text, read by the local AI; or brief, the form)', true],
      'plan_edit' => ['Edit the drafted plan in words, e.g. "make the kitchen bigger; move the sofa beside the window; add a balcony to the living room" (args: text, ai, floor, selected room id; apply: true builds it, else a preview version)', true],
      'plan_use' => ['Build a drafted plan version or option (args: folder from plan_versions or the draft options)', true],
      'plan_competition' => ['Design competition on a brief: different plans critique each other, a 15-critic jury with mandatory gates, synthesis; aesthetics and originality not scored (args: brief e.g. {"bhk": 2, "carpet_sqft": 1000}, style e.g. "warm oak, brighter", rounds 1-3); builds nothing', false],
      'plan_versions' => ['List the drafted plan versions and options of the house', false],
      'project_record' => ['AI6: the whole-house project record (brief, rooms, relations: shared walls, links, rooms over rooms, furniture; decisions) saved as project.json; args changed: ["0:KIT"] also returns what a change to those plan rooms reaches', false],
      'project_budget' => ['AI6: room-wise quantities from the drafted plan and costs where the owner set rates (rates.json); args tier economy|standard|premium|luxury (apply: true rebuilds with it), compare: [tier, tier]', true],
      'ai_design_status' => ['AI Design: the selected room / wall / piece and the reference photos added', false],
      'ai_design_add_ref' => ['AI Design: add a reference photo (args: image_path)', false],
      'ai_design_clear' => ['AI Design: clear the reference photos', false],
      'ai_design_run' => ['AI Design: three alternatives for the selected room from the references (args: text, e.g. "ceiling from the first, panelling from the second"; scope room|wall)', false],
      'ai_design_apply' => ['AI Design: build alternative A, B or C in the selected room (args: key)', true],
      'ai_design_chat' => ['AI Design assistant: one message (args: message, e.g. "make it more luxurious", "use the same design in the other bedrooms")', true],
      'ai_furniture_photo' => ['AI Design: a furniture photo built as an editable piece once its sizes are confirmed (args: image_path, dims {width: 2100, ...}, save: true adds it to the model library)', true],
      'ai_design_set_ref' => ['AI Design: one reference image\'s roles (ceiling, walls, floor, furniture, lighting, palette) and crop (left|right|top|bottom|centre|whole or [x0,y0,x1,y1]) (args: index, roles, crop)', false],
      'ai_design_add_pieces' => ['AI Design: add the pieces the references show and the room lacks, as a previewed plan edit (args: pieces)', false],
      'ai_restyle_piece' => ['AI Design: restyle the selected generated piece from a furniture photo, sizes kept (args: image_path)', true],
      'ai_piece_sheet' => ['AI Design: front, side, top and 3D scenes of the selected piece and a CSV of its parts and boards', true],
      'house_rebuild_room' => ['Rebuild one room with its design (args: room_id, design)', true],
      'build_demo_room' => ['Build the demonstration room', true],
      'build_room' => ['Build a room shell (args: width_mm, depth_mm, height_mm)', true],
      'drawings' => ['Create plan and elevation scenes', true],
      'presentation_views' => ['Create presentation camera scenes', true],
      'boq' => ['Bill of quantities of the model', false]
    }.freeze

    # name => [description, changes the model?, JSON schema or nil]: the actions above plus the procedural engine's
    # proc_* tools, whose arguments are typed and range-checked in Procedural::Tools (no code ever crosses the bridge).
    def self.tools
      extra = defined?(Procedural::Tools) ? Procedural::Tools.list : {}
      TOOLS.transform_values { |d, w| [d, w, nil] }.merge(extra)
    end

    def self.enabled? = Sketchup.read_default('ArchitectAI', ENABLED, false)

    def self.running? = !@server.nil?

    def self.address = @server&.addr&.at(3)

    def self.start
      return true if @server

      @server = TCPServer.new('127.0.0.1', PORT)
      @token = SecureRandom.hex(32)
      @clients = {}
      Dir.mkdir(File.dirname(INFO)) unless Dir.exist?(File.dirname(INFO))
      File.write(INFO, JSON.generate('port' => PORT, 'token' => @token))
      @timer = UI.start_timer(0.05, true) { poll }
      true
    rescue SystemCallError => e
      @server = nil
      Sketchup.status_text = "ARCHITECT AI: MCP bridge not started (#{e.message})"
      false
    end

    def self.stop
      UI.stop_timer(@timer) if @timer
      (@clients || {}).each_key { |c| c.close rescue nil }
      @server&.close
      File.delete(INFO) if File.exist?(INFO)
      @server = @timer = @token = nil
      @clients = {}
    end

    def self.poll
      loop do
        @clients[@server.accept_nonblock] = +''
      rescue IO::WaitReadable, Errno::EINTR
        break
      end
      @clients.keys.each { |c| read(c) }
    rescue StandardError => e # a timer must never raise: SketchUp would swallow it and the bridge would stall
      Sketchup.status_text = "ARCHITECT AI: MCP bridge error #{e.class}"
    end

    # one request per connection: 4-byte length, JSON body; the reply goes back the same way, then the socket closes
    def self.read(c)
      buf = @clients[c]
      return unless buf

      begin
        buf << c.read_nonblock(65_536)
      rescue IO::WaitReadable
        return
      rescue EOFError, SystemCallError
        return drop(c)
      end
      return if buf.bytesize < 4

      len = buf.unpack1('N')
      return reply(c, nil, error: [-32600, "request too large (#{len} bytes, limit #{MAX_FRAME})"]) if len > MAX_FRAME
      return if buf.bytesize < 4 + len

      @clients[c] = nil # being answered; no more reads
      req = JSON.parse(buf.byteslice(4, len))
      handle(req) { |result, error| reply(c, req['id'], result: result, error: error) }
    rescue JSON::ParserError
      reply(c, nil, error: [-32700, 'not JSON'])
    end

    def self.drop(c)
      @clients.delete(c)
      c.close rescue nil
    end

    def self.reply(c, id, result: nil, error: nil)
      body = { 'jsonrpc' => '2.0', 'id' => id }
      error ? body['error'] = { 'code' => error[0], 'message' => error[1] } : body['result'] = result
      data = JSON.generate(body)
      c.write([data.bytesize].pack('N') + data)
    rescue SystemCallError, IOError
      nil
    ensure
      drop(c)
    end

    def self.same?(a, b) # constant-time token comparison
      a.is_a?(String) && a.bytesize == b.bytesize && a.bytes.zip(b.bytes).reduce(0) { |r, (x, y)| r | (x ^ y) }.zero?
    end

    # yields (result, nil) or (nil, [code, message]) exactly once
    def self.handle(req)
      p = req['params'].is_a?(Hash) ? req['params'] : {}
      return yield(nil, [-32001, 'invalid token']) unless same?(p['token'], @token)

      case req['method']
      when 'tools/list'
        yield({ 'tools' => tools.map { |n, (d, w, s)| { 'name' => n, 'description' => d, 'changes_model' => w, 'schema' => s }.compact } }, nil)
      when 'tools/call'
        name = p['name']
        args = p['arguments'].is_a?(Hash) ? p['arguments'] : {}
        return yield(nil, [-32601, "tool not allowed: #{name}"]) unless tools.key?(name)

        files = args.keys.grep(/path|file|dir/i)
        return yield(nil, [-32602, "file arguments are not accepted over MCP: #{files.join(', ')}"]) if files.any?

        call_tool(name, args) { |ok, text, data| yield({ 'ok' => ok, 'text' => text, 'data' => data }, nil) }
      else
        yield(nil, [-32601, "unknown method: #{req['method']}"])
      end
    rescue StandardError => e
      yield(nil, [-32603, "#{e.class}: #{e.message}"])
    end

    # One listed tool (the name already checked against tools): done.(ok, text, data) once. Also the Command bar's runner.
    def self.call_tool(name, args, &done)
      return done.call(true, 'model summary', model_info) if name == 'model_info'
      return done.call(*Procedural::Tools.call(name, args).first(3)) if name.start_with?('proc_')

      Actions::PUBLIC.fetch(name).call(args) { |ok, text, data = nil| done.call(ok, text.to_s, data) }
    end

    def self.model_info
      m = Sketchup.active_model
      house = House.find(m)
      rooms = house ? House.read(house, 'rooms', []) : []
      { 'title' => m.title, 'units_ready' => Units.ready?(m), 'entities' => m.entities.size,
        'tags' => m.layers.map(&:name), 'materials' => m.materials.map(&:name),
        'house' => !house.nil?, 'storeys' => house ? house.entities.grep(Sketchup::Group).map(&:name) : [],
        'rooms' => rooms.map { |r| r.slice('id', 'name', 'type', 'area_m2') } }
    end
  end
end
