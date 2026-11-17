# Scratch SketchUp side of cosmos_client.py "import": run with -RubyStartup in OUR OWN hidden SketchUp (never the owner's).
# Writes host_status.json (pid, ready) once V-Ray is loaded, then polls cmd.json: {"action":"save","name","out"} wraps whatever
# appeared since the baseline into one component, stands it on z=0 (centred), saves it as .skp + a PNG + a size json.
require 'json'
DIR = 'A:/SKETCHUP/Cosmos/scratch'
STATUS = "#{DIR}/host_status.json"
CMD = "#{DIR}/cmd.json"
$aai_base = nil

def aai_status(h) = File.write(STATUS, JSON.pretty_generate(h))

def aai_save(cmd)
  m = Sketchup.active_model
  m.select_tool(nil) # V-Ray leaves its ComponentTool waiting for a click; the definition already exists
  d = m.definitions.find { |x| x.name == cmd['def'] } or raise "definition #{cmd['def'].inspect} not in scratch model: #{m.definitions.map(&:name)}"
  raise 'definition has no geometry' if d.entities.size.zero?
  m.start_operation('cosmos center', true)
  d.name = cmd['name']
  fresh = [d]
  inst = nil
  b = d.bounds
  v = Geom::Vector3d.new(-(b.min.x + b.max.x) / 2, -(b.min.y + b.max.y) / 2, -b.min.z)
  d.entities.transform_entities(Geom::Transformation.translation(v), d.entities.to_a)
  m.commit_operation
  b = d.bounds
  out = cmd['out']
  d.save_as(out)
  tmp = m.entities.add_instance(d, Geom::Transformation.new)
  hidden = m.entities.reject { |e| e == tmp || !e.respond_to?(:visible=) || !e.visible? }
  hidden.each { |e| e.visible = false } # the starter's figure must not appear in the preview
  png = out.sub(/\.skp\z/i, '.png')
  begin
    m.rendering_options['EdgeColorMode'] = 0
    m.active_view.camera = Sketchup::Camera.new(Geom::Point3d.new(2000.mm, -2500.mm, 1800.mm), b.center, Z_AXIS)
    m.active_view.zoom_extents
    m.active_view.write_image(filename: png, width: 900, height: 700, antialias: true)
  rescue StandardError => e
    png = "png failed: #{e.message}"
  end
  hidden.each { |e| e.visible = true }
  m.entities.erase_entities(tmp) # scratch model only
  mats = d.entities.grep(Sketchup::Face).flat_map { |f| [f.material, f.back_material] }.compact.uniq
  { 'saved' => out, 'png' => png, 'w_mm' => b.width.to_mm.round(1), 'd_mm' => b.height.to_mm.round(1), 'h_mm' => b.depth.to_mm.round(1),
    'faces' => d.entities.grep(Sketchup::Face).size, 'instances' => d.entities.grep(Sketchup::ComponentInstance).size,
    'groups' => d.entities.grep(Sketchup::Group).size, 'attr_dicts' => (d.attribute_dictionaries || []).map(&:name), 'top' => d.entities.map { |e| [e.class.to_s, (e.definition.name rescue ''), (e.bounds.diagonal.to_mm.round rescue 0)] }.first(12), 'materials' => mats.map(&:name).first(30), 'textured' => mats.count(&:texture),
    'nested_faces' => d.entities.grep(Sketchup::ComponentInstance).sum { |i| i.definition.entities.grep(Sketchup::Face).size } }
end

UI.start_timer(20, false) do
  boot = lambda do
    next unless defined?(VRay)
    $aai_base = Sketchup.active_model.entities.map(&:entityID)
    aai_status('ready' => true, 'pid' => Process.pid, 'model' => Sketchup.active_model.path, 'base' => $aai_base.size)
    UI.start_timer(2, true) do
      next unless File.file?(CMD)
      cmd = JSON.parse(File.read(CMD))
      File.delete(CMD)
      st = { 'ready' => true, 'pid' => Process.pid }
      begin
        case cmd['action']
        when 'save' then st['result'] = aai_save(cmd)
        when 'probe'
          m = Sketchup.active_model
          st['tool'] = (m.tools.active_tool_name rescue '?')
          st['definitions'] = m.definitions.map(&:name).first(20)
          st['materials'] = m.materials.size
          st['count'] = m.entities.size
          st['entities'] = Sketchup.active_model.entities.to_a.reject { |e| $aai_base.include?(e.entityID) }.map { |e| [e.class.to_s, (e.definition.name rescue ''), (e.bounds.diagonal.to_mm.round rescue 0)] }
        end
        st['done'] = cmd['action']
      rescue StandardError => e
        st['error'] = "#{e.class}: #{e.message} #{(e.backtrace || []).first(3)}"
      end
      aai_status(st)
    end
  end
  boot.call || UI.start_timer(3, true) { |t| (UI.stop_timer(t); boot.call) if defined?(VRay) }
end
