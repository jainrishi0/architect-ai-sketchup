# Run inside SketchUp from the Ruby Console:  load "<full path to this file>"
# (SketchUp 2026 ignores the -RubyStartup flag.)
# Loads the extension from this repo, talks to the engine, builds the test room,
# and writes tmp/selftest_result.json. Requires the engine to be running.
require 'json'

module ArchitectAISelfTest
  REPO = File.expand_path('../..', __dir__)
  RESULT = File.join(REPO, 'tmp', 'selftest_result.json')

  def self.write(result)
    Dir.mkdir(File.dirname(RESULT)) unless Dir.exist?(File.dirname(RESULT))
    File.write(RESULT, JSON.pretty_generate(result.merge(sketchup: Sketchup.version, ruby: RUBY_VERSION)))
  end

  def self.run
    ArchitectAI::Bridge.health do |ok, health|
      next write(ok: false, stage: 'health', error: health) unless ok

      ArchitectAI::Bridge.post('/v1/demo/room', {}) do |ok2, data|
        next write(ok: false, stage: 'room', error: data) unless ok2

        begin
          root = ArchitectAI::Builder.apply(Sketchup.active_model, data['operations'])
          bb = root.bounds
          size = [bb.width, bb.height, bb.depth].map { |v| v.to_mm.round }
          parts = root.entities.grep(Sketchup::Group).map(&:name)
          write(ok: size == [4000, 5000, 3100] && parts.size == 5, stage: 'done',
                engine_version: health['version'], parts: parts, size_mm: size, expected_mm: [4000, 5000, 3100])
        rescue StandardError => e
          write(ok: false, stage: 'build', error: "#{e.class}: #{e.message}")
        end
      end
    end
  end
end

begin
  require File.join(ArchitectAISelfTest::REPO, 'extension', 'architect_ai.rb')
  # register_extension normally loads main.rb; load it directly only if the user disabled the extension
  require File.join(ArchitectAISelfTest::REPO, 'extension', 'architect_ai', 'main.rb') unless defined?(ArchitectAI::Bridge)
  UI.start_timer(3, false) { ArchitectAISelfTest.run } # let SketchUp finish starting up
rescue StandardError, ScriptError => e
  ArchitectAISelfTest.write(ok: false, stage: 'load', error: "#{e.class}: #{e.message}")
end
