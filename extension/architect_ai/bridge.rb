require 'json'

module ArchitectAI
  # Async JSON calls to the local engine. Never blocks the SketchUp UI.
  module Bridge
    BASE_URL = 'http://127.0.0.1:8765'.freeze
    PROTOCOL = 1 # must match engine/architect_engine/__init__.py
    @pending = [] # Sketchup::Http::Request is garbage-collected mid-flight unless referenced

    def self.health(&block)
      request(Sketchup::Http::GET, '/health', nil, &block)
    end

    def self.post(path, payload, &block)
      request(Sketchup::Http::POST, path, payload, &block)
    end

    # Yields (true, data) on success or (false, message) on any failure.
    def self.request(method, path, payload)
      req = Sketchup::Http::Request.new(BASE_URL + path, method)
      if payload
        req.headers = { 'Content-Type' => 'application/json' }
        req.body = JSON.generate(payload)
      end
      @pending << req
      req.start do |r, res|
        @pending.delete(r)
        begin
          data = JSON.parse(res.body)
          if res.status_code != 200
            yield false, (data['error'] || "HTTP #{res.status_code}")
          elsif data['protocol'] != PROTOCOL
            yield false, "protocol mismatch: engine #{data['protocol']}, extension #{PROTOCOL}"
          else
            yield true, data
          end
        rescue JSON::ParserError, TypeError, NoMethodError
          yield false, "engine not reachable or bad reply (HTTP #{res && res.status_code}). Is the engine running?"
        end
      end
      req
    end
  end
end
