# frozen_string_literal: true

require 'json'

module ArchitectAI
  # Site and climate: the owner gives a place (address, name, Google Maps link or lat/lon), the floor or height of the space
  # and optionally the facing of the main facade. The engine (site.py) reads the surroundings and the climate from free,
  # no-key services and works out the sun; this file runs it as a job, keeps the last result on the model so the page can
  # reload it, sets SketchUp shadows to the site and opens the place in the browser. No Google Maps API is used.
  module Site
    SITE_DICT = 'ArchitectAI_site'
    LAST_KEY = 'last'

    def self.model = Sketchup.active_model

    def self.num(v)
      s = v.to_s.strip
      s.empty? ? nil : Float(s)
    rescue ArgumentError, TypeError
      nil
    end

    # The last lookup stored on the model, or nil.
    def self.last
      raw = model.get_attribute(SITE_DICT, LAST_KEY)
      raw.is_a?(String) && !raw.empty? ? JSON.parse(raw) : nil
    rescue JSON::ParserError
      nil
    end

    def self.store(result)
      model.start_operation('ARCHITECT AI: store site lookup', true)
      model.set_attribute(SITE_DICT, LAST_KEY, JSON.generate(result))
      model.commit_operation
    rescue StandardError
      model.abort_operation
      raise
    end

    def self.summary(d)
      loc = d['location'] || {}
      kp = d.dig('climate', 'koppen')
      ann = d.dig('climate', 'annual')
      bits = [loc['name'] || loc['display_name'] || 'Site']
      bits << "Koppen #{kp['code']} (#{kp['name']})" if kp
      bits << "#{ann['tmean_c']} C mean, #{ann['precip_mm']} mm rain a year" if ann
      warn_n = Array(d['warnings']).size
      bits << "#{warn_n} part(s) unavailable" if warn_n.positive?
      bits.join(', ')
    end

    # args: query (address, place or pasted map link) or lat + lon; floor or height_m; facing_deg; radius_m; roof_area_m2;
    # default_levels; refresh (true = ignore the cache)
    def self.lookup(args, &done)
      params = { 'query' => args['query'].to_s.strip }
      %w[lat lon floor height_m facing_deg radius_m roof_area_m2 default_levels].each do |k|
        v = num(args[k])
        params[k] = v unless v.nil?
      end
      params['refresh'] = true if args['refresh'] == true
      if params['query'].empty? && !(params.key?('lat') && params.key?('lon'))
        return done.call(false, 'Give an address, a place name, a Google Maps link or lat and lon', nil)
      end

      Jobs.run('site.lookup', params, label: 'Site and climate') do |ok, d|
        if ok && d.is_a?(Hash)
          begin
            store(d)
          rescue StandardError => e
            d['warnings'] = Array(d['warnings']) + ["The lookup could not be stored on the model (#{e.message})"]
          end
          done.call(true, summary(d), d)
        else
          done.call(false, d.to_s, nil)
        end
      end
    end

    # The stored lookup, for reloading the page.
    def self.last_lookup(_args, &done)
      d = last
      d ? done.call(true, summary(d), d) : done.call(true, 'No site lookup stored in this model yet', nil)
    end

    # args: lat, lon (else the stored lookup), date YYYY-MM-DD, time HH:MM local, utc_offset_h. No date and time = now.
    def self.sun(args, &done)
      stored = last
      lat = num(args['lat']) || stored&.dig('location', 'lat')
      lon = num(args['lon']) || stored&.dig('location', 'lon')
      return done.call(false, 'Give lat and lon, or run a site lookup first', nil) unless lat && lon

      params = { 'lat' => lat, 'lon' => lon }
      params['date'] = args['date'].to_s unless args['date'].to_s.empty?
      params['time'] = args['time'].to_s unless args['time'].to_s.empty?
      off = num(args['utc_offset_h']) || (args['lat'].nil? ? stored&.dig('location', 'utc_offset_h') : nil)
      params['utc_offset_h'] = off if off
      Jobs.run('site.sun', params, label: 'Sun position') do |ok, d|
        if ok
          done.call(true, "Sun #{d['altitude_deg']} deg high, azimuth #{d['azimuth_deg']} deg (#{d['compass']}) at #{d['time']} on #{d['date']}", d)
        else
          done.call(false, d.to_s, nil)
        end
      end
    end

    # Sets SketchUp's shadow settings from the stored lookup: latitude, longitude, time zone, north angle.
    # args: north_angle (degrees, default 0 = the model Y axis points north), date + time (local) to set the shadow time,
    # show_shadows (default true).
    def self.apply_sun(args, &done)
      d = last
      loc = d && d['location']
      return done.call(false, 'Run a site lookup first: there is no location stored in this model', nil) unless loc

      si = model.shadow_info
      north = num(args['north_angle']) || 0.0
      model.start_operation('ARCHITECT AI: site sun', true)
      begin
        si['Latitude'] = loc['lat'].to_f
        si['Longitude'] = loc['lon'].to_f
        si['TZOffset'] = loc['utc_offset_h'].to_f
        si['NorthAngle'] = north
        si['City'] = loc['city'].to_s unless loc['city'].to_s.empty?
        si['Country'] = loc['country'].to_s unless loc['country'].to_s.empty?
        si['DisplayShadows'] = true unless args['show_shadows'] == false
        if args['date'].to_s =~ /\A(\d{4})-(\d{2})-(\d{2})\z/
          y, mo, dd = Regexp.last_match.captures.map(&:to_i)
          hh, mi = (args['time'].to_s =~ /\A(\d{1,2}):(\d{2})/ ? [Regexp.last_match(1).to_i, Regexp.last_match(2).to_i] : [12, 0])
          si['ShadowTime'] = Time.utc(y, mo, dd, hh, mi) - (loc['utc_offset_h'].to_f * 3600)
        end
        model.commit_operation
      rescue StandardError
        model.abort_operation
        raise
      end
      sd = si['SunDirection']
      data = { 'lat' => si['Latitude'], 'lon' => si['Longitude'], 'tz_offset_h' => si['TZOffset'], 'north_angle' => si['NorthAngle'],
               'shadow_time_utc' => si['ShadowTime'].to_s, 'sun_direction' => sd.respond_to?(:to_a) ? sd.to_a.map { |x| x.round(4) } : nil }
      done.call(true, "Shadows set to #{loc['name'] || 'the site'} (lat #{data['lat'].round(4)}, lon #{data['lon'].round(4)}, UTC#{'%+g' % data['tz_offset_h']})", data)
    end

    # args: provider google (default) | osm; lat, lon (else the stored lookup)
    def self.open_map(args, &done)
      stored = last
      lat = num(args['lat']) || stored&.dig('location', 'lat')
      lon = num(args['lon']) || stored&.dig('location', 'lon')
      return done.call(false, 'Give lat and lon, or run a site lookup first', nil) unless lat && lon

      osm = args['provider'].to_s == 'osm'
      url = if osm
              format('https://www.openstreetmap.org/?mlat=%.6f&mlon=%.6f#map=18/%.6f/%.6f', lat, lon, lat, lon)
            else
              format('https://www.google.com/maps/search/?api=1&query=%.6f,%.6f', lat, lon)
            end
      UI.openURL(url)
      done.call(true, "Opened the place in #{osm ? 'OpenStreetMap' : 'Google Maps'} in your browser", { 'url' => url, 'provider' => osm ? 'osm' : 'google' })
    end
  end

  module Actions
    def self.site_lookup(args, &done) = guard(done) { Site.lookup(args, &done) }
    def self.site_last(args, &done) = guard(done) { Site.last_lookup(args, &done) }
    def self.site_sun(args, &done) = guard(done) { Site.sun(args, &done) }
    def self.site_apply_sun(args, &done) = guard(done) { Site.apply_sun(args, &done) }
    def self.site_open_map(args, &done) = guard(done) { Site.open_map(args, &done) }
  end
end
