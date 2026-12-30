"""Measure observed awake time on battery; persist the latest session plus a short history."""
import copy
from contextlib import ExitStack
import fcntl
import json
import math
import os
from pathlib import Path
import tempfile
import time

from battery import collect

MAX_SAMPLES = 241
MAX_DEVICES = 16
MAX_STATE_BYTES = 1024 * 1024
MAX_GAP = 90
# Completed sessions kept for the average between recharges. Brief unplugs
# (a cable bump, moving rooms) would drag the average down, so skip them.
MAX_HISTORY = 10
MIN_HISTORY_ELAPSED = 300
MAX_SUSPENDS = 50
MIN_SUSPEND = 60
# A gauge can wobble by a point or two; more than that is real charge or use.
PERCENT_TOLERANCE = 2
VERSION = 2


def suspend_drop(session):
    return sum(item['drop'] or 0 for item in session.get('suspends', []))


def summary(session):
    return dict(elapsed=session['elapsed'], started_at=session['started_at'],
                ended_at=session['ended_at'], partial=session['partial'],
                start_percentage=session['start_percentage'],
                end_percentage=session['end_percentage'],
                suspend_drop=suspend_drop(session),
                suspend_seconds=sum(item['seconds'] for item in session.get('suspends', [])))


def carried_history(session):
    """History for a new session: the previous one's history plus itself."""
    if not session:
        return []
    history = list(session.get('history', []))
    if (not session['active'] and number(session.get('ended_at'))
            and session['elapsed'] >= MIN_HISTORY_ELAPSED):
        history.append(summary(session))
    return history[-MAX_HISTORY:]


def new_session(name, percent, now, partial, previous):
    return dict(name=name, active=True, partial=partial, started_at=now, ended_at=None,
                elapsed=0, start_percentage=percent, end_percentage=percent,
                samples=[dict(elapsed=0, percentage=percent)], suspends=[],
                history=carried_history(previous))


def add_sample(session, percent):
    samples = session['samples']
    point = dict(elapsed=session['elapsed'], percentage=percent)
    if samples[-1]['elapsed'] == session['elapsed'] and len(samples) > 1:
        samples[-1] = point
    elif samples[-1] != point:
        samples.append(point)
    # Drop the reading whose neighbours are closest in time. Halving the list
    # instead would thin the oldest readings again on every overflow.
    while len(samples) > MAX_SAMPLES:
        samples.pop(min(range(1, len(samples) - 1),
                        key=lambda k: samples[k + 1]['elapsed'] - samples[k - 1]['elapsed']))


def add_suspend(session, seconds, percent):
    """Record a sleep. Without a `percent` its consumption stays unknown."""
    before = session['end_percentage']
    suspends = session['suspends']
    suspends.append({'elapsed': session['elapsed'], 'seconds': seconds, 'from': before,
                     'to': percent, 'drop': None if percent is None else max(0, before - percent)})
    if len(suspends) > MAX_SUSPENDS:
        k = min(range(len(suspends) - 1),
                key=lambda k: suspends[k + 1]['elapsed'] - suspends[k]['elapsed'])
        first, second = suspends[k], suspends[k + 1]
        drops = [item['drop'] for item in (first, second) if item['drop'] is not None]
        suspends[k:k + 2] = [{'elapsed': first['elapsed'], 'from': first['from'], 'to': second['to'],
                              'seconds': first['seconds'] + second['seconds'],
                              'drop': sum(drops) if drops else None}]


def number(value, maximum=float('inf')):
    try:
        return (type(value) in (int, float) and math.isfinite(value)
                and 0 <= value <= maximum)
    except OverflowError:
        return False


def identify(state, devices, continuous):
    """Map device names to battery ids, riding out one incomplete reading."""
    known = state.get('batteries', {})
    result = {}
    for device in devices[:MAX_DEVICES]:
        current = dict(id=device.get('battery_id') or device['name'],
                       fields=device.get('identity_fields', 0), doubtful=False)
        previous = known.get(device['name'])
        if (continuous and previous and not previous['doubtful'] and current['id'] != previous['id']
                and current['fields'] < previous['fields']):
            current = dict(previous, doubtful=True)
        result[device['name']] = current
    return result


def external_power_seconds(state, percentages, on_battery, continuous, slept, awake, forced):
    """Time on external power, sleep included, since the battery was last used."""
    seconds = state.get('ac_seconds', 0)
    if on_battery is None:
        return seconds
    if on_battery or state.get('on_battery'):
        return 0
    if not forced and not state.get('forced_discharge') and (slept >= MIN_SUSPEND or not continuous):
        # The battery was used while nobody was looking.
        before = state.get('percentages', {})
        if any(before[key] - value > PERCENT_TOLERANCE
               for key, value in percentages.items() if key in before):
            return 0
    if continuous and state.get('on_battery') is False:
        seconds += awake + slept
    return seconds


