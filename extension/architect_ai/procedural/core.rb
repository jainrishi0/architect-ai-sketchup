# Architect AI Procedural Design Engine - core: units, undo-safe operations, logging, validation.
# Reimplements the execution guarantees of the Blender MCP add-on (one command at a time on the main thread,
# structured errors with traceback) natively for SketchUp: every engine call runs inside one undoable
# operation that is aborted (model left exactly as it was) when the call raises.
module ArchitectAI
  module Procedural
    VERSION = '0.1.0'

    LOG = []
    MAX_LOG = 500

    def self.log(level, msg)
      LOG << { t: Time.now.strftime('%H:%M:%S.%L'), level: level, msg: msg.to_s }
      LOG.shift while LOG.size > MAX_LOG
    end

    def self.mm(v)
      v.to_f.mm
    end

    # [x, y, z] in mm -> Geom::Point3d
    def self.pt(a)
      Geom::Point3d.new(mm(a[0]), mm(a[1]), mm(a[2] || 0))
    end

    def self.to_mm(len)
      len.to_f.to_mm
    end

    # Run a block as ONE undoable operation. On an exception the operation is aborted, so a failed command never
    # leaves half-built geometry; the error is re-raised with its timing in the log. Returns the block's value.
    def self.operation(name, model = Sketchup.active_model)
      t0 = Time.now
      model.start_operation("AI: #{name}", true)
      begin
        result = yield(model.active_entities)
        model.commit_operation
        log(:info, "#{name} ok in #{((Time.now - t0) * 1000).round} ms")
        result
      rescue StandardError => e
        model.abort_operation
        log(:error, "#{name} aborted: #{e.class}: #{e.message} @ #{(e.backtrace || []).first(2).join(' | ')}")
        raise
      end
    end

    # A structured description of an error, like the add-on's {exception_type, message, traceback}.
    def self.describe_error(e)
      { 'exception_type' => e.class.name, 'message' => e.message, 'traceback' => (e.backtrace || []).first(8) }
    end

    module Validate
      module_function

      # Geometry facts for a group / component instance: bounds (mm), faces, edges, solid?, volume (mm3).
      def report(ent)
        b = ent.bounds
        defn = ent.respond_to?(:definition) ? ent.definition : nil
        ents = defn ? defn.entities : ent.entities
        solid = ent.respond_to?(:manifold?) ? ent.manifold? : false
        vol = solid && ent.respond_to?(:volume) ? ent.volume.to_f : nil
        { 'size_mm' => [b.width, b.height, b.depth].map { |v| Procedural.to_mm(v).round(2) },
          'faces' => ents.grep(Sketchup::Face).size, 'edges' => ents.grep(Sketchup::Edge).size,
          'solid' => solid, 'volume_m3' => vol ? (vol * (0.0254**3)).round(6) : nil }
      end

      def solid!(ent, what = 'geometry')
        raise ArgumentError, "#{what} is not a solid (open or non-manifold mesh)" unless ent.manifold?
        ent
      end
    end
  end
end
