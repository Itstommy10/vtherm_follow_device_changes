<p align="center">
  <img src="custom_components/vtherm_follow_device_changes/brand/icon@2x.png" alt="VTherm Follow Device Changes" width="256" height="256">
</p>

<h1 align="center">VTherm Follow Device Changes</h1>

<p align="center">
  <a href="https://github.com/jmcollin78/vtherm_follow_device_changes/releases"><img src="https://img.shields.io/github/release/jmcollin78/vtherm_follow_device_changes.svg?style=flat-square&amp;include_prereleases" alt="GitHub Release"></a>
  <a href="https://github.com/jmcollin78/vtherm_follow_device_changes/commits/main"><img src="https://img.shields.io/github/commit-activity/m/jmcollin78/vtherm_follow_device_changes.svg?style=flat-square" alt="GitHub Activity"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square" alt="License: MIT"></a>
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=flat-square" alt="HACS"></a>
  <a href="https://www.buymeacoffee.com/jmcollin78"><img src="https://img.shields.io/badge/Buy%20Me%20A%20Coffee-FFDD00?style=flat-square&amp;logo=buy-me-a-coffee&amp;logoColor=black" alt="Buy Me A Coffee"></a>
</p>

A [Versatile Thermostat](https://github.com/jmcollin78/versatile_thermostat) plugin
that follows the changes made **on the physical device** — a setpoint turned on the
equipment as well as an HVAC mode selected there — and applies them to the
thermostat as ordinary user gestures, with a bounded debounce, an echo filter, a
post-off window and a budget against command loops.

The plugin is a *feature manager* of Versatile Thermostat: it does not replace the
thermostat, it plugs into it through `vtherm_api`. It replaces a built-in feature of
the core whose behaviour is now configurable per thermostat.

- [What it does](#what-it-does)
- [Installation](#installation)
- [Turning the core feature off](#turning-the-core-feature-off)
- [The switch](#the-switch)
- [Settings](#settings)
- [Dashboard card and widget](#dashboard-card-and-widget)
- [Accepted limitations](#accepted-limitations)
- [Contributing](#contributing)

## What it does

When someone turns the knob, presses a button on the TRV, or otherwise changes the
target temperature **on the equipment itself**, the thermostat sitting above that
equipment has no idea it happened. Enabled, this plugin notices the change and
forwards it to the thermostat as an ordinary user gesture, so the thermostat's
regulation and its regime follow the physical reality instead of fighting it.

Selecting an HVAC mode on the equipment — heating to off, off to heating, changing
the mode of a multi-mode unit — is followed the same way. The mode is adopted only
for a real transition towards a mode the thermostat offers, and a mode that is
already the one in force is read as an echo rather than as a gesture.

A change is not forwarded blindly. Before a command is emitted, the plugin checks:

| Check                   | Why                                                                                                            |
| ----------------------- | -------------------------------------------------------------------------------------------------------------- |
| **Echo**                | A report equal to the value the plugin itself just sent is its own reflection, not a user gesture.             |
| **Ambiguity**           | A report within a few steps of the last sent value cannot be told apart from a rounding artefact.              |
| **Bounds**              | A value outside the thermostat's own minimum and maximum is refused rather than clamped.                       |
| **Post-off window**     | The equipment reports its own "off" setpoint right after being switched off; that is not a gesture.            |
| **HVAC mode alignment** | A mode reported by one equipment while another still reports the previous one is a transition, not a decision. |
| **Budget**              | A device that keeps reporting new values cannot induce an unbounded number of commands.                        |
| **Gate**                | With the switch off, nothing happens at all.                                                                   |

Every verdict — a setpoint or a mode forwarded, ignored as an echo, refused as
ambiguous or as a mode the thermostat does not offer, held back by the budget — is
recorded in a bounded trace and published as a thermostat attribute, which is what
the widget displays.

### Changes made while Home Assistant was not running

A setpoint changed on the equipment while Home Assistant was stopped is not a
state change Home Assistant can observe: the equipment simply reports the new value
when it comes back. Without help, the thermostat would restore its own setpoint
and send it, overwriting the change.

When the switch is on, the plugin therefore compares, once at startup and before
the thermostat sends anything, the setpoint each equipment reports with the one
the thermostat had sent before the shutdown (read from the state Home Assistant
stored for the thermostat). A different value is adopted as a manual gesture, like
a live change. It is not adopted when the thermostat or the equipment is off,
before or now, when an equipment is unavailable or not initialized yet, when the
difference is within the ambiguity tolerance, when the value is outside the
thermostat bounds, when several equipments moved to different values, or when the
budget is exhausted. An equipment still holding the value it was sent shows no
change, so a cached or restored device state is never adopted.

## Installation

### HACS

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=jmcollin78&repository=vtherm_follow_device_changes&category=Integration)

1. In HACS, open **Integrations** → the three-dot menu → **Custom repositories**.
2. Add `https://github.com/jmcollin78/vtherm_follow_device_changes` with category
   **Integration**.
3. Install it, then restart Home Assistant.

The built dashboard bundle
(`vtherm-follow-device-changes.js`) is committed under
`custom_components/vtherm_follow_device_changes/www/`, so HACS installs a working
integration with **no build step**.

### Manual

Copy `custom_components/vtherm_follow_device_changes/` into your Home Assistant
`config/custom_components/` folder and restart.

### Requirements

- Home Assistant 2026.11 or later.
- Versatile Thermostat, installed and configured.
- `vtherm_api>=0.14.1` (declared in the manifest, installed by Home Assistant).

`vtherm_dashboard` is **optional**. Without it the plugin, the switch and the
policy work exactly the same; only the configuration card and the widget are
absent, and no error is logged for that absence. With it, the feature becomes
comfortable to use — see [Dashboard card and widget](#dashboard-card-and-widget).

## Turning the core feature off

This is the one step that matters, and it is the one step that is easy to forget.

The core Versatile Thermostat has its own "follow the underlying device changes"
switch. This plugin **takes over its entity identifier** on first setup, so the
entity you already have keeps its identity — but the core feature must be
disabled, or both implementations will react to the same report and the second
one will see the first one's command as an echo.

1. Open the thermostat in Home Assistant.
2. Find the core switch whose entity id ends with
   `_follow_underlying_temp_change` (its friendly name is built from the
   thermostat name, so it reads "*your thermostat* follow underlying temperature
   change").
3. **Turn it off.**
4. Turn this plugin's switch on, from the same device page.

Do this before enabling the plugin's switch. Doing it the other way round is not
destructive — the plugin refuses rather than doubles — but the thermostat may
emit one redundant command while both are on.

## The switch

The plugin creates **one switch per eligible thermostat**, at install time, without
requiring any configuration:

- It is attached to the **thermostat's device**, not to the integration's, and its
  entity category is *config*, so it sits with the other settings of that
  thermostat.
- It adopts the **historical identifier** of the core switch. The entity you
  already had keeps its entity id, its name and its place in your dashboards and
  automations. The old entity moves to the plugin's ownership; nothing else about
  it changes.
- If the identifier is still held by the core when the plugin is set up, the
  plugin **waits and retries** instead of creating a suffixed duplicate. A
  suffixed duplicate would be a second entity reacting to the same device, which
  is precisely what causes command loops. The retries are bounded, so an
  identifier held by somebody else is not chased forever; the next registry
  change still tries again.
- If the identifier belongs to an **unrelated** entity, setup fails for that
  thermostat with a message naming the conflicting entity, and the other
  thermostats are unaffected.

Only thermostats declaring `thermostat_over_climate` are eligible: a thermostat
over a switch or over a valve drives no underlying climate entity, so it has no
device setpoint to follow. Valve *regulation* is a mode of an `over_climate`
thermostat, not another type, so those thermostats are eligible. A thermostat
created after installation gets its switch on the next registry change, without
reinstalling anything; a thermostat deleted or reconfigured to an incompatible
type loses its switch while the others keep theirs.

Turning the switch **off** stops the policy and discards whatever it was about to
decide. It never touches the stored configuration: turning it back on resumes with
exactly the values that were in force.

## Settings

> [!WARNING]
> **The settings below are safeguards against control loops, not preferences.**
> Each device this plugin follows is commanded by two mechanisms at once:
> Versatile Thermostat, and the device's own logic. Each one reacts to what the
> other sends, so the pair can settle into a loop of commands that neither side is
> able to break on its own. The debounce, the ambiguity threshold, the post-off
> window and the budget all exist to bound that loop.
>
> Loosening or disabling them — a debounce at its 1 s minimum,
> `off_settle_delay_sec` at 0 so the post-off window never applies,
> `max_induced_commands` raised to its 20 maximum — can cause an incident, or
> leave Home Assistant itself unresponsive while it processes an endless stream of
> commands. **Only change a setting if you have understood how it works and are
> certain of what you are doing.** No incident on your Home Assistant or on the
> equipment it controls can be attributed to Versatile Thermostat.

Six settings, per thermostat (a *dedicated* entry) or installation-wide (the
*global* entry). A dedicated entry **replaces** the global one entirely rather
than overriding individual keys, so a configured thermostat is never a silent mix
of two scopes.

The global entry holds installation-wide defaults and is created by the
configuration flow, **never by setup**. The first **Add integration** creates it
with the built-in values and stops there — no menu, no form, since the entry
carries the defaults and is edited afterwards from the integration's options. The
next **Add integration** opens the thermostat form directly, because the only
thing left to add is a configuration for one thermostat. Repeat it as many times
as there are thermostats to configure.

A dedicated entry is only created once the global entry exists: it is seeded from
it, so there is nothing to seed an override from before that. The central
configuration is also what the dashboard's central page edits.

| Setting                                   | Key                              | Default | Bounds  | Unit     | What it does                                                                                                                                                             |
| ----------------------------------------- | -------------------------------- | ------- | ------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Debounce before adopting a setpoint       | `candidate_delay_sec`            | 5       | 1 – 30  | s        | How long the equipment must report the same setpoint before the plugin forwards it. A repeated identical report does not restart it by default.                          |
| Post-off window                           | `off_settle_delay_sec`           | 15      | 0 – 120 | s        | Setpoint reports arriving within this window after an off command are ignored. **0 disables the window.**                                                                |
| Commands allowed per intention            | `max_induced_commands`           | 10      | 0 – 20  | commands | The number of extra followed changes the plugin may apply for one user gesture. One followed change costs one unit, however many equipments it drives. **0 suspends induced commands entirely.** Ordinary thermostat commands are never counted. |
| Budget reset period                       | `budget_reset_delay_sec`         | 300     | 0 – 3600 | s       | How long the budget stays as it is after the last command the plugin induced. Once this period elapses without any induced command, the budget is restored. **0 disables the automatic reset: only a gesture on the thermostat restores the budget then.** |
| Ambiguity threshold (in steps)            | `ambiguity_step_ratio`           | 1       | 0 – 5   | steps    | A reported setpoint whose gap to the last sent one does not exceed this many equipment steps is treated as a rounding artefact and ignored. **0 keeps only the exact echo; 1 ignores a one-step report; 5 tolerates up to five steps.** |
| Restart the debounce on a repeated report | `restart_candidate_on_duplicate` | off     | —       | —        | When on, a report repeating the pending one waits the debounce again *from now*. Off keeps the first deadline.                                                           |

The debounce ceiling is **30 s**, the core's preset-expiration hold limit: a
configured debounce can never outlive the guarantee the thermostat gives about its
own timed preset. Every default satisfies its own bounds.

The values are declared once, in `CONFIG_FIELDS`, and that single declaration
drives the config flow, the options form and the dashboard write path. A value
accepted by one is accepted by the others, and a value changed in the declaration
changes the form.

## Dashboard card and widget

Applied from Home Assistant's own screens, this feature asks the user to know which
of the six settings to change, in which scope, for which thermostat. With
[`vtherm_dashboard`](https://github.com/jmcollin78/vtherm_dashboard) installed, none
of that is asked: the plugin registers an entry in the dashboard's menu, a
configuration card and a widget, all seeded from the values actually in force.
**Using the dashboard is what makes this feature simple to use and simple to
configure** — the settings, what they do and the decisions they produce are shown
rather than inferred from a thermostat attribute.

With the dashboard present, the plugin:

- serves its bundle under `/vtherm_follow_device_changes_static/`, versioned by the
  manifest version so an update is picked up instead of a cached file;
- declares itself to the dashboard once, and withdraws the declaration on unload
  so a reload declares it again instead of duplicating it.

The plugin's page is reached from the dashboard's own menu, next to the pages of the
sibling plugins:

![The Follow device changes entry in the vtherm_dashboard menu](images/dashboard-menu.png)

The **configuration card** shows the six settings of the selected thermostat with
the scope in force, seeded from the effective values. Discard restores them; save
sends only the fields you changed. A refused save keeps your draft and marks the
faulty field with the reason, and reports **every** faulty key at once. Below the
form, a drawing replays what the current values would do to a set of sample
reports — drawn from the values only, never from a recorded history, so it is the
same drawing on a thermostat that has never decided anything.

![The configuration card: the six settings in force, and the drawing that replays what they would do](images/config-panel.png)

On a thermostat's page, inherited central values are read-only. **Use dedicated
settings** copies the current central values without changing how the thermostat
behaves. **Return to central settings** asks for confirmation, deletes only
that thermostat's dedicated settings, and applies the current central values.
These scope actions take effect immediately, independently of Save and Discard.
They do not change the follow switch. Only Home Assistant administrators can
read or change these settings through the dashboard. If a change is saved but
cannot be applied to a running thermostat, the card reports that separately.

The same card is also offered in the **central configuration** of the dashboard,
under *Optional features*, next to the pages of the sibling plugins. That page
belongs to the installation rather than to a thermostat: it reads and writes the
**global** entry, states that scope, and offers no action that would make the
values specific to one thermostat. When no entry exists yet it is read-only, since
there would be nothing to write to.

The **widget** shows the recent verdicts of the thermostat and, above them, the
state of its induced-command budget. It is visible only while the switch is on,
and displays an explicit empty state when nothing has been decided yet: an absent
attribute means *the policy is off*, an empty one means *it is on and has decided
nothing*, and the widget never shows a zero it did not observe.

![The thermostat widget: the budget line, then the recent verdicts](images/vtherm-widget.png)

The budget line reads the consumed count against the maximum — `Budget 3 / 10` —
and marks it exhausted once the count reaches the maximum. It deliberately shows
the two published counts and never a remainder: the policy admits a demand already
in flight when the ceiling is reached, so the count can pass the maximum and a
subtracted remainder could be negative. A thermostat whose state carries no budget
shows a missing value, not a zero — "nothing published" and "nothing spent" are two
different facts.

While an inactivity window is armed the line also states when the budget comes
back: `next restore in 4 min`, counted down to the instant the integration
publishes. The instant is published rather than a remaining duration, because a
duration would already be stale by the time the state is read; the widget derives
the minutes itself and redraws at the boundary where the label changes, so the
countdown advances without waiting for the next decision. Minutes are floored, and
under a minute the line says "less than a minute" rather than `0 min`. Once the
instant has passed — the state not yet republished — the countdown disappears
instead of going negative, and when no window is armed the line shows the budget
alone rather than a countdown to nothing.

## Accepted limitations

Four behaviours are deliberate, and knowing them saves a confusing diagnosis.

### The budget counts demands, not the commands a demand sends

The budget does not count commands. It counts the **demands** the plugin submits,
one unit each, however many equipments a demand reaches. A thermostat over
four underlyings therefore spends one unit per followed change, exactly like a
thermostat over one, and the ceiling no longer depends on the size of the
installation. This is the intended rule, not an approximation: the budget exists
to break command loops, and a loop needs a fresh admitted demand per step, so
counting demands already bounds it.

### The budget can overshoot by the demands already in flight

The budget is charged when a command is actually **sent**, through the core's
command-sent hook — not when the plugin is about to submit the demand. A demand
the core refuses costs nothing, which is what makes the budget reflect reality
rather than intent.

The consequence: when several demands are already past the debounce and queued in
front of the send, the batch can complete more demands than the budget had left.
The overshoot is bounded by that in-flight set, never by the rate of reports, and
the ceiling still stops *new* demands the moment it is reached.

### The reset period bounds a burst, not a loop

An exhausted budget used to be a shutdown: the core restores it only on a gesture
on the thermostat, so a device left alone stayed unfollowed until someone touched
it. The budget is now restored by two paths — a gesture, and the **budget reset
period** (five minutes by default) elapsing without any command the plugin
induced. The period is measured from the last command actually sent, so a policy
that keeps inducing commands keeps its window moving.

The consequence works both ways. A thermostat nobody touches recovers by itself,
which is the point. A **self-oscillating** equipment — one that keeps reporting new
setpoints on its own — now gets up to ten commands per period instead of stopping
for the day. That is the deliberate trade: the budget still bounds a burst, but it
no longer bounds it forever. Raise the period, or set it to **0** to restore the
core's behaviour exactly — from then on only a gesture gives the budget back.

### Setpoint changes during a valve recalibration are not observed

While the thermostat runs a valve recalibration, it withholds or rewrites the
underlying observations. The plugin therefore takes **no decision** for a change
reported during that operation, and deliberately does not try to compensate for
what it did not see: guessing would mean inferring a user gesture from an artefact
of the recalibration.

If you turn a radiator during a recalibration, that turn is not followed. It has
to be repeated once the recalibration is over.

## Contributing

Development, tests, the bundle build, the CI workflows and the release procedure
live in [CONTRIBUTING.md](CONTRIBUTING.md). Start there if you want to change
something rather than to use it.

## Licence

MIT — see [LICENSE](LICENSE).

## 🍻 Buy me a coffee 🍻

[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/jmcollin78)

If this plugin saved you a thermostat that was fighting your radiators, you can
buy me a coffee in return. Thank you to everyone who already did.