def advance(state, devices, on_battery, now, monotonic, boot_id, boottime=None):
    """Advance a snapshot using CLOCK_MONOTONIC, which excludes Linux suspend.

    CLOCK_BOOTTIME includes it, so the difference between both is time asleep
    no matter what happens to the wall clock.
    """
    boottime = monotonic if boottime is None else boottime
    previous = state.get('monotonic')
    continuous = (state.get('boot_id') == boot_id and number(previous)
                  and 0 <= monotonic - previous <= MAX_GAP)
    delta = monotonic - previous if continuous else 0
    slept = max(0, boottime - state.get('boottime', previous) - delta) if continuous else 0
    suspended = slept >= MIN_SUSPEND
    was_on_battery = state.get('on_battery')
    sessions = copy.deepcopy(state.get('devices', {}))
    batteries = identify(state, devices, continuous)
    present = {battery['id'] for battery in batteries.values()}
    percentages = {}
    for key, session in sessions.items():
        if session['active'] and (not continuous or key not in present):
            session.update(active=False, ended_at=state.get('wall', now))

    for device in devices[:MAX_DEVICES]:
        name = device['name']
        key = batteries[name]['id']
        percent = device.get('percentage')
        valid_percent = number(percent, 100)
        if valid_percent:
            percentages[key] = percent
        session = sessions.get(key)
        if on_battery is None:
            if session and session['active']:
                session['partial'] = True
            continue
        if session and session['active'] and suspended:
            recharged = valid_percent and percent - session['end_percentage'] > PERCENT_TOLERANCE
            if not on_battery or recharged:
                # Power changed while asleep: only what was read on battery counts.
                add_suspend(session, slept, None)
                session.update(active=False, ended_at=state.get('wall', now))
                if on_battery:
                    sessions[key] = new_session(name, percent, now, True, session)
                continue
        if on_battery and (not session or not session['active']):
            if not valid_percent:
                continue
            sessions[key] = new_session(name, percent, now,
                                        not (continuous and was_on_battery is False), session)
            continue
        if not session or not session['active']:
            continue
        session['name'] = name
        if continuous and was_on_battery is True:
            session['elapsed'] += delta
        else:
            session['partial'] = True
        if suspended:
            add_suspend(session, slept, percent if valid_percent else None)
        if valid_percent:
            session['end_percentage'] = percent
            add_sample(session, percent)
        if not on_battery:
            session.update(active=False, ended_at=now)

    # Prefer batteries that are present, then the most recently used ones.
    keys = sorted(sessions, key=lambda key: (key not in present, -sessions[key]['started_at']))[:MAX_DEVICES]
    forced = any(device.get('forced_discharge') for device in devices)
    return dict(version=VERSION, boot_id=boot_id, monotonic=monotonic, boottime=boottime, wall=now,
                on_battery=on_battery, forced_discharge=forced, batteries=batteries,
                # A battery without a reading keeps its last one for comparison.
                percentages={key: value for key, value in
                             {**state.get('percentages', {}), **percentages}.items() if key in present},
                ac_seconds=external_power_seconds(state, percentages, on_battery, continuous,
                                                  slept, delta, forced),
                devices={key: sessions[key] for key in keys})


def validate(state):
    """Treat persisted JSON as untrusted, including finite numbers and bounds."""
    if not isinstance(state, dict) or state.get('version') != VERSION:
        return False
    if not isinstance(state.get('boot_id'), str) or not 1 <= len(state['boot_id']) <= 128:
        return False
    if not number(state.get('monotonic')) or not number(state.get('wall')):
        return False
    if state.get('on_battery') is not None and type(state['on_battery']) is not bool:
        return False
    if not number(state.get('boottime')) or not number(state.get('ac_seconds')):
        return False
    if type(state.get('forced_discharge')) is not bool:
        return False
    percentages = state.get('percentages')
    if (not isinstance(percentages, dict) or len(percentages) > MAX_DEVICES
            or any(not number(value, 100) for value in percentages.values())):
        return False
    batteries = state.get('batteries')
    if not isinstance(batteries, dict) or len(batteries) > MAX_DEVICES:
        return False
    for battery in batteries.values():
        if (not isinstance(battery, dict) or not isinstance(battery.get('id'), str)
                or not 1 <= len(battery['id']) <= 128 or type(battery.get('fields')) is not int
                or type(battery.get('doubtful')) is not bool):
            return False
    devices = state.get('devices')
    if not isinstance(devices, dict) or len(devices) > MAX_DEVICES:
        return False
    for name, session in devices.items():
        if not isinstance(name, str) or not 1 <= len(name) <= 128 or not isinstance(session, dict):
            return False
        if any(type(session.get(key)) is not bool for key in ('active', 'partial')):
            return False
        if any(not number(session.get(key)) for key in ('started_at', 'elapsed')):
            return False
        if session.get('ended_at') is not None and not number(session['ended_at']):
            return False
        if any(not number(session.get(key), 100) for key in ('start_percentage', 'end_percentage')):
            return False
        samples = session.get('samples')
        if not isinstance(samples, list) or not 1 <= len(samples) <= MAX_SAMPLES:
            return False
        previous = -1
        for point in samples:
            if (not isinstance(point, dict) or not number(point.get('elapsed'), session['elapsed'])
                    or not number(point.get('percentage'), 100) or point['elapsed'] < previous):
                return False
            previous = point['elapsed']
        if not isinstance(session.get('name'), str) or not 1 <= len(session['name']) <= 128:
            return False
        suspends = session.get('suspends')
        if not isinstance(suspends, list) or len(suspends) > MAX_SUSPENDS:
            return False
        for item in suspends:
            if (not isinstance(item, dict) or not number(item.get('elapsed'), session['elapsed'])
                    or not number(item.get('seconds')) or not number(item.get('from'), 100)
                    or any(item.get(key) is not None and not number(item[key])
                           for key in ('to', 'drop'))):
                return False
        history = session.get('history', [])
        if not isinstance(history, list) or len(history) > MAX_HISTORY:
            return False
        for entry in history:
            if (not isinstance(entry, dict)
                    or any(not number(entry.get(key)) for key in
                           ('elapsed', 'started_at', 'ended_at', 'suspend_drop', 'suspend_seconds'))
                    or type(entry.get('partial')) is not bool
                    or any(not number(entry.get(key), 100)
                           for key in ('start_percentage', 'end_percentage'))):
                return False
    return True


