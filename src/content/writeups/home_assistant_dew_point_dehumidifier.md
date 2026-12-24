---
title: "Dual-ceiling dew-point dehumidifier control in Home Assistant"
seoTitle: "Dew-point dehumidifier control in Home Assistant"
date: 2026-12-20
image: "./images/dehumidifier-dew-point/ceilings-crossover.png"
description:
  "Drive a Home Assistant dehumidifier from two dew-point ceilings—cold window
  condensation and 55% RH—using a drop-in Jinja macro and external sensors."
---

This is a guide to stopping water condensation from forming on metal window
frames in cold weather, using dynamic dew-point limits, Zigbee temperature and
humidity sensors, smart dehumidifiers, and Home Assistant. The setup holds a
consistent relative humidity to prevent mold during wet weather and pulls
humidity lower only when outdoor temperatures drop, avoiding condensation
without wasting electricity year-round.

High indoor humidity creates two different problems. In cold weather, water
vapor condenses on metal window frames, pooling on sills and damaging paint or
wood. In mild weather, damp indoor air slows drying towels, lets dust mites
thrive, and encourages mildew in cool closets and exterior corners.

One fixed relative-humidity target cannot handle both across the year. On a cold
winter night, 50% RH in a 68 °F room still condenses on cold frames, so a fixed
55% target starts too late. Dropping that fixed target low enough for winter
over-dries the house on mild days, wastes electricity, and risks frosting the
coils. Guarding only against window condensation fails the other way, letting
indoor humidity pass 75% RH on mild, damp days.

