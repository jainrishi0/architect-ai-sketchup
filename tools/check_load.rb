# Load check, run inside a fresh SketchUp by tools/build_rbz.py before an install: loads every file main.rb loads (the list
# is read from main.rb itself) from the staged copy in ARCHITECT_AI_CHECK_DIR and writes one line per failure, then "done",
# to ARCHITECT_AI_CHECK_OUT. A syntax error or a load error stops the install; the installed copy is left as it was.
UI.start_timer(5, false) do
  dir = ENV['ARCHITECT_AI_CHECK_DIR'].to_s
  out = ENV['ARCHITECT_AI_CHECK_OUT'].to_s
  lines = []
  begin
    files = File.read(File.join(dir, 'main.rb'))[/%w\[([^\]]+)\]/, 1].to_s.split
    lines << 'main.rb: no load list found' if files.empty?
    files.each do |f|
      path = File.join(dir, "#{f}.rb")
      next lines << "#{f}.rb: missing" unless File.file?(path)

      begin
        load path
      rescue Exception => e # rubocop:disable Lint/RescueException -- a SyntaxError is a ScriptError, not a StandardError
        lines << "#{f}.rb: #{e.class}: #{e.message.lines.first(3).join(' ').strip[0, 500]}"
      end
    end
    # every other .rb in the package must at least parse (files loaded later, on demand)
    Dir.glob(File.join(dir, '**', '*.rb')).each do |path|
      RubyVM::InstructionSequence.compile_file(path)
    rescue SyntaxError => e
      lines << "#{path.sub(dir + '/', '')}: SyntaxError: #{e.message.lines.first(2).join(' ').strip[0, 400]}"
    end
  rescue Exception => e # rubocop:disable Lint/RescueException
    lines << "check: #{e.class}: #{e.message[0, 300]}"
  end
  File.write(out, (lines.uniq + ['done']).join("\n"))
end
