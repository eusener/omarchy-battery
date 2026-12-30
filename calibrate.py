"""Run and follow a full battery calibration with `tlp recalibrate`.

The discharge runs as root in a transient systemd unit whose ExecStopPost turns
forced discharge off however the unit ends, with or without this plugin. All
the rest, including the recharge, is followed here without privileges.
"""
import argparse
import fcntl
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from battery import collect
from limit import limit_state, read_json, set_limit, write_json
from usage import number, power_source, state_dir

UNIT = 'omarchy-battery-calibration'
RESULT = Path('/run/omarchy-battery-calibration.result')
SYSFS = Path('/sys/class/power_supply')
RUNNING = ('discharging', 'charging')
MAX_CHARGING = 12 * 3600
# Two readings in a row, but not two monitors reading at the same instant.
MIN_BETWEEN_MISSES = 15
MAX_HISTORY = 10


def start_command(name):
    """The only root command of the plugin. `name` never reaches a shell raw."""
    if not re.fullmatch(r'BAT[0-9]+', name):
        raise ValueError('unexpected battery name')
    behaviour = SYSFS / name / 'charge_behaviour'
    cleanup = (f'/bin/sh -c \'echo auto > {behaviour}; '
               f'echo "$$SERVICE_RESULT $$EXIT_STATUS" > {RESULT}; chmod 644 {RESULT}\'')
    return ['systemd-run', '--quiet', '--collect', f'--unit={UNIT}',
            '--property=KillSignal=SIGINT', '--property=TimeoutStopSec=20',
            f'--property=ExecStartPre=/bin/rm -f {RESULT}', f'--property=ExecStopPost={cleanup}',
            'systemd-inhibit', '--what=sleep:idle:handle-lid-switch', '--who=Omarchy Battery',
            '--why=Battery calibration', 'tlp', 'recalibrate', name]


def stop_command():
    return ['systemctl', 'stop', f'{UNIT}.service']


def recover_command(name):
    if not re.fullmatch(r'BAT[0-9]+', name):
        raise ValueError('unexpected battery name')
    return ['sh', '-c', f'echo auto > {SYSFS / name / "charge_behaviour"}']


