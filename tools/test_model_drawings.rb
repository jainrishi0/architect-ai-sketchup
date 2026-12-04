# Plain-Ruby checks of the drawings-of-any-model logic (extension/architect_ai/model_drawings.rb): floor levels, ground,
# section and elevation directions. No SketchUp: the few DrawingsAI helpers it uses are stubbed here.
# Run: ruby tools/test_model_drawings.rb
module ArchitectAI
  module DrawingsAI
    DIRS = { 'N' => [0.0, 1.0, 0.0], 'E' => [1.0, 0.0, 0.0], 'S' => [0.0, -1.0, 0.0], 'W' => [-1.0, 0.0, 0.0] }.freeze
    SIDE_NAMES = { 'N' => 'North', 'E' => 'East', 'S' => 'South', 'W' => 'West' }.freeze
    NUDGE = 0.37
    def self.dot(a, b) = (a[0] * b[0]) + (a[1] * b[1]) + (a[2] * b[2])
    def self.cross(a, b) = [(a[1] * b[2]) - (a[2] * b[1]), (a[2] * b[0]) - (a[0] * b[2]), (a[0] * b[1]) - (a[1] * b[0])]
    def self.unit(a) = (l = Math.sqrt(dot(a, a))) && a.map { |x| x / l }
    def self.fmt(x) = x.round.to_s
  end
  module Actions; end
  module Simulation
    NORTH_SIGN = -1
  end
end
load File.join(__dir__, '..', 'extension', 'architect_ai', 'model_drawings.rb')
M = ArchitectAI::ModelDrawings
F = Struct.new(:outer, :holes, :n, :cls)
$fails = 0
$n = 0
def ok(name, got, want)
  $n += 1
  return puts("PASS #{name}") if got == want

  $fails += 1
  puts "FAIL #{name}: got #{got.inspect}, want #{want.inspect}"
end
sq = ->(x0, y0, x1, y1, z, nz = 1.0, cls = :other) { F.new([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], [], [0, 0, nz], cls) }

# a two-storey block: slab, screed 20 above it, first floor, wall tops under the roof slab, roof
block = [sq.(0, 0, 10_000, 8000, 0), sq.(0, 0, 10_000, 8000, 20), sq.(200, 200, 9800, 7800, 3200), sq.(-300, -300, 10_300, 8300, 6250),
         sq.(0, 0, 10_000, 200, 6000), sq.(0, 7800, 10_000, 8000, 6000), sq.(0, 200, 200, 7800, 6000), sq.(9800, 200, 10_000, 7800, 6000)]
ok 'levels: slab (screed merged), first floor, roof; wall tops under the roof are no level', M.levels_of(faces: block).map(&:round), [0, 3200, 6250]
soffits = block + [sq.(-300, -300, 10_300, 8300, 6000, -1.0), sq.(200, 200, 9800, 7800, 3000, -1.0), sq.(0, 0, 10_000, 8000, -200, -1.0)]
ok %q(soffits under slabs and the roof do not replace the levels above them), M.levels_of(faces: soffits).map(&:round), [0, 3200, 6250]
ok 'a floor drawn with its back up still counts', M.levels_of(faces: [sq.(0, 0, 8000, 6000, 3000, -1.0)]).map(&:round), [3000]
flat = [sq.(0, 0, 10_000, 6000, 0), sq.(0, 0, 2000, 1800, 550), sq.(3000, 0, 6000, 600, 900)] # a 60 m2 flat, a bed, a counter
ok 'a bed and a counter are not storeys', M.levels_of(faces: flat).map(&:round), [0]
ok 'furniture never makes a level', M.levels_of(faces: [sq.(0, 0, 10_000, 8000, 0), sq.(0, 0, 9000, 7000, 750, 1.0, :furniture)]).map(&:round), [0]
pitched = [sq.(0, 0, 10_000, 8000, 0), sq.(0, 0, 10_000, 200, 3000), sq.(0, 7800, 10_000, 8000, 3000)] # walls under a pitched roof
ok 'wall tops under a pitched roof are no level', M.levels_of(faces: pitched).map(&:round), [0]
walls = [F.new([[0, 0, 0], [10_000, 0, 0], [10_000, 0, 6000], [0, 0, 6000]], [], [0, -1.0, 0], :other),
         F.new([[0, 8000, 0], [10_000, 8000, 0], [10_000, 8000, 6000], [0, 8000, 6000]], [], [0, 1.0, 0], :other)]
