# Plain-Ruby check of the PowerPoint writer in extension/architect_ai/deck.rb (Deck.pptx, Deck.zip, Deck.picture).
# Writes decks to a temp folder, reads the ZIP back with its own parser, checks every part is there and named in the
# content types, and that pictures keep their proportions. Then, when python-pptx is importable by the Python given in
# ARCHITECT_AI_PPTX_PYTHON (a scratch venv, not a project dependency), the decks are reopened by it; with
# ARCHITECT_AI_CHECK_POWERPOINT=1, by PowerPoint too (hidden, read only), only when PowerPoint is not already running: it
# refused a deck python-pptx accepted (a bare normalViewPr), so it is the reader that counts.
# Run: ruby tools/test_deck.rb
require 'tmpdir'
require 'zlib'
require 'rexml/document'
load File.join(__dir__, '..', 'extension', 'architect_ai', 'deck.rb')
D = ArchitectAI::Deck
$n = 0
$fails = 0
def ok(name, got, want)
  $n += 1
  return puts("PASS #{name}") if got == want

  $fails += 1
  puts "FAIL #{name}: got #{got.inspect}, want #{want.inspect}"
end

# a plain RGB PNG of w x h
def png(w, h, rgb = [200, 180, 160])
  row = "\x00".b + (rgb.pack('C3') * w)
  chunk = ->(t, d) { [d.bytesize].pack('N') + t + d + [Zlib.crc32(t + d)].pack('N') }
  "\x89PNG\r\n\x1A\n".b + chunk.('IHDR', [w, h, 8, 2, 0, 0, 0].pack('NNCCCCC')) + chunk.('IDAT', Zlib::Deflate.deflate(row * h)) + chunk.('IEND', '')
end

# the entries of a ZIP, read from its central directory: {name => bytes}
$methods = {}
def unzip(b)
  eocd = b.rindex([0x06054b50].pack('V'))
  count, size, start = b.byteslice(eocd + 10, 10).unpack('vVV')
  out = {}
  at = start
  count.times do
    method, _t, _d, crc, csize, usize, nlen, xlen, clen = b.byteslice(at + 10, 24).unpack('vvvVVVvvv')
    off = b.byteslice(at + 42, 4).unpack1('V')
    name = b.byteslice(at + 46, nlen)
    lnlen, lxlen = b.byteslice(off + 26, 4).unpack('vv')
    data = b.byteslice(off + 30 + lnlen + lxlen, csize)
    data = Zlib::Inflate.new(-Zlib::MAX_WBITS).inflate(data) if method == 8
    raise "#{name}: size #{data.bytesize} != #{usize}" unless data.bytesize == usize
    raise "#{name}: crc" unless Zlib.crc32(data) == crc

    out[name] = data
    $methods[name] = method
    at += 46 + nlen + xlen + clen
  end
  raise 'central directory size' unless at - start == size

  out
end

