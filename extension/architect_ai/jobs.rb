module ArchitectAI
  # Runs engine work as background jobs. Never blocks SketchUp: submit + timer-driven polling.
  # The done block runs on SketchUp's main thread, so it may change the model (inside Builder's undo step).
  module Jobs
    POLL_S = 0.25
    MAX_POLL_FAILURES = 3 # tolerates a brief engine restart
    MAX_WAIT_S = 1800 # a multi-storey apartment block builds for over 10 minutes when the GPU is busy
    @active = {}

    def self.active
      @active.values
    end

    # Yields (true, result) or (false, message) exactly once.
    # on_progress: optional ->(progress, message) called on every progress poll.
    def self.run(kind, params, label:, on_progress: nil, &done)
      model = Sketchup.active_model
      params = params.merge('models' => Models.catalog(model)) if kind == 'house.build' # the owner's model library
      Bridge.post('/v1/jobs', 'kind' => kind, 'params' => params) do |ok, d|
        next done.call(false, d) unless ok

        job = { id: d['job']['id'], label: label, model: model, done: done, started: Time.now, fails: 0,
                finished: false, on_progress: on_progress }
        @active[job[:id]] = job
        Panel.job_update(job, d['job'])
        poll(job)
      end
    end

    def self.poll(job)
      UI.start_timer(POLL_S, false) do
        next if job[:finished]

        Bridge.get("/v1/jobs/#{job[:id]}") { |ok, d| on_poll(job, ok, d) }
      end
    end

    def self.on_poll(job, ok, d)
      return if job[:finished]

      unless ok
        job[:fails] += 1
        return job[:fails] >= MAX_POLL_FAILURES ? finish(job, false, "Lost contact with the AI engine: #{d}") : poll(job)
      end
      job[:fails] = 0
      s = d['job']
      case s['status']
      when 'done' then finish(job, true, s['result'])
      when 'failed' then finish(job, false, s['error'])
      when 'cancelled' then finish(job, false, 'Cancelled')
      else
        Panel.job_update(job, s)
        job[:on_progress]&.call(s['progress'], s['message'])
        return poll(job) if Time.now - job[:started] < MAX_WAIT_S

        Bridge.post("/v1/jobs/#{job[:id]}/cancel", {}) { |_ok, _d| } # stop the engine work; report the timeout, not "Cancelled"
        finish(job, false, "#{job[:label]} timed out after #{MAX_WAIT_S / 60} minutes")
      end
    end

    # Stops waiting at once and discards any result; also asks the engine to stop the work.
    def self.cancel(id)
      job = @active[id] or return false
      Bridge.post("/v1/jobs/#{id}/cancel", {}) { |_ok, _d| }
      finish(job, false, 'Cancelled')
      true
    end

    def self.finish(job, ok, payload)
      return if job[:finished]

      job[:finished] = true
      @active.delete(job[:id])
      if ok && job[:model] != Sketchup.active_model
        ok = false
        payload = 'The active model changed while the job ran; result discarded'
      end
      Panel.job_done(job, ok)
      begin
        job[:done].call(ok, payload)
      rescue StandardError => e
        # An error while using a job's result must reach the owner as a failure, never leave the panel waiting for ever
        # (a result field the code expected and the engine did not send hung "Draft a plan", 2026-11-14).
        warn "ARCHITECT AI job #{job[:id]}: #{e.class}: #{e.message}\n#{Array(e.backtrace).first(4).join("\n")}"
        raise unless ok # the failure path itself failed: nothing more to report through

        begin
          job[:done].call(false, "ARCHITECT AI could not use the result (#{e.class}: #{e.message.to_s[0, 160]})")
        rescue StandardError
          nil
        end
      end
    end
  end
end