def as_root(command, reason):
    """Run through pkexec, telling the password dialog why."""
    try:
        subprocess.run(['omarchy-shell', '-q', 'omarchy.polkit', 'expect', ' '.join(command), reason],
                       capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        return subprocess.run(['pkexec', *command], capture_output=True).returncode
    except OSError:
        return 127


def unit_active():
    try:
        state = subprocess.run(['systemctl', 'is-active', f'{UNIT}.service'], capture_output=True,
                               text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    return state in ('active', 'activating', 'deactivating', 'reloading')


def read_result(path=RESULT):
    """Exit status left by the unit, such as '0', '5' or 'KILL'."""
    try:
        return path.read_text()[:64].split()[1]
    except (OSError, UnicodeError, IndexError):
        return None


def transition(state, facts):
    """Next (phase, reason) for a running calibration."""
    if state['phase'] == 'discharging':
        if facts['boot_id'] != state['boot_id']:
            return 'incomplete', 'interrupted'
        if facts['active'] is not False:
            return 'discharging', None
        result = facts['result']
        if result == '0':
            return 'charging', None
        if result == '2':
            return 'incomplete', 'unplugged'
        if result in ('5', '130', 'INT'):
            return 'cancelled', None
        return 'incomplete', 'interrupted' if result is None else 'failed'
    if facts['status'] == 'Full' or (facts['percentage'] or 0) >= 100:
        return 'done', None
    if state.get('misses', 0) >= 2:
        return 'incomplete', 'unplugged'
    if facts['now'] - state['charging_since'] > MAX_CHARGING:
        return 'incomplete', 'timeout'
    return 'charging', None


def valid(state):
    if state.get('phase') not in RUNNING:
        return False
    return (isinstance(state.get('boot_id'), str) and isinstance(state.get('battery'), str)
            and number(state.get('at'))
            and (state['phase'] != 'charging' or number(state.get('charging_since'))))


class Calibration:
    def __init__(self, directory=None, root=SYSFS):
        self.directory, self.root = directory or state_dir(), root
        self.path = self.directory / 'calibration.json'
        self.devices = collect(root)
        self.online = power_source(root, self.devices)
        self.online = None if self.online is None else not self.online

    def locked(self):
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        lock = (self.directory / 'calibration.lock').open('a')
        fcntl.flock(lock, fcntl.LOCK_EX)
        return lock

    def device(self, name=None):
        for device in self.devices:
            if name is None and re.fullmatch(r'BAT[0-9]+', device['name']) and self.can_force(device['name']):
                return device
            if name is not None and device['name'] == name:
                return device
        return None

    def can_force(self, name):
        try:
            return 'force-discharge' in (self.root / name / 'charge_behaviour').read_text()
        except (OSError, UnicodeError):
            return False

    def missing(self):
        """What prevents a calibration here, or None."""
        if not self.device():
            return 'hardware'
        if not all(shutil.which(command) for command in ('tlp', 'pkexec', 'systemd-run')):
            return 'tlp'
        return None

    def start(self):
        if valid(read_json(self.path)) or unit_active():
            return self.status(error='running')
        if self.missing():
            return self.status(error='missing')
        if not self.online:
            return self.status(error='unplugged')
        device, limit = self.device(), limit_state()
        # Kept aside until the unit runs: if the shell dies while the password is
        # being typed, the next reading still finds what it needs to follow it.
        with self.locked():
            self.request(dict(phase='discharging', at=time.time(), boot_id=boot_id(), battery=device['name'],
                              limit=limit, unit=device['capacity_unit'], full_before=device['full']))
        # No lock while the password dialog is open: other widgets keep reading.
        accepted = as_root(start_command(device['name']), 'Omarchy Battery will drain and recharge the battery') == 0
        with self.locked():
            if accepted:
                self.begin()
            else:
                self.request(None)
        return self.status(error=None if accepted else 'refused')

    def request(self, pending):
        state = read_json(self.path)
        state.pop('requested', None)
        if pending:
            state['requested'] = pending
        if state:
            write_json(self.path, state)
        else:
            self.path.unlink(missing_ok=True)

    def begin(self):
        """Turn the request into the calibration being followed."""
        state = read_json(self.path)
        requested = state.get('requested')
        if valid(state) or not isinstance(requested, dict) or not valid(requested):
            return
        write_json(self.path, dict(requested, history=state.get('history', [])))
        if requested.get('limit') in ('on', 'once', 'mixed'):
            # Also drops a pending one-time charge, which would bring the limit back midway.
            set_limit('off')

    def cancel(self):
        state = read_json(self.path)
        if not valid(state):
            return self.status()
        if state['phase'] == 'discharging' and unit_active():
            if as_root(stop_command(), 'Omarchy Battery will stop the calibration') != 0:
                return self.status(error='refused')
            # Read before the password dialog, which may have been open for long.
            self.devices = collect(self.root)
            return self.status()
        with self.locked():
            state = read_json(self.path)
            if valid(state) and state['phase'] == 'charging':
                self.finish(state, 'cancelled', None)
        return self.status()

    def recover(self):
        device = next((device for device in self.devices if device['forced_discharge']), None)
        if device and re.fullmatch(r'BAT[0-9]+', device['name']):
            if as_root(recover_command(device['name']), 'Omarchy Battery will turn forced discharge off') != 0:
                return self.status(error='refused')
            self.devices = collect(self.root)
        return self.status()

    def finish(self, state, phase, reason):
        device = self.device(state['battery'])
        entry = dict(at=time.time(), phase=phase, reason=reason, unit=state.get('unit'),
                     full_before=state.get('full_before'),
                     full_after=device['full'] if device and phase == 'done' else None)
        write_json(self.path, dict(
            phase=phase, history=(state.get('history', []) + [entry])[-MAX_HISTORY:],
            restore=state.get('limit') in ('on', 'once', 'mixed')))

    def follow(self):
        """Advance the recorded phase; returns whether a calibration is running."""
        state = read_json(self.path)
        if 'requested' in state and not valid(state) and unit_active():
            self.begin()
            state = read_json(self.path)
        if valid(state):
            device = self.device(state['battery']) or {}
            now = time.time()
            if state['phase'] == 'charging':
                if self.online is not False:
                    state['misses'] = 0
                elif now - state.get('missed_at', 0) >= MIN_BETWEEN_MISSES:
                    state.update(misses=state.get('misses', 0) + 1, missed_at=now)
            phase, reason = transition(state, dict(
                boot_id=boot_id(), active=unit_active(), result=read_result(), now=now,
                status=device.get('status'), percentage=device.get('percentage')))
            if phase in RUNNING:
                if phase != state['phase']:
                    state.update(phase=phase, charging_since=now, misses=0)
                write_json(self.path, state)
            else:
                self.finish(state, phase, reason)
        state = read_json(self.path)
        if state.get('restore') and not valid(state) and set_limit('on'):
            state['restore'] = False
            write_json(self.path, state)
        return state

    def status(self, error=None):
        try:
            with self.locked():
                state = self.follow()
        except OSError:
            return dict(phase='', missing=self.missing(), error='storage')
        running = valid(state)
        device = self.device(state['battery'] if running else None) or {}
        now, full, power = device.get('now'), device.get('full'), device.get('power')
        eta = None
        if running and power and now is not None and full and device.get('capacity_unit') == 'Wh':
            eta = (now if state['phase'] == 'discharging' else max(0, full - now)) / power * 3600
        history = [item for item in state.get('history', []) if isinstance(item, dict)]
        forced = any(item['forced_discharge'] for item in self.devices)
        return dict(phase=state['phase'] if running else '', percentage=device.get('percentage'), eta=eta,
                    missing=self.missing(), online=self.online, last=history[-1] if history else None,
                    stuck=forced and not running and unit_active() is False,
                    error=error or ('restore' if state.get('restore') else None))


def boot_id():
    try:
        return Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:
        return ''


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('status', 'start', 'cancel', 'recover'))
    print(json.dumps(getattr(Calibration(), parser.parse_args().action)(), ensure_ascii=False))
