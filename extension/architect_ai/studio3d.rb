# frozen_string_literal: true

require 'json'
require 'fileutils'
require 'tmpdir'

module ArchitectAI
  # Studio 3D: a finished 3D model taken further in Blender, in the background - cleaned and stood at its real size,
  # split into parts, made low-poly or quad, restyled (voxel, brick, faceted), animated (turntable, explode, build, open
  # doors and drawers) and written as GLB, FBX, OBJ, STL or USDZ, with a preview frame. The work is done by
  # tools/ai_models/studio3d.py (one script for this window, the studio3d skill and scripted runs). Nothing in the
  # SketchUp model changes: the result is files in a FurniMaker job folder.
  module Studio3D
    INPUTS = /\.(glb|gltf|fbx|obj|stl|ply)\z/i
    FORMATS = %w[glb fbx obj stl usdz 3mf].freeze
    SPLITS = %w[loose crease colour].freeze
    SHAPES = %w[as_is lowpoly quad].freeze
    STYLES = %w[none voxel brick faceted].freeze
    ANIMS = %w[none turntable explode build open].freeze
    CUTS = %w[door drawer lid].freeze
    RIGS = %w[idle wave walk].freeze # a two-legged figure: bones, skin weights and this clip

    # where FurniMaker finds the AI tools: a path beside the extension exists in the repo only, and the installed copy said
    # 'needs Blender and tools/ai_models/studio3d.py' to every export and every photo check
    def self.script
      f = FurniMaker::TOOLS_DIR && File.join(FurniMaker::TOOLS_DIR, 'studio3d.py')
      f if f && File.file?(f)
    end

    def self.blender = ENV['ARCHITECT_AI_BLENDER'] || Dir['C:/Program Files/Blender Foundation/Blender */blender.exe'].max
    def self.ready? = !script.nil? && File.file?(blender.to_s)

    # The window's choices as the script's operations. size: [w, d, h] mm or nil. Unknown choices are refused, not guessed.
    def self.ops(a, size = nil)
      shape, style, anim = a['shape'] || 'as_is', a['style'] || 'none', a['animate'] || 'none'
      formats = Array(a['formats']).map(&:to_s) & FORMATS
      raise ArgumentError, "shape: #{SHAPES.join(', ')}" unless SHAPES.include?(shape)
      raise ArgumentError, "style: #{STYLES.join(', ')}" unless STYLES.include?(style)
      rig = anim[/\Arig_(\w+)\z/, 1]
      split = a['split'] || 'loose'
      raise ArgumentError, "animation: #{(ANIMS + RIGS.map { |r| "rig_#{r}" }).join(', ')}" unless ANIMS.include?(anim) || RIGS.include?(rig)
      raise ArgumentError, "split: #{SPLITS.join(', ')}" unless SPLITS.include?(split)
      raise ArgumentError, 'choose at least one file format' if formats.empty?

      faces = a['faces'].to_i.between?(200, 500_000) ? a['faces'].to_i : 20_000
      list = [{ 'op' => 'segment', 'by' => split, 'min_faces' => 50, 'drop_ground' => a['drop_ground'] != false }, { 'op' => 'normalize', 'size_mm' => size }]
      if (cut = a['cut']) # a door, drawer or lid marked by its box on a one-piece model, so 'open' has something to move
        box = Array(cut['box_mm']).map { |v| Float(v) rescue nil }
        raise ArgumentError, 'door box: six numbers in mm (x0, y0, z0, x1, y1, z1), from the middle of the piece on the floor: x left to right, y front (minus) to back, z up' unless box.length == 6 && box.all? && (0..2).all? { |i| box[i + 3] > box[i] }
        raise ArgumentError, 'door box: name it door, drawer or lid' unless CUTS.include?(cut['name'].to_s)

        list << { 'op' => 'cut', 'name' => cut['name'].capitalize, 'box_mm' => box }
      end
      list << { 'op' => 'retopo', 'mode' => shape, 'faces' => faces } unless shape == 'as_is'
      list << { 'op' => 'style', 'kind' => style, 'size_mm' => a['block_mm'].to_f.positive? ? a['block_mm'].to_f : 40 } unless style == 'none'
      secs = (a['seconds'] || 4).to_f.clamp(1, 30)
      list << { 'op' => 'rig', 'animate' => rig, 'seconds' => secs } if rig
      list << { 'op' => 'animate', 'preset' => anim, 'seconds' => secs } unless anim == 'none' || rig
      list << { 'op' => 'export', 'formats' => formats, 'name' => (a['name'] || 'model').to_s }
      list << { 'op' => 'preview', 'frame' => anim == 'none' ? 1 : 'mid', 'px' => 768 }
    end

    # The FurniMaker model made last, written out for Blender: one placed copy of it, as OBJ (the selection only).
    # Selecting it is the only thing done to the model, and the owner's selection is put back.
    def self.export_component(model, defn, dir)
      inst = defn.instances.find { |i| i.model.equal?(model) }
      raise ArgumentError, 'Place the model first (Studio 3D works from a placed copy)' unless inst

      path = File.join(dir, 'source.obj')
      sel = model.selection.to_a
      begin
        model.selection.clear
        model.selection.add(inst)
        ok = model.export(path, { units: 'm', triangulated_faces: true, selectionset_only: true, texture_maps: true, doublesided_faces: false, swap_yz: true }) # Y up, as OBJ readers expect
      ensure
        model.selection.clear
        model.selection.add(sel.select(&:valid?)) unless sel.empty?
      end
      raise ArgumentError, 'SketchUp could not write the model as OBJ' unless ok && File.size?(path)

      path
    end

    # Runs in the background; on_done gets the script's report (ok, steps, files, preview) and the job folder.
    def self.start(source, a, size = nil, &on_done)
      raise ArgumentError, 'Studio 3D needs Blender and tools/ai_models/studio3d.py' unless ready?
      raise ArgumentError, 'choose a 3D file (GLB, glTF, FBX, OBJ, STL or PLY)' unless File.file?(source.to_s) && source.to_s =~ INPUTS

      job, out = FurniMaker.new_job('report.json')
      ops_file = File.join(job, 'ops.json')
      File.write(ops_file, JSON.generate(ops(a, size)), encoding: 'utf-8')
      cmd = [blender, '-b', '--factory-startup', '-P', script, '--', File.expand_path(source), job, '--ops', ops_file, '--report', out]
      FurniMaker.start_job(cmd, {}, job, out, &on_done)
    end

    # The model against the photo it was made from: a verdict and every difference (studio3d.py "match"). Never changes it.
    def self.start_match(source, photo, mask: nil, crop: nil, drop_ground: true, &on_done)
      raise ArgumentError, 'The photo check needs Blender and tools/ai_models/studio3d.py' unless ready?
      raise ArgumentError, 'no 3D file to check' unless File.file?(source.to_s) && source.to_s =~ INPUTS
      raise ArgumentError, 'no photo to check against' unless File.file?(photo.to_s)

      job, out = FurniMaker.new_job('report.json')
      ops = [{ 'op' => 'segment', 'by' => 'loose', 'min_faces' => 50, 'drop_ground' => drop_ground }, { 'op' => 'normalize', 'size_mm' => nil },
             # front: the photo the model was made from shows its front (a plain back, brightly lit, can pass for it)
             { 'op' => 'match', 'photo' => File.expand_path(photo), 'mask' => mask && File.expand_path(mask), 'crop' => crop, 'front' => true }]
      File.write(File.join(job, 'ops.json'), JSON.generate(ops), encoding: 'utf-8')
      cmd = [blender, '-b', '--factory-startup', '-P', script, '--', File.expand_path(source), job, '--ops', File.join(job, 'ops.json'), '--report', out]
      FurniMaker.start_job(cmd, {}, job, out, &on_done)
    end

    # [ok, text, data] for the window from a match report
    def self.match_summary(rep)
      m = (rep['steps'] || []).find { |s| s['op'] == 'match' }
      return [false, "Photo check: #{rep['error'] || 'failed'}", {}] unless rep['ok'] && m
      return [false, "Photo check not measured: #{m['why']}", { 'verdict' => m['verdict'], 'differences' => [] }] if m['verdict'] == 'not measured'

      text = "Photo check: #{m['verdict']} - outline #{m['outline_percent']} %, colour off by #{m['colour_off_percent']} %" \
             "#{m['differences'].empty? ? '' : ", #{m['differences'].size} difference(s)"}"
      [m['matches'] == true, text, m.slice('verdict', 'outline_percent', 'colour_off_percent', 'differences', 'view', 'limits')
                                    .merge('png' => m['png'], 'url' => m['png'] && AIStudio.file_url(m['png']))]
    end

    # The report in words, and what the window shows: the preview picture and each file written.
    def self.summary(rep)
      steps = rep['steps'] || []
      exp = steps.find { |s| s['op'] == 'export' } || {}
      pre = steps.reverse.find { |s| s['op'] == 'preview' } || {}
      files = (exp['files'] || {}).map { |fmt, f| { 'format' => fmt, 'path' => f['path'], 'kb' => (f['bytes'].to_i / 1024.0).ceil } }
      words = steps.filter_map do |s|
        case s['op']
        when 'segment' then "#{s['parts']} parts#{s['ground_plates_removed'].to_i.positive? ? ' (ground plate removed)' : ''}"
        when 'normalize' then "#{FurniMaker.size_text(s['size_mm']).join(' x ')}"
        when 'retopo' then "#{s['faces']} faces#{s['quad_share'].to_f > 0.5 ? " (#{(s['quad_share'] * 100).round} % quads)" : ''}"
        when 'style' then "restyled#{s['studs'].to_i.positive? ? " with #{s['studs']} studs" : ''}"
        when 'animate' then "#{s['preset']} animation, #{s['frames']} frames"
        when 'rig' then "rigged with #{s['bones']} bones (#{s['weights']}), #{s['clip']} clip"
        end
      end
      { 'text' => words.join(', '), 'files' => files, 'preview' => pre['png'], 'preview_url' => pre['png'] && AIStudio.file_url(pre['png']) }
    end
  end
end
