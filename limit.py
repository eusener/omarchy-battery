"""Choose between the charge limit and a full charge, and say why.

Only runs while the user has the automatic mode on. It acts at a few moments
(see triggers) instead of continuously, so a change made elsewhere survives
until the next one.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from usage import MAX_GAP, MAX_STATE_BYTES, MIN_HISTORY_ELAPSED, number, state_dir

LONG_ON_POWER = 24 * 3600
# From the usual 80% limit down to 20%: beyond that the limit would be missed.
HEAVY_DROP = 60
RECENT_SESSIONS = 5
MIN_SESSIONS = 3
MIN_HEAVY = 2


def finished_drops(session):
    """Charge spent by each finished session, sleep included, oldest first."""
    if not session:
        return []
    entries = list(session.get('history', []))
    if not session['active']:
        entries.append(session)
    return [entry['start_percentage'] - entry['end_percentage'] for entry in entries
            if entry['elapsed'] >= MIN_HISTORY_ELAPSED]


def decide(state, drops, external_seconds, calibrating=False):
    """Return (action, reason); the action is 'on', 'off' or 'keep'."""
    if calibrating:
        return 'keep', 'calibrating'
    if state not in ('on', 'off', 'mixed'):
        return 'keep', 'once' if state == 'once' else 'unsupported'
    if external_seconds >= LONG_ON_POWER:
        return 'on', 'long'
    if len(drops) < MIN_SESSIONS:
        return 'keep', 'little'
    recent = drops[-RECENT_SESSIONS:]
    if sum(drop > HEAVY_DROP for drop in recent) >= MIN_HEAVY:
        return 'off', 'heavy'
    return 'on', 'light'


def triggers(previous, current):
    """Name the moment that calls for a decision, or None."""
    if current['mode'] != 'auto' or current['on_battery'] is not False:
        return None
    if previous.get('mode') != 'auto':
        return 'enabled'
    if (previous.get('boot_id') != current['boot_id'] or not number(previous.get('monotonic'))
            or not 0 <= current['monotonic'] - previous['monotonic'] <= MAX_GAP):
        return 'started'
    if previous.get('on_battery') is not False:
        return 'plugged'
    if previous.get('calibrating') and not current['calibrating']:
        return 'calibrated'
    if current['long'] and not previous.get('long'):
        return 'long'
    return None


def limit_state():
    """What the hardware applies right now, as Omarchy reads it."""
    try:
        result = subprocess.run(['omarchy-battery-limit', 'status'], capture_output=True,
                                text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return 'unsupported'
    state = result.stdout.strip()
    return state if result.returncode == 0 and state in ('on', 'off', 'once', 'mixed') else 'unsupported'


def set_limit(action):
    try:
        return subprocess.run(['omarchy-battery-limit', action], capture_output=True,
                              timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def read_json(path):
    try:
        with path.open() as stream:
            raw = stream.read(MAX_STATE_BYTES + 1)
        value = json.loads(raw) if len(raw) <= MAX_STATE_BYTES else {}
        return value if isinstance(value, dict) else {}
    except (OSError, UnicodeError, ValueError, RecursionError):
        return {}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, suffix='.tmp', delete=False) as stream:
        temporary = Path(stream.name)
        json.dump(value, stream, ensure_ascii=False, allow_nan=False)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def current_drops(usage):
    """Sessions of the installed batteries; the one used the most decides."""
    devices = usage.get('devices', {})
    installed = [devices.get(battery['id']) for battery in usage.get('batteries', {}).values()]
    return max((finished_drops(session) for session in installed),
               key=lambda drops: sum(drops[-RECENT_SESSIONS:]), default=[])


def run(mode, directory=None):
    directory = directory or state_dir()
    path = directory / 'limit.json'
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    # One widget per monitor: the first to see a moment handles it for all.
    with (directory / 'limit.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        previous = read_json(path)
        usage = read_json(directory / 'usage-v2.json')
        external = usage.get('ac_seconds', 0)
        calibration = read_json(directory / 'calibration.json')
        # Decide only after the limit from before the calibration is back.
        calibrating = calibration.get('phase') in ('discharging', 'charging') or calibration.get('restore') is True
        current = dict(mode=mode, on_battery=usage.get('on_battery'), boot_id=usage.get('boot_id'),
                       monotonic=time.monotonic(), calibrating=calibrating,
                       long=external >= LONG_ON_POWER, decision=previous.get('decision'))
        moment = triggers(previous, current)
        if moment:
            state = limit_state()
            action, reason = decide(state, current_drops(usage), external, calibrating)
            failed = action not in ('keep', state) and not set_limit(action)
            current['decision'] = dict(action=action, reason=reason, moment=moment,
                                       at=time.time(), failed=failed)
        elif mode != 'auto':
            current['decision'] = None
        write_json(path, current)
        return dict(mode=mode, decision=current['decision'], changed=bool(moment))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('auto', 'manual'), required=True)
    print(json.dumps(run(parser.parse_args().mode)))
