require 'sketchup.rb'
require 'extensions.rb'

module ArchitectAI
  VERSION = '1.1.0'.freeze

  unless file_loaded?(__FILE__)
    # Tests set ARCHITECT_AI_DEV_DIR to the repo copy (extension/architect_ai): work in progress runs from there, and the
    # installed copy the owner uses changes only when a tested version is installed.
    dev = ENV['ARCHITECT_AI_DEV_DIR'].to_s
    main = !dev.empty? && File.file?(File.join(dev, 'main.rb')) ? File.join(dev, 'main') : File.join(__dir__, 'architect_ai', 'main')
    EXTENSION = SketchupExtension.new('ARCHITECT AI', main)
    EXTENSION.version = VERSION
    EXTENSION.creator = 'Rishi Jain'
    EXTENSION.copyright = '2026 Rishi Jain'
    EXTENSION.description = 'AI architectural design assistant: architecture, interiors, furniture, ' \
                            'CAD import, materials, technical drawings, BOQ and rendering.'
    Sketchup.register_extension(EXTENSION, true) # true = load on every SketchUp start
    file_loaded(__FILE__)
  end
end
