# Plain-Ruby geometry checks for the site tools (fences and roads), no SketchUp needed:
#   ruby tools/test_site_geometry.rb
# Loads the engine's mesh, shapes and site files with SketchUp's group writer stubbed, then checks the built meshes.
D = File.expand_path('../extension/architect_ai/procedural', __dir__)
require File.join(D, 'mesh.rb')
require File.join(D, 'shapes.rb')
require File.join(D, 'site.rb')

P = ArchitectAI::Procedural
Site = P::Site

FakeGroup = Struct.new(:name, :entities)
class FakeEnts
  attr_reader :groups

  def initialize = @groups = []

  def add_group = (@groups << FakeGroup.new(nil, [])).last
end

module ArchitectAI
  module Procedural
    class Mesh
      def to_group(entities, name: nil, **) = entities << [name, self]
    end
  end
end

$fails = 0
def check(label, ok)
  puts "#{ok ? 'PASS' : 'FAIL'} #{label}"
  $fails += 1 unless ok
end

def parts(g) = g.entities.to_h

def raises(pattern)
  yield
  false
rescue ArgumentError => e
  e.message.match?(pattern)
end

# 1. a sloped L (10 % grade, 90 degree turn): every road section level across and plumb
ents = FakeEnts.new
path = [[0, 0, 0], [20_000, 0, 2000], [20_000, 20_000, 4000]]
g, f = Site.road(ents, path, width: 7000, footpath: 1500)
cw = parts(g)['Carriageway']
secs = cw.points.each_slice(5).to_a # [-h,-d] [h,-d] [h,0] [0,crown] [-h,0]
check('sloped L road: carriageway edges level across at every section', secs.all? { |s| (s[0][2] - s[1][2]).abs < 1e-6 && (s[2][2] - s[4][2]).abs < 1e-6 })
check('sloped L road: 2.5 % camber, crown 87.5 mm above the edges', secs.all? { |s| (s[3][2] - s[2][2] - 87.5).abs < 1e-6 } && f['camber_crown_mm'] == 87.5)
check('sloped L road: carriageway edges plumb', secs.all? { |s| Math.hypot(s[1][0] - s[2][0], s[1][1] - s[2][1]) < 1e-6 })
check('sloped L road: length is measured on the slope', (f['length_m'] - 2 * Math.hypot(20_000, 2000) / 1000).abs < 0.01)
check('every road part winds outward (positive volume)', parts(g).values.all? { |m| Site.volume(m).positive? })

# 2. a closed loop that climbs and falls: still level across, closed solids outward
loop_ = [[0, 0, 0], [12_000, 0, 600], [12_000, 12_000, 1200], [0, 12_000, 600]]
g, = Site.fence(FakeEnts.new, loop_, style: 'wall', closed: true)
wall = parts(g)['Wall']
check('sloped closed wall: sections level across', wall.points.each_slice(4).all? { |s| (s[0][2] - s[1][2]).abs < 1e-6 })
check('sloped closed wall: every part outward', parts(g).values.all? { |m| Site.volume(m).positive? })

# 3. corners: the 10 m / 6 m L takes a 10.3 m road; an arc too tight for it is refused and says how to fix it
check('10 m / 6 m L accepted for a 10.3 m road', !raises(/./) { Site.check_turns([[0, 0, 0], [10_000, 0, 0], [10_000, 6000, 0]], false, 5150) })
arc = ->(r) { (0..12).map { |k| a = k * Math::PI / 24; [r * Math.cos(a), r * Math.sin(a), 0] } }
check('arc r 6000 accepted for a 10.3 m road', !raises(/./) { Site.check_turns(arc.call(6000), false, 5150) })
check('arc r 4000 refused for a 10.3 m road, message names the arc fix', raises(/arc/) { Site.check_turns(arc.call(4000), false, 5150) })
check('tight corner refused', raises(/legs too short/) { Site.road(FakeEnts.new, [[0, 0, 0], [3000, 0, 0], [3000, 3000, 0]]) })

