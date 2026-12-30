import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1]))
import calibrate


class TransitionTests(unittest.TestCase):
    def next(self, phase, state=None, **facts):
        state = dict(dict(phase=phase, boot_id='a', charging_since=1000), **(state or {}))
        return calibrate.transition(state, dict(dict(
            boot_id='a', active=False, result=None, now=1100, status='Charging', percentage=50), **facts))

    def test_discharging(self):
        self.assertEqual(self.next('discharging', active=True), ('discharging', None))
        self.assertEqual(self.next('discharging', active=None), ('discharging', None))
        self.assertEqual(self.next('discharging', result='0'), ('charging', None))
        self.assertEqual(self.next('discharging', result='2'), ('incomplete', 'unplugged'))
        for code in ('5', '130', 'INT'):
            self.assertEqual(self.next('discharging', result=code), ('cancelled', None))
        for code in ('3', '8', 'KILL'):
            self.assertEqual(self.next('discharging', result=code), ('incomplete', 'failed'))
        self.assertEqual(self.next('discharging'), ('incomplete', 'interrupted'))
        self.assertEqual(self.next('discharging', boot_id='b', result='0'), ('incomplete', 'interrupted'))

    def test_charging(self):
        self.assertEqual(self.next('charging'), ('charging', None))
        self.assertEqual(self.next('charging', boot_id='b'), ('charging', None))
        self.assertEqual(self.next('charging', percentage=100), ('done', None))
        self.assertEqual(self.next('charging', status='Full', percentage=99), ('done', None))
        self.assertEqual(self.next('charging', {'misses': 1}), ('charging', None))
        self.assertEqual(self.next('charging', {'misses': 2}), ('incomplete', 'unplugged'))
        self.assertEqual(self.next('charging', now=1001 + 12 * 3600), ('incomplete', 'timeout'))


class CommandTests(unittest.TestCase):
    def test_start(self):
        command = calibrate.start_command('BAT0')
        self.assertEqual(command[-3:], ['tlp', 'recalibrate', 'BAT0'])
        self.assertIn('--unit=omarchy-battery-calibration', command)
        self.assertIn('--property=KillSignal=SIGINT', command)
        cleanup = [part for part in command if 'ExecStopPost' in part][0]
        self.assertIn('echo auto > /sys/class/power_supply/BAT0/charge_behaviour;', cleanup)

    def test_unexpected_names_are_refused(self):
        for name in ('BAT0; reboot', '../BAT0', 'BAT', 'BAT0\n', ''):
            for build in (calibrate.start_command, calibrate.recover_command):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    build(name)

    def test_stop_and_recover(self):
        self.assertEqual(calibrate.stop_command(), ['systemctl', 'stop', 'omarchy-battery-calibration.service'])
        self.assertEqual(calibrate.recover_command('BAT1')[-1],
                         'echo auto > /sys/class/power_supply/BAT1/charge_behaviour')


class CycleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root, self.dir = Path(temp.name) / 'sys', Path(temp.name) / 'state'
        for name in ('BAT0', 'AC'):
            (self.root / name).mkdir(parents=True)
        self.write('AC', type='Mains', online=1)
        self.write('BAT0', type='Battery', capacity=80, status='Charging', energy_full_design=50000000,
                   energy_full=40000000, energy_now=20000000, power_now=10000000,
                   charge_behaviour='[auto] inhibit-charge force-discharge')
        self.active, self.result, self.boot, self.limit, self.now = False, None, 'a', 'on', 10000
        self.root_calls, self.limits, self.root_rc, self.limit_ok = [], [], 0, True

        def as_root(command, reason):
            self.root_calls.append(command)
            if self.root_rc == 0:
                self.active = command[0] == 'systemd-run'
                if command[0] == 'systemctl':
                    self.result = '5'
                    self.write('BAT0', charge_behaviour='[auto] inhibit-charge force-discharge')
            return self.root_rc

        def set_limit(action):
            if self.limit_ok:
                self.limits.append(action)
            return self.limit_ok
        for name, value in dict(as_root=as_root, set_limit=set_limit, limit_state=lambda: self.limit,
                                unit_active=lambda: self.active, read_result=lambda: self.result,
                                boot_id=lambda: self.boot).items():
            self.patch(calibrate, name, value)
        self.patch(calibrate.shutil, 'which', lambda command: '/usr/bin/' + command)
        self.patch(calibrate.time, 'time', lambda: self.now)

    def patch(self, target, name, value):
        patcher = patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, device, **fields):
        for key, value in fields.items():
            (self.root / device / key).write_text(str(value))

    def run_(self, action='status'):
        return getattr(calibrate.Calibration(self.dir, self.root), action)()

    def saved(self):
        return json.loads((self.dir / 'calibration.json').read_text())

    def test_complete_cycle_restores_the_limit(self):
        started = self.run_('start')
        self.assertEqual((started['phase'], started['eta']), ('discharging', 7200))
        self.assertEqual(self.limits, ['off'])
        self.active, self.result = False, '0'
        self.write('BAT0', capacity=1)
        self.assertEqual(self.run_()['phase'], 'charging')
        # The recharge goes on across a reboot.
        self.boot = 'b'
        self.assertEqual(self.run_()['phase'], 'charging')
        self.write('BAT0', capacity=100, energy_full=42000000)
        done = self.run_()
        self.assertEqual(done['phase'], '')
        self.assertEqual((done['last']['phase'], done['last']['full_before'], done['last']['full_after']), ('done', 40, 42))
        self.assertEqual(self.limits, ['off', 'on'])
        self.run_()
        self.assertEqual(self.limits, ['off', 'on'])

    def test_limit_before_the_calibration(self):
        for before, expected in (('off', []), ('once', ['off', 'on']), ('unsupported', [])):
            with self.subTest(before=before):
                self.limit, self.limits, self.active, self.result = before, [], False, None
                self.run_('start')
                self.run_('cancel')
                self.assertEqual(self.limits, expected)

    def test_cancel_while_discharging(self):
        self.run_('start')
        self.write('BAT0', charge_behaviour='auto inhibit-charge [force-discharge]')
        cancelled = self.run_('cancel')
        self.assertEqual((cancelled['last']['phase'], cancelled['stuck']), ('cancelled', False))
        self.assertEqual(self.root_calls[-1][:2], ['systemctl', 'stop'])
        self.assertEqual(self.limits, ['off', 'on'])

    def test_cancel_while_charging_needs_no_password(self):
        self.run_('start')
        self.active, self.result = False, '0'
        self.run_()
        self.assertEqual(self.run_('cancel')['last']['phase'], 'cancelled')
        self.assertEqual(len(self.root_calls), 1)
        self.assertEqual(self.limits, ['off', 'on'])

    def test_refused_password_records_nothing(self):
        self.root_rc = 126
        self.assertEqual(self.run_('start')['error'], 'refused')
        self.assertFalse((self.dir / 'calibration.json').exists())
        self.assertEqual(self.limits, [])

    def test_refused_password_keeps_the_previous_result(self):
        self.run_('start')
        self.run_('cancel')
        before = self.saved()
        self.root_rc = 126
        self.run_('start')
        self.assertEqual(self.saved(), before)

    def test_shell_lost_during_the_password_dialog(self):
        def die(command, reason):
            self.active = True
            raise KeyboardInterrupt
        with patch.object(calibrate, 'as_root', die), self.assertRaises(KeyboardInterrupt):
            self.run_('start')
        self.assertEqual(self.run_()['phase'], 'discharging')
        self.assertEqual(self.limits, ['off'])
        self.assertEqual(self.run_('cancel')['last']['phase'], 'cancelled')
        self.assertEqual(self.limits, ['off', 'on'])

    def test_refused_password_when_cancelling_keeps_running(self):
        self.run_('start')
        self.root_rc = 126
        result = self.run_('cancel')
        self.assertEqual((result['phase'], result['error']), ('discharging', 'refused'))

    def test_preconditions(self):
        self.write('AC', online=0)
        self.assertEqual(self.run_('start')['error'], 'unplugged')
        self.write('AC', online=1)
        with patch.object(calibrate.shutil, 'which', lambda command: None):
            self.assertEqual(self.run_()['missing'], 'tlp')
            self.assertEqual(self.run_('start')['error'], 'missing')
        (self.root / 'BAT0' / 'charge_behaviour').unlink()
        self.assertEqual(self.run_()['missing'], 'hardware')
        self.assertEqual(self.root_calls, [])

    def test_starting_twice(self):
        self.run_('start')
        self.assertEqual(self.run_('start')['error'], 'running')
        self.assertEqual(len(self.root_calls), 1)

    def test_charger_glitch_is_tolerated_but_absence_is_not(self):
        self.run_('start')
        self.active, self.result = False, '0'
        self.run_()
        self.write('AC', online=0)
        self.run_()
        self.assertEqual(self.run_()['phase'], 'charging')
        self.write('AC', online=1)
        self.now += 30
        self.run_()
        self.write('AC', online=0)
        self.now += 30
        self.assertEqual(self.run_()['phase'], 'charging')
        self.now += 30
        self.assertEqual(self.run_()['last']['reason'], 'unplugged')
        self.assertEqual(self.limits, ['off', 'on'])

    def test_failed_restore_is_retried(self):
        self.run_('start')
        self.limit_ok = False
        self.assertEqual(self.run_('cancel')['error'], 'restore')
        self.limit_ok = True
        self.assertIsNone(self.run_()['error'])
        self.assertEqual(self.limits, ['off', 'on'])

    def test_power_loss_leaves_an_alert_and_a_way_out(self):
        self.run_('start')
        self.boot, self.active, self.result = 'b', False, None
        self.write('BAT0', charge_behaviour='auto inhibit-charge [force-discharge]')
        result = self.run_()
        self.assertEqual((result['last']['phase'], result['last']['reason'], result['stuck']),
                         ('incomplete', 'interrupted', True))
        self.run_('recover')
        self.assertEqual(self.root_calls[-1][0], 'sh')

    def test_damaged_state_does_not_crash(self):
        self.dir.mkdir()
        for content in ('broken', '{"phase":"charging"}', '{"history":[1]}'):
            (self.dir / 'calibration.json').write_text(content)
            self.assertEqual(self.run_()['phase'], '')


if __name__ == '__main__':
    unittest.main()
