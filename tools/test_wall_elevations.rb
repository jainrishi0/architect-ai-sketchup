# Plain-Ruby check of the wall-by-wall elevation geometry in extension/architect_ai/drawings_ai.rb (clean_outline, compass_room?,
# walls_of, wall_strips, wall_depth, on_wall?, view_wall, key_plan). drawings_ai.rb needs SketchUp to load, so only that block is read out and evaluated.
# Run: ruby tools/test_wall_elevations.rb
src = File.read(File.join(__dir__, '..', 'extension', 'architect_ai', 'drawings_ai.rb'), encoding: 'utf-8')
block = src[/    # ---- wall by wall\r?\n.*?(?=    # ---- end wall by wall)/m] or abort('wall-by-wall block not found')
module DrawingsAI; end
DrawingsAI.module_eval(block)
D = DrawingsAI
$n = 0
$fails = 0
def ok(name, got, want)
  $n += 1
  return puts("PASS #{name}") if got == want

  $fails += 1
  puts "FAIL #{name}: got #{got.inspect}, want #{want.inspect}"
end
r = ->(v) { v.map { |c| c.round(3) + 0.0 } }

rect = [[0, 0], [4000, 0], [4000, 3000], [0, 3000]]
ok 'a rectangle on the axes is a rectangle', D.compass_room?(rect), true
w = D.walls_of(rect)
ok 'rectangle: four walls', w.size, 4
ok 'rectangle: looking S, E, N, W in outline order', w.map { |x| x[:bearing] }, %w[S E N W]
ok 'rectangle: depth behind the south wall is the room', w[0][:depth].round, 3000
ok 'clockwise outline gives the same walls outward', D.walls_of(rect.reverse).map { |x| r.call(x[:v]) }.sort, w.map { |x| r.call(x[:v]) }.sort

ell = [[0, 0], [6000, 0], [6000, 3000], [3000, 3000], [3000, 6000], [0, 6000]]
ok 'an L is not a rectangle', D.compass_room?(ell), false
w = D.walls_of(ell)
ok 'L: six walls', w.size, 6
ok 'L: lengths', w.map { |x| x[:len].round }, [6000, 3000, 3000, 3000, 3000, 6000]
ok 'L: the inner wall looks north, out of the room', [w[2][:bearing], r.call(w[2][:v])], ['N', [0.0, 1.0, 0.0]]
ok 'L: the inner north wall sees only its arm, 3000 deep', w[2][:depth].round, 3000
ok 'L: the far north wall sees the whole 6000', w[4][:depth].round, 6000
ok 'L: the inner east wall sees 3000, not through the other arm', w[3][:depth].round, 3000
ok 'L: the long south wall is two stretches, 6000 deep in one arm and only 3000 before the notch (never through it)',
   w[0][:strips].map { |s| s.map(&:round) }, [[0, 3000, 6000], [3000, 6000, 3000]]
v0 = D.view_wall(w[0], 150.0, *w[0][:strips][1])
ok 'L: the stretch before the notch starts its view at the notch wall', [v0[:d0].round, v0[:lat].map(&:round)], [-2999, [-6000, -3000]]
ok 'L with a 1500 notch out of 6000 x 4000 is not a compass room', D.compass_room?([[0, 0], [6000, 0], [6000, 2500], [4500, 2500], [4500, 4000], [0, 4000]]), false
ok 'a room with a 900 deep wardrobe recess still takes four compass views', D.compass_room?([[0, 0], [4000, 0], [4000, 3000], [2600, 3000], [2600, 3900], [1400, 3900], [1400, 3000], [0, 3000]]), true

ok 'a closed ring (last point = first) keeps its corners', D.walls_of(rect + [[0, 0]]).map { |x| [x[:bearing], x[:len].round] }.sort, [['E', 3000], ['N', 4000], ['S', 4000], ['W', 3000]]
ok 'a doubled corner keeps its corner', D.walls_of([[0, 0], [4000, 0], [4000, 0], [4000, 3000], [0, 3000]]).map { |x| x[:bearing] }, %w[S E N W]
ok 'a corner drawn twice 0.4 mm apart keeps its corner', D.walls_of([[0, 0], [4000, 0], [4000.4, 0.2], [4000, 3000], [0, 3000]]).map { |x| x[:bearing] }, %w[S E N W]

jog = [[0, 0], [2500, 0], [2500, 20], [6000, 20], [6000, 3000], [3000, 3000], [3000, 6000], [0, 6000]]
w = D.walls_of(jog)
ok 'a wall with a 20 mm traced jog is one wall, not two', [w.size, w[0][:bearing], w[0][:len].round], [6, 'S', 6000]
col = [[0, 0], [4000, 0], [4000, 3000], [0, 3000], [0, 2000], [115, 2000], [115, 1600], [0, 1600]]
w = D.walls_of(col)
ok 'a wall with a 115 x 400 column on it is one wall', w.map { |x| [x[:bearing], x[:len].round] }, [['S', 4000], ['E', 3000], ['N', 4000], ['W', 3000]]
ok 'behind the column too the view starts at the far wall, 4000 from the wall plane', w[3][:strips].map(&:last).map(&:round).minmax, [4000, 4000]
rec = [[0, 0], [4000, 0], [4000, 3000], [2600, 3000], [2600, 3250], [1400, 3250], [1400, 3000], [0, 3000]]
w = D.walls_of(rec)
ok 'a 250 deep recess is part of its wall, and the view reaches its back', [w.size, w[2][:bearing], w[2][:back].round], [4, 'N', 250]
ok 'a window in the recess is on that wall', D.on_wall?(w[2], 2000, 3250 + 75, 120), true

jogged = [[0, 0], [1800, 0], [1800, -120], [2200, -120], [2200, 0], [4000, 0], [4000, 3000], [250, 3000], [250, 2750], [0, 2750]]
ok 'a rectangle with a nib and a column corner still takes four compass views', D.compass_room?(jogged), true
ok 'a slightly off-square traced wall (10 mm in 4000) is still on its axis', D.compass_room?([[0, 0], [4000, 10], [4000, 3000], [0, 3000]]), true

split = [[0, 0], [2000, 0], [4000, 0], [4000, 3000], [0, 3000]]
ok 'a wall drawn in two pieces is one wall', D.walls_of(split).map { |x| x[:len].round }, [4000, 3000, 4000, 3000]
nib = [[0, 0], [4000, 0], [4000, 3000], [2100, 3000], [2100, 3100], [0, 3100]]
ok 'a 100 mm return is not a wall of its own, and the wall it steps is one wall', D.walls_of(nib).size, 4

splay = [[0, 0], [4000, 0], [5000, 1000], [5000, 4000], [0, 4000]]
ok 'a splayed corner is not a rectangle', D.compass_room?(splay), false
w = D.walls_of(splay)
sw = w[1]
ok 'splayed wall: true length', sw[:len].round, 1414
ok 'splayed wall: looks SE', sw[:bearing], 'SE'
v = D.view_wall(sw, 150.0)
ok 'splayed wall: the view is as wide as the wall', (v[:lat][1] - v[:lat][0]).round, 1414
ok 'splayed wall: right is square to the look and level', [((v[:right][0] * v[:v][0]) + (v[:right][1] * v[:v][1])).round(6), v[:right][2]], [0.0, 0.0]
ok 'splayed wall: the far plane is past the wall face by its thickness', (v[:d1] - ((sw[:a][0] * sw[:v][0]) + (sw[:a][1] * sw[:v][1]))).round, 155
ok 'a door in the splayed wall is on it', D.on_wall?(sw, 4550, 450, 120), true # 71 mm outside the face: the wall's centre line
ok 'a door in the next wall is not', D.on_wall?(sw, 5075, 2500, 120), false
ok 'a door on the same line but past the end is not', D.on_wall?(sw, 5500, 1500, 120), false

k = D.key_plan(nib, D.walls_of(nib), 3, 16.0)
ok 'key plan: the whole outline (returns too), every wall numbered, one marked',
   [k[:outline].size, k[:walls].size, k[:walls].count { |_, _, this, _| this }, k[:walls].find { |_, _, this, _| this }[3]], [6, 4, 1, 3]
ok 'key plan: fits its box', k[:outline].flat_map { |a, b| a + b }.minmax.map { |c| c.round(3) }, [0.0, 16.0]

ok 'inner point: an ordinary room keeps the middle of its box', D.inner_point(rect), [2000.0, 1500.0]
ok 'inner point: a room with a nib and a column corner keeps it too', D.inner_point(jogged), [2000.0, 1440.0]
ip = D.inner_point(ell)
ok 'inner point: the middle of an L is on its notch wall, so the point moves into the room, well clear of every wall',
   [D.inside_outline?(ip[0], ip[1], ell), D.edge_distance(ip[0], ip[1], ell) >= 1500, D.edge_distance(3000, 3000, ell).round], [true, true, 0]
ip = D.inner_point(splay)
ok 'inner point: a room with a splayed corner keeps the middle of its box (it is inside and clear)', ip, [2500.0, 2000.0]

rows = D.sheet_rows([[100, 50], [120, 80], [90, 40], [200, 60], [30, 30]], 330.0, 6.0)
ok 'sheet rows: a row breaks when the next drawing does not fit', rows.map { |r| r[:cells].map(&:first) }, [[0, 1, 2], [3, 4]]
ok 'sheet rows: each drawing sits after the one before, a gap apart', rows[0][:cells].map { |_, x| x.round }, [0, 106, 232]
ok 'sheet rows: a row is as tall as its tallest drawing, the next starts under it', rows.map { |r| [r[:y].round, r[:h].round] }, [[0, 80], [86, 60]]
ok 'sheet rows: a drawing wider than the sheet does not fit', D.sheet_rows([[400, 50]], 330.0, 6.0), nil

puts "#{$n - $fails}/#{$n} passed"
exit($fails.zero? ? 0 : 1)