# 4. an arc gets posts by distance, not one per edge
g, f = Site.fence(FakeEnts.new, arc.call(6000), style: 'picket')
check("picket on a 13-point arc: #{f['posts']} posts, not 13", f['posts'] == 5)
check("picket on the arc: largest gap #{f['max_clear_gap_mm']} <= 60", f['max_clear_gap_mm'] <= 60)

# 5. the centre line follows a curve: 6 dashes on a 47 m arc, every point within the 100 mm line of the arc
big = (0..24).map { |k| a = k * Math::PI / 48; [30_000 * Math.cos(a), 30_000 * Math.sin(a), 0] }
g, f = Site.road(FakeEnts.new, big)
cl = parts(g)['Centre line']
check("dashes on a 47 m arc: #{f['centre_line_dashes']} == 6", f['centre_line_dashes'] == 6)
check('dashes stay on the curve', cl.points.all? { |x, y, _| (Math.hypot(x, y) - 30_000).abs <= 70 }) # 50 each side + 16 sag of a 3.75 degree chord

# 6. glass on a 10 % slope: every pane point at least 50 mm under the top rail
g, f = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 1000]], style: 'glass', height: 1000)
gl = parts(g)['Glass']
check("glass on a 10 % slope: #{f['glass_panels']} panes under the rail", gl.points.all? { |x, _, z| z <= 0.1 * x + 1000 - 100 + 1e-6 })
check('glass bottom 100 above the run on the slope', gl.points.all? { |x, _, z| z >= 0.1 * x + 100 - 1e-6 })
check("glass m2 from the panes: #{f['glass_m2']}", (f['glass_m2'] - f['glass_panels'] * (10_000 / 7.0 - 70) * 800 / 1e6).abs < 0.02)

# 7. a closed balustrade does not double its first baluster; gaps <= 100
g, f = Site.fence(FakeEnts.new, [[0, 0, 0], [5000, 0, 0], [5000, 5000, 0], [0, 5000, 0]], style: 'balustrade', closed: true)
check("closed balustrade: #{f['newels']} newels, #{f['balusters']} balusters == 16, 16 x 9", f['newels'] == 16 && f['balusters'] == 144)
check("closed balustrade gap #{f['max_clear_gap_mm']} <= 100", f['max_clear_gap_mm'] <= 100)

# 8. wall quantities are net of the piers: 10 m, 5 piers, 1800 high
_, f = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 0]], style: 'wall')
check("wall net volume #{f['wall_m3']} == 3.46 m3 (5 piers)", f['piers'] == 5 && (f['wall_m3'] - 3.46).abs < 0.01)

# 9. refusals: too many pieces (before anything is built), a 2-point loop, a vertical edge
e = FakeEnts.new
check('3 km balustrade refused by the cap', raises(/limit is 20000/) { Site.fence(e, [[0, 0, 0], [3_000_000, 0, 0]], style: 'balustrade') })
check('nothing built when the cap refuses', e.groups.empty?)
check('closed run of 2 points refused', raises(/at least 3/) { Site.fence(FakeEnts.new, [[0, 0, 0], [5000, 0, 0]], closed: true) })
check('vertical edge refused with a clear message', raises(/vertical edge/) { Site.road(FakeEnts.new, [[0, 0, 0], [0, 0, 3000], [5000, 0, 3000]]) })

# 10. a SketchUp circle (24 sides, 15 degree turns) is one smooth stretch: piers evenly round it
circ = (0...24).map { |k| a = k * Math::PI / 12; [5000 * Math.cos(a), 5000 * Math.sin(a), 0] }
_, f = Site.fence(FakeEnts.new, circ, style: 'wall', closed: true)
check("wall round a 24-sided circle: #{f['piers']} piers == 11", f['piers'] == 11)

