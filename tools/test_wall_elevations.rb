# Plain-Ruby check of the wall-by-wall elevation geometry in extension/architect_ai/drawings_ai.rb (clean_outline, compass_room?,
# walls_of, wall_strips, wall_depth, on_wall?, view_wall, key_plan, sheet_rows, inner_point, face_area_in). drawings_ai.rb needs SketchUp to load, so only that block is read out and evaluated.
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

# ---- the second review's cases (2026-12-09)
thin = [[0, 0], [6000, 0], [6000, 900], [900, 900], [900, 6000], [0, 6000]]
ok 'a thin L (a 900 corridor) is not a compass room: its notch is deep in the box though its corner is not', D.compass_room?(thin), false
ok 'a thin L: six walls, the long outer ones 6000', D.walls_of(thin).map { |x| x[:len].round }.sort, [900, 900, 5100, 5100, 6000, 6000]
fin = [[0, 0], [6000, 0], [6000, 5000], [3115, 5000], [3115, 2000], [2885, 2000], [2885, 5000], [0, 5000]]
fw = D.walls_of(fin).select { |x| x[:len].round == 3000 }
ok 'both faces of a 230 fin wall see the room before them (2885 deep), not nothing', fw.map { |x| x[:strips].map { |t| t[2].round } }, [[2885], [2885]]
step = [[0, 0], [2000, 0], [2000, -200], [4000, -200], [4000, -400], [6000, -400], [6000, 3000], [3000, 3000], [3000, 6000], [0, 6000]]
w = D.walls_of(step)
ok 'a wall stepping back 200 twice does not wander: it breaks where it is 400 off its first plane', w.select { |x| x[:bearing] == 'S' }.map { |x| x[:len].round }, [4000, 2000]
ok 'and no stretch of any wall of it is drawn empty (the least is the 2000 room beside the last step)', w.flat_map { |x| x[:strips].map(&:last) }.min.round, 2000
slant = [[0, 0], [6000, 0], [6000, 3000], [4000, 3000], [3000, 6000], [0, 6000]]
s1 = D.walls_of(slant)[0]
past = s1[:strips].select do |t0, t1, dep|
  [t0 + 1, t1 - 1].any? { |t| dep > D.wall_depth(D.clean_outline(slant), [s1[:a][0] + ((s1[:b][0] - s1[:a][0]) * t / s1[:len]), s1[:a][1]], s1[:v]) + 1 }
end
ok 'before a slanted wall no stretch looks deeper than the room is at either of its ends', past, []
ok 'and the view still reaches the slanted wall where it is deep (more than 5000 at its near end)', s1[:strips].find { |t0, _, _| t0 < 3001 && t0 > 2999 }&.last.to_f > 5000, true
closet = [[0, 0], [1800, 0], [1800, 550], [0, 550]]
ok 'inner point: a 550 closet keeps the middle of its box', D.inner_point(closet), [900.0, 275.0]
cor = [[0, 0], [8000, 0], [8000, 1100], [4200, 1100], [4200, 800], [3800, 800], [3800, 1100], [0, 1100]]
ip = D.inner_point(cor)
ok 'inner point: a corridor with a nib at its middle moves along it only as far as it must, on its centre line',
   [ip[1].round, (ip[0] - 4000).abs < 1000], [550, true]
round = [[0, 0], [3000, 0]] + (0..12).map { |q| a = Math::PI * q / 12; [1500 + (1500 * Math.cos(a)), 3000 + (1500 * Math.sin(a))] }
w = D.walls_of(round)
cw = w.find { |x| x[:curved] }
ok 'a half-round end drawn as 12 facets is one curved wall, not 12', [w.size, cw && cw[:len].round, cw && cw[:back].round, cw && cw[:bearing]], [4, 3000, 1500, 'N']
ok 'the curved wall is seen as deep as the room is from its chord (3000)', cw[:strips].map { |t| t[2].round }.uniq, [3000]
ok 'a window on a facet of the curve is on the curved wall', D.on_wall?(cw, 1500 + (1580 * Math.cos(1.2)), 3000 + (1580 * Math.sin(1.2)), 120), true
oct = [[0, 0], [4000, 0], [4000, 2000], [3300, 2700], [2300, 2700], [1700, 2700], [700, 2700], [0, 2000]]
midd = ->(x) { (x[:strips].find { |t0, t1, _| (x[:len] / 2.0).between?(t0, t1) } || [0, 0, 0]).last }
circle = ->(r, n) { (0...n).map { |q| [r * Math.cos(2 * Math::PI * q / n), r * Math.sin(2 * Math::PI * q / n)] } }
[[3000, 24], [2000, 16], [6000, 64]].each do |r, n|
  w = D.walls_of(circle.(r, n))
  ok "a round room of #{n} facets (r #{r}) is two half-round walls on their chords, bowing out (back r), seen deep into the room at the middle",
     [w.size, w.all? { |x| x[:curved] }, w.map { |x| (x[:len] / (2.0 * r)).round(1) }, w.map { |x| (x[:back] / r).round(1) }, w.all? { |x| midd.(x) > r / 2 }], [2, true, [1.0, 1.0], [1.0, 1.0], true]
