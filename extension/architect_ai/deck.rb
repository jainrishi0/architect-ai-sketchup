# frozen_string_literal: true

require 'zlib'
require 'fileutils'

module ArchitectAI
  # A PowerPoint deck of the project (present_deck): a cover, the house views, and each room's drawing sheet and its
  # elevations-and-views board, one picture a slide, 16:9. Written here with Ruby's own zlib, no other program or gem:
  # the PPTX writer (Deck.pptx) is plain Ruby, checked without SketchUp by tools/test_deck.rb, and every deck it makes is
  # reopened there by python-pptx (and by PowerPoint itself when it is installed and not in use).
  module Deck
    W = 12_192_000 # slide size in EMU (13.333 x 7.5 in)
    H = 6_858_000
    MM = 36_000 # EMU in a millimetre
    NS = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" ' \
         'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ' \
         'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
    REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    CT = 'application/vnd.openxmlformats-officedocument.presentationml'
    XML = %(<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n)

    # ---- the writer (plain Ruby) ----------------------------------------------------------------------------------
    # slides: [{ title:, sub: (optional), image: path of a PNG or JPEG (optional), pic: Deck.picture of it (optional, read
    # once by the caller), cover: true (optional) }]. Writes path, or "<name> (2).pptx" and on when path is open in
    # PowerPoint (Windows will not replace it); returns { slides:, path: }. Raises on a picture it cannot read.
    def self.pptx(path, slides, title: 'ARCHITECT AI', footer: nil)
      raise ArgumentError, 'a deck needs at least one slide' if slides.empty?

      media = {} # a picture used twice (the cover's) is stored once: path => [number, picture]
      parts = []
      slides.each_with_index do |s, i|
        img = s[:pic] || (s[:image] && picture(s[:image]))
        m = img && (media[s[:image] || img.object_id] ||= [media.size + 1, img])
        parts << ["ppt/slides/slide#{i + 1}.xml", slide_xml(s, m, footer, i + 1, slides.size)]
        rels = [rel(1, 'slideLayout', '../slideLayouts/slideLayout1.xml')]
        rels << rel(2, 'image', "../media/image#{m[0]}.#{img[:ext]}") if m
        parts << ["ppt/slides/_rels/slide#{i + 1}.xml.rels", rels_xml(rels)]
      end
      media.each_value { |k, m| parts << ["ppt/media/image#{k}.#{m[:ext]}", m[:bytes]] }
      n = slides.size
      head = [['[Content_Types].xml', content_types(n)],
              ['_rels/.rels', rels_xml([%(<Relationship Id="rId1" Type="#{REL}/officeDocument" Target="ppt/presentation.xml"/>),
                                       %(<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>),
                                       %(<Relationship Id="rId3" Type="#{REL}/extended-properties" Target="docProps/app.xml"/>)])],
              ['docProps/core.xml', core_xml(title)],
              ['docProps/app.xml', %(#{XML}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>ARCHITECT AI</Application><Slides>#{n}</Slides></Properties>)],
              ['ppt/presentation.xml', presentation_xml(n)],
              ['ppt/_rels/presentation.xml.rels', rels_xml([rel(1, 'slideMaster', 'slideMasters/slideMaster1.xml'), rel(2, 'theme', 'theme/theme1.xml'),
                                                            rel(3, 'presProps', 'presProps.xml'), rel(4, 'viewProps', 'viewProps.xml'),
                                                            rel(5, 'tableStyles', 'tableStyles.xml')] + (1..n).map { |i| rel(5 + i, 'slide', "slides/slide#{i}.xml") })],
              ['ppt/presProps.xml', %(#{XML}<p:presentationPr #{NS}/>)],
              ['ppt/viewProps.xml', %(#{XML}<p:viewPr #{NS}><p:gridSpacing cx="76200" cy="76200"/></p:viewPr>)], # (a normalViewPr needs its two restored sizes: PowerPoint refuses it bare)
              ['ppt/tableStyles.xml', %(#{XML}<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>)],
              ['ppt/slideMasters/slideMaster1.xml', master_xml],
              ['ppt/slideMasters/_rels/slideMaster1.xml.rels', rels_xml([rel(1, 'slideLayout', '../slideLayouts/slideLayout1.xml'), rel(2, 'theme', '../theme/theme1.xml')])],
              ['ppt/slideLayouts/slideLayout1.xml', %(#{XML}<p:sldLayout #{NS} type="blank" preserve="1"><p:cSld name="Blank">#{tree('')}</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>)],
              ['ppt/slideLayouts/_rels/slideLayout1.xml.rels', rels_xml([rel(1, 'slideMaster', '../slideMasters/slideMaster1.xml')])],
              ['ppt/theme/theme1.xml', theme_xml]]
      FileUtils.mkdir_p(File.dirname(path))
      tmp = "#{path}.part"
      File.binwrite(tmp, zip(head + parts))
      (1..9).each do |k|
        to = k == 1 ? path : path.sub(/(\.pptx)?\z/i, " (#{k}).pptx")
        begin
          File.rename(tmp, to)
          return { slides: n, path: to }
        rescue Errno::EACCES, Errno::EBUSY # open in PowerPoint: that deck stays as it is, this one gets the next name
          next
        end
      end
      raise "#{File.basename(path)} and nine more of its names are open or locked: close them in PowerPoint and make the deck again"
    ensure
      File.delete(tmp) if tmp && File.file?(tmp)
    end

    # a PNG's or JPEG's bytes and pixel size, from the file itself; anything else, or a broken one, refused in words
    def self.picture(file)
      b = File.binread(file)
      name = File.basename(file)
      if b.start_with?("\x89PNG".b)
        raise ArgumentError, "#{name}: a broken PNG (no size)" unless b.bytesize >= 24 && b.byteslice(12, 4) == 'IHDR'

        w, h = b.byteslice(16, 8).unpack('NN')
        raise ArgumentError, "#{name}: a PNG of no size (#{w} x #{h})" unless w.positive? && h.positive?

        return { bytes: b, ext: 'png', w: w, h: h }
      end
      raise ArgumentError, "#{name} is not a PNG or JPEG picture" unless b.start_with?("\xFF\xD8".b)

      i = 2
      turn = [0, false]
      while i + 9 < b.bytesize
        i += 1 while b.getbyte(i) != 0xFF && i < b.bytesize
        i += 1 while b.getbyte(i) == 0xFF && i < b.bytesize
        m = b.getbyte(i)
        len = b.byteslice(i + 1, 2).to_s.unpack1('n').to_i
        turn = exif_turn(b.byteslice(i + 3, len - 2).to_s) || turn if m == 0xE1 && len > 2 # APP1: a camera's EXIF, how to stand it up (an XMP APP1 after it keeps it)
        if (0xC0..0xCF).cover?(m) && ![0xC4, 0xC8, 0xCC].include?(m) # a start of frame: the size
          h, w = b.byteslice(i + 4, 4).to_s.unpack('nn')
          raise ArgumentError, "#{name}: a JPEG of no size" unless w.to_i.positive? && h.to_i.positive?

          return { bytes: b, ext: 'jpeg', w: w, h: h, rot: turn[0], flip: turn[1] }
        end
        i += 1 + len
      end
      raise ArgumentError, "#{name}: no size found in the JPEG"
    end

    # EXIF orientation (tag 0x0112) to [degrees clockwise, mirrored]: the turn PowerPoint gives the stored pixels so a
    # phone photo saved sideways stands up as the camera saw it (a mirror applies before the turn, as DrawingML does)
    TURNS = { 1 => [0, false], 2 => [0, true], 3 => [180, false], 4 => [180, true], 5 => [270, true], 6 => [90, false],
              7 => [90, true], 8 => [270, false] }.freeze

    def self.exif_turn(seg)
      return nil unless seg.start_with?("Exif\0\0".b) && seg.bytesize >= 14 # not EXIF (XMP): says nothing about the turn

      t = seg.byteslice(6..)
      le = t.start_with?('II')
      u16 = ->(o) { t.byteslice(o, 2).to_s.unpack1(le ? 'v' : 'n') }
      u32 = ->(o) { t.byteslice(o, 4).to_s.unpack1(le ? 'V' : 'N') }
      ifd = u32.call(4).to_i
      (u16.call(ifd) || 0).times do |k|
        e = ifd + 2 + (12 * k)
        return TURNS[u16.call(e + 8)] || [0, false] if u16.call(e) == 0x0112
      end
      [0, false]
    rescue StandardError # a broken EXIF block: the pixels as stored
      [0, false]
    end

    # a picture placed to fit the box as it is shown (turned a quarter: its width and height swap), proportions kept
    def self.place(id, img, bx, by, bw, bh, name)
      p = img[1]
      rot = p[:rot].to_i
      side = [90, 270].include?(rot)
      x, y, w, h = fit(side ? p[:h] : p[:w], side ? p[:w] : p[:h], bx, by, bw, bh)
      return pic(id, img[0], x, y, w, h, name, rot: rot, flip: p[:flip]) unless side

      # the frame is laid out unturned (width and height swapped back) and turned about its centre onto the shown box
      pic(id, img[0], x + ((w - h) / 2.0), y + ((h - w) / 2.0), h, w, name, rot: rot, flip: p[:flip])
    end

    # any text as UTF-8: bytes that already are UTF-8 kept (a console labels them otherwise), anything else converted
    def self.utf8(s)
      s = s.to_s
      return s if s.encoding == Encoding::UTF_8 && s.valid_encoding?

      t = s.dup.force_encoding(Encoding::UTF_8)
      t.valid_encoding? ? t : s.encode(Encoding::UTF_8, invalid: :replace, undef: :replace)
    end

    def self.esc(s) = utf8(s).gsub('&', '&amp;').gsub('<', '&lt;').gsub('>', '&gt;').gsub('"', '&quot;').gsub(/[\x00-\x08\x0B\x0C\x0E-\x1F\uFFFE\uFFFF]/, '') # (characters XML may not hold)
    def self.rel(i, type, target) = %(<Relationship Id="rId#{i}" Type="#{REL}/#{type}" Target="#{target}"/>)
    def self.rels_xml(list) = %(#{XML}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">#{list.join}</Relationships>)

    def self.tree(inner)
      '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>' \
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>' \
        "#{inner}</p:spTree>"
    end

    def self.text_box(id, x, y, w, h, text, size:, bold: false, color: '161616', anchor: 't', spacing: 0)
      %(<p:sp><p:nvSpPr><p:cNvPr id="#{id}" name="Text #{id}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>) +
        %(<p:spPr><a:xfrm><a:off x="#{x.round}" y="#{y.round}"/><a:ext cx="#{w.round}" cy="#{h.round}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>) +
        %(<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="#{anchor}"><a:normAutofit/></a:bodyPr><a:lstStyle/>) +
        (utf8(text).delete("\r").split("\n").then { |l| l.empty? ? [''] : l }).map do |line| # (a text body needs a paragraph, even an empty one)
          %(<a:p><a:r><a:rPr lang="en-GB" sz="#{(size * 100).round}" b="#{bold ? 1 : 0}" spc="#{spacing}" dirty="0"><a:solidFill><a:srgbClr val="#{color}"/></a:solidFill>) +
            %(<a:latin typeface="Arial"/></a:rPr><a:t>#{esc(line)}</a:t></a:r></a:p>)
        end.join + '</p:txBody></p:sp>'
    end

    def self.rule(id, x, y, w, color = 'C8C8C8')
      %(<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="#{id}" name="Rule #{id}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr><p:spPr><a:xfrm><a:off x="#{x.round}" y="#{y.round}"/><a:ext cx="#{w.round}" cy="0"/></a:xfrm>) +
        %(<a:prstGeom prst="line"><a:avLst/></a:prstGeom><a:ln w="9525"><a:solidFill><a:srgbClr val="#{color}"/></a:solidFill></a:ln></p:spPr></p:cxnSp>)
    end

    # where a picture of w x h pixels fits in the box, its proportions kept, centred
    def self.fit(w, h, bx, by, bw, bh)
      k = [bw / w.to_f, bh / h.to_f].min
      [bx + ((bw - (w * k)) / 2), by + ((bh - (h * k)) / 2), w * k, h * k]
    end

    def self.cut(s, n) = (t = utf8(s)).length > n ? "#{t[0, n - 1].rstrip}…" : t

    def self.slide_xml(s, img, footer, page, pages)
      s = s.merge(title: cut(s[:title], s[:cover] ? 60 : 80), sub: s[:sub] && (s[:cover] ? s[:sub] : cut(s[:sub], 160)))
      footer = footer && cut(footer, 140)
      m = 12 * MM
      body = +''
      if s[:cover]
        tx = img ? W * 0.42 : W - (2 * m)
        body << text_box(2, m, H * 0.30, tx - m, 30 * MM, s[:title], size: 36, bold: true, anchor: 'b')
        body << rule(3, m, (H * 0.30) + (33 * MM), 60 * MM, '161616')
        body << text_box(4, m, (H * 0.30) + (37 * MM), tx - m, 60 * MM, s[:sub], size: 12, color: '555555')
        if img
          body << place(5, img, W * 0.46, m, (W * 0.54) - m, H - (2 * m), s[:title])
        end
      else
        body << text_box(2, m, 8 * MM, W - (2 * m), 11 * MM, s[:title], size: 20, bold: true, anchor: 'b', spacing: 40)
        body << text_box(3, m, 20 * MM, W - (2 * m), 6 * MM, s[:sub], size: 10, color: '666666') if s[:sub]
        body << rule(4, m, 28 * MM, W - (2 * m))
        if img
          body << place(5, img, m, 31 * MM, W - (2 * m), H - (31 * MM) - (14 * MM), s[:title])
        end
      end
      foot = [footer && utf8(footer), "#{page} / #{pages}"].compact.join('   ·   ')
      body << text_box(9, m, H - (9 * MM), W - (2 * m), 5 * MM, foot, size: 8, color: '888888')
      %(#{XML}<p:sld #{NS}><p:cSld>#{tree(body)}</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>)
    end

    def self.pic(id, _n, x, y, w, h, name, rot: 0, flip: false)
      turn = (rot.to_i.zero? ? '' : %( rot="#{rot.to_i * 60_000}")) + (flip ? ' flipH="1"' : '')
      %(<p:pic><p:nvPicPr><p:cNvPr id="#{id}" name="Picture #{id}" descr="#{esc(name)}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>) +
        %(<p:blipFill><a:blip r:embed="rId2"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>) +
        %(<p:spPr><a:xfrm#{turn}><a:off x="#{x.round}" y="#{y.round}"/><a:ext cx="#{w.round}" cy="#{h.round}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>)
    end

    def self.content_types(n)
      o = ->(part, type) { %(<Override PartName="/#{part}" ContentType="#{type}"/>) }
      %(#{XML}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">) +
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>' \
        '<Default Extension="png" ContentType="image/png"/><Default Extension="jpeg" ContentType="image/jpeg"/>' +
        o.call('ppt/presentation.xml', "#{CT}.presentation.main+xml") + o.call('ppt/slideMasters/slideMaster1.xml', "#{CT}.slideMaster+xml") +
        o.call('ppt/slideLayouts/slideLayout1.xml', "#{CT}.slideLayout+xml") + o.call('ppt/theme/theme1.xml', 'application/vnd.openxmlformats-officedocument.theme+xml') +
        o.call('ppt/presProps.xml', "#{CT}.presProps+xml") + o.call('ppt/viewProps.xml', "#{CT}.viewProps+xml") + o.call('ppt/tableStyles.xml', "#{CT}.tableStyles+xml") +
        o.call('docProps/core.xml', 'application/vnd.openxmlformats-package.core-properties+xml') +
        o.call('docProps/app.xml', 'application/vnd.openxmlformats-officedocument.extended-properties+xml') +
        (1..n).map { |i| o.call("ppt/slides/slide#{i}.xml", "#{CT}.slide+xml") }.join + '</Types>'
    end

    def self.core_xml(title)
      %(#{XML}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" ) +
        %(xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>#{esc(title)}</dc:title><dc:creator>ARCHITECT AI</dc:creator>) +
        %(<dcterms:created xsi:type="dcterms:W3CDTF">#{Time.now.utc.strftime('%Y-%m-%dT%H:%M:%SZ')}</dcterms:created></cp:coreProperties>)
    end

    def self.presentation_xml(n)
      %(#{XML}<p:presentation #{NS} saveSubsetFonts="1"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>) +
        %(<p:sldIdLst>#{(1..n).map { |i| %(<p:sldId id="#{255 + i}" r:id="rId#{5 + i}"/>) }.join}</p:sldIdLst>) +
        %(<p:sldSz cx="#{W}" cy="#{H}"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>)
    end

    def self.master_xml
      %(#{XML}<p:sldMaster #{NS}><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>#{tree('')}</p:cSld>) +
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>' \
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'
    end

    def self.theme_xml
      c = ->(n, v) { %(<a:#{n}><a:srgbClr val="#{v}"/></a:#{n}>) }
      fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
      font = '<a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/>'
      %(#{XML}<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="ARCHITECT AI"><a:themeElements><a:clrScheme name="ARCHITECT AI">) +
        c.call('dk1', '161616') + c.call('lt1', 'FFFFFF') + c.call('dk2', '3A3A3A') + c.call('lt2', 'F2F0EC') + c.call('accent1', '8A6E52') + c.call('accent2', '5F6B5A') +
        c.call('accent3', 'B59A6A') + c.call('accent4', '6E7A86') + c.call('accent5', 'A35D45') + c.call('accent6', '4F5B66') + c.call('hlink', '3A5A78') + c.call('folHlink', '6A5A78') +
        %(</a:clrScheme><a:fontScheme name="ARCHITECT AI"><a:majorFont>#{font}</a:majorFont><a:minorFont>#{font}</a:minorFont></a:fontScheme>) +
        %(<a:fmtScheme name="ARCHITECT AI"><a:fillStyleLst>#{fill * 3}</a:fillStyleLst>) +
        %(<a:lnStyleLst>#{%(<a:ln w="6350">#{fill}</a:ln>) * 3}</a:lnStyleLst>) +
        %(<a:effectStyleLst>#{'<a:effectStyle><a:effectLst/></a:effectStyle>' * 3}</a:effectStyleLst><a:bgFillStyleLst>#{fill * 3}</a:bgFillStyleLst></a:fmtScheme>) +
        '</a:themeElements></a:theme>'
    end

    # A ZIP archive (deflated where that is smaller) of [[name, bytes], ...], in order.
    def self.zip(entries)
      out = String.new(encoding: Encoding::BINARY)
      dir = String.new(encoding: Encoding::BINARY)
      entries.each do |name, data|
        data = data.b
        name = name.b
        crc = Zlib.crc32(data)
        # shortcut: no ZIP64, so a deck stops at 4 GB and 65535 parts (refused, never written wrong); far past any deck of drawings
        raise ArgumentError, 'the deck is larger than 4 GB: make it in parts' if data.bytesize >= 0xFFFFFFFF || out.bytesize >= 0xFFFFFFFF
        raise ArgumentError, 'the deck has more than 65535 parts' if entries.size > 65_535

        packed = name.start_with?('ppt/media/') ? data : Zlib::Deflate.new(Zlib::BEST_COMPRESSION, -Zlib::MAX_WBITS).then { |z| z.deflate(data, Zlib::FINISH).tap { z.close } }
        method = 8
        if packed.bytesize >= data.bytesize # stored as it is (pictures are packed already)
          packed = data
          method = 0
        end
        at = out.bytesize
        out << [0x04034b50, 20, 0, method, 0, 0x21, crc, packed.bytesize, data.bytesize, name.bytesize, 0].pack('VvvvvvVVVvv') << name << packed
        dir << [0x02014b50, 20, 20, 0, method, 0, 0x21, crc, packed.bytesize, data.bytesize, name.bytesize, 0, 0, 0, 0, 0, at].pack('VvvvvvvVVVvvvvvVV') << name
      end
      start = out.bytesize
      raise ArgumentError, 'the deck is larger than 4 GB: make it in parts' if start + dir.bytesize >= 0xFFFFFFFF

      out << dir << [0x06054b50, 0, 0, entries.size, entries.size, dir.bytesize, start, 0].pack('VvvvvVVv')
    end

    # ---- the action (in SketchUp) ----------------------------------------------------------------------------------
    # present_deck: rooms (ids or names; default the main rooms), sheets (default true: each room's A1 drawing sheet),
    # boards (default true: its elevations-and-views board), views (default true: plan and dollhouse of the house),
    # images (more pictures, a slide each: renders), dir, background (default true: a step a timer tick, so SketchUp
    # answers between the views, sheets and boards; the panel shows it as a job with Cancel). A room that cannot be drawn
    # is left out and named.
    JOB_ID = 'deck'

    def self.running? = !@job.nil?

    # asks the deck being made to stop after the step in hand; false when no deck is being made (or id is another job's)
    def self.cancel(id = JOB_ID)
      return false unless @job && id.to_s == JOB_ID

      @job[:cancel] = true
    end

    # runs the steps in turn, the next one a tick later (tick: how a step is put off; a test runs it at once), then
    # finish.call(error or nil). cancelled: nil to go on, true or a reason to stop before the next step. Anything a step
    # or the tick raises ends the run with its message, so a run never stops without finish.
    def self.drive(steps, finish, tick: ->(blk) { UI.start_timer(0.05, false) { blk.call } }, cancelled: -> { false })
      go = lambda do |i|
        why = cancelled.call
        return finish.call(why.is_a?(String) ? why : 'Cancelled') if why
        return finish.call(nil) if i >= steps.size

        begin
          steps[i].call
          tick.call(-> { go.call(i + 1) })
        rescue Exception => e # rubocop:disable Lint/RescueException (a timer's exception would otherwise leave the deck running forever)
          finish.call(e.message)
        end
      end
      go.call(0)
    end

    def self.present_deck(args, &done)
      raise 'A deck is already being made: wait for it, or cancel it in the panel' if @job

      Present.house!
      DrawingsAI.fresh!
      rooms = Present.pick_rooms(args)
      dir = Present.out_dir(args, 'deck')
      model = Sketchup.active_model
      title = (model.title.to_s.empty? ? 'Untitled project' : model.title)
      want = ->(k) { args[k] != false && args[k].to_s != 'false' }
      bg = want.call('background')
      slides = []
      skipped = []
      total = rooms.size * ((want.call('sheets') ? 1 : 0) + (want.call('boards') ? 1 : 0)) + (want.call('views') ? 1 : 0)
      job = { id: JOB_ID, label: "Deck: #{title}", cancel: false, n: 0 }
      busy = lambda do |what|
        job[:n] += 1
        Sketchup.status_text = "ARCHITECT AI deck: #{what} (#{job[:n]} of #{total})#{bg ? '' : '; SketchUp is busy until the deck is made'}"
        Panel.job_update(job, 'status' => 'running', 'progress' => (job[:n] - 1).to_f / [total, 1].max, 'message' => what) if bg && defined?(Panel)
      end
      run = lambda do |what| # an action of its own, answered before it returns: [ok, text, data]
        got = nil
        what.call(proc { |ok, text, data| got = [ok, text.to_s, data || {}] })
        got || [false, 'no answer', {}]
      rescue StandardError => e
        [false, e.message, {}]
      end
      add = lambda do |slide| # the picture read now: one that cannot be read is left out, not the whole deck
        slide[:pic] = picture(slide[:image])
        slides << slide
      rescue StandardError => e
        skipped << "#{slide[:title].to_s.downcase}: #{e.message}"
      end
      cover = nil
      steps = []
      if want.call('views')
        steps << lambda do
          busy.call('the plan and dollhouse views')
          # pictures only: the model's own scenes and style are left as they were (no Present scenes made or removed)
          _ok, text, d = run.call(->(cb) { Present.views({ 'kinds' => %w[dollhouse plan], 'width' => 2400, 'dir' => File.join(dir, 'views'), 'pictures_only' => true }, &cb) })
          imgs = d['images'] || []
          skipped << "views: #{text}" if imgs.empty?
          imgs.each do |i|
            next skipped << "#{i['name']}: no picture" unless i['ok'] && i.dig('check', 'ok') != false && i['png'] && File.file?(i['png'])

            n = slides.size
            add.call({ title: i['name'].to_s.upcase, sub: 'View of the model', image: i['png'] })
            cover ||= slides.last if slides.size > n && i['kind'] == 'dollhouse'
          end
        end
      end
      twin = lambda do |r| # a Bedroom on each storey says its storey; two of one name on one storey say their ids
        same = rooms.select { |o| o.label == r.label }
        next r.label if same.size < 2

        same.count { |o| o.storey == r.storey } > 1 ? "#{r.label} (#{r.storey}, #{r.id})" : "#{r.label} (#{r.storey})"
      end
      rooms.each do |r|
        base = { 'room_id' => r.id, 'pdf' => false }
        own = DrawingsAI.safe(r.id.to_s).then { |x| x.empty? ? r.object_id.to_s : x } # each room in its own folder: two of one name never overwrite each other
        if want.call('sheets')
          steps << lambda do
            busy.call("#{twin.call(r)}: drawing sheet")
            ok, text, d = run.call(->(cb) { DrawingsAI.room_sheet(base.merge('dir' => File.join(dir, 'sheets', own)), &cb) })
            png = d.dig('files', 'png')
            if ok && png && File.file?(png)
              add.call({ title: "#{twin.call(r).upcase} — ROOM DRAWINGS", sub: "#{r.storey} · #{DrawingsAI.area_text(r.area_m2)} · #{d['scale']} on A1", image: png })
            else
              skipped << "#{twin.call(r)} sheet: #{text}"
            end
          end
        end
        next unless want.call('boards')

        steps << lambda do
          busy.call("#{twin.call(r)}: elevations and views board")
          ok, text, d = run.call(->(cb) { Present.board(base.merge('dir' => File.join(dir, 'boards', own)), &cb) })
          png = d.dig('files', 'png')
          if ok && png && File.file?(png)
            add.call({ title: "#{twin.call(r).upcase} — ELEVATIONS AND VIEWS", sub: "#{r.storey} · wall elevations above eye-level views", image: png })
          else
            skipped << "#{twin.call(r)} board: #{text}"
          end
        end
      end
      write = lambda do # the deck itself, once every step is done: [ok, text, data]
        Array(args['images']).each do |f|
          f = f.to_s
          next skipped << "#{File.basename(f)}: not found" unless File.file?(f)

          add.call({ title: File.basename(f, '.*').tr('_-', '  ').upcase, sub: 'Render', image: f })
        end
        next [false, "Nothing to put in the deck: #{skipped.join('; ')}", nil] if slides.empty?

        date = Time.now.strftime('%d %b %Y')
        slides.unshift({ cover: true, title: title, image: cover && cover[:image], pic: cover && cover[:pic],
                         sub: "#{rooms.map { |r| twin.call(r) }.join(' · ')}\n\nDrawings and views from the model · #{date}\nARCHITECT AI" })
        name = DrawingsAI.safe(title).then { |x| x.empty? ? 'project' : x } # a title in another script has no safe letters
        r = pptx(File.join(dir, "#{name}_deck.pptx"), slides, title: title, footer: "#{title}   ·   ARCHITECT AI   ·   #{date}")
        [true, "Deck of #{title}: #{r[:slides]} slides (#{rooms.size} room(s))#{skipped.empty? ? '' : "; left out: #{skipped.join('; ')}"}. #{r[:path]}",
         { 'pptx' => r[:path], 'slides' => r[:slides], 'cover' => cover && cover[:image], 'rooms' => rooms.map { |x| DrawingsAI.room_summary(x) },
           'skipped' => skipped, 'dir' => dir, 'files' => { 'pptx' => r[:path] } }]
      end
      # the one answer: the outcome worked out first (the panel and the caller agree), done called once
      finish = lambda do |err|
        next if job[:over]

        job[:over] = true
        @job = nil
        Sketchup.status_text = nil
        ok, text, data = begin
          err ? [false, err == 'Cancelled' ? 'Deck cancelled: nothing written' : "Deck not made: #{err}", nil] : write.call
        rescue StandardError => e
          [false, "Deck not made: #{e.message}", nil]
        end
        Panel.job_done(job, ok || err == 'Cancelled') if bg && defined?(Panel)
        done.call(ok, text, data)
      end
      gone = 'The active model changed while the deck was made; deck not written'
      stop = -> { job[:cancel] || (Sketchup.active_model.equal?(model) ? nil : gone) } # another model open: stop at once
      @job = job
      tick = bg ? ->(blk) { UI.start_timer(0.05, false) { blk.call } } : ->(blk) { blk.call }
      return drive(steps, finish, tick: tick, cancelled: stop) unless bg

      Panel.job_update(job, 'status' => 'running', 'progress' => 0, 'message' => 'starting') if defined?(Panel)
      tick.call(-> { drive(steps, finish, tick: tick, cancelled: stop) }) # the first step a tick later too: Cancel works from the start
    rescue StandardError
      if @job && @job.equal?(job) # a refused second deck leaves the running one (and its status line) alone
        @job = nil
        Sketchup.status_text = nil
      end
      raise
    end
  end

  module Actions
    def self.present_deck(args, &done) = guard(done) { Deck.present_deck(args, &done) }
  end
end