c18 = (0...18).map { |k| a = k * Math::PI / 9; [5000 * Math.cos(a), 5000 * Math.sin(a), 0] }
_, f = Site.fence(FakeEnts.new, c18, style: 'wall', closed: true)
check("wall round an 18-sided circle: #{f['piers']} piers == 11", f['piers'] == 11)
_, f = Site.fence(FakeEnts.new, [[0, 0, 0], [4000, 0, 0], [8000, 1300, 0]], style: 'glass')
check("glass has a post at an 18 degree kink: #{f['posts']} posts == 3 + 3 + 1", f['posts'] == 7)

# 11. a run at the schema limits is refused at once, before stations are laid out
zig = (0...500).map { |k| [-10_000_000 + (k + 1) / 2 * 80_000, -10_000_000 + k / 2 * 80_000, 0] } # a 40 km staircase
t0 = Time.now
check('500-point, 40 km picket refused by the cap', raises(/limit is 20000/) { Site.fence(FakeEnts.new, zig, style: 'picket', spacing: 500) })
check("refused in #{(Time.now - t0).round(2)} s (< 1 s)", Time.now - t0 < 1)

# 12. corner posts stay square to a leg (not turned into diamonds)
g, = Site.fence(FakeEnts.new, [[0, 0, 0], [6000, 0, 0], [6000, 6000, 0]], style: 'wall')
xs = parts(g)['Piers'].points.map { |x, _, _| x.round(3) }.uniq
check('corner pier square to the legs', xs.include?(6000 - 175.0) && xs.include?(6000 + 175.0))

# 13. a short stretch between corners still gets glass (no open slot over 90 mm)
_, f = Site.fence(FakeEnts.new, [[0, 0, 0], [3000, 0, 0], [3000, 169, 0], [6000, 169, 0]], style: 'glass')
check("short 169 mm stretch gets a steel filler plate, not a 99 mm sliver of glass: #{f['glass_panels']} panes, #{f['filler_plates']} plate", f['glass_panels'] == 4 && f['filler_plates'] == 1 && f['clamps'] == 16)

# 14. every fence style's parts wind outward
%w[balustrade picket glass wall].each do |st|
  g, = Site.fence(FakeEnts.new, [[0, 0, 0], [8000, 0, 400], [8000, 6000, 400]], style: st)
  check("#{st}: every part outward", parts(g).values.all? { |m| m.faces.empty? || Site.volume(m).positive? })
end

# 15. road details on a level straight road along x (lateral = y): edge lines sit on the cambered top, kerbs and
#     footpaths fall to the road
g, f = Site.road(FakeEnts.new, [[0, 0, 0], [20_000, 0, 0]])
cz = ->(y) { 87.5 * (1 - y.abs / 3500.0) }
el = parts(g)['Edge lines']
check("edge lines: #{f['edge_line_m']} m, every point on the camber and at most 3 mm proud", f['edge_line_m'] == 40.0 && el.points.all? { |_, y, z| z >= cz.call(y) - 1e-6 && z <= cz.call(y) + 3 + 1e-6 })
check('centre line dashes follow the crown, never below the road top', parts(g)['Centre line'].points.all? { |_, y, z| z >= cz.call(y) - 1e-6 && z <= cz.call(y) + 3 + 1e-6 })
fp = parts(g)['Footpaths'].points
check('footpaths fall 1 in 40 to the kerb (outer edge 37.5 above the kerb top)', fp.map { |p| p[2].round(3) }.max == 187.5 && fp.select { |_, y, _| y.abs.round == 3650 }.all? { |p| p[2] <= 150 + 1e-6 })
kp = parts(g)['Kerbs'].points.map { |_, y, z| [y.abs.round, z.round] }.uniq
check('kerb top 150, road face battered 25 mm (top from 3525, face up to 125 at 3500)', kp.include?([3525, 150]) && kp.include?([3500, 125]) && !kp.include?([3500, 150]))

