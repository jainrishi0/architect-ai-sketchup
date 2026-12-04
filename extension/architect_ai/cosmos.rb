# frozen_string_literal: true

require 'json'
require 'net/http'
require 'base64'

module ArchitectAI
  # Chaos Cosmos from ARCHITECT AI: search its catalogue and bring a model into the model, through the owner's own Cosmos
  # install. Cosmos (installed with V-Ray) runs a local server for its browser window; its address is in
  # %LOCALAPPDATA%\Chaos\Cosmos\runtime.json. Search is that browser's own call (PackagesAPI/FindPackages, gRPC-web text,
  # read on 2026-11-14 from the browser at 127.0.0.1); placing a model goes through V-Ray's own link
  # (VRay::Galaxy.connection), signed in as the owner. Nothing here reaches the internet itself; Cosmos does, as it does
  # for its own window. Undocumented by Chaos: if a Cosmos update changes the call, search returns an error and the
  # owner uses V-Ray's Cosmos window instead.
  module Cosmos
    RUNTIME = File.join(ENV['LOCALAPPDATA'].to_s, 'Chaos', 'Cosmos', 'runtime.json')
    MODELS_TAG = 1132 # the browser's own filter for "3D Models" (assets that are geometry, not materials or HDRIs)

    def self.port
      JSON.parse(File.read(RUNTIME)).dig('servers', 'http', 'port').to_i
    rescue StandardError
      nil
    end

    def self.available? = !port.nil? && port.positive?

    # ---- the browser's request, as protobuf (tag numbers as the browser sends them) ----
    def self.vi(n)
      out = +''.b
      loop do
        c = n & 0x7f
        n >>= 7
        return out << (n.zero? ? c : c | 0x80).chr if n.zero?

        out << (c | 0x80).chr
      end
    end

    def self.fld(f, payload) = vi(f << 3 | 2) + vi(payload.bytesize) + payload.b
    def self.fv(f, v) = vi(f << 3) + vi(v)

    def self.request(text, size)
      q = fld(1, fv(1, 1) + fld(3, fv(1, 1) + fld(2, fv(1, 1) + fld(3, text.to_s.b))) + fld(3, fv(1, 1) + fld(2, fv(1, 2) + fv(2, MODELS_TAG))))
      body = fld(1, q + fld(3, "\x01".b)) + fld(2, fv(1, 2) + fv(2, 2)) + fld(3, fv(2, size))
      "\x00".b + [body.bytesize].pack('N') + body
    end

    # ---- the reply: each package's id, name and description, read from its protobuf ----
    def self.read_varint(s, i)
      v = 0
      sh = 0
      loop do
        c = s.getbyte(i)
        i += 1
        v |= (c & 0x7f) << sh
        sh += 7
        return [v, i] if c < 0x80
      end
    end

    # Every length-delimited field of a message: [[field, bytes]].
    def self.fields(s)
      out = []
      i = 0
      while i < s.bytesize
        key, i = read_varint(s, i)
        f, t = key >> 3, key & 7
        case t
        when 0 then _, i = read_varint(s, i)
        when 1 then i += 8
        when 5 then i += 4
        when 2
          len, i = read_varint(s, i)
          out << [f, s.byteslice(i, len)]
          i += len
        else return out
        end
      end
      out
    rescue StandardError
      out
    end

    UUID = /\A[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\z/.freeze

    # [{'id', 'name', 'about'}] for a search, at most `size`. Raises on no Cosmos or an unexpected reply.
    def self.search(text, size: 12)
      raise IOError, 'Chaos Cosmos is not running here (it runs with V-Ray)' unless available?

      http = Net::HTTP.new('127.0.0.1', port)
      http.read_timeout = 20
      req = Net::HTTP::Post.new('/content.v1beta2.PackagesAPI/FindPackages', 'content-type' => 'application/grpc-web-text', 'x-grpc-web' => '1')
      req.body = Base64.strict_encode64(request(text, size.to_i.clamp(1, 50)))
      res = http.request(req)
      raise IOError, "Cosmos answered #{res.code}" unless res.code == '200'

      raw = Base64.decode64(res.body.to_s)
      frame = raw.byteslice(5, raw.byteslice(1, 4).unpack1('N').to_i) # the first gRPC-web frame is the message
      pkgs = fields(frame.to_s).select { |f, _| f == 1 }.flat_map { |_, m| fields(m).select { |f, _| f == 1 }.map(&:last) }
      pkgs = fields(frame.to_s).map(&:last) if pkgs.empty?
      found = pkgs.filter_map do |pk|
        parts = fields(pk)
        id = parts.find { |f, v| f == 3 && fields(v).any? { |_, x| x.force_encoding('UTF-8') =~ UUID } }
        id = id && fields(id[1]).map(&:last).find { |x| x =~ UUID }
        texts = parts.select { |f, _| f == 4 }.map { |_, v| v.dup.force_encoding('UTF-8').scrub }
        id && { 'id' => id, 'name' => texts[0].to_s, 'about' => texts[1].to_s[0, 300] }
      end
      found = scan(frame.to_s) if found.empty?
      found.uniq { |x| x['id'] }
    end

    # Fallback: ids followed by their name, read straight from the bytes (the layout the reply had on 2026-11-14).
    def self.scan(bytes)
      s = bytes.dup.force_encoding('BINARY')
      s.scan(/\x1a\x26\x0a\x24([0-9a-f-]{36})\x22(.)/n).each_with_index.filter_map do |(id, _), k|
        i = s.index(id) + 36 + 2
        n = s.getbyte(i - 1)
        { 'id' => id, 'name' => s.byteslice(i, n).to_s.force_encoding('UTF-8').scrub, 'about' => '' } if k < 50
      end
    end

    # The packages of these ids through V-Ray's own Cosmos link (signed in as the owner). nil without V-Ray.
    def self.packages(ids)
      return nil unless defined?(::VRay::Galaxy)

      ::VRay::Context.active
      ::VRay::Galaxy.connection.get_packages(packages: Array(ids))
    end

    # Selftest of the request encoding against the bytes the browser sent for "armchair".
    def self.selftest
      Base64.strict_encode64(request('armchair', 22)) == 'AAAAADAKJAofCAEaEAgBEgwIARoIYXJtY2hhaXIaCQgBEgUIAhDsCBoBARIECAIQAhoCEBY='
    end
  end
end
