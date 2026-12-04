# Plain-Ruby check of curved-mesh merging in extension/architect_ai/drawings_ai.rb (simplify and its helpers).
# drawings_ai.rb needs SketchUp to load, so only the pieces simplify uses are read out of it and evaluated here.
# Run: ruby tools/test_soft_mesh.rb
src = File.read(File.join(__dir__, '..', 'extension', 'architect_ai', 'drawings_ai.rb'), encoding: 'utf-8')
pick = lambda do |re|
  src[re] or abort("not found: #{re.source[0, 40]}")
end
module DrawingsAI; end
[/^    def self\.dot\(.*$/, /^    def self\.cross\(.*$/, /^    def self\.loop_area\(l\).*?^    end$/m, /^    Face3 = .*$/,
 /^    MERGE_COS =.*?(?=^    # -{10,} cutting)/m, /^    def self\.chain\(segs.*?^    end$/m].each { |re| DrawingsAI.module_eval(pick.(re)) }
D = DrawingsAI
$n = 0
$fails = 0
def ok(name, got, want)
  $n += 1
  return puts("PASS #{name}") if got == want

  $fails += 1
  puts "FAIL #{name}: got #{got.inspect}, want #{want.inspect}"
end

# a column: 24 facets, radius 500, 2000 high; the vertical edges between facets are soft
SEG = 24
ring = (0...SEG).map { |i| a = 2 * Math::PI * i / SEG; [500 * Math.cos(a), 500 * Math.sin(a)] }
facet = lambda do |i, soft: true, cls: :wall, owner: :col, rgb: [200, 200, 200]|
  p, q = ring[i], ring[(i + 1) % SEG]
  outer = [[p[0], p[1], 0.0], [q[0], q[1], 0.0], [q[0], q[1], 2000.0], [p[0], p[1], 2000.0]]
  m = 2 * Math::PI * (i + 0.5) / SEG
  keys = soft ? [D.mesh_key(outer[1], outer[2]), D.mesh_key(outer[3], outer[0])] : nil
  D::Face3.new(outer, [], [Math.cos(m), Math.sin(m), 0.0], rgb, 1.0, cls, owner, false, 'col', 'stone', :wall, keys)
end
col = D.simplify((0...SEG).map { |i| facet.(i) })
ok 'a 24-facet column becomes a few patches, not 24 faces', col.size.between?(3, 8), true
ok 'every facet is kept inside a patch, for exact cuts', col.sum { |f| (f.parts || [f]).size }, SEG
ok 'no patch spans more than 90 degrees', col.all? { |f| (f.parts || [f]).all? { |g| D.dot(g.n, (f.parts || [f])[0].n) > D::SOFT_COS - 1e-9 } }, true
ok 'a patch outline is one closed loop', col.select(&:parts).all? { |f| f.outer.size >= 4 && f.holes.empty? }, true

seam = col.flat_map { |f| f.soft || [] }.tally
ok %q(patches keep their seams, each shared by exactly two patches), [seam.size.positive?, seam.values.uniq], [true, [2]]

hard = D.simplify((0...SEG).map { |i| facet.(i, soft: false) })
ok 'hard edges on a wall are never merged', hard.size, SEG
half = (0...SEG).map { |i| facet.(i, soft: i.even?) } # a soft edge only counts when both faces say so
ok 'an edge soft on one side only stays', D.simplify(half).size, SEG
two = (0...SEG).map { |i| facet.(i, rgb: i < SEG / 2 ? [200, 200, 200] : [90, 60, 40]) }
ok 'a colour change stops the patch', D.simplify(two).none? { |f| (f.parts || [f]).map(&:rgb).uniq.size > 1 }, true
owners = (0...SEG).map { |i| facet.(i, owner: i.zero? ? :other : :col) }
ok 'faces of two objects never merge', D.simplify(owners).count { |f| f.owner == :other }, 1

box = [[[0, 0, 0], [100, 0, 0], [100, 0, 100], [0, 0, 100]], [[100, 0, 0], [100, 100, 0], [100, 100, 100], [100, 0, 100]]]
cube = [D::Face3.new(box[0], [], [0.0, -1.0, 0.0], [1, 1, 1], 1.0, :furniture, :b, false, 'b', 'm', :f, nil),
        D::Face3.new(box[1], [], [1.0, 0.0, 0.0], [1, 1, 1], 1.0, :furniture, :b, false, 'b', 'm', :f, nil)]
ok 'a furniture corner (90 degrees) keeps its edge', D.simplify(cube).size, 2
# cut outlines (chain): loose geometry leaves small gaps, and a single-face wall never closes
box = [[[0, 0], [100, 0]], [[100.3, 0], [100, 50]], [[100, 50], [0, 50.2]], [[0, 50], [0, 0]]]
ok 'a cut with 0.3 mm gaps still closes at 0.5 mm', D.chain(box, res: 2).size, 1
ok 'the same gaps stay open at the 0.05 mm grid', D.chain(box).size, 0
op = []
D.chain([[[0, 0], [100, 0]], [[0, 200], [100, 200]]], res: 2, open: op)
ok 'a single-face wall cut is kept as an open line', op.size, 2


# a soft terrain of 20 x 20 flat quads: patches stop at MAX_PATCH facets, so depth order stays sane
grid = (0...20).flat_map do |i|
  (0...20).map do |j|
    o = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]].map { |x, y| [x * 1000.0, y * 1000.0, 0.0] }
    keys = o.each_index.map { |k| D.mesh_key(o[k], o[(k + 1) % 4]) }
    D::Face3.new(o, [], [0.0, 0.0, 1.0], [90, 120, 60], 1.0, :other, :site, false, 'site', 'grass', :site, keys)
  end
end
ter = D.simplify(grid)
ok 'terrain: no patch over MAX_PATCH facets, every facet kept', [ter.all? { |f| (f.parts || [f]).size <= D::MAX_PATCH }, ter.sum { |f| (f.parts || [f]).size }], [true, 400]


puts "#{$n - $fails}/#{$n} passed"
exit($fails.zero? ? 0 : 1)