# 16. balustrade on a 10 % slope: balusters start inside the bottom rail and end inside the handrail; newels to handrail
g, f = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 1000]], style: 'balustrade', height: 1000)
bz = parts(g)['Balusters'].points.group_by { |x, _, z| (z - 0.1 * x).round }.keys.minmax # z above the run under each point (~)
check("balusters run from inside the bottom rail to inside the handrail: #{bz.inspect}", bz[0].between?(50, 90) && bz[1].between?(975, 1025))
check("sloped balustrade gap #{f['max_clear_gap_mm']} <= 100, under the bottom rail #{f['gap_under_bottom_rail_mm']}", f['max_clear_gap_mm'] <= 100 && f['gap_under_bottom_rail_mm'] == 50)

# 17. pickets have pointed tops 50 under the post height; posts carry caps
g, = Site.fence(FakeEnts.new, [[0, 0, 0], [6000, 0, 0]], style: 'picket')
pz = parts(g)['Pickets'].points.map { |p| p[2].round }.uniq.sort
check("picket points: apex at #{pz.max}, shoulders at #{pz[-2]}", pz.max == 1150 && pz[-2] == 1105)
check('post caps on every post, top at height + 50', parts(g)['Post caps'].points.map { |p| p[2].round }.max == 1250)

# 18. a glass railing round a 90 degree SketchUp arc of radius 1000 or 1500 (6 edges) is all glass, no filler plates
[1000, 1500].each do |r|
  a6 = (0..6).map { |k| a = k * Math::PI / 12; [r * Math.cos(a), r * Math.sin(a), 0] }
  _, f = Site.fence(FakeEnts.new, a6, style: 'glass')
  check("glass round an r #{r} arc: #{f['glass_panels']} panes, #{f['filler_plates']} plates", f['glass_panels'] == 6 && f['filler_plates'].zero?)
end

# 19. wall below ground: 600 x 300 footing, 230 x 300 foundation wall net of piers, piers from the footing, capped
g, f = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 0]], style: 'wall')
check("wall footing #{f['footing_m3']} m3 == 1.8, foundation wall #{f['foundation_wall_m3']} m3 == 0.59", f['footing_m3'] == 1.8 && f['foundation_wall_m3'] == 0.59)
pz = parts(g)['Piers'].points.map { |p| p[2].round }.minmax
check("piers from the footing (#{pz[0]}) to 100 over the wall (#{pz[1]}), capped at #{parts(g)['Pier caps'].points.map { |p| p[2].round }.max}", pz == [-300, 1900] && parts(g)['Pier caps'].points.map { |p| p[2].round }.max == 1960)

# 20. reviewer round 7: a U with 500 mm legs still builds as a wall (narrower footing); a 200 mm wall has no negative
#     quantities; a tight glass arc warns instead of silently turning to steel; newels stop under the handrail
_, f = Site.fence(FakeEnts.new, [[0, 0, 0], [5000, 0, 0], [5000, 500, 0], [0, 500, 0]], style: 'wall')
g, f = Site.fence(FakeEnts.new, [[0, 0, 0], [5000, 0, 0], [5000, 500, 0], [0, 500, 0]], style: 'wall')
check("wall on a U with 500 mm legs builds, footing #{f['footing_width_mm']} wide, piers on #{f['pier_pads']} pads", f['footing_width_mm'] == 300 && f['pier_pads'] == f['piers'] && parts(g)['Pier pads'] && f['footing_note'])
check('200 mm wall refused (shorter than a pier at each end)', raises(/at least 700/) { Site.fence(FakeEnts.new, [[0, 0, 0], [200, 0, 0]], style: 'wall') })
_, f = Site.fence(FakeEnts.new, [[0, 0, 0], [700, 0, 0]], style: 'wall')
check("700 mm wall: quantities #{f.values_at('wall_m2', 'wall_m3', 'foundation_wall_m3').inspect} not negative", f.values_at('wall_m2', 'wall_m3', 'foundation_wall_m3').all? { |v| v >= 0 })
a12 = (0..12).map { |k| a = k * Math::PI / 24; [1000 * Math.cos(a), 1000 * Math.sin(a), 0] }
_, f = Site.fence(FakeEnts.new, a12, style: 'glass')
check("glass on an r 1000 arc of 12 edges: #{f['filler_plates']} plates, warned", f['glass_panels'].zero? && f['warning'].to_s.include?('fewer, longer edges'))
g, = Site.fence(FakeEnts.new, [[0, 0, 0], [3000, 0, 0]], style: 'balustrade')
check('newels stop at the handrail underside', parts(g)['Newels'].points.map { |p| p[2].round }.max == 975)