The Home Assistant setup below converts both limits into **dew point** and
enforces whichever ceiling is lower. Driving each unit in `continuous` mode from
an external room sensor also works around the
[common Midea Cube sensor failure](https://www.reddit.com/r/Midea/comments/1w3zpk0/midea_smart_cube_30_humidity_fix_new_sensor/),
where onboard humidistats read well below room humidity.

## Stopping window condensation and indoor dampness

Preventing both problems takes two different limits because condensation on cold
frames and general room dampness track different measurements. Relative humidity
(`% RH`) measures how full the air is at its current temperature. Warming a room
lowers `% RH` without removing any water; cooling a room raises `% RH` without
adding any. Dew point (°F) measures actual water vapor in the air — the
temperature at which moisture starts condensing onto a cold surface.

To keep both in check year-round, this setup enforces whichever of two ceilings
is lower — one based on **dew point** and one based on **relative humidity**:

1. **Window-frame dew-point ceiling.** Estimates how cold the metal window frame
   gets from indoor and outdoor temperatures, then keeps the room's dew point
   just below that surface temperature so water cannot condense on the frame.
2. **General relative-humidity ceiling.** Caps mid-room air at `55% RH`. That
   gives closets and exterior wall corners, which run 3–5 °F cooler than the
   room, a buffer below the surface humidity where mold grows. It also stays
   near the range that dehydrates dust mites and stays above 45% RH, where
   refrigerant coils start to frost.

The controller converts both limits into dew point and follows whichever ceiling
is lower at the moment. Once drying starts, it runs until the room drops
`1.0 °F` below the active limit. That small stop gap prevents both long runs on
cooling nights and short-cycling in the morning.

With a 68.0 °F room, a `0.4` window-frame factor, a `1.0 °F` margin, a `55%` max
RH cap, and a `1.0 °F` stop gap, the two ceilings trade off automatically:

![Chart showing the active dehumidifier ceiling across outdoor temperatures from 20 to 65 °F in a 68 °F room. Below 41.7 °F outside, the window-frame ceiling governs (50.6% RH at 38 °F); above 41.7 °F, the 55% max RH ceiling governs instead of letting humidity rise toward 78.3% RH.](./images/dehumidifier-dew-point/ceilings-crossover.png)

| Scenario      | Outdoor |      Frame ceiling |     Max-RH ceiling | Active limit |            Shutoff | Governed by  |
| :------------ | ------: | -----------------: | -----------------: | -----------: | -----------------: | :----------- |
| Cold night    | 38.0 °F | 49.0 °F (50.6% RH) | 51.2 °F (55.0% RH) |  **49.0 °F** | 48.0 °F (48.8% RH) | Window frame |
| Mild damp day | 58.0 °F | 61.0 °F (78.3% RH) | 51.2 °F (55.0% RH) |  **51.2 °F** | 50.2 °F (52.9% RH) | Max RH       |

On the cold night, the window-frame ceiling pulls the room down to 50.6% RH
before condensation can form. On the mild damp day, the frame ceiling would not
trigger until 78.3% RH, so the 55% RH ceiling takes over.

## Calculating the limits

**Estimating window-frame temperature.** An interior window frame sits partway
between the outdoor and indoor air temperatures depending on how well it
insulates. A single weighting factor between `0` (outdoor temperature) and `1`
(room temperature) estimates the frame temperature from the two air readings:

```text
frame_temp     = outdoor_temp + factor * (room_temp - outdoor_temp)
frame_dp_limit = frame_temp - margin
```

A factor of `0.4` fits uninsulated steel or aluminum frames; thermally broken or
vinyl frames sit higher. An inexpensive IR thermometer on a cold morning
measures `frame_temp` directly, giving
`factor = (frame_temp - outdoor_temp) / (room_temp - outdoor_temp)`. A `1.0 °F`
margin keeps indoor dew point safely below the frame.

**Comparing both ceilings on one scale.** To compare the `55% RH` cap against
`frame_dp_limit`, the controller converts `55% RH` at the current room
temperature into an equivalent dew point using the Magnus approximation with
Alduchov–Eskridge (1996) constants (`b = 17.625`, `c = 243.04 °C`). The lower
value, `min(frame_dp_limit, max_rh_dp_limit)`, becomes the start threshold, and
subtracting the `1.0 °F` stop gap sets the shutoff threshold.

### Conservative outdoor temperature

When a home has multiple outdoor temperature sources, such as shaded Zigbee
sensors and a local weather integration, the controller should take the
**minimum** valid reading after bounding each source to `15–130 °F`. A
sun-warmed sensor then never underestimates window chill on the shaded side of
the house, and a dead sensor drops out cleanly instead of stalling the model.

## Home Assistant setup

The setup lives in two files inside the Home Assistant config directory:

- **`custom_templates/humidity.jinja`** holds the shared dew-point and
  two-ceiling math so multiple rooms can reuse one formula instead of repeating
  it across YAML sensors.
- **A package file** (`packages/humidity.yaml`) wires together the tuning
  sliders, computed sensors, and automation. Packages load via
  `packages: !include_dir_named packages` under `homeassistant:` in
  `configuration.yaml`; without packages enabled, each top-level YAML block
  below (`input_number:`, `template:`, `script:`, `automation:`) can go directly
  in `configuration.yaml` or its matching split file.

### How the pieces connect

![Four-stage Home Assistant dehumidifier control pipeline: external sensors and four shared tuning sliders feed window-frame and humidity.jinja limit calculations, which drive the on/off decision sensor and a queued automation calling the shared reconcile_dehumidifier script.](./images/dehumidifier-dew-point/ha-data-flow.png)

Data moves through four simple stages:

1. **Existing entities (inputs).** The package reads an external room
   temperature and dew-point sensor (`sensor.room_temperature`,
   `sensor.room_dew_point`), an outdoor temperature sensor
   (`sensor.outdoor_temperature`), and the dehumidifier
   (`humidifier.dehumidifier`, `select.dehumidifier_fan_speed`, and optionally
   `binary_sensor.dehumidifier_tank_full`). Many Zigbee sensors expose dew point
   directly; otherwise, a template sensor can call `dew_point_from_rh_f` from
   `humidity.jinja`. An optional `binary_sensor.peak_electricity_hours` pauses
   drying during time-of-use peak windows (drop those conditions if not used).
2. **Tuning helpers (`input_number`).** Four UI sliders set the max relative
   humidity (`55%`), window-frame factor (`0.4`), condensation margin
   (`1.0 °F`), and stop gap (`1.0 °F`).
3. **Computed sensors (`template`).** One sensor estimates the window-frame
   temperature, a second calls `dew_point_limit` from `humidity.jinja` to pick
   the lower ceiling, and a binary sensor (`room_dehumidifier_needed`) turns on
   above that limit and stays on until dew point drops by the stop gap. A
   separate latch holds tank-full alerts across brief Wi-Fi dropouts.
4. **Control (`script` + `automation`).** Whenever `room_dehumidifier_needed`
   flips, peak hours start or end, the dehumidifier reconnects, or Home
   Assistant restarts, the automation calls a shared script to switch the unit
   on (in `continuous` mode on `low` fan) or off.

To install it, save `custom_templates/humidity.jinja`, add the package YAML with
entity IDs matched to the house, and restart Home Assistant once (custom
templates and new helpers load on restart). Adding a second dehumidified room
only duplicates the room's sensors and automation; the math helper, tuning
sliders, and control script are already shared.

### 1. Shared math helper (`custom_templates/humidity.jinja`)

Home Assistant YAML templates cannot share functions across sensors, so this
file puts the two-ceiling calculation in one place. Every `float` filter keeps
an explicit default so startup unknowns never raise template errors; when an
input is unavailable, `dew_point_limit` returns `none`, which fails
`| is_number` cleanly inside a sensor's `availability:` check.

```jinja
{# Convert room temperature (°F) and target relative humidity (%) to dew point
   (°F) using the Alduchov-Eskridge Magnus approximation. -#}
{%- macro dew_point_from_rh_f(temp_f, rh_pct) -%}
  {# Clamp RH to valid bounds and convert room temperature from °F to °C. -#}
  {%- set rh = (rh_pct | float(55)) | clamp(1.0, 100.0) -%}
  {%- set tc = ((temp_f | float(65)) - 32.0) / 1.8 -%}
  {# Magnus constants (Alduchov & Eskridge, 1996) and intermediate gamma term. -#}
  {%- set b = 17.625 -%}
  {%- set c = 243.04 -%}
  {%- set gamma = ((rh / 100.0) | log) + (b * tc) / (c + tc) -%}
  {# Invert Magnus for dew point in °C, convert back to °F, and trim whitespace. -#}
  {{- (((c * gamma) / (b - gamma)) * 1.8 + 32.0) | round(1) -}}
{%- endmacro -%}

{# Return the lower of the two dew-point ceilings (°F) for a room,
   or `none` if no valid ceiling can be computed. -#}
{%- macro dew_point_limit(room_temp_entity, frame_temp_entity) -%}
  {# 1. Read the room temperature, estimated frame temp, and tuning helpers. -#}
  {%- set room_temp = states(room_temp_entity) -%}
  {%- set frame_temp = states(frame_temp_entity) -%}
  {%- set margin = states('input_number.condensation_margin') -%}
  {%- set max_rh = states('input_number.dehumidifier_max_humidity') -%}

  {# 2. Guard against startup unknowns and out-of-range readings. -#}
  {%- set room_ok = (room_temp | is_number) and 15 <= (room_temp | float(0)) <= 130 -%}
  {%- set rh_ok = (max_rh | is_number) and 1 <= (max_rh | float(0)) <= 100 -%}

  {# 3. Compute the window-frame ceiling (frame temperature minus margin). -#}
  {%- set frame_ceiling = ((frame_temp | float(0)) - (margin | float(0))) | round(1)
       if (frame_temp | is_number) and (margin | is_number) else none -%}

  {# 4. Convert the max % RH cap into an equivalent dew point at room temp. -#}
  {%- set rh_ceiling = (dew_point_from_rh_f(room_temp, max_rh) | float(0))
       if room_ok and rh_ok else none -%}

  {# 5. Return whichever valid ceiling is lower. -#}
  {%- set limits = [frame_ceiling, rh_ceiling] | reject('none') | list -%}
  {{- ((limits | min) | round(1)) if limits else none -}}
{%- endmacro -%}
```

### 2. Tuning helpers (`packages/humidity.yaml`)

Add these `input_number:` helpers to `packages/humidity.yaml` (or directly in
`configuration.yaml`) to expose the four limits as live UI sliders.

```yaml
input_number:
  dehumidifier_max_humidity:
    name: "Max indoor relative humidity"
    icon: mdi:water-percent
    unit_of_measurement: "%"
    initial: 55
    min: 40
    max: 70
    step: 1
  window_frame_factor:
    name: "Window frame temperature factor"
    icon: mdi:window-closed-variant
    initial: 0.4
    min: 0
    max: 1
    step: 0.05
  condensation_margin:
    name: "Condensation margin"
    icon: mdi:thermometer-water
    unit_of_measurement: "°F"
    initial: 1.0
    min: 0
    max: 10
    step: 0.5
  dehumidifier_stop_gap:
    name: "Dehumidifier stop gap"
    icon: mdi:arrow-collapse-down
    unit_of_measurement: "°F"
    initial: 1.0
    min: 0.5
    max: 10
    step: 0.5
```

### 3. Limit and decision sensors (`packages/humidity.yaml`)

Add this `template:` block to `packages/humidity.yaml` (or directly in
`configuration.yaml`).

When the room's dew point sits between the start limit and the shutoff limit
(`limit - gap <= dew <= limit`), `room_dehumidifier_needed` keeps whatever state
it already had (`this.state`), staying `on` while finishing a drying cycle and
`off` while idle. At Home Assistant startup, before `this.state` is `on` or
`off`, it falls back to whether the dehumidifier is already running so a restart
mid-cycle neither cuts a run short nor starts a new one.

The tank-full latch uses the same `this.state` pattern across Wi-Fi dropouts. If
the dehumidifier goes `unavailable` while full, the latch stays `on` and clears
only after one full minute of confirmed `off`.

```yaml
template:
  - sensor:
      - name: "Room window frame temperature"
        unique_id: "room-window-frame-temperature"
        unit_of_measurement: "°F"
        state_class: "measurement"
        device_class: "temperature"
        state: |
          {% set factor = states('input_number.window_frame_factor') | float(0) %}
          {% set inside = states('sensor.room_temperature') | float(0) %}
          {% set outside = states('sensor.outdoor_temperature') | float(0) %}
          {{ (outside + factor * (inside - outside)) | round(1) }}
        availability: |
          {% set inside = states('sensor.room_temperature') %}
          {{ states('input_number.window_frame_factor') | is_number and
             inside | is_number and 15 <= (inside | float(0)) <= 130 and
             states('sensor.outdoor_temperature') | is_number }}

      - name: "Room dehumidifier dew point limit"
        unique_id: "room-dehumidifier-dew-point-limit"
        unit_of_measurement: "°F"
        state_class: "measurement"
        device_class: "temperature"
        icon: mdi:water-alert
        state: |
          {% from 'humidity.jinja' import dew_point_limit %}
          {{ dew_point_limit('sensor.room_temperature', 'sensor.room_window_frame_temperature') }}
        availability: |
          {% from 'humidity.jinja' import dew_point_limit %}
          {{ dew_point_limit('sensor.room_temperature', 'sensor.room_window_frame_temperature') | is_number }}

  - binary_sensor:
      - name: "Room dehumidifier needed"
        unique_id: "room-dehumidifier-needed"
        icon: mdi:water-alert
        state: |
          {% set dew = states('sensor.room_dew_point') | float(0) %}
          {% set limit = states('sensor.room_dehumidifier_dew_point_limit') | float(0) %}
          {% set gap = states('input_number.dehumidifier_stop_gap') | float(0) %}
          {% if dew > limit %} true
          {% elif dew < limit - gap %} false
          {% elif this.state in ('on', 'off') %} {{ this.state == 'on' }}
          {% else %} {{ is_state('humidifier.dehumidifier', 'on') }}
          {% endif %}
        availability: |
          {{ states('input_number.dehumidifier_stop_gap') | is_number and
             states('sensor.room_dew_point') | is_number and
             states('sensor.room_dehumidifier_dew_point_limit') | is_number }}

      - name: "Room dehumidifier tank full latch"
        unique_id: "room-dehumidifier-tank-full-latch"
        device_class: "problem"
        delay_off:
          minutes: 1
        state: |
          {% set raw = states('binary_sensor.dehumidifier_tank_full') %}
          {% if raw in ('on', 'off') %}
            {{ raw == 'on' }}
          {% else %}
            {{ this.state is defined and this.state == 'on' }}
          {% endif %}
```

### 4. Control script and automation (`packages/humidity.yaml`)

Add these `script:` and `automation:` blocks to `packages/humidity.yaml` (or
split them into `scripts.yaml` and `automations.yaml`).

A shared `mode: parallel` script handles multiple rooms concurrently, while each
room's `mode: queued` automation serializes overlapping transitions around its
`wait_template` steps. The `from: [unavailable, unknown]` trigger reconciles the
unit automatically after a Wi-Fi drop.

```yaml
script:
  reconcile_dehumidifier:
    alias: "Reconcile dehumidifier state"
    mode: parallel
    fields:
      dehumidifier:
        required: true
      drying_sensor:
        required: true
      fan_speed_select:
        required: true
    sequence:
      - condition: template
        value_template: "{{ has_value(dehumidifier) }}"
      - choose:
          - conditions:
              - condition: template
                value_template: >-
                  {{ is_state('binary_sensor.peak_electricity_hours', 'on') or
                     is_state(drying_sensor, 'off') }}
            sequence:
              - if:
                  - condition: template
                    value_template: "{{ is_state(dehumidifier, 'on') }}"
                then:
                  - action: humidifier.turn_off
                    target:
                      entity_id: "{{ dehumidifier }}"
          - conditions:
              - condition: template
                value_template: >-
                  {{ is_state(drying_sensor, 'on') and
                     is_state('binary_sensor.peak_electricity_hours', 'off') }}
            sequence:
              - if:
                  - condition: template
                    value_template: "{{ is_state(dehumidifier, 'off') }}"
                then:
                  - action: humidifier.turn_on
                    target:
                      entity_id: "{{ dehumidifier }}"
                  - wait_template: "{{ is_state(dehumidifier, 'on') }}"
                    timeout: "00:01:00"
                    continue_on_timeout: false
              - if:
                  - condition: template
                    value_template: >-
                      {{ state_attr(dehumidifier, 'mode') != 'continuous' }}
                then:
                  - action: humidifier.set_mode
                    target:
                      entity_id: "{{ dehumidifier }}"
                    data:
                      mode: "continuous"
                  - wait_template: >-
                      {{ state_attr(dehumidifier, 'mode') == 'continuous' }}
                    timeout: "00:01:00"
                    continue_on_timeout: false
              - if:
                  - condition: template
                    value_template: >-
                      {{ has_value(fan_speed_select) and
                         not is_state(fan_speed_select, 'low') }}
                then:
                  - action: select.select_option
                    target:
                      entity_id: "{{ fan_speed_select }}"
                    data:
                      option: "low"

automation:
  - id: "room_dehumidifier_control"
    alias: "Room dehumidifier control"
    mode: queued
    triggers:
      - trigger: state
        entity_id:
          - binary_sensor.room_dehumidifier_needed
          - binary_sensor.peak_electricity_hours
        to: ~
      - trigger: state
        entity_id: humidifier.dehumidifier
        from:
          - "unavailable"
          - "unknown"
        to:
          - "on"
          - "off"
      - trigger: homeassistant
        event: start
    actions:
      - action: script.reconcile_dehumidifier
        data:
          dehumidifier: humidifier.dehumidifier
          drying_sensor: binary_sensor.room_dehumidifier_needed
          fan_speed_select: select.dehumidifier_fan_speed
```

## Hardware quirks: Midea Cube and `midealocal`

I run this package on two Midea Cube units over `midealocal`. Four device quirks
shaped the script above:

- **The built-in sensor under-reads while running.** Because the onboard sensor
  sits near dried exhaust air, it reads roughly 30 percentage points lower than
  a Zigbee sensor across the room. Driving the unit in `continuous` mode and
  toggling power from an external room sensor bypasses the onboard humidistat
  completely.
- **Fire-and-forget packets need `wait_template` barriers.** `midealocal` packs
  all device settings into one `MessageA1Set` frame. Back-to-back `turn_on`,
  `set_mode`, and `select_option` calls let a later packet snapshot a stale mode
  or lose the `low` fan setting to a firmware mode-entry reset. Waiting for `on`
  before `set_mode`, and for `continuous` before `select_option`, eliminates
  that race.
- **Why `low` fan speed.** On the Midea Cube, `low` cuts broadband air-rush
  noise by roughly 2–6 dBA while dropping airflow by only ~10–18% CFM. Slower
  airflow over the same evaporator runs the coil colder with longer dwell time,
  which lowers the Sensible Heat Ratio and condenses more water per pass.
  Moisture pull-down slows by only ~5–15% with virtually unchanged efficiency,
  though a colder coil enters defrost slightly more often when winter room air
  drops near 60–62 °F.
- **Muting the beep.** Midea A1 units do not persist mute state on-device, and
  `midealocal` embeds `prompt_tone` in every `MessageSet` packet. Adding this
  automation to `packages/humidity.yaml` (or `automations.yaml`) keeps the
  prompt-tone switch forced `off` and silences every automated toggle:

```yaml
automation:
  - id: "dehumidifier_mute_prompt_tone"
    alias: "Mute dehumidifier prompt tone"
    mode: queued
    triggers:
      - trigger: state
        entity_id: switch.dehumidifier_prompt_tone
        to: "on"
      - trigger: homeassistant
        event: start
    conditions:
      - condition: state
        entity_id: switch.dehumidifier_prompt_tone
        state: "on"
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.dehumidifier_prompt_tone
```

## References

- US EPA,
  [A Brief Guide to Mold, Moisture, and Your Home](https://www.epa.gov/mold/brief-guide-mold-moisture-and-your-home)
  (EPA 402-K-02-003) — keep indoor RH below 60% (ideally 30–50%).
- Arundel, Sterling, Biggin & Sterling (1986),
  [Indirect health effects of relative humidity in indoor environments](https://pmc.ncbi.nlm.nih.gov/articles/PMC1474709/),
  _Environ. Health Perspect._ 65:351–361 — 40–60% RH optimum zone ("Sterling
  chart").
- Arlian, Neal, Morgan et al. (2001),
  [Reducing relative humidity is a practical way to control dust mites and their allergens in homes in temperate climates](https://pubmed.ncbi.nlm.nih.gov/11149998/),
  _J. Allergy Clin. Immunol._ 107(1):99–104 — dust mites dehydrate near/below
  50% RH.
- ANSI/ASHRAE Std 62.1 & Std 160; ISO 13788:2012 — interior surface temperature
  estimation and critical surface humidity for condensation and mold.
- Alduchov & Eskridge (1996), _Improved Magnus form approximation of saturation
  vapor pressure_, _J. Appl. Meteorol._ 35(4):601–609 — Magnus constants
  `b = 17.625`, `c = 243.04 °C`.
