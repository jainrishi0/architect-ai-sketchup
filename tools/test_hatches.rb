# Plain-Ruby check of the material hatches in extension/architect_ai/drawings_ai.rb (hatch_for, hatch_segments).
# drawings_ai.rb needs SketchUp to load, so only the hatch block is read out of it and evaluated here.
# Run: ruby tools/test_hatches.rb
src = File.read(File.join(__dir__, '..', 'extension', 'architect_ai', 'drawings_ai.rb'), encoding: 'utf-8')
block = src[/    # ---- material hatches.*?(?=    # ---- hidden lines for the DXF)/m] or abort('hatch block not found')
module DrawingsAI; end
DrawingsAI.module_eval(src[/^    def self\.poly_area2.*$/] || abort('poly_area2 not found'))
DrawingsAI.module_eval(block)
DrawingsAI.module_eval(src[/    # ---- hidden lines for the DXF.*?(?=    # DXF \(R12)/m])
D = DrawingsAI
$n = 0
$fails = 0
def ok(name, got, want)
  $n += 1
  return puts("PASS #{name}") if got == want

  $fails += 1
  puts "FAIL #{name}: got #{got.inspect}, want #{want.inspect}"
end

# which hatch: the words of material, tag and names decide; the element's class is the fallback
h = ->(words, cls = :other) { D.hatch_for(cls, words) }
ok 'an RCC column, a concrete beam, a slab', [h.('Column C1'), h.('Concrete'), h.('First floor slab')], %w[rcc rcc rcc]
ok 'PCC bed and screed are plain concrete, not RCC', [h.('PCC bed 1:4:8'), h.('Screed 50')], %w[pcc pcc]
ok 'brick, AAC block, stone, earth', [h.('Brick 230'), h.('AAC block 200'), h.('Random rubble stone'), h.('Earth fill')], %w[brick block stone earth]
ok 'glass, steel, timber, plywood, insulation, gypsum', [h.('Glass 12 mm'), h.('MS angle'), h.('Teak'), h.('Plywood 18'), h.('Rockwool'), h.('Gypsum board')],
   %w[glass steel timber board insulation gypsum]
ok 'unnamed: an ARCHITECT AI wall is brick, a slab RCC, anything else plain', [h.('', :wall), h.('', :structure), h.('', :other)], %w[brick rcc none]

ok %q(material before element: steel beam, MS column, concrete block, brick column), [h.(%q(steel beam)), h.(%q(MS column)), h.(%q(concrete block)), h.(%q(Brick column))], %w[steel steel block brick]
ok %q(no false matches: glass wool, glazed tile, kitchen granite slab, metal bed hardcore), [h.(%q(glass wool insulation)), h.(%q(glazed tile dado)), h.(%q(kitchen granite slab)), h.(%q(metal bed hardcore))], %w[insulation tile marble hardcore]
ok %q(no false matches: ground floor wall, background, universal), [h.(%q(Ground Floor wall), :wall), h.(%q(background wall)), h.(%q(universal))], %w[brick none none]
ok %q(AutoCAD patterns: brick ANSI31, RCC ANSI31 + AR-CONC, PCC AR-CONC, earth EARTH, hardcore GRAVEL, steel ANSI32), %w[brick rcc pcc earth hardcore steel].map { |m| D::HATCHES[m][:pats].map(&:first) },
   [%w[ANSI31], %w[ANSI31 AR-CONC], %w[AR-CONC], %w[EARTH], %w[GRAVEL], %w[ANSI32]]
ok %q(sand fill is sand, not sandstone), [h.(%q(Sand filling)), h.(%q(Sandstone cladding))], %w[sand stone]
ok %q(a door shutter is no exposed concrete), [D.surface_for(%q(main door shutter teak)), D.surface_for(%q(Exposed concrete))], [%q(timber), %q(exposed)]

inside = ->(p, loops) { D.inside_eo?(p, loops) }
mid = ->(a, b) { [(a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0] }
wall = [[[0, 0], [230, 0], [230, 3000], [0, 3000]]] # a 230 brick wall cut 3 m high
segs = D.hatch_segments(wall, 'brick', 50)
ok 'brick at 1:50: ANSI31 at 45 degrees, 1.27 mm apart on paper, all inside the wall', [segs.size.between?(30, 50), segs.all? { |a, b| inside.(mid.(a, b), wall) }], [true, true]
ok 'brick lines run at 45 degrees', segs.all? { |a, b| ((b[1] - a[1]) - (b[0] - a[0])).abs < 1e-6 }, true
rcc = D.hatch_segments(wall, 'rcc', 50)
ok 'RCC: the ANSI31 diagonals of brick plus AR-CONC aggregate, all inside', [rcc.size > segs.size, (segs - rcc).empty? || rcc.size > segs.size, rcc.all? { |a, b| inside.(mid.(a, b), wall) }], [true, true, true]
pcc = D.hatch_segments(wall, 'pcc', 50)
ok 'PCC: AR-CONC only, no long diagonals', [pcc.size.positive?, pcc.all? { |a, b| Math.hypot(b[0] - a[0], b[1] - a[1]) < 1.2 * 50 }], [true, true]
big_wall = [[[0, 0], [3000, 0], [3000, 3000], [0, 3000]], [[900, 900], [2100, 900], [2100, 2100], [900, 2100]]]
row = D.pat_family(big_wall, 0, 0, 0, 0, 75, nil, 1).select { |p, q| (p[1] - 2100).abs < 1e-6 }.map { |p, q| [p[0].round, q[0].round].sort }.sort
ok 'a row on a window head keeps the wall either side, drops only the stretch on the edge', row, [[0, 900], [2100, 3000]]
holed = [[[0, 0], [3000, 0], [3000, 3000], [0, 3000]], [[1000, 1000], [2000, 1000], [2000, 2000], [1000, 2000]]] # a wall with an opening
ok 'nothing hatched in an opening', D.hatch_segments(holed, 'block', 50).none? { |a, b| m = mid.(a, b); m[0].between?(1010, 1990) && m[1].between?(1010, 1990) }, true
ok 'a scale change keeps the paper spacing: twice the scale, half the lines', [D.hatch_segments(wall, 'brick', 100).size, D.hatch_segments(wall, 'brick', 50).size].then { |a, b| (b.to_f / a).round }, 2
big = [[[0, 0], [60_000, 0], [60_000, 40_000], [0, 40_000]]]
ok 'a huge cut at a large scale stays under the segment cap', D.hatch_segments(big, 'rcc', 20).size <= D::HATCH_MAX * 1.2, true
ok 'stone dashes are pieces, not whole lines', D.hatch_segments(wall, 'stone', 20).size > D.hatch_segments(wall, 'brick', 20).size / 1.6, true
ok 'glass and an unnamed cut have no line work', [D.hatch_segments(wall, 'glass', 50), D.hatch_segments(wall, 'none', 50)], [[], []]
# elevations: joints at true size, only where the words name the material
ok %q(surfaces: exposed brick, stone cladding, a plastered brick wall stays plain, an unnamed wall plain),
   [D.surface_for(%q(Brick exposed)), D.surface_for(%q(Stone cladding)), D.surface_for(%q(Brick wall, plastered)), D.surface_for(%q())], [%q(brick), %q(stone), nil, nil]
face = [[[0, 0], [3000, 0], [3000, 2400], [0, 2400]]]
br = D.surface_segments(face, %q(brick), 50)
courses = br.select { |a, b| (a[1] - b[1]).abs < 1e-6 }.map { |a, _| a[1].round }.uniq.size
edge = br.count { |a, b| (a[1] - b[1]).abs < 1e-6 && (a[1].abs < 1e-6 || (a[1] - 2400).abs < 1e-6) }
ok %q(brick at 1:50: a course every 75 mm (31 inside 2400, none on its edges), perps between), [courses, edge, br.size > courses], [31, 0, true]
perps = br.reject { |a, b| (a[1] - b[1]).abs < 1e-6 }
row = ->(y) { perps.select { |a, b| [a[1], b[1]].min < y && [a[1], b[1]].max > y }.map { |a, _| a[0].round }.sort }
ok %q(stretcher bond: the joints of one course sit half a brick from the next), (row.(37) & row.(112)).empty? && !row.(37).empty?, true
ok %q(too fine to draw at 1:200: no joints), D.surface_segments(face, %q(brick), 200), []
wallf = { t: :poly, loops: face, fill: %q(#eeeeee), stroke: %q(#161616), sw: 0.18, op: 1.0, layer: %q(A-WALL), cls: :wall, pattern: %q(brick) }
box = { t: :poly, loops: [[[1000, 0], [2000, 0], [2000, 1000], [1000, 1000]]], fill: %q(#cccccc), stroke: %q(#161616), sw: 0.12, op: 1.0, layer: %q(A-FURN), cls: :furniture }
v = D.visible_edges([wallf, box], 0.05 * 50, 50)
pat = v.select { |l, _, _| l == %q(A-WALL-PATTERN) }
ok %q(DXF: joints on their own layer, none behind what stands in front), [pat.size.positive?, pat.none? { |_, a, b| m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; m[0] > 1010 && m[0] < 1990 && m[1] < 990 }], [true, true]

ok %q(furniture and fittings by material: sofa fabric, aluminium window, acrylic, carpet, cork, mirror, an unnamed cabinet keeps its light tone), [h.(%q(Sofa fabric)), h.(%q(Aluminium window frame)), h.(%q(Acrylic sheet)), h.(%q(Carpet)), h.(%q(Cork board)), h.(%q(Mirror)), h.(%q(), :furniture)], %w[fabric aluminium plastic carpet cork glass none]
ok %q(AutoCAD names: marble ANSI36, aluminium ANSI38, plastic ANSI34, fabric ZIGZAG, grass GRASS), %w[marble aluminium plastic fabric grass].map { |m| D::HATCHES[m][:pats][0][0] }, %w[ANSI36 ANSI38 ANSI34 ZIGZAG GRASS]
ok %q(elevation surfaces: fluted panel, louvres, mirror, herringbone floor, wall panelling, a painted wall plain), [D.surface_for(%q(Fluted panel)), D.surface_for(%q(Louvre)), D.surface_for(%q(Mirror)), D.surface_for(%q(herringbone)), D.surface_for(%q(Wall panelling)), D.surface_for(%q(Painted wall))], [%q(fluted), %q(slat), %q(reflect), %q(herringbone), %q(panel), nil]
fl = D.surface_segments(face, %q(fluted), 20)
ok %q(fluted panel at 1:20: a flute every 30 mm (99 inside 3000)), fl.size, 99
ok %q(every pattern used exists), D::HATCHES.values.flat_map { |x| x[:pats].map(&:first) }.concat(D::SURFACE_PATS.values.map(&:first)).all? { |p| D::PATTERNS.key?(p) }, true

# review round 10: names read cleanly, the element's own words first, a wall is not its finish
ok %q(block only as a material: Block A, block 2 are names), [h.(%q(Block A)), h.(%q(block 2)), h.(%q(AAC block 200)), h.(%q(Concrete_block))], [%q(none), %q(none), %q(block), %q(block)]
ok %q(ground level and GL are no earth; bed only as a concrete bed), [h.(%q(ground_level slab)), h.(%q(Ground-FL)), h.(%q(Bed)), h.(%q(Mortar bed 20))], %w[rcc none none pcc]
ok %q(deck slab is RCC, decking is timber), [h.(%q(Deck slab)), h.(%q(Teak decking))], %w[rcc timber]
ok %q(raft, stair, parapet, DPC, ACP, bamboo, cane), [h.(%q(Raft)), h.(%q(Stair flight)), h.(%q(Parapet)), h.(%q(DPC 40)), h.(%q(ACP cladding)), h.(%q(Bamboo screen)), h.(%q(Cane chair))],
   %w[rcc rcc brick pcc aluminium timber timber]
ok %q(digits glued to words: 230mm brick, RCC200), [h.(%q(230mmBrick)), h.(%q(RCC200))], %w[brick rcc]
ok %q(a wall is not its finish: Wall tile, plastered wall), [h.(%q(Wall tile), :wall), h.(%q(Plaster), :wall), h.(%q(Tile), :floorfin)], %w[brick brick tile]
ok %q(own material before the group name), D.hatch_pick(:other, [%q(Teak), %q(Column C1), %q(Block A), nil]), %q(timber)
ok %q(shape guess: a 600 cube, a 450 plinth box and a shelf are no RCC; a column, a high beam, a big slab are),
   [[0, 0, 0, 600, 600, 600], [0, 0, 0, 2000, 450, 450], [0, 0, 900, 1800, 300, 925], [0, 0, 0, 300, 300, 3000], [0, 0, 2600, 4000, 230, 3000], [0, 0, 2850, 4000, 4000, 3000]].map { |b| D.structural_guess(b) },
   %w[none none none rcc rcc rcc]
ok %q(a dot takes no room along the line: [0, -5] gives a dot every 5), D.pat_dash(0, 20, [[true, 0.1, 0.0], [false, 5, 5]], 0).map(&:first), [0, 5, 10, 15]
ok %q(dashed hatch thins by the square: AR-CONC over a 60 m slab at 1:100 stays under twice the cap),
   D.hatch_segments([[[0, 0], [60_000, 0], [60_000, 3000], [0, 3000]]], 'pcc', 100).size.between?(1, 2 * D::HATCH_MAX), true
sq = [[0, 0], [100, 0], [100, 100], [0, 100]]
ok %q(seg_outside: a line through a square keeps the two outer parts), D.seg_outside([[[-50, 50], [150, 50]]], sq).map { |a, b| [a[0].round, b[0].round] }, [[-50, 0], [100, 150]]
ok %q(furniture with no material has no hatch key), D.hatch_for(:furniture, ''), %q(none)

puts "#{$n - $fails}/#{$n} passed"
exit($fails.zero? ? 0 : 1)
