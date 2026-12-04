# Plain-Ruby check of extension/architect_ai/model_detail.rb: rooms from cut walls, names, openings, marks, labels.
# Run: ruby tools/test_model_detail.rb
require_relative '../extension/architect_ai/model_detail'
M = ArchitectAI::ModelDetail
$n = 0
$fails = 0
def ok(name, got, want)
  $n += 1
  return puts("PASS #{name}") if got == want

  $fails += 1
  puts "FAIL #{name}: got #{got.inspect}, want #{want.inspect}"
end

rect = ->(x0, y0, x1, y1) { [[x0, y0], [x1, y0], [x1, y1], [x0, y1]] }
# walls 230 thick around 0..8230 x 0..4230, a cross wall at x 4000..4230 with a 900 door gap (plugged at head height)
outer = [rect.(0, 0, 8230, 230), rect.(0, 4000, 8230, 4230), rect.(0, 0, 230, 4230), rect.(8000, 0, 8230, 4230)]
cross = [rect.(4000, 230, 4230, 1500), rect.(4000, 2400, 4230, 4000)]
r = M.rooms(outer + cross, [0, 0, 8230, 4230])
ok 'two rooms with an open doorway are one region without the plug', r.list.size, 1
plug = [[[4115, 1500], [4115, 2400]]]
r = M.rooms(outer + cross + plug, [0, 0, 8230, 4230])
ok 'with the plug across the doorway: two rooms', r.list.size, 2
ok 'their areas: 3.77 x 3.77 = 14.21 sq.m each, within 0.15 (the raster is 25 mm)', r.list.map { |x| (x[:area_m2] - 14.21).abs < 0.15 }, [true, true]
ok 'a point in the left room is in room 0 or 1, the wall in none', [r.at(2000, 2000).nil?, r.at(4100, 3000)], [false, nil]
ok 'the tag point is near the middle of its room', r.list.map { |x| x[:at][1].between?(1700, 2500) }, [true, true]

# an L-shaped room
l = [[0, 0], [6000, 0], [6000, 3000], [3000, 3000], [3000, 6000], [0, 6000]]
inner = [[230, 230], [5770, 230], [5770, 2770], [2770, 2770], [2770, 5770], [230, 5770]]
lw = l.each_with_index.map { |a, i| [l[i - 1], a] } # thick outline from two loops: draw each edge pair as a quad
quads = l.each_index.map { |i| [l[i - 1], l[i], inner[i], inner[i - 1]] }
r = M.rooms(quads, [0, 0, 6000, 6000])
want = ((5540 * 2540) + (2540 * 3000)) / 1e6
ok 'an L-shaped room is one room of the right area', [r.list.size, (r.list[0][:area_m2] - want).abs < 0.15], [1, true]
ok 'its tag sits inside it', r.at(*r.list[0][:at]), 0

# a room on a rotated plan (30 degrees)
rot = ->(p) { c = Math.cos(Math::PI / 6); s = Math.sin(Math::PI / 6); [(p[0] * c) - (p[1] * s), (p[0] * s) + (p[1] * c)] }
rw = [rect.(0, 0, 4230, 230), rect.(0, 3000, 4230, 3230), rect.(0, 0, 230, 3230), rect.(4000, 0, 4230, 3230)].map { |q| q.map(&rot) }
xs = rw.flatten(1).map(&:first)
ys = rw.flatten(1).map(&:last)
r = M.rooms(rw, [xs.min, ys.min, xs.max, ys.max])
ok 'a rotated room: one, 3.77 x 2.77 = 10.4 sq.m', [r.list.size, r.list[0] && (r.list[0][:area_m2] - 10.44).abs < 0.15], [1, true]
ok 'no walls (a table alone): no rooms', M.rooms([], [0, 0, 1200, 800]).list, []
ok 'a hollow column (400 square inside) is no room', M.rooms([rect.(0, 0, 600, 100), rect.(0, 500, 600, 600), rect.(0, 0, 100, 600), rect.(500, 0, 600, 600)], [0, 0, 600, 600]).list, []

# names
ok 'clean names', [M.clean_name('Group#12'), M.clean_name('Sofa_3 seater#2'), M.clean_name('Component 4'), M.clean_name('')], [nil, 'Sofa 3 seater', nil, nil]
ok 'room named by a group', M.room_name(['Bedroom 2 floor'], []), 'BEDROOM 2 FLOOR'
ok 'room from what is in it', [M.room_name([], ['Queen bed', 'Bedside table']), M.room_name([], ['Hob 4 burner', 'Sink']), M.room_name([], ['WC', 'Wash basin']),
                               M.room_name([], ['Shower', 'WC']), M.room_name([], ['Sofa', 'TV unit']), M.room_name([], ['Chair']), M.room_name([], ['Bedside lamp'])],
   ['BEDROOM', 'KITCHEN', 'TOILET', 'BATH', 'LIVING', nil, nil]
ok 'openings by name; their parts are not', %w[Door_900 Window-1200 Ventilator Door\ handle Window\ sill Wardrobe\ door Sliding\ door French\ window Table].map { |w| M.opening_kind(w) },
   ['door', 'window', 'ventilator', nil, nil, nil, 'door', 'door', nil]
ops = [{ kind: 'door', w: 900, h: 2100, sill: 0 }, { kind: 'door', w: 1000, h: 2100, sill: 0 }, { kind: 'door', w: 902, h: 2100, sill: 0 },
       { kind: 'window', w: 1500, h: 1200, sill: 900 }, { kind: 'ventilator', w: 600, h: 450, sill: 2100 }]
mk, rows = M.marks(ops)
ok 'marks: same size same mark, widest first', mk, %w[D2 D1 D2 W1 V1]
ok 'schedule rows', rows, [['D1', 'door', 1000, 2100, 0, 1], ['D2', 'door', 900, 2100, 0, 2], ['W1', 'window', 1500, 1200, 900, 1], ['V1', 'ventilator', 600, 450, 2100, 1]]
lr = M.label_rows([['A', 0, 900, 1000], ['B', 500, 900, 1000], ['C', 2000, 900, 1000]], 100)
ok 'labels: overlapping ones go up a row', lr.map { |t, _, _, row| [t, row] }, [['A', 0], ['B', 1], ['C', 0]]

puts "#{$n - $fails}/#{$n} passed"
exit($fails.zero? ? 0 : 1)