end
three = circle.(3000, 24).reject.with_index { |_, i| i == 5 }
w = D.walls_of(three)
ok 'a round room with one long facet: every curved wall bows out of the room, and every wall is seen deep into it at its middle',
   [w.select { |x| x[:curved] }.all? { |x| x[:back] > 1000 }, w.all? { |x| midd.(x) > 1000 }], [true, true]
l1 = [[0, 0], [6000, 0], [6000, 3000], [3000, 3000], [3000, 6000], [0, 6000]]
l2 = [[0, 0], [6000, 0], [6000.001, 3000], [3000, 3000], [3000, 6000], [0, 6000]]
ok 'wall numbers do not change when a corner moves 0.001 mm', D.walls_of(l1).map { |x| x[:bearing] }, D.walls_of(l2).map { |x| x[:bearing] }
stad = [[0, 0], [4000, 0]] + (1..7).map { |q| a = -Math::PI / 2 + (Math::PI * q / 8); [4000 + (1500 * Math.cos(a)), 1500 + (1500 * Math.sin(a))] } +
       [[4000, 3000], [0, 3000]] + (1..7).map { |q| a = Math::PI / 2 + (Math::PI * q / 8); [1500 * Math.cos(a), 1500 + (1500 * Math.sin(a))] }
w = D.walls_of(stad)
ok 'a stadium room: two straight walls and two curved ends, the second end across the outline start joined up', [w.size, w.count { |x| x[:curved] }], [4, 2]
wrap = [[1000, -250], [2000, -250], [2000, -500], [3000, -500], [3000, 3000], [0, 3000], [0, 0], [1000, 0]]
ok 'steps across the outline start do not add up either: no wall lies 300 or more off its plane', D.walls_of(wrap).map { |x| x[:back] }.max < 300, true
conc = [[0, 0], [6000, 0], [6000, 3000]] + (1..7).map { |q| a = Math::PI * q / 16; [6000 - (2000 * Math.sin(a)), 3000 + (2000 * (1 - Math.cos(a)))] } + [[4000, 5000], [0, 5000]]
cw = D.walls_of(conc).find { |x| x[:curved] }
mid = [6000 - (2000 * Math.sin(Math::PI / 4)), 3000 + (2000 * (1 - Math.cos(Math::PI / 4)))]
ok 'a window on a curve bowing into the room is on its curved wall', cw && D.on_wall?(cw, mid[0] + 80, mid[1] + 80, 120), true
spl = [[0, 0], [5000, 0], [5000, 2000], [3000, 4000], [0, 4000]]
ok 'a splayed room is a few renders, not dozens (strips in all)', D.walls_of(spl).sum { |x| x[:strips].size } <= 12, true
wedge = [[0, 0], [20_000, 0], [20_000, 2000], [0, 12_000]]
ok 'a long wedge too', D.walls_of(wedge).sum { |x| x[:strips].size } <= 40, true
nib = [[0, 0], [4000, 0], [4000, 3000], [2100, 3000], [2100, 2700], [1900, 2700], [1900, 3000], [0, 3000]]
ok 'inner point: a room with a small nib in its north wall keeps the middle of its box', D.inner_point(nib), [2000.0, 1500.0]
ok 'two 45-degree splays either side of a wall are not a curve', D.walls_of(oct).count { |x| x[:curved] }, 0

# a wall face 6000 x 2700 running on past a partition at x 3000; the room in front of it is y > 0
face = [[0, 0, 0], [6000, 0, 0], [6000, 0, 2700], [0, 0, 2700]]
ra = [[0, 0], [3000, 0], [3000, 3000], [0, 3000]]
rb = [[3000, 0], [6000, 0], [6000, 3000], [3000, 3000]]
win = [[600, 0, 900], [1800, 0, 900], [1800, 0, 2400], [600, 0, 2400]]
ok 'finish area: a window in one half is taken off that room only (6.30 and 8.10 m2)',
   [D.face_area_in(face, [win], [0, 1, 0], ra), D.face_area_in(face, [win], [0, 1, 0], rb)].map { |x| (x / 1e6).round(2) }, [6.3, 8.1]
door = [[0, 0, 0], [4000, 0, 0], [4000, 0, 2100], [4900, 0, 2100], [4900, 0, 0], [6000, 0, 0], [6000, 0, 2700], [0, 0, 2700]]
ok 'finish area: a door cut into the face outline is taken off its own room only (8.10 and 6.21 m2)',
   [D.face_area_in(door, [], [0, 1, 0], ra), D.face_area_in(door, [], [0, 1, 0], rb)].map { |x| (x / 1e6).round(2) }, [8.1, 6.21]
ok 'finish area: a face looking away from the room counts nothing', D.face_area_in(face, [], [0, -1, 0], ra), 0.0

ok 'finish area: a partition at 3010 splits a face exactly (8.127 and 8.073 m2)',
   [D.face_area_in(face, [], [0, 1, 0], [[0, 0], [3010, 0], [3010, 3000], [0, 3000]]), D.face_area_in(face, [], [0, 1, 0], [[3010, 0], [6000, 0], [6000, 3000], [3010, 3000]])].map { |x| (x / 1e6).round(3) }, [8.127, 8.073]

puts "#{$n - $fails}/#{$n} passed"
exit($fails.zero? ? 0 : 1)