# 21. gates: every style hangs a framed gate between two gate posts, fence either side, every part outward
%w[balustrade picket glass wall].each do |st|
  g, f = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 0], [10_000, 6000, 600]], style: st, gate_at: 5000, gate_width: 1200)
  ps = parts(g)
  pw = Site::POST[st]
  fx = ps['Gate stiles'].points.map { |x, _, _| x.round }.minmax
  check("#{st} gate: frame, infill and hardware, 10 mm off each post face (#{fx.inspect}), all outward",
        %w[Gate\ stiles Gate\ rails Gate\ infill Gate\ hardware].all? { |k| ps[k] } && fx == [4410, 5590] && f['gate_clear_mm'] == 1200 && f['gate_leaves'] == 1 &&
        ps.values.all? { |m| m.faces.empty? || Site.volume(m).positive? } && pw.positive?)
  inside = ps.reject { |k, _| k.start_with?("Gate") || k.end_with?("caps") }.values.flat_map(&:points).select { |x, y, _| y.abs < 300 && x > 4400 + 1 && x < 5600 - 1 }
  check("#{st} gate: nothing of the fence inside the opening but the caps over the posts (#{inside.size} points)", inside.empty?)
end

# 22. a wide gate gets two leaves meeting in the middle; a closed loop takes a gate mid-side
g, f = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 0], [10_000, 10_000, 0], [0, 10_000, 0]], style: 'wall', closed: true, gate_at: 5000, gate_width: 3600)
check("3.6 m gate in a walled loop: #{f['gate_leaves']} leaves, #{f['piers']} piers", f['gate_leaves'] == 2 && f['piers'] == 17)
st = parts(g)['Gate stiles'].points.map { |x, _, _| x.round }.uniq.sort
check('two leaves 10 mm apart at the middle (stiles end at 4995 and start at 5005)', st.include?(4995) && st.include?(5005) && !st.any? { |x| x > 4995 && x < 5005 })

# 23. a gate on a slope hangs level, 50 mm over the higher end
g, f = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 1000]], style: 'picket', gate_at: 5000, gate_width: 1000)
gz = parts(g)['Gate stiles'].points.map { |p| p[2].round }.minmax
check("sloped gate: level frame from #{gz[0]} to #{gz[1]} (50 over the leaf's higher end, 549), ground gap up to #{f['gate_ground_gap_mm']}", gz == [599, 1649] && f['gate_ground_gap_mm'] == 148)
pk = parts(g)['Pickets'].points.map { |p| (p[2] - 0.1 * p[0]).round }.max
gk = parts(g)['Gate infill'].points.map { |p| p[2].round }.max
check("gate picket tops (#{gk}) at the fence picket height over the ground (#{pk} + 549 = #{pk + 549})", gk == pk + 549)
_, f = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 1000]], style: 'balustrade', gate_at: 5000, gate_width: 3000)
check("3 m balustrade gate on a 10 % slope warns: #{f['gate_ground_gap_mm']} mm under it", f['gate_ground_gap_mm'] > 100 && f['warning'].to_s.include?('100 mm'))

