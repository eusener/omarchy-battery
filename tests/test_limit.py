import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1]))
import limit

HEAVY, LIGHT = 70, 30


class DecisionTests(unittest.TestCase):
    def test_recent_heavy_use_releases_full_charge(self):
        self.assertEqual(limit.decide('on', [LIGHT, HEAVY, HEAVY, LIGHT, HEAVY], 0), ('off', 'heavy'))

    def test_light_use_limits(self):
        self.assertEqual(limit.decide('off', [LIGHT] * 5, 0), ('on', 'light'))
        self.assertEqual(limit.decide('off', [LIGHT, LIGHT, HEAVY], 0), ('on', 'light'))

    def test_only_the_last_five_sessions_count(self):
        self.assertEqual(limit.decide('off', [HEAVY] * 5 + [LIGHT] * 5, 0), ('on', 'light'))

    def test_exactly_sixty_points_is_not_heavy(self):
        self.assertEqual(limit.decide('off', [60, 60, 60], 0), ('on', 'light'))

    def test_a_day_on_external_power_limits_even_with_heavy_use(self):
        self.assertEqual(limit.decide('off', [HEAVY] * 5, 24 * 3600), ('on', 'long'))
        self.assertEqual(limit.decide('off', [], 24 * 3600), ('on', 'long'))

    def test_too_few_sessions_keep_the_current_limit(self):
        self.assertEqual(limit.decide('off', [HEAVY, HEAVY], 3600), ('keep', 'little'))

    def test_full_charge_once_calibration_and_unsupported_are_left_alone(self):
        self.assertEqual(limit.decide('once', [HEAVY] * 5, 99 * 3600), ('keep', 'once'))
        self.assertEqual(limit.decide('on', [HEAVY] * 5, 0, True), ('keep', 'calibrating'))
        self.assertEqual(limit.decide('unsupported', [HEAVY] * 5, 0), ('keep', 'unsupported'))

    def test_sessions_considered(self):
        entry = dict(elapsed=3600, start_percentage=90, end_percentage=25, suspend_drop=25)
        brief = dict(entry, elapsed=60)
        last = dict(entry, active=True, history=[entry, brief])
        self.assertEqual(limit.finished_drops(last), [65])
        self.assertEqual(limit.finished_drops(dict(last, active=False)), [65, 65])
        self.assertEqual(limit.finished_drops(None), [])


class TriggerTests(unittest.TestCase):
    def moment(self, previous=None, **current):
        base = dict(mode='auto', on_battery=False, boot_id='a', monotonic=100, calibrating=False, long=False)
        before = {} if previous is None else {**base, 'monotonic': 70, **previous}
        return limit.triggers(before, dict(base, **current))

    def test_each_moment(self):
        self.assertEqual(self.moment(), 'enabled')
        self.assertEqual(self.moment({'mode': 'manual'}), 'enabled')
        self.assertEqual(self.moment({'boot_id': 'b'}), 'started')
        self.assertEqual(self.moment({}, monotonic=900), 'started')
        self.assertEqual(self.moment({'on_battery': True}), 'plugged')
        self.assertEqual(self.moment({'calibrating': True}), 'calibrated')
        self.assertEqual(self.moment({}, long=True), 'long')

    def test_nothing_happens_between_moments(self):
        self.assertIsNone(self.moment({}))

    def test_never_on_battery_or_in_manual_mode(self):
        self.assertIsNone(self.moment(on_battery=True))
        self.assertIsNone(self.moment(on_battery=None))
        self.assertIsNone(self.moment(mode='manual'))


class RunTests(unittest.TestCase):
    """Against a fake omarchy-battery-limit that logs what it was asked."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name) / 'state'
        self.dir.mkdir()
        self.log, self.state = Path(temp.name) / 'log', Path(temp.name) / 'limit'
        self.log.write_text('')
        self.state.write_text('off')
        command = Path(temp.name) / 'omarchy-battery-limit'
        command.write_text(f'''#!/bin/sh
if [ "$1" = status ]; then cat {self.state}; exit; fi
echo "$1" >> {self.log}
[ -e {temp.name}/refuse ] && exit 1
printf %s "$1" > {self.state}
''')
        command.chmod(0o755)
        self.refuse = Path(temp.name) / 'refuse'
        patcher = patch.dict(os.environ, {'PATH': f'{temp.name}:{os.environ["PATH"]}'})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.usage()

    def usage(self, drop=LIGHT, on_battery=False, ac_seconds=0):
        entry = dict(elapsed=3600, start_percentage=90, end_percentage=90 - drop)
        (self.dir / 'usage-v2.json').write_text(json.dumps(dict(
            boot_id='a', on_battery=on_battery, ac_seconds=ac_seconds, batteries={'BAT0': {'id': 'x'}},
            devices={'x': dict(entry, active=False, history=[entry] * 4)})))

    def calls(self):
        return self.log.read_text().split()

    def test_two_monitors_act_once(self):
        threads = [threading.Thread(target=limit.run, args=('auto', self.dir)) for _ in range(2)]
        [thread.start() for thread in threads]
        [thread.join() for thread in threads]
        self.assertEqual(self.calls(), ['on'])

    def test_outside_change_survives_until_the_charger_is_connected_again(self):
        limit.run('auto', self.dir)
        self.state.write_text('off')
        limit.run('auto', self.dir)
        self.assertEqual(self.state.read_text(), 'off')
        self.usage(on_battery=True)
        limit.run('auto', self.dir)
        self.usage()
        self.assertEqual(limit.run('auto', self.dir)['decision']['moment'], 'plugged')
        self.assertEqual(self.calls(), ['on', 'on'])

    def test_waits_for_the_limit_to_be_restored_after_a_calibration(self):
        def calibration(**state):
            (self.dir / 'calibration.json').write_text(json.dumps(state))
        self.usage(HEAVY)
        self.state.write_text('on')
        calibration(phase='charging')
        limit.run('auto', self.dir)
        calibration(phase='done', restore=True)
        limit.run('auto', self.dir)
        self.assertEqual(self.calls(), [])
        calibration(phase='done', restore=False)
        self.assertEqual(limit.run('auto', self.dir)['decision']['reason'], 'heavy')
        self.assertEqual(self.calls(), ['off'])

    def test_full_charge_once_is_not_interrupted(self):
        self.state.write_text('once')
        self.assertEqual(limit.run('auto', self.dir)['decision']['reason'], 'once')
        self.assertEqual(self.calls(), [])

    def test_manual_mode_never_touches_the_limit(self):
        self.assertIsNone(limit.run('manual', self.dir)['decision'])
        self.assertEqual(self.calls(), [])

    def test_refusal_is_reported_and_not_retried_in_a_loop(self):
        self.refuse.touch()
        self.assertTrue(limit.run('auto', self.dir)['decision']['failed'])
        self.assertTrue(limit.run('auto', self.dir)['decision']['failed'])
        self.assertEqual(self.calls(), ['on'])
        self.assertEqual(self.state.read_text(), 'off')

    def test_already_right_does_nothing(self):
        self.usage(drop=HEAVY)
        self.assertEqual(limit.run('auto', self.dir)['decision']['action'], 'off')
        self.assertEqual(self.calls(), [])

    def test_damaged_files_do_not_crash(self):
        (self.dir / 'limit.json').write_text('[]')
        (self.dir / 'usage-v2.json').write_text('broken')
        self.assertIsNone(limit.run('auto', self.dir)['decision'])


if __name__ == '__main__':
    unittest.main()
