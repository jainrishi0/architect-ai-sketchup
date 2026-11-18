# SketchUp -> 3ds Max bridge, SketchUp side. Run inside a (hidden) SketchUp with
#   SketchUp.exe -RubyStartup tools/max_bridge_export.rb <copy-of-model.skp>
# (see tools/max_bridge.py, which writes the job file and starts SketchUp through run_wait.ps1).
# Job file: A:/3DSMAX/exchange/_job.json  { "name", "out_dir", "formats": ["fbx", "glb"] }
# Output (in out_dir): <name>.fbx / <name>.glb, textures/*, <name>.bridge.json, export_done.json ("saved" | "error")
# Reads only; never saves the model.
require 'json'
require 'fileutils'

module ArchitectAIMaxBridge
  extend self
  JOB = 'A:/3DSMAX/exchange/_job.json'.freeze
  DICT = 'architect_ai'.freeze

  def status(out_dir, st, extra = {})
    File.write(File.join(out_dir, 'export_done.json'), JSON.pretty_generate(extra.merge('status' => st)))
  end

  def m(len) = len.to_m.round(5)
  def pt(p) = [m(p.x), m(p.y), m(p.z)]

  def save_tex(tex, dir, base, colorize = false)
    return nil unless tex && tex.respond_to?(:write)
    ext = (File.extname(tex.filename.to_s) || '.png').downcase
    ext = '.png' if ext.empty?
    path = File.join(dir, "#{base}#{ext}")
    colorize ? tex.write(path, true) : tex.write(path) # colorize = bake the material's tint into the pixels
    File.exist?(path) ? path : nil
  rescue StandardError
    nil
  end

  # Material use by what is really placed: walk from the model root into instances. Hidden or untagged-off content is
  # counted apart (SketchUp's exporters skip it, so its materials never reach Max). Unplaced definitions count as neither.
  def use_counts(model)
    placed = Hash.new(0)
    hidden = Hash.new(0)
    walk = lambda do |ents, off, depth|
      ents.each do |e|
        next unless e.respond_to?(:material)
        gone = off || e.hidden? || (e.respond_to?(:layer) && e.layer && !e.layer.visible?)
        bucket = gone ? hidden : placed
        bucket[e.material.name] += 1 if e.material
        bucket[e.back_material.name] += 1 if e.respond_to?(:back_material) && e.back_material
        if depth < 12 && (e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance))
          walk.call(e.definition.entities, gone, depth + 1)
        end
      end
    end
    walk.call(model.entities, false, 0)
    [placed, hidden]
  end

  def material_records(model, tex_dir)
    uses, hidden_uses = use_counts(model)
    model.materials.map do |mat|
      safe = mat.name.gsub(/[^A-Za-z0-9_.-]+/, '_')
      spec = begin JSON.parse(mat.get_attribute(DICT, 'spec').to_s) rescue nil end
      rec = { 'name' => mat.name, 'color' => mat.color.to_a.first(3), 'alpha' => mat.alpha.round(4),
              'texture' => nil, 'tile_m' => nil, 'colorize' => nil, 'metallic' => nil, 'roughness' => nil,
              'roughness_map' => nil, 'normal_map' => nil, 'metallic_map' => nil, 'emission' => nil }
      if mat.texture
        deltas = (mat.colorize_deltas rescue nil)
        tinted = deltas ? deltas.any? { |d| d.abs > 1e-6 } : nil # nil = this SketchUp cannot say
        rec['colorized'] = tinted
        rec['texture'] = save_tex(mat.texture, tex_dir, safe, tinted == true)
        rec['tile_m'] = [mat.texture.width.to_m.round(4), mat.texture.height.to_m.round(4)] rescue nil
        rec['colorize'] = mat.colorize_type rescue nil
      end
      # SketchUp ignores the factors unless the channel is enabled; so do we (imported glTF defaults are metal 1 / rough 1).
      metal_on = mat.respond_to?(:metalness_enabled?) ? mat.metalness_enabled? : true
      rough_on = mat.respond_to?(:roughness_enabled?) ? mat.roughness_enabled? : true
      rec['metallic_enabled'] = metal_on
      rec['roughness_enabled'] = rough_on
      rec['metallic'] = mat.metallic_factor.round(4) if metal_on && mat.respond_to?(:metallic_factor) && mat.metallic_factor
      rec['roughness'] = mat.roughness_factor.round(4) if rough_on && mat.respond_to?(:roughness_factor) && mat.roughness_factor
      rec['roughness_map'] = save_tex(mat.roughness_texture, tex_dir, "#{safe}_rough") if mat.respond_to?(:roughness_texture)
      rec['normal_map'] = save_tex(mat.normal_texture, tex_dir, "#{safe}_nor") if mat.respond_to?(:normal_texture)
      rec['metallic_map'] = save_tex(mat.metallic_texture, tex_dir, "#{safe}_metal") if mat.respond_to?(:metallic_texture)
      if mat.respond_to?(:emission_enabled?) && mat.emission_enabled?
        rec['emission'] = { 'factor' => (mat.emission_factor rescue 1.0) }
      end
      rec['use_count'] = uses[mat.name] || 0
      rec['hidden_use_count'] = hidden_uses[mat.name] || 0
      rec['architect_ai_spec'] = spec if spec
      rec['emitter'] = true if mat.name.include?('LED Emitter')
      rec
    end
  end

  def camera_record(name, cam)
    { 'name' => name, 'eye' => pt(cam.eye), 'target' => pt(cam.target), 'up' => cam.up.to_a.map { |v| v.round(5) },
      'fov' => cam.fov.round(4), 'fov_is_height' => cam.fov_is_height?, 'perspective' => cam.perspective?,
      'aspect' => (cam.aspect_ratio rescue 0.0), 'focal_length_mm' => (cam.focal_length rescue nil) }
  end

  def light_records(model)
    return { 'error' => 'ArchitectAI::Procedural::BlenderLink not loaded in this SketchUp' } unless defined?(ArchitectAI::Procedural::BlenderLink)
    ArchitectAI::Procedural::BlenderLink.light_rig(model).map { |l| l.reject { |_, v| v.nil? } }
  rescue StandardError => e
    { 'error' => "#{e.class}: #{e.message}" }
  end

  def run
    job = JSON.parse(File.read(JOB))
    out_dir = job['out_dir']
    FileUtils.mkdir_p(File.join(out_dir, 'textures'))
    model = Sketchup.active_model
    name = job['name']
    info = { 'source' => model.path, 'formats' => {}, 'sketchup' => Sketchup.version }
    (job['formats'] || ['fbx']).each do |fmt|
      file = File.join(out_dir, "#{name}.#{fmt}")
      opts = { triangulated_faces: true, doublesided_faces: false, edges: false,
               texture_maps: true, selectionset_only: false, show_summary: false }
      # FBX numbers come out in model units (inches), Z-up, whatever :units says; max_bridge.py's importer matches that.
      opts[:swap_yz] = false if fmt == 'fbx'
      ok = begin model.export(file, opts) rescue "#{$!.class}: #{$!.message}" end
      info['formats'][fmt] = { 'ok' => ok == true && File.exist?(file), 'bytes' => (File.size(file) rescue 0), 'detail' => ok.to_s }
    end
    mats = material_records(model, File.join(out_dir, 'textures'))
    cams = [camera_record('current_view', model.active_view.camera)]
    model.pages.each { |pg| cams << camera_record(pg.name, pg.camera) }
    ents = model.entities
    info['stats'] = { 'materials' => mats.size, 'faces' => model.entities.grep(Sketchup::Face).size,
                      'groups' => ents.grep(Sketchup::Group).size, 'instances' => ents.grep(Sketchup::ComponentInstance).size,
                      'definitions' => model.definitions.size, 'pages' => model.pages.size }
    lights = light_records(model)
    bb = model.bounds
    info['bounds_m'] = { 'min' => pt(bb.min), 'max' => pt(bb.max) }
    File.write(File.join(out_dir, "#{name}.bridge.json"),
               JSON.pretty_generate(info.merge('units' => 'm', 'materials' => mats, 'cameras' => cams, 'lights' => lights)))
    begin # SketchUp's own picture of the same view, for comparing with the Max render
      model.active_view.write_image(File.join(out_dir, "#{name}.su_view.png"), 960, 540, true, 0.9)
    rescue StandardError
      nil
    end
    status(out_dir, info['formats'].values.any? { |f| f['ok'] } ? 'saved' : 'error', 'info' => info)
  rescue StandardError, ScriptError => e
    begin
      od = (JSON.parse(File.read(JOB))['out_dir'] rescue 'A:/3DSMAX/exchange')
      FileUtils.mkdir_p(od)
      status(od, 'error', 'error' => "#{e.class}: #{e.message}", 'at' => e.backtrace.first(4))
    rescue StandardError
      nil
    end
  end
end

# The model arrives asynchronously with -RubyStartup; wait for it, then run once.
UI.start_timer(20, false) { ArchitectAIMaxBridge.run }
