require 'json'
require 'fileutils'
require 'tmpdir'

module ArchitectAI
  # The Command bar (panel and Room Generator): a request in plain words -> an AI plans a few steps, each a whitelisted
  # ARCHITECT AI action (the MCP bridge's list plus the Room Generator's) -> the steps run one after another through
  # the same actions the buttons use. The AI only names actions and their plain JSON arguments: nothing it writes is
  # ever run as code, a name outside the list is refused, and the only files a step may name are photos the user
  # attached (written "@photo1", "@photo2"). Planning runs ai/command_ai.py beside SketchUp (never blocking it): the
  # local model by default; a cloud model only when the owner chose one and set its key under AI connections.
  module Commander
    SCRIPT = File.join(__dir__, 'ai', 'command_ai.py').freeze
    HOME = File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI').freeze
    PROVIDERS = File.join(HOME, 'ai_providers.json').freeze # the owner's AI connections (keys stay on this computer)
    MAX_STEPS = 8
    KINDS = { 'local' => 'Local AI (Ollama, this computer)', 'openai' => 'OpenAI-compatible', 'gemini' => 'Google Gemini', 'anthropic' => 'Anthropic Claude' }.freeze
    ENV_KEYS = { 'openai' => %w[OPENAI_API_KEY], 'gemini' => %w[GEMINI_API_KEY GOOGLE_API_KEY], 'anthropic' => %w[ANTHROPIC_API_KEY] }.freeze
    LOCAL_URL = %r{\Ahttps?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?(/|\z)}
    FILE_ARG = /path|file|dir|photo|image/i
    EXTRA = {
      'room_generator_spaces' => ["The open project's spaces (rooms) the Room Generator can build: id, name, type, storey", false],
      'room_generator_generate' => ['Build one space of the open project from a room photo with the local vision AI: its furniture, finishes and ' \
                                    'fittings placed in that space (args: space: its id or name, e.g. "Bedroom 3"; photo: "@photo1"; ' \
                                    'type: bedroom|living room|dining room|study|kitchen|bathroom, optional)', true],
      'furnimaker_open' => ['Open FurniMaker (a furniture photo to an editable model)', false],
      'room_generator_open' => ['Open the Room Generator window', false],
      'room_generator_change' => ['Change only the named things in the room last generated and rebuild it in place (args: finishes {floor, walls, rug_size mm, rug_shape, ceiling, bedding_colour [r,g,b], rug_colour [r,g,b], wall_colour [r,g,b], floor_colour [r,g,b] ...}; drop [piece kinds to leave out]; set [{kind, colour [r,g,b]}])', true],
      'design_reader_open' => ['Open the Design Reader window: read every detail of a photo before modelling it, then check the model against it', false]
    }.freeze

    # name => [description, changes the model?, schema or nil]
    def self.catalog = MCP.tools.merge(EXTRA.transform_values { |d, w| [d, w, nil] })

    # What the AI may know of the open model: its house and rooms, the selection, the attached files' names.
    def self.context(attached)
      sel = Sketchup.active_model.selection.first(5).map { |e| e.respond_to?(:name) && !e.name.to_s.empty? ? e.name : e.typename }
      MCP.model_info.slice('title', 'house', 'storeys', 'rooms').merge('selection' => sel, 'attached' => attached.map { |p| File.basename(p) })
    end

    def self.python = File.file?(FurniMaker.python) ? FurniMaker.python : 'pythonw' # stdlib only: any Python 3.10+ will do

    # Plan a request; done.(ok, text, {reply, steps, notes, provider_used}) on SketchUp's thread.
    def self.plan(text, provider, attached, &done)
      raise ArgumentError, 'type what ARCHITECT AI should do' if text.to_s.strip.empty?

      attached = photos(attached)
      kind = provider.to_s.empty? ? 'local' : provider.to_s
      raise ArgumentError, "unknown AI provider #{kind}" unless KINDS.key?(kind)

      cat = catalog.map { |n, (d, w, s)| { 'name' => n, 'description' => d, 'changes_model' => w, 'schema' => s }.compact }
      FileUtils.mkdir_p(HOME)
      File.write(File.join(HOME, 'catalog.json'), JSON.generate(cat)) # the command line plans with the same list
      job, out = FurniMaker.new_job('command.json')
      req = File.join(job, 'request.json')
      File.write(req, JSON.generate('text' => text.to_s, 'catalog' => cat, 'context' => context(attached), 'provider' => { 'kind' => kind }))
      FurniMaker.start_job([python, SCRIPT, req, out], FurniMaker::ENV_VARS, job, out) do |res, j|
        if res['error'] || !res['steps'].is_a?(Array)
          done.call(false, "Planning: #{res['error'] || 'no plan'} (log: #{j})")
        else
          said = res['steps'].empty? ? (res['reply'].to_s.empty? ? 'Nothing in ARCHITECT AI does that' : res['reply']) : res['reply']
          done.call(true, "#{said} (#{res['steps'].size} step(s), #{res['provider_used']})", res)
        end
      end
    end

    # The attached files: real files only, as full paths.
    def self.photos(attached)
      Array(attached).map do |p|
        raise ArgumentError, "attached file not found: #{File.basename(p.to_s)}" unless File.file?(p.to_s)

        File.expand_path(p.to_s)
      end
    end

    # A plan checked before anything runs: list size, every action in the catalog, plain JSON arguments, "@photoN" for
    # attached files, and every file-like argument one of those files. Returns the steps with photos filled in.
    def self.check(steps, attached)
      raise ArgumentError, 'no steps to run' unless steps.is_a?(Array) && steps.any?
      raise ArgumentError, "at most #{MAX_STEPS} steps at once" if steps.size > MAX_STEPS

      names = catalog
      steps.each_with_index.map do |s, i|
        raise ArgumentError, "step #{i + 1} is not an action" unless s.is_a?(Hash) && s['action'].is_a?(String)

        name = s['action']
        raise ArgumentError, "step #{i + 1}: #{name.inspect} is not an ARCHITECT AI action" unless name.match?(/\A[a-z][a-z0-9_]*\z/) && names.key?(name)

        args = s['args'].nil? ? {} : s['args']
        raise ArgumentError, "step #{i + 1}: arguments must be a JSON object" unless args.is_a?(Hash)

        args = fill(args, attached, i)
        args.each do |k, v|
          next unless k.to_s.match?(FILE_ARG) && !v.nil?
          raise ArgumentError, "step #{i + 1}: #{k} must be a photo you attached (@photo1...)" unless v.is_a?(String) && attached.include?(v)
        end
        { 'action' => name, 'args' => args, 'why' => s['why'].to_s }
      end
    end

    def self.fill(v, attached, i)
      case v
      when Hash then v.to_h { |k, x| [k.to_s, fill(x, attached, i)] }
      when Array then v.map { |x| fill(x, attached, i) }
      when String
        return v unless (m = v.match(/\A@photo(\d+)\z/))

        attached[m[1].to_i - 1] || raise(ArgumentError, "step #{i + 1}: photo #{m[1]} is not attached")
      when Numeric, true, false, nil then v
      else raise ArgumentError, "step #{i + 1}: arguments must be plain JSON"
      end
    end

    # Run checked steps in order; stops at the first failure. done.(ok, text, {log: [{action, ok, text}]}).
    def self.run(steps, attached, &done)
      steps = check(steps, photos(attached))
      log = []
      go = lambda do |i|
        next done.call(true, "Done: #{steps.size} step(s)", 'log' => log) if i == steps.size

        s = steps[i]
        begin
          MCP.call_tool(s['action'], s['args']) do |ok, text, _data|
            log << { 'action' => s['action'], 'ok' => ok, 'text' => text.to_s }
            ok ? UI.start_timer(0, false) { go.call(i + 1) } : done.call(false, "Stopped at step #{i + 1} (#{s['action']}): #{text}", 'log' => log)
          end
        rescue StandardError => e
          log << { 'action' => s['action'], 'ok' => false, 'text' => "#{e.class}: #{e.message}" }
          done.call(false, "Stopped at step #{i + 1} (#{s['action']}): #{e.message}", 'log' => log)
        end
      end
      go.call(0)
    end

    def self.saved
      s = File.file?(PROVIDERS) ? JSON.parse(File.read(PROVIDERS)) : {}
      s.is_a?(Hash) ? s : {}
    rescue JSON::ParserError, SystemCallError
      {}
    end

    # The AI connections for the panel: what is set, never a key.
    def self.providers
      s = saved
      KINDS.map do |kind, label|
        p = s[kind].is_a?(Hash) ? s[kind] : {}
        env = ENV_KEYS.fetch(kind, []).any? { |k| !ENV[k].to_s.empty? }
        local = kind == 'local' || p['base_url'].to_s.match?(LOCAL_URL)
        { 'kind' => kind, 'label' => label, 'model' => p['model'].to_s, 'base_url' => p['base_url'].to_s, 'key_set' => !p['key'].to_s.empty? || env,
          'configured' => kind == 'local' || !p['key'].to_s.empty? || env || (local && !p['base_url'].to_s.empty?), 'internet' => !local }
      end
    end

    # Save one connection from the panel (a blank key keeps the saved one; clear removes the connection).
    def self.set_provider(a)
      kind = a['kind'].to_s
      raise ArgumentError, "unknown AI provider #{kind}" unless KINDS.key?(kind)

      s = saved
      if a['clear'] == true
        s.delete(kind)
      else
        url = a['base_url'].to_s.strip
        raise ArgumentError, 'base URL: http:// or https://' unless url.empty? || url.match?(%r{\Ahttps?://\S+\z})
        raise ArgumentError, 'base URL: a key may only travel over https (http is for this computer)' if url.start_with?('http://') && !url.match?(LOCAL_URL)
        raise ArgumentError, 'the local AI runs on this computer: its base URL is localhost' if kind == 'local' && !url.empty? && !url.match?(LOCAL_URL)

        p = s[kind].is_a?(Hash) ? s[kind] : {}
        p['model'] = a['model'].to_s.strip
        p['base_url'] = url
        p['key'] = a['key'].to_s.strip unless a['key'].to_s.strip.empty?
        s[kind] = p.reject { |_, v| v.to_s.empty? }
      end
      FileUtils.mkdir_p(HOME)
      File.write(PROVIDERS, JSON.pretty_generate(s))
      providers
    end

    # Checks without any AI: [[name, ok, detail], ...] (called from the procedural test suite).
    def self.selftest
      photo = File.join(Dir.tmpdir, 'architect_ai_cmd_selftest.jpg')
      File.binwrite(photo, "\xFF\xD8\xFF\xD9")
      plan = [{ 'action' => 'room_generator_spaces' },
              { 'action' => 'room_generator_generate', 'args' => { 'space' => 'Bedroom 3', 'photo' => '@photo1' }, 'why' => 'photo' }]
      refused = lambda do |steps, att = [photo]|
        check(steps, att)
        'not refused'
      rescue ArgumentError => e
        e.message
      end
      ok = check(plan, [photo])
      many = Array.new(MAX_STEPS + 1) { { 'action' => 'room_generator_spaces' } }
      [['commander: a hand-written plan checks, @photo1 becomes the attached file',
        ok.size == 2 && ok[1]['args']['photo'] == photo && ok[0]['args'] == {}, ok.map { |s| s['action'] }.join(', ')],
       ['commander: an action outside the list is refused', (r = refused.call([{ 'action' => 'delete_everything' }])).include?('not an ARCHITECT AI action'), r],
       ['commander: eval-like names are refused', %w[eval instance_eval send system].all? { |n| refused.call([{ 'action' => n }]).include?('not an ARCHITECT AI action') }, 'eval, instance_eval, send, system'],
       ['commander: a file path the AI wrote is refused', (r = refused.call([{ 'action' => 'room_generator_generate', 'args' => { 'photo' => 'C:/Windows/win.ini' } }])).include?('must be a photo you attached'), r],
       ['commander: a photo not attached is refused', (r = refused.call([plan[1]], [])).include?('not attached'), r],
       ["commander: at most #{MAX_STEPS} steps", (r = refused.call(many)).include?("at most #{MAX_STEPS}"), r],
       ['commander: every catalog action can run', catalog.keys.all? { |n| n == 'model_info' || n.start_with?('proc_') || Actions::PUBLIC.key?(n) },
        (catalog.keys.reject { |n| n == 'model_info' || n.start_with?('proc_') || Actions::PUBLIC.key?(n) }.join(', ').then { |m| m.empty? ? "#{catalog.size} actions" : "missing: #{m}" })]]
    ensure
      File.delete(photo) if photo && File.file?(photo)
    end
  end
end
