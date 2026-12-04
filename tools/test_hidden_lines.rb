# Plain-Ruby check of the DXF hidden-line removal in extension/architect_ai/drawings_ai.rb (visible_edges and helpers).
# drawings_ai.rb needs SketchUp to load, so only the hidden-line block is read out of it and evaluated here.
# Run: ruby tools/test_hidden_lines.rb
src = File.read(File.join(__dir__, '..', 'extension', 'architect_ai', 'drawings_ai.rb'), encoding: 'utf-8')
block = src[/    # ---- hidden lines for the DXF.*?(?=    # DXF \(R12)/m] or abort('hidden-line block not found')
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
sq = ->(x0, y0, x1, y1, fill = '#eeeeee', stroke = '#161616', cls = :wall) { { t: :poly, loops: [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]], fill: fill, stroke: stroke, op: 1.0, layer: 'A-WALL', cls: cls } }
norm = ->(segs) { segs.map { |_, a, b| [a, b].map { |p| p.map { |v| v.round(3) } }.sort }.sort }
len = ->(segs) { segs.sum { |_, a, b| Math.hypot(b[0] - a[0], b[1] - a[1]) }.round(3) }

far = sq.(0, 0, 10, 10)
near = sq.(5, 5, 15, 15)
v = D.visible_edges([far, near], 0.01)
ok 'far square behind a near one: 30 of its 40 outline visible, the near one whole (40)', len.(v), 70.0
ok 'the far square loses the corner under the near one', norm.(v).include?([[5.0, 10.0], [10.0, 10.0]]), false
ok 'the near square edge across the far one is kept whole', norm.(v).include?([[5.0, 5.0], [15.0, 5.0]]), true
v = D.visible_edges([near, far], 0.01) # painted the other way round: the far one is now on top
ok 'order decides: what is painted later hides', norm.(v).include?([[5.0, 10.0], [5.0, 15.0]]) && norm.(v).include?([[10.0, 5.0], [15.0, 5.0]]) && len.(v) == 70.0, true
v = D.visible_edges([sq.(0, 0, 10, 10), sq.(10, 0, 20, 10)], 0.01)
ok 'two faces side by side: the shared edge once (outline 60 + 10)', [len.(v), v.size], [70.0, 7]
v = D.visible_edges([sq.(0, 0, 10, 10), sq.(-5, -5, 20, 20)], 0.01)
ok 'a face fully behind a bigger one is gone', len.(v), 100.0
tri = ->(pts) { { t: :poly, loops: [pts], fill: '#aaaaaa', stroke: '#aaaaaa', op: 1.0, layer: 'A-FURN', cls: :furniture } }
v = D.visible_edges([tri.([[0, 0], [10, 0], [10, 10]]), tri.([[0, 0], [10, 10], [0, 10]])], 0.01)
ok 'a mesh drawn in its own colour loses the diagonal it shares, keeps its outline', len.(v), 40.0
glass = sq.(5, 5, 15, 15).merge(op: 0.4)
v = D.visible_edges([far, glass], 0.01)
ok 'see-through glass hides nothing', len.(v), 80.0
holed = { t: :poly, loops: [[[0, 0], [30, 0], [30, 30], [0, 30]], [[10, 10], [20, 10], [20, 20], [10, 20]]], fill: '#eeeeee', stroke: '#161616', op: 1.0, layer: 'A-WALL', cls: :wall }
v = D.visible_edges([sq.(12, -5, 18, 35), holed], 0.01)
ok 'a wall with a window opening: the strip behind shows only beyond the wall and through the hole', len.(v), 120.0 + 40.0 + 52.0
v = D.visible_edges([sq.(0, 0, 10, 10), sq.(3, -1, 6, 1), sq.(0, -10, 10, 0)], 0.01) # the shared edge y 0: partly hidden for the first face, whole for the last
on = v.select { |_, a, b| a[1].abs < 1e-9 && b[1].abs < 1e-9 }
ok %q(an edge two faces share is written once, as the union of what they show), [on.size, len.(on)], [1, 10.0]

puts "#{$n - $fails}/#{$n} passed"
exit($fails.zero? ? 0 : 1)
