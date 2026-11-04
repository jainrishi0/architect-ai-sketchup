require 'sketchup.rb'
require 'extensions.rb'

module ArchitectAI
  VERSION = '0.2.0'.freeze

  unless file_loaded?(__FILE__)
    EXTENSION = SketchupExtension.new('ARCHITECT AI', File.join(__dir__, 'architect_ai', 'main'))
    EXTENSION.version = VERSION
    EXTENSION.creator = 'Rishi Jain'
    EXTENSION.copyright = '2026 Rishi Jain'
    EXTENSION.description = 'AI architectural design assistant: architecture, interiors, furniture, ' \
                            'CAD import, materials, technical drawings, BOQ and rendering.'
    Sketchup.register_extension(EXTENSION, true) # true = load on every SketchUp start
    file_loaded(__FILE__)
  end
end