site = block + walls + [sq.(-20_000, -20_000, 30_000, 30_000, -600)] # a 50 x 50 m site plane under the house
ok 'a site plane 30 times the house does not hide its floors', M.levels_of(faces: site).map(&:round), [-600, 0, 3200, 6250]
ceiling = block + [sq.(200, 200, 9800, 7800, 2600, -1.0)] # a false ceiling 600 below the first floor
ok 'a false ceiling 600 mm under a floor is no level', M.levels_of(faces: ceiling).map(&:round), [0, 3200, 6250]
box_walls = [[0, 0, 8230, 0], [0, 4230, 8230, 4230], [0, 0, 0, 4230], [8230, 0, 8230, 4230]].map { |x0, y0, x1, y1| F.new([[x0, y0, 0], [x1, y1, 0], [x1, y1, 3000], [x0, y0, 3000]], [], [0, 1.0, 0], :other) }
N3 = Struct.new(:outer, :holes, :n, :cls, :name, :near)
fc = ->(z, nm, hn) { N3.new([[200, 200, z], [9800, 200, z], [9800, 7800, z], [200, 7800, z]], [], [0, 0, 1.0], :other, nm, hn) }
ok 'a false ceiling named so (or in a group named so) with no floor over it is no level', [M.levels_of(faces: block + [fc.(2750, 'False ceiling', '')]), M.levels_of(faces: block + [fc.(2750, '', 'Living > Ceiling 2700')])].map { |l| l.map(&:round) }, [[0, 3200, 6250], [0, 3200, 6250]]

bed = N3.new([[5000, 1500, 500], [6800, 1500, 500], [6800, 3600, 500], [5000, 3600, 500]], [], [0, 0, 1.0], :other, '', 'Queen bed')
ok 'walls with no floor slab: the top of a group named Queen bed is no level', M.levels_of(faces: box_walls + [bed]).map(&:round), []
ok 'a slab in a group named Tablet hall or Bedrock is still a level (whole words only)', M.levels_of(faces: [N3.new(bed.outer, [], [0, 0, 1.0], :other, '', 'Bedrock Tablet hall')]).map(&:round), [500]
ok 'a floor inside a room group named Master Bed Room or Bedroom 2 is a level', M.levels_of(faces: [fc.(0, '', 'Master Bed Room'), fc.(3200, '', 'Bedroom 2')]).map(&:round), [0, 3200]
ok 'only the nearest group counts: a slab directly in a group named Ceiling design is no level, one in a Slab group is', [M.levels_of(faces: [fc.(0, '', 'Ceiling design')]), M.levels_of(faces: [fc.(0, '', 'Slab')])].map { |l| l.map(&:round) }, [[], [0]]
cwall = [[-20_000, -20_000, 30_000, -20_000], [-20_000, 30_000, 30_000, 30_000]].map { |x0, y0, x1, y1| F.new([[x0, y0, -600], [x1, y1, -600], [x1, y1, 1200], [x0, y0, 1200]], [], [0, 1.0, 0], :other) }
ok 'a 1.8 m compound wall round a 50 x 50 m site does not hide the floors', M.levels_of(faces: site + cwall).map(&:round), [-600, 0, 3200, 6250]
lsite = [sq.(0, 0, 10_000, 3000, 0), sq.(0, 3000, 4000, 8000, 0), sq.(-20_000, -20_000, 30_000, 30_000, -300)] + walls # an L plinth 300 over the site
ok 'an L plinth 300 mm over the site plane is the level, not the site', M.levels_of(faces: lsite).map(&:round), [0]
sill = [sq.(0, 0, 10_000, 8000, 0, -1.0), sq.(1000, 0, 2200, 230, 900), sq.(0, 0, 10_000, 8000, 3200)] # a back-up ground slab, a window sill
ok 'a 900 mm sill over a slab drawn back up does not hide the ground floor', M.levels_of(faces: sill).map(&:round), [0, 3200]
tree = F.new([[25_000, 25_000, -600], [26_000, 25_000, -600], [26_000, 25_000, 5400], [25_000, 25_000, 5400]], [], [0, 1.0, 0], :other)
ok 'a 6 m face-me tree 25 m away does not widen the footprint', M.levels_of(faces: site + [tree]).map(&:round), [-600, 0, 3200, 6250]
ok 'room groups Master Bed, Bed 2 and Bed-Room 3 hold floors', M.levels_of(faces: [fc.(0, '', 'Master Bed'), fc.(3200, '', 'Bed 2'), fc.(6400, '', 'Bed-Room 3')]).map(&:round), [0, 3200, 6400]
fl = ->(levels, ground, z1) { M.floor_levels({ levels: levels, ground: ground, bb: [[0, 1], [0, 1], [ground, z1]] }) }
ok 'a plinth 450 over the site plane is one storey: planned once, from the plinth', fl.([0.0, 450.0, 3650.0, 6850.0], 0.0, 9000.0), [450.0, 3650.0, 6850.0]
ok 'a roof level is not planned (its cut is over the model)', fl.([0.0, 3000.0], 0.0, 3300.0), [0.0]
ok 'level 1.5 is refused', (begin; M.plan_cuts({ levels: [0.0, 3200.0], ground: 0.0, bb: [[0, 1], [0, 1], [0.0, 6000.0]] }, 'level' => 1.5); rescue RuntimeError => e; e.message[0, 15]; end), 'level must be 0'
ok 'ground: the slab at z 0', M.ground_of({}, [0.0, 3200.0], -200.0), 0.0
ok 'ground: a selected table (top 750, legs from 0) is drawn from its feet', M.ground_of({}, [750.0], 0.0), 0.0
ok 'ground: a model built at +100 000 on its slab', M.ground_of({}, [100_000.0, 103_000.0], 99_800.0), 100_000.0
ok 'ground: given', M.ground_of({ 'ground_mm' => 450 }, [0.0], 0.0), 450.0
pc = ->(levels, ground, z0, z1, args = {}) { M.plan_cuts({ levels: levels, ground: ground, bb: [[0, 1], [0, 1], [z0, z1]] }, args) }
ok 'plan cut: footings to -1500 under levels 0 and 3000 still cut the ground floor, levels unshifted', [pc.([0.0, 3000.0], -1500.0, -1500.0, 6000.0), pc.([0.0, 3000.0], -1500.0, -1500.0, 6000.0, 'level' => 1)], [[1200.0], [4200.0]]
ok 'plan cut: a 750 mm selection standing on its only level is cut once', pc.([0.0], 0.0, 0.0, 750.0, 'level' => 0), [1200.0]
ok 'plan cut: walls with no floor slab and a false ceiling at 2750 the only level are cut from the ground', pc.([2750.0], 0.0, 0.0, 3000.0), [1200.0]