# 24. gate refusals: across a corner, too near the end, a bad width; nothing built
e = FakeEnts.new
check('gate across a corner refused', raises(/straight stretch/) { Site.fence(e, [[0, 0, 0], [10_000, 0, 0], [10_000, 6000, 0]], style: 'picket', gate_at: 10_000) })
check('gate too near the end refused, says how much fence is left', raises(/leaves 0 mm of picket/) { Site.fence(e, [[0, 0, 0], [10_000, 0, 0]], style: 'picket', gate_at: 300) })
check('gate 500 mm wide refused', raises(/600 - 5000/) { Site.fence(e, [[0, 0, 0], [10_000, 0, 0]], style: 'picket', gate_at: 5000, gate_width: 500) })
check('nothing built by a refused gate', e.groups.empty?)

# 25. reviewer round 9: stronger checks
# every separate solid inside every part winds outward (one inside-out solid among many cannot hide in the sum)
def solids(m)
  up = (0...m.points.size).to_a
  find = ->(i) { up[i] == i ? i : (up[i] = find.call(up[i])) }
  m.faces.each { |fc| fc.each_cons(2) { |p, q| up[find.call(p)] = find.call(q) } }
  m.faces.group_by { |fc| find.call(fc[0]) }.values.map do |fs|
    x = ArchitectAI::Procedural::Mesh.new
    m.points.each { |p| x.add_point(p) }
    fs.each { |fc| x.add_face(fc) }
    x
  end
end
bad = []
%w[balustrade picket glass wall].each do |st|
  g, = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 0], [10_000, 6000, 600]], style: st, gate_at: 3000, gate_width: 3000)
  parts(g).each { |nm, m| bad << "#{st} #{nm}" unless solids(m).all? { |x| Site.volume(x).positive? } }
end
check("every separate solid of every part outward, gates included (#{bad.first(3).inspect})", bad.empty?)
# no rail, handrail, coping or wall face spans the gate opening (x 1455 .. 4545 for a 3 m picket gate at 3 m)
g, = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 0]], style: 'wall', gate_at: 3000, gate_width: 3000)
span = parts(g).reject { |k, _| k.start_with?('Gate') }.select { |_, m| m.faces.any? { |fc| xs = fc.map { |i| m.points[i][0] }; xs.min < 1325 && xs.max > 4675 } }.keys
check("no wall, coping or footing face spans the gate opening (#{span.inspect})", span.empty?)
# a gate across the start of a closed loop (the loop starts mid-side)
loop2 = [[5000, 0, 0], [10_000, 0, 0], [10_000, 10_000, 0], [0, 10_000, 0], [0, 0, 0]]
g, f = Site.fence(FakeEnts.new, loop2, style: 'picket', closed: true, gate_at: 39_500, gate_width: 2000)
gx = parts(g)['Gate stiles'].points.map { |x, _, _| x.round }.minmax
check("gate across a loop's start: stiles #{gx.inspect} either side of x 4500, posts #{f['posts']} == 20", gx == [3510, 5490] && f['posts'] == 20 && f['gate_centre_mm'] == [4500, 0, 0])
# glass gate: no middle rail through the pane; a two-leaf gate has a drop bolt into the ground
g, = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 0]], style: 'glass', gate_at: 5000, gate_width: 1200)
check('glass gate has two rails, none through the pane', parts(g)['Gate rails'].points.map { |p| p[2].round }.uniq.sort == [50, 100, 950, 1000])
g, = Site.fence(FakeEnts.new, [[0, 0, 0], [10_000, 0, 0]], style: 'picket', gate_at: 5000, gate_width: 3000)
check('two-leaf gate: hinges, latch and a drop bolt reaching 50 into the ground', parts(g)['Gate hardware'].points.map { |p| p[2].round }.min == -50)
# warnings from both pieces beside a gate are kept
check('combine keeps the warnings of both pieces', Site.combine([{ 'warning' => 'a' }, { 'warning' => 'b' }])['warning'] == 'a; b')

puts $fails.zero? ? 'ALL PASS' : "#{$fails} FAILED"
exit($fails.zero? ? 0 : 1)