Dir.mktmpdir('aai_deck') do |tmp|
  wide = File.join(tmp, 'wide sheet.png')
  tall = File.join(tmp, 'tall.png')
  File.binwrite(wide, png(1600, 900))
  File.binwrite(tall, png(300, 900, [40, 60, 80]))
  jpg = File.join(__dir__, '..', 'extension', 'architect_ai', 'textures', 'suede_nap.jpg')
  ok 'a PNG is read with its size', D.picture(wide).values_at(:ext, :w, :h), ['png', 1600, 900]
  pj = D.picture(jpg)
  ok 'a JPEG is read with its size', [pj[:ext], pj[:w] > 0, pj[:h] > 0], ['jpeg', true, true]
  ok 'anything else is refused in words', (begin; D.picture(__FILE__); rescue ArgumentError => e; e.message; end).include?('not a PNG or JPEG'), true

  deck = File.join(tmp, 'out', 'Villa & Sons_deck.pptx')
  slides = [{ cover: true, title: 'Villa & Sons <test>', sub: "Living · Study\n\nDrawings", image: wide },
            { title: 'LIVING — ROOM DRAWINGS', sub: 'Ground · 27 m²', image: wide },
            { title: 'STUDY — ELEVATIONS', image: tall },
            { title: 'RENDER', image: jpg },
            { title: 'A SLIDE WITH NO PICTURE' }]
  r = D.pptx(deck, slides, title: 'Villa & Sons <test>', footer: 'Villa & Sons   ·   ARCHITECT AI')
  ok 'five slides written where asked, no part file left behind', [r, File.file?(deck), Dir.glob(File.join(tmp, 'out', '*.part'))], [{ slides: 5, path: deck }, true, []]
  z = unzip(File.binread(deck))
  ok 'the content types come first', z.keys.first, '[Content_Types].xml'
  need = %w[_rels/.rels ppt/presentation.xml ppt/_rels/presentation.xml.rels ppt/slideMasters/slideMaster1.xml ppt/slideLayouts/slideLayout1.xml ppt/theme/theme1.xml
            docProps/core.xml docProps/app.xml] + (1..5).map { |i| "ppt/slides/slide#{i}.xml" }
  ok 'every part is in the package', need - z.keys, []
  ok 'the cover and the next slide share one picture: three pictures stored, the JPEG as image/jpeg', z.keys.grep(%r{\Appt/media/}).sort, %w[ppt/media/image1.png ppt/media/image2.png ppt/media/image3.jpeg]
  ok 'pictures are stored as they are (already packed), the XML deflated', [$methods['ppt/media/image3.jpeg'], $methods['ppt/slides/slide1.xml']], [0, 8]
  ct = z['[Content_Types].xml']
  ok 'every slide is named in the content types', (1..5).all? { |i| ct.include?("/ppt/slides/slide#{i}.xml") }, true
  bad = z.select { |k, _| k.end_with?('.xml', '.rels') }.filter_map do |k, v|
    REXML::Document.new(v.force_encoding('utf-8'))
    nil
  rescue REXML::ParseException => e
    "#{k}: #{e.message.lines.first}"
  end
  ok 'every XML part parses (the & and < of the title escaped)', bad, []
  ok 'the title is in the deck as text', z['ppt/slides/slide1.xml'].force_encoding('utf-8').include?('Villa &amp; Sons &lt;test&gt;'), true
  rels = z['ppt/slides/_rels/slide5.xml.rels']
  ok 'a slide with no picture has no picture relation', rels.include?('/image'), false
  s3 = z['ppt/slides/slide3.xml']
  ext = s3.match(/<p:pic>.*?<a:ext cx="(\d+)" cy="(\d+)"/m).captures.map(&:to_i)
  ok 'a tall picture keeps its proportions (1 : 3)', (ext[1].to_f / ext[0]).round(2), 3.0
  ok 'the stored size is 16:9', z['ppt/presentation.xml'][/<p:sldSz cx="(\d+)" cy="(\d+)"/].scan(/\d+/).map(&:to_i), [12_192_000, 6_858_000]
  ok 'an empty deck is refused', (begin; D.pptx(File.join(tmp, 'x.pptx'), []); rescue ArgumentError => e; e.message; end), 'a deck needs at least one slide'

  odd = [{ title: "Caf\xE9 lounge".b.force_encoding('Windows-1252'), sub: "Ground \xC2\xB7 27 m\xC2\xB2".b.force_encoding('IBM437'), image: wide }]
  D.pptx(File.join(tmp, 'odd.pptx'), odd, footer: "Caf\xC3\xA9 \xC2\xB7 ARCHITECT AI".b.force_encoding('IBM437'))
  x = unzip(File.binread(File.join(tmp, 'odd.pptx')))['ppt/slides/slide1.xml'].force_encoding('utf-8')
  ok 'text in another encoding is written as UTF-8 (a Windows-1252 name, UTF-8 bytes a console labelled otherwise)', [x.valid_encoding?, x.include?('Café lounge'), x.include?('Ground · 27 m²'), x.include?('Café · ARCHITECT AI')], [true, true, true, true]

  # ---- the review's cases (2026-12-10)
  edge = File.join(tmp, 'edge.pptx')
  D.pptx(edge, [{ title: '' }, { title: "\n" }, { title: "line one\r\nline two", sub: "bad ￿ char ￾ and \u0007 bell" }, { cover: true, title: 'cover, no picture, no sub' },
                { title: 'L' * 300, sub: 'S' * 400 }], footer: 'F' * 300)
  e = unzip(File.binread(edge))
  bad = e.select { |k, _| k.end_with?('.xml') }.filter_map do |k, v|
    REXML::Document.new(v.force_encoding('utf-8'))
    nil
  rescue REXML::ParseException => x
    "#{k}: #{x.message.lines.first}"
  end
  ok 'empty, blank, CR LF, U+FFFF and bell texts all make valid XML', bad, []
  ok 'every text body has a paragraph, even an empty title', (1..5).all? { |i| e["ppt/slides/slide#{i}.xml"].scan('<p:txBody>').size == e["ppt/slides/slide#{i}.xml"].scan(/<p:txBody>.*?<a:p>/m).size }, true
  ok 'no CR and no U+FFFF in the text', [e['ppt/slides/slide3.xml'].include?("\r"), e['ppt/slides/slide3.xml'].force_encoding('utf-8').include?("￿")], [false, false]
  ok 'a 300-letter title is cut to the slide with an ellipsis', e['ppt/slides/slide5.xml'].force_encoding('utf-8')[%r{<a:t>(L+…)</a:t>}, 1]&.length, 80
  broken = File.join(tmp, 'broken.png')
  File.binwrite(broken, "\x89PNG\r\n\x1A\n".b + "\x00" * 8)
  zero = File.join(tmp, 'zero.png')
  File.binwrite(zero, png(1, 1).sub([1, 1].pack('NN'), [0, 0].pack('NN')))
  webp = File.join(tmp, 'render.webp')
  File.binwrite(webp, 'RIFF....WEBPVP8 ')
  said = [broken, zero, webp].map { |f| begin; D.picture(f); 'read'; rescue ArgumentError => x; x.message; end }
  ok 'a broken PNG, a PNG of no size and a WebP are refused in words, not crashes', said,
     ['broken.png: a broken PNG (no size)', 'zero.png: a PNG of no size (0 x 0)', 'render.webp is not a PNG or JPEG picture']
  held = File.join(tmp, 'held.pptx')
  D.pptx(held, [{ title: 'first' }])
  got = File.open(held, 'rb') { D.pptx(held, [{ title: 'second' }]) } # Windows will not replace a file that is open
  ok 'a deck open elsewhere is left as it is: the new one is saved beside it as (2)', [got[:path].end_with?('held (2).pptx'), unzip(File.binread(held))['ppt/slides/slide1.xml'].include?('first'), Dir.glob(File.join(tmp, '*.part'))], [true, true, []]
  big = File.join(tmp, 'big.pptx')
  pics = [wide, tall, jpg]
  n = D.pptx(big, (1..60).map { |i| { title: "SLIDE #{i}", image: pics[i % 3] } })[:slides]
  ok 'sixty slides of mixed PNG and JPEG: three pictures stored once each', [n, unzip(File.binread(big)).keys.grep(%r{\Appt/media/}).size], [60, 3]

  py = ENV['ARCHITECT_AI_PPTX_PYTHON'].to_s
  if !py.empty? && File.file?(py)
    script = File.join(tmp, 'read.py')
    File.write(script, <<~PY)
      import sys
      from pptx import Presentation
      from pptx.util import Emu
      p = Presentation(sys.argv[1])
      pics = [sum(1 for s in sl.shapes if s.shape_type == 13) for sl in p.slides]
      texts = [" | ".join(s.text_frame.text for s in sl.shapes if s.has_text_frame) for sl in p.slides]
      print(len(p.slides), p.slide_width, p.slide_height, pics, texts[1], p.core_properties.title)
    PY
    out = IO.popen({ 'PYTHONIOENCODING' => 'utf-8' }, [py, script, deck], err: %i[child out], &:read).force_encoding('utf-8').strip
    ok 'python-pptx reopens the deck: 5 slides, 16:9, pictures where they were put, the texts and the title',
       out, '5 12192000 6858000 [1, 1, 1, 1, 0] LIVING — ROOM DRAWINGS | Ground · 27 m² | Villa & Sons   ·   ARCHITECT AI   ·   2 / 5 Villa & Sons <test>'
  else
    puts 'SKIP python-pptx reader: set ARCHITECT_AI_PPTX_PYTHON to a Python with python-pptx'
  end
  if ENV['ARCHITECT_AI_CHECK_POWERPOINT'] == '1'
    if `tasklist /FI "IMAGENAME eq POWERPNT.EXE" 2>NUL`.include?('POWERPNT')
      puts 'SKIP PowerPoint: it is open (the owner is using it: never touched)'
    else
      ps = File.join(tmp, 'open.ps1')
      File.write(ps, <<~PS)
        param([string]$f)
        $p = New-Object -ComObject PowerPoint.Application
        try { $d = $p.Presentations.Open($f, -1, 0, 0); 'slides ' + $d.Slides.Count; $d.Close() } catch { 'PowerPoint: ' + $_.Exception.Message } finally { $p.Quit() }
      PS
      { deck => 5, File.join(tmp, 'odd.pptx') => 1, File.join(tmp, 'edge.pptx') => 5, File.join(tmp, 'big.pptx') => 60 }.each do |f, want|
        out = IO.popen(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ps, '-f', f.tr('/', '\\')], err: %i[child out], &:read).to_s.strip
        ok "PowerPoint opens #{File.basename(f)}: #{want} slides", out, "slides #{want}"
      end
    end
  end
end
puts "#{$n - $fails}/#{$n} passed"
exit($fails.zero? ? 0 : 1)
