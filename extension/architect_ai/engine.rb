require 'json'

module ArchitectAI
  # Engine supervisor: checks health every few seconds, starts the engine if it is not running,
  # restarts it after a crash (limited tries), and stops it on quit only if it started it.
  module Engine
    CHECK_S = 5
    START_GRACE_S = 25 # how long a freshly started engine may take before we call it failed
    MAX_STARTS = 3
    DIR = File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI')
    CONFIG = File.join(DIR, 'config.json') # written by tools/build_rbz.py --install
    LOG = File.join(DIR, 'engine.log')

    @state = 'starting'
    @info = {}
    @starts = 0
    @spawned_pid = nil
    @spawned_at = nil
    @checking = false
    @listeners = []

    def self.state
      @state
    end

    def self.status
      { state: @state, online: @state == 'online', version: @info['version'], pid: @info['pid'],
        error: @info['error'], starts: @starts }
    end

    def self.on_change(&block)
      @listeners << block
    end

    def self.start
      return if @timer

      check
      @timer = UI.start_timer(CHECK_S, true) { check }
    end

    def self.check
      return if @checking

      @checking = true
      Bridge.get('/health') do |ok, d|
        @checking = false
        ok ? online(d) : offline(d)
      end
    end

    def self.online(health)
      @starts = 0 # a successful start resets the restart budget
      @spawned_at = nil
      set('online', health)
    end

    # User-requested retry after the supervisor gave up.
    def self.retry_now
      @starts = 0
      @spawned_at = nil
      check
    end

    def self.offline(message)
      return set('starting', 'error' => 'AI engine is starting…') if @spawned_at && Time.now - @spawned_at < START_GRACE_S
      return set('failed', 'error' => "AI engine failed to start #{MAX_STARTS} times. See #{LOG}") if @starts >= MAX_STARTS

      spawn_engine ? set('starting', 'error' => 'Starting AI engine…') : set('offline', 'error' => message)
    end

    def self.config
      JSON.parse(File.read(CONFIG))
    rescue StandardError
      nil
    end

    def self.spawn_engine
      cfg = config
      return false unless cfg && File.directory?(cfg['engine_dir'].to_s) && File.exist?(cfg['pythonw'].to_s)

      Dir.mkdir(DIR) unless Dir.exist?(DIR)
      @starts += 1
      @spawned_at = Time.now
      @spawned_pid = Process.spawn(cfg['pythonw'], '-m', 'architect_engine.server',
                                   chdir: cfg['engine_dir'], out: [LOG, 'a'], err: [:child, :out])
      Process.detach(@spawned_pid)
      true
    rescue StandardError => e
      @info = { 'error' => "Could not start the AI engine: #{e.message}" }
      false
    end

    # Called when SketchUp quits: leave an engine the user started themselves running.
    def self.stop_if_ours
      return unless @spawned_pid && @info['pid'] == @spawned_pid

      Process.kill('KILL', @spawned_pid)
    rescue StandardError
      nil
    end

    def self.set(state, info)
      changed = state != @state || info['pid'] != @info['pid']
      @state = state
      @info = info
      @listeners.each { |l| l.call(status) } if changed
    end
  end
end
