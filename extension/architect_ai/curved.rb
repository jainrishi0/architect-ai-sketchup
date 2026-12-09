# frozen_string_literal: true

require 'json'

module ArchitectAI
  # Curved furniture: pieces built from the engine's curve tools (engine/architect_engine/furniture/curves.py, lib_d,
  # lib_e) and baked by tools/bake_curved.py into curved/<id>.json, so the Room Generator builds them inside SketchUp
  # with no engine call. A tub chair's back is one curved band, a desk's leg one sculpted pylon: no box stands in for a
  # curved part. Each part is its own group, soft-edged, in its finish.
  module Curved
    DIR = File.join(__dir__, 'curved')

    def self.have?(id) = File.file?(File.join(DIR, "#{id}.json"))

    def self.data(id)
      (@data ||= {})[id] ||= JSON.parse(File.read(File.join(DIR, "#{id}.json"), encoding: 'utf-8'))
    end

    # The colour a part takes: the first of `colours` whose key is part of the part's role or name, else its own.
    def self.colour(part, colours)
      hit = colours.find { |k, _| part['role'].include?(k.to_s) || part['name'].downcase.include?(k.to_s) }
      hit ? hit[1].map(&:to_i) : part['rgb'].map(&:to_i)
    end

    # The piece `id` in `ents`, its footprint centred on the origin, standing on z = 0, facing -y. size: [w, d, h] mm
    # (default: as baked; each axis is scaled, so keep close to the baked proportions). colours: { 'top' => [r, g, b] }
    # recolours the parts whose role or name holds that word. finish: ->(rgb, set:, roughness:, metallic:) a material.
    def self.build(ents, id, size: nil, colours: {}, finish: nil)
      d = data(id)
      k = size ? (0..2).map { |i| size[i] ? size[i].to_f / d['size_mm'][i] : 1.0 } : [1.0, 1.0, 1.0]
      grp = ents.add_group
      grp.name = d['label']
      d['parts'].each do |part|
        pm = Geom::PolygonMesh.new(part['v'].size, part['f'].size)
        part['v'].each { |v| pm.add_point(Geom::Point3d.new((v[0] * k[0]).mm, (v[1] * k[1]).mm, (v[2] * k[2]).mm)) }
        part['f'].each { |f| pm.add_polygon(f.map { |i| i + 1 }) }
        own = colour(part, {}) == colour(part, colours) # a recoloured part keeps no texture image: the image's own tone would win over the photo's colour
        mat = finish&.call(colour(part, colours), set: own ? part['set'] : nil, roughness: part['roughness'].to_f, metallic: part['metallic'].to_f)
        pg = grp.entities.add_group
        pg.name = part['name']
        pg.entities.add_faces_from_mesh(pm, Geom::PolygonMesh::AUTO_SOFTEN | Geom::PolygonMesh::SMOOTH_SOFT_EDGES, mat, mat)
      end
      grp
    end
  end
end
