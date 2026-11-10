require 'json'

module ArchitectAI
  # Async JSON calls to the local engine. Never blocks the SketchUp UI.
  module Bridge
    # ARCHITECT_AI_PORT moves the local engine off 8765 (a test run beside another engine); loopback only
    BASE_URL = "http://127.0.0.1:#{ENV['ARCHITECT_AI_PORT'].to_s =~ /\A\d{4,5}\z/ ? ENV['ARCHITECT_AI_PORT'] : 8765}".freeze
    PROTOCOL = 2 # must match engine/architect_engine/__init__.py
    TIMEOUT_S = 20
    @pending = [] # Sketchup::Http::Request is garbage-collected mid-flight unless referenced

    def self.get(path, &block)
      request(Sketchup::Http::GET, path, nil, &block)
    end

    def self.post(path, payload, &block)
      request(Sketchup::Http::POST, path, payload, &block)
    end

    # Calls block exactly once with (true, data) or (false, message).
    def self.request(method, path, payload, &block)
      req = Sketchup::Http::Request.new(BASE_URL + path, method)
      if payload
        req.headers = { 'Content-Type' => 'application/json' }
        req.body = JSON.generate(payload)
      end
      done = false
      finish = lambda do |ok, data|
        next if done
        done = true
        @pending.delete(req)
        block.call(ok, data)
      end
      @pending << req
      req.start { |_r, res| finish.call(*parse(res)) }
      UI.start_timer(TIMEOUT_S, false) do
        next if done
        req.cancel
        finish.call(false, "AI engine did not answer within #{TIMEOUT_S} s")
      end
      req
    end

    def self.parse(res)
      data = JSON.parse(res.body)
      return [false, data['error'] || "HTTP #{res.status_code}"] unless (200..299).cover?(res.status_code) # 202 = job accepted
      return [false, "protocol mismatch: engine #{data['protocol']}, extension #{PROTOCOL}"] if data['protocol'] != PROTOCOL

      [true, data]
    rescue JSON::ParserError, TypeError, NoMethodError
      [false, 'AI engine not reachable. Start it: cd engine, then py -m architect_engine.server']
    end
  end
end
