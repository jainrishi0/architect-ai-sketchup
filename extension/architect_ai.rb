require 'sketchup.rb'
require 'extensions.rb'

module ArchitectAI
  unless file_loaded?(__FILE__)
    EXTENSION = SketchupExtension.new('ARCHITECT AI', File.join(__dir__, 'architect_ai', 'main'))
    EXTENSION.version = '0.1.0'
    EXTENSION.creator = 'Rishi Jain'
    EXTENSION.description = 'AI architectural design assistant for SketchUp.'
    Sketchup.register_extension(EXTENSION, true)
    file_loaded(__FILE__)
  end
end