bb = [[0, 10_000], [0, 8000], [-200, 6250]]
c = { bb: bb, edges: [] }
v, = M.section_view(c, { 'line_mm' => [[0, 4000], [10_000, 4000]] })
ok 'a line drawn west to east looks north (to its left)', v[:v].map { _1.round(6) + 0.0 }, [0.0, 1.0, 0.0]
v, = M.section_view(c, { 'line_mm' => [[0, 4000], [10_000, 4000]], 'flip' => true })
ok 'flip looks south', v[:v].map { _1.round(6) + 0.0 }, [0.0, -1.0, 0.0]
v, w, at = M.section_view(c, { 'look' => 'W', 'at_mm' => 2500 })
ok 'look west at x 2500: keeps what lies west of the cut', [v[:v], at, w], [[-1.0, 0.0, 0.0], -2500.0, 'at x = 2500 mm']
err = ->(a) { M.section_view(c, a) && nil rescue $!.message }
ok 'a cut outside the model is refused', err.({ 'look' => 'N', 'at_mm' => 50_000 }).include?('misses'), true
ok 'a one-point line is refused plainly', err.({ 'line_mm' => [[0, 0]] }).include?('two plan points'), true
ok 'a vertical edge is refused', err.({ 'line_mm' => [[5, 5], [5, 5]] }).include?('length in plan'), true
e = M.elevation_view('N', bb)
ok 'north elevation: seen from the north, looking south, west on the right', [e[:v], e[:right].map { _1 + 0.0 }], [[0.0, -1.0, 0.0], [-1.0, 0.0, 0.0]]
ok 'labels relative to ground', [M.rel(3200, 0), M.rel(-200, 0), M.rel(0.4, 0)], ['+3200', '-200', '+0']
ok 'bearing of a diagonal look', M.bearing_name(M.section_view(c, { 'line_mm' => [[0, 0], [10_000, 8000]] })[0][:v]), 'north-west (321 degrees)'
n = ->(v, a) { M.bearing_name(v, a) }
ok 'north angle 0: model +y is north', n.([0.0, 1.0, 0.0], 0), 'north'
ok 'north angle 90: model +y faces west, +x faces north', [n.([0.0, 1.0, 0.0], 90), n.([1.0, 0.0, 0.0], 90)], %w[west north]
ok 'north angle 30: model +y faces 330, near north-west', n.([0.0, 1.0, 0.0], 30), 'north-west (330 degrees)'
ok 'north angle 45: model +y faces north-west exactly', n.([0.0, 1.0, 0.0], 45), 'north-west'
puts "#{$n - $fails}/#{$n} passed"
exit($fails.zero? ? 0 : 1)
