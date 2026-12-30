# Battery details

Extend the existing Omarchy power panel using its typography, foreground colors,
spacing, KeyboardPanel, separators and profile controls. No new visual theme.

Show physical battery telemetry after the existing energy controls. Bound the
popup to the screen and allow wheel, touch and Page Up / Page Down scrolling.
Wrap long identifiers, render every hardware string as plain text, and retain
the shell's keyboard navigation and Escape behavior.

The default view emphasizes health, degradation and cycles in three quiet metric
surfaces. Compare design, full and remaining capacity with aligned bars sharing
the design-capacity scale. Keep manufacturer and model visible; place the other
identity and electrical fields behind a technical-details disclosure (button or
D key). Show a stable charge-state subtitle; avoid rotating copy and pulsing
decoration. Use the active theme's corner radius and low-alpha foreground fills.

Read detailed local sysfs telemetry while the panel is open, on opening and every
five seconds. Separately, measure runtime every 30 seconds while the battery
widget is loaded, on power-source changes, and on panel refreshes, including
with the popup closed. Use CLOCK_MONOTONIC to exclude suspend. Persist the latest
session for each battery, plus duration/charge summaries of its last 10
completed sessions of at least 5 minutes, atomically in XDG_STATE_HOME/omarchy-battery/usage-v2.json,
keyed by a hash of the battery identity. Record sleep separately, from the
difference between CLOCK_BOOTTIME and CLOCK_MONOTONIC.
Only bridge observations within the same boot and at most 90 awake seconds
apart; otherwise start a clearly labeled partial observation. Reconnecting AC
ends the session even when a charge limit means the battery is not charging.

Place real usage before battery condition, using the existing MetricCard,
DetailLine, PanelSectionHeader and panel scroller. UsageChart owns the graph:
remaining percentage on a fixed 0–100% vertical scale, actual accumulated awake
time on the horizontal scale, at most 24 equal slices, each showing its last
real reading or nothing. Mark sleep with an accent line and explain it in a
legend. Label both axes. Next
to the measured time, show the mean duration of the completed sessions as the
average between recharges. Keep duration, partial
observation, loading, empty and persistence-error states explicit. Keep the
latest completed session visible until the next unplug. Do not extrapolate
total runtime from a partial discharge. Chart colors and typography are owned
by the active bar; spacing and geometry follow qs.Commons.Style.

Place the charge limit after the power profiles. Show the state in effect, never
the configured one, and never move a switch before the hardware agrees. The
automatic mode is opt-in, acts only at the moments listed in `limit.py`, and
always says why. Changing the limit by hand turns it off.

Up and Down move between control rows, Left and Right within the profile row,
Enter activates. The view scrolls to keep the cursor visible.

The diagnosis shows the exact text and the agent's name before anything leaves the
panel, and asks every time. Confirmations and previews open inside the panel, and
the cursor moves to what replaced the pressed button. A resting mouse never takes
the cursor while the keyboard scrolls.

Use Portuguese and English catalogs following the shell language. Format numbers
with the shell locale. Missing readings say “Não informado” / “Not reported”.
Brand and part number are independent firmware fields, never inferred from model
or manufacturer. Capacities use Wh for energy or mAh for charge-only drivers.
Health is full charge capacity divided by design capacity; degradation is its
complement, bounded at zero. Remaining charge is a separate instantaneous reading.

Sections of the panel live in their own files so `scripts/preview.sh` can render
each state offscreen. They take `foreground` and `fontFamily` from the bar.

Canonical component owner: `/usr/share/omarchy/shell/Ui` (read only).
Runtime token owner: `qs.Commons.Style` and the active bar theme.