def power_source(root, devices):
    online = []
    for device in root.glob('*'):
        try:
            if (device / 'type').read_text().strip() == 'Battery':
                continue
            if (device / 'scope').exists() and (device / 'scope').read_text().strip() == 'Device':
                continue
            value = (device / 'online').read_text().strip()
            if value in ('0', '1'):
                online.append(value == '1')
        except (OSError, UnicodeError):
            continue
    if online:
        return not any(online)
    if any(device.get('forced_discharge') for device in devices):
        # Calibration drains the battery on purpose, which needs external power.
        return False
    statuses = [device.get('status') for device in devices]
    if 'Discharging' in statuses:
        return True
    if any(status in ('Charging', 'Full') for status in statuses):
        return False
    return None


def report(state, storage_error):
    return dict(devices=state['devices'], storage_error=storage_error,
                batteries={name: battery['id'] for name, battery in state['batteries'].items()},
                on_battery=state['on_battery'], ac_seconds=state['ac_seconds'])


def state_dir():
    base = os.environ.get('XDG_STATE_HOME', '')
    return (Path(base) if base and Path(base).is_absolute() else Path.home() / '.local/state') / 'omarchy-battery'


def snapshot(root=Path('/sys/class/power_supply'), state_path=None):
    if state_path is None:
        state_path = state_dir() / 'usage-v2.json'
    # Widgets are instantiated per monitor. Lock the complete transaction, not
    # just the atomic replacement, so a stale writer cannot undo a power event.
    with ExitStack() as stack:
        try:
            state_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            lock = stack.enter_context(state_path.with_suffix('.lock').open('a'))
            fcntl.flock(lock, fcntl.LOCK_EX)
        except OSError:
            return _snapshot(root, state_path, persist=False)
        return _snapshot(root, state_path)


def _snapshot(root, state_path, persist=True):
    state = {}
    try:
        with state_path.open() as stream:
            raw = stream.read(MAX_STATE_BYTES + 1)
        if len(raw) <= MAX_STATE_BYTES:
            candidate = json.loads(raw)
            if validate(candidate):
                state = candidate
    except FileNotFoundError:
        pass
    except OSError:
        persist = False
    except (UnicodeError, ValueError, RecursionError):
        pass
    if persist and not state and state_path.exists():
        # Unreadable or from another version: set it aside, never overwrite it.
        try:
            os.replace(state_path, state_path.with_name(state_path.stem + '.invalid.json'))
        except OSError:
            persist = False
    devices = collect(root)
    try:
        boot_id = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:
        # Without a boot identity do not resume persisted monotonic timestamps.
        boot_id = str(time.time_ns())
    state = advance(state, devices, power_source(root, devices),
                    time.time(), time.monotonic(), boot_id,
                    time.clock_gettime(time.CLOCK_BOOTTIME))
    if not persist:
        return report(state, True)
    storage_error = False
    temporary = None
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(mode='w', dir=state_path.parent,
                                         suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(state, stream, ensure_ascii=False, allow_nan=False)
        os.replace(temporary, state_path)
    except OSError:
        storage_error = True
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
    return report(state, storage_error)


if __name__ == '__main__':
    print(json.dumps(snapshot(), ensure_ascii=False, allow_nan=False))
