module ArchitectAI
  # Project measurement system. A project is a SketchUp model: its unit lives in Model Info (UnitsOptions,
  # saved in the .skp) plus our marker that the user chose it. SketchUp stores true lengths, so changing
  # units only changes how lengths are shown and typed, never the geometry.
  module Units
    KEY = 'project_unit'.freeze
    # LengthUnit: 0 in, 2 mm, 3 cm, 4 m. LengthFormat: 0 decimal, 1 architectural. Area/VolumeUnit: 1 ft, 4 m.
    SYSTEMS = {
      'mm' => { label: 'Millimetres (mm)', short: 'mm', unit: 2, format: 0, precision: 0, area: 4, volume: 4 },
      'cm' => { label: 'Centimetres (cm)', short: 'cm', unit: 3, format: 0, precision: 1, area: 4, volume: 4 },
      'ft_in' => { label: 'Feet & Inches (ft + in)', short: 'ft + in', unit: 0, format: 1, precision: 4, area: 1, volume: 1 },
      'm' => { label: 'Metres (m)', short: 'm', unit: 4, format: 0, precision: 3, area: 4, volume: 4 }
    }.freeze
    VOLUME = { 4 => ['m³', 0.0254**3], 1 => ['ft³', (1 / 12.0)**3] }.freeze # cubic inches -> unit

    # The marker only records THAT the user chose; WHICH unit is always read from SketchUp's own options,
    # because SketchUp does not undo option changes and the two could otherwise disagree after Ctrl+Z.
    def self.chosen(model)
      model.get_attribute(DICT, KEY)
    end

    # 'new' = never saved and no unit chosen yet (must ask); 'chosen'; 'existing' = saved model from before.
    def self.state(model)
      return 'chosen' if chosen(model)

      model.path.empty? ? 'new' : 'existing'
    end

    def self.ready?(model)
      state(model) != 'new'
    end

    # The system the model's current options correspond to (nil if not one of the four).
    def self.current(model)
      o = model.options['UnitsOptions']
      SYSTEMS.find { |_, s| s[:unit] == o['LengthUnit'] && (s[:format] == 1) == (o['LengthFormat'] == 1) }&.first
    end

    def self.info(model)
      st = state(model)
      key = st == 'new' ? nil : current(model) # a new project has no unit until the user chooses one
      o = model.options['UnitsOptions']
      { state: st, unit: key, label: key ? SYSTEMS[key][:label] : (st == 'new' ? 'Not chosen' : 'Other (as set in Model Info)'),
        short: key ? SYSTEMS[key][:short] : (st == 'new' ? 'not chosen' : 'other'), volume_unit: VOLUME.fetch(o['VolumeUnit'], VOLUME[4])[0],
        systems: SYSTEMS.map { |k, s| { id: k, label: s[:label] } } }
    end

    # Sets the project's units. Geometry is not touched. SketchUp does not undo unit settings, so only the
    # first choice (the marker) is an undo step; later changes are made, and reverted, in Project Settings.
    def self.apply(model, key)
      s = SYSTEMS.fetch(key) { raise ArgumentError, "unknown unit system: #{key.inspect}" }
      first = chosen(model).nil?
      model.start_operation('ARCHITECT AI: Project units', true) if first
      o = model.options['UnitsOptions']
      o['LengthFormat'] = s[:format]
      o['LengthUnit'] = s[:unit]
      o['LengthPrecision'] = s[:precision]
      keys = o.keys
      o['AreaUnit'] = s[:area] if keys.include?('AreaUnit')
      o['VolumeUnit'] = s[:volume] if keys.include?('VolumeUnit')
      o['SuppressUnitsDisplay'] = false if keys.include?('SuppressUnitsDisplay')
      return unless first

      model.set_attribute(DICT, KEY, 'chosen')
      model.commit_operation
    rescue StandardError
      model.abort_operation if first
      raise
    end

    WORDS = [[/\s*(millimet(?:er|re)s?)\b/i, 'mm'], [/\s*(centimet(?:er|re)s?)\b/i, 'cm'],
             [/\s*(met(?:er|re)s?)\b/i, 'm'], [/\s*(feet|foot|ft)\b\.?/i, "'"], [/\s*(inches|inch|in)\b\.?/i, '"']].freeze

    # "3000 mm", "300 cm", "3 m", "10 ft", "120 in", "10' 6\"" -> Length. A bare number uses the project unit
    # (SketchUp's own parser). Raises ArgumentError with a readable message.
    def self.parse(text, what = 'Value')
      s = text.to_s.strip
      raise ArgumentError, "#{what} is empty" if s.empty?
      # "3,000 mm" is ambiguous: a thousands separator, or a decimal comma? Refuse rather than guess.
      if s.include?(',') && decimal_separator == '.'
        raise ArgumentError, "#{what}: remove the comma from #{text.inspect} (write 3000 mm, not 3,000 mm)"
      end

      WORDS.each { |re, sym| s = s.gsub(re, sym) }
      len = s.gsub(/(\d)\s+(?=mm|cm|m\b|'|")/, '\1').to_l # "3000 mm" -> "3000mm"
      raise ArgumentError, "#{what} must be greater than zero" unless len.positive?

      len
    rescue ArgumentError => e
      raise if e.message.start_with?(what)

      raise ArgumentError, "#{what}: could not read #{text.inspect} (try e.g. 3000 mm, 300 cm, 10 ft or 10' 6\")"
    end

    def self.decimal_separator
      Sketchup::RegionalSettings.decimal_separator
    rescue StandardError
      '.'
    end

    def self.length(len_or_mm)
      Sketchup.format_length(len_or_mm.is_a?(Length) ? len_or_mm : len_or_mm.to_f.mm)
    end

    AREA = { 4 => ['m²', 0.0254**2], 1 => ['ft²', (1 / 12.0)**2] }.freeze # square inches -> unit

    def self.area(model, m2)
      name, per_in2 = AREA.fetch(model.options['UnitsOptions']['AreaUnit'], AREA[4])
      [(m2 / AREA[4][1]) * per_in2, name]
    end

    def self.volume(model, m3)
      name, per_in3 = VOLUME.fetch(model.options['UnitsOptions']['VolumeUnit'], VOLUME[4])
      [(m3 / VOLUME[4][1]) * per_in3, name] # m3 -> in3 -> project unit
    end
  end
end
