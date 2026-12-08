# frozen_string_literal: true

require 'json'
require 'uri'
require 'net/http'
require 'fileutils'

module ArchitectAI
  # A shop's product page (the link the owner pasted) read for FurniMaker: its main picture, its name, the kind of piece
  # and its width, depth and height when the page states them. The page's structured data (schema.org Product) is read
  # first, then its og: tags, then labelled sizes in its text. Nothing is guessed silently: what was not found is said.
  # Only http(s), a few redirects, size limits; the picture is saved in a FurniMaker job folder.
  module ProductLink
    PAGE_MAX = 4 * 1024 * 1024
    IMAGE_MAX = 20 * 1024 * 1024
    AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) ArchitectAI-FurniMaker'
    # words in a product name, most specific first, to a FurniMaker kind
    KIND_WORDS = [[/sofa\s*bed|sleeper/i, 'sofa'], [/single\s*bed/i, 'bed_single'], [/bedside|night\s*stand|nightstand/i, 'bedside'],
                  [/coffee\s*table/i, 'coffee_table'], [/side\s*table|end\s*table/i, 'side_table'], [/dining\s*table/i, 'dining_table'],
                  [/dining\s*chair/i, 'dining_chair'], [/office\s*chair|desk\s*chair|task\s*chair/i, 'office_chair'],
                  [/tv\s*(unit|stand|cabinet)|media\s*(unit|console)/i, 'tv_unit'], [/floor\s*lamp/i, 'floor_lamp'],
                  [/table\s*lamp|desk\s*lamp/i, 'table_lamp'], [/pendant|chandelier/i, 'pendant'], [/sofa|couch|settee|loveseat|sectional/i, 'sofa'],
                  [/arm\s*chair|lounge\s*chair|accent\s*chair|recliner/i, 'armchair'], [/\bbed\b/i, 'bed'], [/console|sideboard/i, 'console'],
                  [/\bdesk\b/i, 'desk'], [/bench|ottoman/i, 'bench'], [/mirror/i, 'mirror'], [/vase/i, 'vase'], [/plant|planter/i, 'plant'],
                  [/\bchair\b/i, 'armchair'], [/\btable\b/i, 'dining_table']].freeze
    UNIT_MM = { 'mm' => 1.0, 'cm' => 10.0, 'm' => 1000.0, 'in' => 25.4, '"' => 25.4, 'inch' => 25.4, 'inches' => 25.4,
                'MMT' => 1.0, 'CMT' => 10.0, 'MTR' => 1000.0, 'INH' => 25.4 }.freeze

    module_function

    # url -> { 'name', 'kind' (or nil), 'size' [w, d, h] in mm (or nil), 'image' (picture url), 'found' [what was read] }
    def read(url)
      page, base = fetch(url, PAGE_MAX, /html|xml|text/)
      parse(page.force_encoding('utf-8').scrub, base)
    end

    # The page's facts without any network: kept apart so it can be checked offline.
    def parse(html, base)
      found = []
      prod = products(html).first || {}
      name = text(prod['name']) || meta(html, 'og:title') || html[%r{<title[^>]*>(.*?)</title>}im, 1]&.strip
      image = first_image(prod['image']) || meta(html, 'og:image') || meta(html, 'twitter:image')
      found << 'structured data' unless prod.empty?
      size = schema_size(prod)
      found << 'sizes from structured data' if size
      unless size
        size = text_size(strip(html))
        found << 'sizes from the page text' if size
      end
      image = URI.join(base, image).to_s if image
      { 'name' => clean(name), 'kind' => kind_of(name.to_s), 'size' => size, 'image' => image, 'found' => found }
    end

    # Reads the page, then saves its picture into a new FurniMaker job: [facts, picture path].
    def fetch_all(url)
      facts = read(url)
      raise ArgumentError, 'the page has no product picture (no og:image or structured data)' unless facts['image']

      data, = fetch(facts['image'], IMAGE_MAX, %r{\Aimage/})
      ext = { "\xFF\xD8".b => '.jpg', "\x89P".b => '.png', 'RI'.b => '.webp', 'BM'.b => '.bmp' }[data.byteslice(0, 2).b]
      raise ArgumentError, 'the product picture is not a JPG, PNG, WebP or BMP' unless ext

      _job, path = FurniMaker.new_job("product#{ext}")
      File.binwrite(path, data)
      [facts, path]
    end

    def fetch(url, limit, type, hops = 4)
      uri = URI.parse(url.to_s.strip)
      raise ArgumentError, 'paste a product link starting with http:// or https://' unless uri.is_a?(URI::HTTP) && uri.host

      Net::HTTP.start(uri.host, uri.port, use_ssl: uri.scheme == 'https', open_timeout: 10, read_timeout: 20) do |http|
        req = Net::HTTP::Get.new(uri)
        req['User-Agent'] = AGENT
        req['Accept'] = '*/*'
        http.request(req) do |res|
          if res.is_a?(Net::HTTPRedirection) && res['location'] && hops.positive?
            return fetch(URI.join(uri, res['location']).to_s, limit, type, hops - 1)
          end
          raise ArgumentError, "the site answered #{res.code} #{res.message}".strip unless res.is_a?(Net::HTTPSuccess)
          raise ArgumentError, "the link is not #{type.source.include?('image') ? 'a picture' : 'a web page'} (#{res['content-type']})" unless res['content-type'].to_s =~ type

          body = +''
          res.read_body do |chunk|
            body << chunk
            raise ArgumentError, "too large (over #{limit / 1024 / 1024} MB)" if body.bytesize > limit
          end
          return [body, uri.to_s]
        end
      end
    end

    # schema.org Product objects in the page's JSON-LD, @graph and lists included
    def products(html)
      html.scan(%r{<script[^>]+application/ld\+json[^>]*>(.*?)</script>}im).flat_map do |(js)|
        walk(JSON.parse(js.strip))
      rescue JSON::ParserError
        []
      end
    end

    def walk(obj)
      case obj
      when Array then obj.flat_map { |o| walk(o) }
      when Hash
        t = Array(obj['@type']).map(&:to_s)
        (t.any? { |x| x =~ /Product|IndividualProduct|ProductModel/ } ? [obj] : []) + walk(obj['@graph']) + walk(obj['mainEntity'])
      else []
      end
    end

    def schema_size(prod)
      vals = %w[width depth height].map { |k| quantity(prod[k]) }
      vals[1] ||= quantity(prod['length'])
      vals.all? ? vals : nil
    end

    # a number as pages write it: 210, 92.5, 92,5, 26 3/4, 2 ¾ - then its unit (none given: nil, never guessed)
    NUM = '(\d+(?:[.,]\d+)?(?:\s+\d+/\d+|\s*[¼½¾⅛⅜⅝⅞])?)'
    UNIT = '(?:(mm|cm|m|inches|inch|in|"|”|″)(?![a-z]))' # wrapped, so a "?" after it makes the whole unit optional
    FRAC = { '¼' => 0.25, '½' => 0.5, '¾' => 0.75, '⅛' => 0.125, '⅜' => 0.375, '⅝' => 0.625, '⅞' => 0.875 }.freeze

    def number(s)
      whole, frac = s.to_s.strip.split(%r{\s+(?=\d+/)|(?=[¼½¾⅛⅜⅝⅞])}, 2)
      v = whole.tr(',', '.').to_f
      v + (frac.to_s.include?('/') ? frac.split('/').then { |a, b| a.to_f / b.to_f } : FRAC[frac.to_s.strip].to_f)
    end

    def to_mm(num, unit)
      f = UNIT_MM[unit.to_s] || UNIT_MM[unit.to_s.downcase] || ({ '”' => 25.4, '″' => 25.4 }[unit.to_s])
      return nil unless f

      mm = (number(num) * f).round
      mm.between?(20, 6000) ? mm : nil
    end

    def quantity(q)
      q = q.first if q.is_a?(Array)
      v, u = q.is_a?(Hash) ? [q['value'], q['unitCode'] || q['unitText']] : [q, nil]
      m = decode(v.to_s).match(/#{NUM}\s*#{UNIT}?/io) or return nil
      to_mm(m[1], m[2] || u)
    end

    # "W 210 x D 90 x H 82 cm", "Width: 210 cm ... Depth: 90 cm ... Height: 82 cm", "Width 26 3/4 \" Depth ..."
    def text_size(txt)
      sep = '\s*(?:x|×|,)?\s*'
      if (m = txt.match(/\bW(?:idth)?\s*:?\s*#{NUM}\s*#{UNIT}?#{sep}D(?:epth)?\s*:?\s*#{NUM}\s*#{UNIT}?#{sep}H(?:eight)?\s*:?\s*#{NUM}\s*#{UNIT}/io))
        out = [m[1], m[3], m[5]].map { |n| to_mm(n, m[6]) }
        return out if out.all?
      end
      labels = %w[width depth height].map { |l| txt.match(/\b#{l}\s*:?\s*#{NUM}\s*#{UNIT}/i) }
      labels[1] ||= txt.match(/\blength\s*:?\s*#{NUM}\s*#{UNIT}/io)
      out = labels.map { |m| m && to_mm(m[1], m[2]) }
      out.all? ? out : nil
    end

    def kind_of(name) = KIND_WORDS.find { |re, _| name =~ re }&.last

    def meta(html, prop)
      tag = html.scan(/<meta\b[^>]*>/i).find { |t| t =~ /(?:property|name)\s*=\s*["']#{Regexp.escape(prop)}["']/i }
      v = tag && (tag[/content\s*=\s*"([^"]*)"/i, 1] || tag[/content\s*=\s*'([^']*)'/i, 1])
      text(v) # an empty content="" is no value (it would join to the page's own address)
    end

    def first_image(img)
      img = img.first if img.is_a?(Array)
      img = img['url'] || img['contentUrl'] if img.is_a?(Hash)
      img.is_a?(String) && !img.empty? ? img : nil
    end

    def text(v) = v.is_a?(String) && !v.strip.empty? ? v.strip : nil
    def decode(s) = s.gsub(/&nbsp;|&#160;/, ' ').gsub(/&times;/, 'x').gsub(/&quot;|&#34;/, '"').gsub(/&amp;/, '&')
    def strip(html) = decode(html.gsub(%r{<(script|style)\b.*?</\1>}im, ' ').gsub(/<[^>]+>/, ' ')).squeeze(' ')
    def clean(s) = s.to_s.gsub(/&amp;/, '&').gsub(/&#39;|&apos;/, "'").gsub(/&quot;/, '"').gsub(/\s+/, ' ').strip[0, 120]
  end
end
