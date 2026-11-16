# Architect AI - background processes with no console window. SketchUp has no console, so every console program it starts
# (Blender -b, python, ffmpeg, headless Chrome, taskkill) opens a black window in front of the owner's work. HiddenSpawn
# starts them with CreateProcessW + CREATE_NO_WINDOW (children inherit the hidden console) and redirected handles.
#
# Same call shapes as Process.spawn / Process.detach / Process.wait / Process.kill, for the subset ARCHITECT AI uses:
#   spawn([env,] cmd..., in:/out:/err:/[:out, :err] => path | [path, 'w'|'a'|'r'] | [:child, :out], chdir:)  -> pid
#   detach(pid) -> thread (value: Status), wait(pid, flags) / wait2, alive?(pid), kill(pid, tree:), system(...), capture(...)
# Anything it cannot do (not Windows, Fiddle error, option it does not know, CreateProcess refused) falls back to the plain
# Process.* call, so behaviour (and the error raised) is the one the call site had before. Pids it did not start go to Process.*.
require 'fiddle'
require 'tmpdir'
require 'timeout'

module ArchitectAI
  module HiddenSpawn
    Status = Struct.new(:pid, :exitstatus) do
      def success? = exitstatus == 0
      def exited? = true
      def to_i = exitstatus.to_i
    end

    CREATE_NO_WINDOW = 0x08000000
    CREATE_UNICODE_ENVIRONMENT = 0x400
    STARTF_USESTDHANDLES = 0x100
    STARTF_USESHOWWINDOW = 1
    WAIT_OBJECT_0 = 0
    @mutex = Mutex.new
    @procs = {} # pid => process handle (ours, still running or not yet reaped)
    @done = {}  # pid => Status

    class << self
      def spawn(*args)
        hidden_spawn(args)
      rescue StandardError, LoadError
        Process.spawn(*args)
      end

      # [pid, Status] when the process has ended, nil when flags has WNOHANG and it is still running
      def wait2(pid, flags = 0)
        if tracked?(pid)
          loop do
            st = reap(pid)
            return [pid, st] if st
            return nil if flags & Process::WNOHANG != 0

            sleep 0.05
          end
        else
          r = Process.wait2(pid, flags)
          r && [r[0], Status.new(r[0], r[1].exitstatus)]
        end
      end

      def wait(pid, flags = 0) = wait2(pid, flags)&.first

      def alive?(pid)
        return !reap(pid) if tracked?(pid)

        Process.waitpid(pid, Process::WNOHANG).nil?
      rescue SystemCallError
        false
      end

      def detach(pid)
        return Process.detach(pid) unless tracked?(pid)

        Thread.new { wait2(pid)[1] }
      end

      # Ends the process (tree: and every process under it, as taskkill /T does). false when it was already over.
      def kill(pid, tree: false)
        h = @mutex.synchronize { @procs[pid] }
        unless h
          return false if @done.key?(pid)

          Process.kill('KILL', pid)
          return true
        end
        system('taskkill', '/PID', pid.to_s, '/T', '/F') if tree
        api[:term].call(h, 1) if @mutex.synchronize { @procs[pid] }
        true
      rescue StandardError
        false
      end

      def system(*args)
        pid = spawn(*args)
        wait2(pid)[1].success?
      rescue SystemCallError
        nil
      end

      # Output of a command (stderr merged, or dropped with merge_err: false) and its Status, through a temp file. A timeout ends the
      # process tree and raises Timeout::Error; so does an outer Timeout.timeout around the call.
      def capture(*cmd, stdin_data: nil, timeout: nil, env: nil, merge_err: true, chdir: nil)
        base = File.join(Dir.tmpdir, "ai_hs_#{Process.pid}_#{rand(1_000_000_000)}")
        out_f = "#{base}.out"
        in_f = nil
        if stdin_data && !stdin_data.empty?
          in_f = "#{base}.in"
          File.binwrite(in_f, stdin_data)
        end
        opts = { in: in_f || File::NULL, out: out_f, err: merge_err ? %i[child out] : File::NULL }
        opts[:chdir] = chdir if chdir
        pid = spawn(*[env].compact, *cmd, opts)
        res = nil
        t0 = Process.clock_gettime(Process::CLOCK_MONOTONIC)
        begin
          until (res = wait2(pid, Process::WNOHANG))
            raise Timeout::Error, "#{File.basename(cmd[0].to_s)} did not finish in #{timeout} s" if timeout && Process.clock_gettime(Process::CLOCK_MONOTONIC) - t0 > timeout

            sleep 0.05
          end
        ensure
          unless res
            kill(pid, tree: true)
            wait2(pid) rescue nil
          end
        end
        [File.binread(out_f).force_encoding(Encoding.default_external), res[1]]
      ensure
        [out_f, in_f].compact.each { |f| File.delete(f) rescue nil }
      end

      private

      def tracked?(pid) = @mutex.synchronize { @procs.key?(pid) || @done.key?(pid) }

      def reap(pid)
        @mutex.synchronize do
          return @done[pid] if @done.key?(pid)

          h = @procs[pid] or raise Errno::ECHILD
          return nil unless api[:wait].call(h, 0) == WAIT_OBJECT_0

          code = Fiddle::Pointer.malloc(4, Fiddle::RUBY_FREE)
          api[:code].call(h, code)
          api[:close].call(h)
          @procs.delete(pid)
          @done[pid] = Status.new(pid, code[0, 4].unpack1('L'))
        end
      end

      def api
        @api = begin
          raise 'Windows 64-bit only' unless Gem.win_platform? && Fiddle::SIZEOF_VOIDP == 8

          k = Fiddle::Handle.new('kernel32.dll')
          v = Fiddle::TYPE_VOIDP
          i = Fiddle::TYPE_UINT
          h = Fiddle::TYPE_INTPTR_T
          n = Fiddle::TYPE_INT
          f = ->(name, a, r) { Fiddle::Function.new(k[name], a, r) }
          { create: f.('CreateProcessW', [v, v, v, v, n, i, v, v, v, v], n), file: f.('CreateFileW', [v, i, i, v, i, i, h], h),
            close: f.('CloseHandle', [h], n), wait: f.('WaitForSingleObject', [h, i], i), code: f.('GetExitCodeProcess', [h, v], n),
            term: f.('TerminateProcess', [h, i], n) }
        end unless @api
        @api
      end

      def zero(n)
        p = Fiddle::Pointer.malloc(n, Fiddle::RUBY_FREE)
        p[0, n] = "\0" * n
        p
      end

      def wide(str)
        b = (str.to_s + "\0").encode('UTF-16LE', invalid: :replace, undef: :replace).b
        p = Fiddle::Pointer.malloc(b.bytesize + 2, Fiddle::RUBY_FREE)
        p[0, b.bytesize] = b
        p[b.bytesize, 2] = "\0\0"
        p
      end

      def quote(arg)
        a = arg.to_s
        return a if !a.empty? && a !~ /[\s"]/

        "\"#{a.gsub(/(\\*)"/) { "#{$1}#{$1}\\\"" }.sub(/(\\+)\z/) { "#{$1}#{$1}" }}\""
      end

      def env_block(over)
        h = ENV.to_h
        over.each { |k, v| v.nil? ? h.delete(k.to_s) : h[k.to_s] = v.to_s }
        wide(h.sort_by { |k, _| k.upcase }.map { |k, v| "#{k}=#{v}\0" }.join + "\0")
      end

      # an inheritable handle on a file; mode :r | :w | :a
      def open_file(path, mode)
        sa = zero(24)
        sa[0, 4] = [24].pack('L')
        sa[16, 4] = [1].pack('L')
        nul = path.to_s.casecmp?(File::NULL)
        access, disp = { r: [0x80000000, 3], a: [0x4, 4], w: [0x40000000, 2] }.fetch(mode)
        disp = 3 if nul
        h = api[:file].call(wide(path.to_s.tr('/', '\\')), access, 7, sa, disp, 0x80, 0)
        raise Errno::ENOENT, path.to_s if h == -1 || h.zero?

        h
      end

      def io_target(spec, dflt)
        case spec
        when String then [spec, dflt]
        when Array
          mode = { 'w' => :w, 'a' => :a, 'r' => :r }[spec[1].to_s] or raise ArgumentError, "unsupported mode #{spec[1].inspect}"
          raise ArgumentError, 'unsupported redirect' unless spec[0].is_a?(String)

          [spec[0], mode]
        else raise ArgumentError, "unsupported redirect #{spec.inspect}"
        end
      end

      def hidden_spawn(args)
        a = api
        args = args.dup
        opts = args.last.is_a?(Hash) ? args.pop : {}
        env = args.first.is_a?(Hash) ? args.shift : nil
        raise ArgumentError, 'no command' if args.empty?
        raise ArgumentError, 'shell form' if args.size == 1 && args[0] =~ /[\s"&|<>^%]/ && !File.file?(args[0])
        raise ArgumentError, 'argv0 form' if args[0].is_a?(Array)

        io = {}
        chdir = nil
        opts.each do |k, v|
          case k
          when :in, :out, :err then io[k] = v
          when Array
            raise ArgumentError, "unsupported #{k}" unless k.all? { |x| %i[in out err].include?(x) }

            k.each { |x| io[x] = v }
          when :chdir then chdir = v.to_s
          when :close_others, :new_pgroup then nil
          else raise ArgumentError, "unsupported option #{k.inspect}"
          end
        end
        child_out = ->(s) { s == :out || s == %i[child out] }
        opened = []
        begin
          h_in = open_file(*io_target(io[:in] || File::NULL, :r)).tap { |h| opened << h }
          h_out = open_file(*io_target(io[:out] || File::NULL, :w)).tap { |h| opened << h }
          h_err = if io[:err].nil? then open_file(File::NULL, :w).tap { |h| opened << h }
                  elsif child_out.call(io[:err]) || io[:err] == io[:out] then h_out
                  else open_file(*io_target(io[:err], :w)).tap { |h| opened << h }
                  end
          si = zero(104)
          si[0, 4] = [104].pack('L')
          si[60, 4] = [STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW].pack('L')
          si[80, 24] = [h_in, h_out, h_err].pack('QQQ')
          pi = zero(24)
          cmdline = wide(([args[0].to_s.tr('/', '\\')] + args[1..].map(&:to_s)).map { |x| quote(x) }.join(' '))
          envp = env && !env.empty? ? env_block(env) : nil
          ok = a[:create].call(nil, cmdline, nil, nil, 1, CREATE_NO_WINDOW | CREATE_UNICODE_ENVIRONMENT, envp, chdir && wide(chdir), si, pi)
          raise Errno::ENOENT, args[0].to_s if ok.zero?

          a[:close].call(pi[8, 8].unpack1('Q'))
          pid = pi[16, 4].unpack1('L')
          @mutex.synchronize do
            @done.delete(pid)
            @procs[pid] = pi[0, 8].unpack1('Q')
          end
          pid
        ensure
          opened.each { |h| a[:close].call(h) }
        end
      end
    end
  end
end
