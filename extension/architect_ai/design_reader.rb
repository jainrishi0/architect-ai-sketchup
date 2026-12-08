# frozen_string_literal: true

require 'json'
require 'tmpdir'

module ArchitectAI
  # Design Reader: a photo studied before it is modelled, and the model checked against it afterwards
  # (furnimaker/design_reader.py). Read: the photo zone by zone and then element by element, close up - every piece of
  # architecture, furniture, light, textile and decor with its parts, form, edges, proportions, material, finish, fixing
  # and measured colour - as a specification and a spec sheet to build from and tick off. Check: the current SketchUp
  # view beside the photo, zone by zone: the differences a client would notice and a measured match. The reading AI is
  # the best vision model on this computer, or a cloud one when the owner saved its key under AI connections (the
  # photo is then sent to that service). Nothing is called a match unless every zone agrees.
  module DesignReader
    SCRIPT = File.join(__dir__, 'furnimaker', 'design_reader.py').freeze
    KINDS = %w[room furniture].freeze
    @dialog = nil
    @busy = false
    @spec = nil

    def self.ready? = FurniMaker.design_ready? && File.file?(SCRIPT)

    # Runs the reader: action 'read' (paths: photo) or 'compare' (paths: photo, view image). Yields (result, job folder).
    def self.start(action, paths, kind, &on_done)
      raise ArgumentError, 'the Design Reader needs the FurniMaker environment (A:/SKETCHUP/FurniMaker)' unless ready?
      raise ArgumentError, "kind: one of #{KINDS.join(', ')}" unless KINDS.include?(kind)

      job, out = FurniMaker.new_job('design.json')
      FurniMaker.start_job([FurniMaker.python, SCRIPT, action, *paths, out, '--kind', kind], FurniMaker::ENV_VARS, job, out, &on_done)
    end

    # The current view as an image in the photo's proportions (the camera should stand where the photo's did);
    # with no photo size known (Check before any Read), the view's own proportions.
    def self.view_image(model, size)
      view = model.active_view
      w, h = size.is_a?(Array) && size.size == 2 && size.all? { |v| v.to_f.positive? } ? size.map(&:to_f) : [view.vpwidth.to_f, view.vpheight.to_f]
      w, h = [1600.0, 1000.0] unless w.positive? && h.positive?
      path = File.join(Dir.tmpdir, "architect_ai_view_#{Time.now.to_i}.png")
      ok = view.write_image(filename: path, width: 1600, height: (1600 * h / w).round, antialias: true)
      raise 'the view could not be saved as an image' unless ok && File.file?(path)

      path
    end

    def self.show
      @dialog ||= create
      @dialog.visible? ? @dialog.bring_to_front : @dialog.show
    end

    def self.create
      d = UI::HtmlDialog.new(dialog_title: 'Design Reader - ARCHITECT AI', preferences_key: 'ArchitectAI_DesignReader', width: 640, height: 780,
                             min_width: 480, min_height: 560, resizable: true, style: UI::HtmlDialog::STYLE_DIALOG)
      d.set_file(File.join(__dir__, 'ui', 'design_reader.html'))
      d.add_action_callback('dr') { |_ctx, json| handle(JSON.parse(json)) }
      d
    end

    def self.reply(id, ok, text, data = {})
      @dialog&.execute_script("DR.reply(#{JSON.generate(id: id, ok: ok, text: text.to_s, data: data)})")
    end

    def self.handle(msg)
      id, a = msg['id'], msg['args'] || {}
      case msg['action']
      when 'state'
        # a reopened window gets the last reading back (SketchUp still holds it) and hears if one is still running
        last = @spec && { 'elements' => @spec['elements'], 'notes' => @spec['notes'], 'sheet' => @spec['sheet'], 'photo' => @spec_photo, 'kind' => @spec_kind,
                          'url' => @spec_photo && AIStudio.file_url(@spec_photo) }
        reply(id, ready?, ready? ? 'Ready' : 'Needs the FurniMaker environment on A:', { 'kinds' => KINDS, 'last' => last, 'busy' => @busy == true })
      when 'photo'
        path = UI.openpanel('Design photo', Models::DOWNLOADS.find { |dd| Dir.exist?(dd) }.to_s, 'Images|*.jpg;*.jpeg;*.png;*.webp;*.bmp||')
        url = path && "file:///#{URI::DEFAULT_PARSER.escape(path.tr('\\', '/'), %r{[^A-Za-z0-9\-._~/:]})}"
        path && path =~ FurniMaker::PHOTO ? reply(id, true, File.basename(path), { 'path' => path, 'url' => url }) : reply(id, false, 'No photo chosen')
      when 'read', 'compare'
        return reply(id, false, 'Already working: wait for it to finish') if @busy

        photo, = FurniMaker.checked(a['photo'], [1000, 1000, 1000])
        paths = msg['action'] == 'read' ? [photo] : [photo, view_image(Sketchup.active_model, @spec && @spec['photo_size'])]
        @busy = true
        start(msg['action'], paths, a['kind'].to_s) do |res, job|
          @busy = false
          next reply(id, false, "#{res['error']} (log: #{job})", { 'done' => true }) unless res['ok']

          if msg['action'] == 'read'
            @spec, @spec_photo, @spec_kind = res, photo, a['kind'].to_s
            reply(id, true, "Read by #{res['reader']}: #{res['elements'].size} elements in #{res.dig('stats', 'seconds')} s. Spec sheet: #{res['sheet']}",
                  { 'done' => true, 'elements' => res['elements'], 'notes' => res['notes'], 'sheet' => res['sheet'] })
          else
            reply(id, res['match_percent'] >= 90 && res['differences'].empty?, "Match #{res['match_percent']} %: #{res['verdict']} (read by #{res['reader']})",
                  { 'done' => true, 'zones' => res['zones'], 'differences' => res['differences'], 'notes' => res['notes'] })
          end
        end
        reply(id, true, msg['action'] == 'read' ? 'Reading the photo zone by zone, then every element close up (several minutes)…' : 'Checking this view against the photo, zone by zone…', { 'done' => false })
      when 'sheet'
        return reply(id, false, 'Read a photo first') unless @spec && File.file?(@spec['sheet'].to_s)

        UI.openURL("file:///#{@spec['sheet'].tr('\\', '/')}")
        reply(id, true, 'Spec sheet opened in your browser')
      else reply(id, false, "Unknown action #{msg['action']}")
      end
    rescue StandardError => e
      @busy = false
      reply(id, false, "#{e.class}: #{e.message}")
    end

    # ---- actions (the command line) ----

    def self.open_action(_args, &done)
      show
      done.call(true, 'Design Reader opened')
    end
  end
end
