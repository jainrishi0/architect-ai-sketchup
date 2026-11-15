require 'fileutils'

module ArchitectAI
  # AR / VR on Home: the open model exported to a format an AR viewer opens (a .glb for Android Scene Viewer, Windows Mixed
  # Reality and WebXR viewers; a .usdz for iPhone Quick Look), under the project folder, and the folder opened.
  # SketchUp's own exporter writes the file: formats it lacks are reported, never faked.
  module ArExport
    FORMATS = %w[glb usdz].freeze

    def self.folder(model)
      base = model.path.to_s.empty? ? File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI') : File.dirname(model.path)
      File.join(base, 'AR')
    end

    # args format glb | usdz (default: the first one this SketchUp can write)
    def self.run(args, &done)
      model = Sketchup.active_model
      return done.call(false, 'The model is empty: nothing to export') if model.bounds.empty?

      want = FORMATS.include?(args['format'].to_s) ? [args['format'].to_s] : FORMATS
      dir = folder(model)
      FileUtils.mkdir_p(dir)
      title = model.title.to_s.empty? ? 'ARCHITECT_AI_model' : model.title.to_s.gsub(/[^\w\-]+/, '_')
      tried = []
      want.each do |fmt|
        path = File.join(dir, "#{title}.#{fmt}")
        File.delete(path) if File.file?(path)
        ok = begin
          model.export(path, false)
        rescue StandardError, ScriptError => e
          tried << "#{fmt}: #{e.message[0, 80]}"
          false
        end
        next tried << "#{fmt}: SketchUp could not write it" unless ok && File.size?(path)

        UI.openURL("file:///#{dir.tr('\\', '/')}")
        return done.call(true, "AR file saved: #{path}#{model.path.to_s.empty? ? ' (the model is not saved yet: saved under the ARCHITECT AI folder)' : ''}",
                         'path' => path, 'format' => fmt, 'folder' => dir)
      end
      done.call(false, "This SketchUp cannot export an AR format (#{tried.join('; ')})", 'tried' => tried)
    end
  end
end
