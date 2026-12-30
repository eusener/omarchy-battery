import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('usage', Path(__file__).parents[1] / 'usage.py')
usage = importlib.util.module_from_spec(spec)
if spec.loader and Path(spec.origin).exists():
    spec.loader.exec_module(usage)


class UsageTests(unittest.TestCase):
    def step(self, state=None, *, plugged=False, t=100, wall=None, percent=80,
             boot='boot-a', names=('BAT0',), asleep=0, ids=None, fields=3, forced=False):
        devices = [{'name': name, 'percentage': percent, 'identity_fields': fields,
                    'battery_id': (ids or {}).get(name, name), 'forced_discharge': forced}
                   for name in names]
        return usage.advance(state or {}, devices, None if plugged is None else not plugged,
                             t + 1000 if wall is None else wall, t, boot, t + asleep)

    def test_unplug_counts_and_replug_finishes(self):
        state = self.step(plugged=True)
        self.assertEqual(state['devices'], {})
        state = self.step(state, t=130)
        self.assertFalse(state['devices']['BAT0']['partial'])
        self.assertEqual(state['devices']['BAT0']['elapsed'], 0)
        state = self.step(state, t=190, percent=75)
        state = self.step(state, t=220, plugged=True, percent=74)
        session = state['devices']['BAT0']
        self.assertFalse(session['active'])
        self.assertEqual(session['elapsed'], 90)
        self.assertEqual(session['start_percentage'], 80)
        self.assertEqual(session['end_percentage'], 74)
        self.assertEqual(session['samples'][-1], {'elapsed': 90, 'percentage': 74})
        self.assertEqual(self.step(state, t=250, plugged=True)['devices']['BAT0'], session)

    def test_new_unplug_starts_a_new_session(self):
        state = self.step()
        state = self.step(state, t=130, plugged=True)
        state = self.step(state, t=160, percent=100)
        self.assertEqual(state['devices']['BAT0']['elapsed'], 0)
        self.assertEqual(state['devices']['BAT0']['start_percentage'], 100)
        self.assertTrue(state['devices']['BAT0']['active'])

    def discharge(self, state, start, seconds, percent=90):
        """Unplug at `start`, stay on battery for `seconds`, then replug."""
        state = self.step(state, t=start, plugged=True, percent=percent)
        for t in range(start + 30, start + 30 + seconds + 1, 60):
            state = self.step(state, t=t, percent=percent)
        return self.step(state, t=start + 30 + seconds + 30, plugged=True, percent=percent - 10)

    def test_completed_sessions_feed_the_history(self):
        state = self.discharge({}, 100, 600)
        self.assertEqual(state['devices']['BAT0']['history'], [])
        self.assertEqual(state['devices']['BAT0']['elapsed'], 630)
        state = self.step(state, t=state['monotonic'] + 30, percent=100)
        session = state['devices']['BAT0']
        self.assertTrue(session['active'])
        self.assertEqual(len(session['history']), 1)
        self.assertEqual(session['history'][0]['elapsed'], 630)
        self.assertEqual(session['history'][0]['start_percentage'], 90)
        self.assertEqual(session['history'][0]['end_percentage'], 80)
        self.assertTrue(usage.validate(state))

    def test_brief_unplugs_stay_out_of_the_history(self):
        state = self.discharge({}, 100, 60)
        state = self.step(state, t=state['monotonic'] + 30)
        self.assertEqual(state['devices']['BAT0']['history'], [])

    def test_history_is_bounded(self):
        state = {}
        for i in range(usage.MAX_HISTORY + 3):
            state = self.discharge(state, state.get('monotonic', 0) + 30, 300 + i * 60)
        state = self.step(state, t=state['monotonic'] + 30)
        history = state['devices']['BAT0']['history']
        self.assertEqual(len(history), usage.MAX_HISTORY)
        self.assertEqual(history[-1]['elapsed'], 330 + (usage.MAX_HISTORY + 2) * 60)
        self.assertTrue(usage.validate(state))

    def test_history_is_validated_and_optional(self):
        state = self.discharge({}, 100, 600)
        state = self.step(state, t=state['monotonic'] + 30)
        legacy = json.loads(json.dumps(state))
        del legacy['devices']['BAT0']['history']
        self.assertTrue(usage.validate(legacy))
        broken = json.loads(json.dumps(state))
        broken['devices']['BAT0']['history'][0]['end_percentage'] = 140
        self.assertFalse(usage.validate(broken))
        broken['devices']['BAT0']['history'] = [state['devices']['BAT0']['history'][0]] * (usage.MAX_HISTORY + 1)
        self.assertFalse(usage.validate(broken))

    def test_starting_on_battery_is_labeled_partial(self):
        self.assertTrue(self.step()['devices']['BAT0']['partial'])

    def test_suspend_and_wall_clock_changes_do_not_add_usage(self):
        state = self.step()
        state = self.step(state, t=130, wall=1100 + 4 * 3600)
        self.assertEqual(state['devices']['BAT0']['elapsed'], 30)
        state = self.step(state, t=160, wall=500)
        self.assertEqual(state['devices']['BAT0']['elapsed'], 60)

    def test_short_restart_preserves_a_session(self):
        state = json.loads(json.dumps(self.step()))
        self.assertEqual(self.step(state, t=130)['devices']['BAT0']['elapsed'], 30)

    def test_reboot_and_long_unobserved_gaps_start_partial_session(self):
        for t, boot in [(5, 'boot-b'), (500, 'boot-a')]:
            with self.subTest(t=t, boot=boot):
                session = self.step(self.step(), t=t, boot=boot)['devices']['BAT0']
                self.assertEqual(session['elapsed'], 0)
                self.assertTrue(session['partial'])

    def test_missing_percentage_does_not_invent_graph_values(self):
        self.assertEqual(self.step(percent=None)['devices'], {})
        state = self.step()
        state = self.step(state, t=130, percent=None)
        self.assertEqual(state['devices']['BAT0']['elapsed'], 30)
        self.assertEqual(len(state['devices']['BAT0']['samples']), 1)

    def test_unknown_power_source_does_not_count_or_finish(self):
        state = self.step()
        state = self.step(state, t=130, plugged=None)
        self.assertEqual(state['devices']['BAT0']['elapsed'], 0)
        self.assertTrue(state['devices']['BAT0']['active'])
        state = self.step(state, t=160)
        self.assertEqual(state['devices']['BAT0']['elapsed'], 0)
        self.assertTrue(state['devices']['BAT0']['partial'])

    def test_unknown_power_interval_preserves_initial_observation(self):
        state = self.step(percent=80)
        state = self.step(state, t=130, plugged=None, percent=79)
        state = self.step(state, t=160, percent=78)
        samples = state['devices']['BAT0']['samples']
        self.assertEqual(samples[0], {'elapsed': 0, 'percentage': 80})
        self.assertEqual(samples[-1], {'elapsed': 0, 'percentage': 78})

    def test_batteries_are_independent_and_removal_ends_measurement(self):
        state = self.step(names=('BAT0', 'BAT1'))
        state = self.step(state, names=('BAT1',), t=130)
        self.assertFalse(state['devices']['BAT0']['active'])
        self.assertEqual(state['devices']['BAT1']['elapsed'], 30)

    def test_samples_stay_bounded_and_preserve_first_and_last(self):
        state = self.step()
        for i in range(1, 2000):
            state = self.step(state, t=100 + i * 30, percent=80 - i / 100)
        samples = state['devices']['BAT0']['samples']
        self.assertLessEqual(len(samples), usage.MAX_SAMPLES)
        self.assertEqual(samples[0], {'elapsed': 0, 'percentage': 80})
        self.assertEqual(samples[-1]['elapsed'], 1999 * 30)
        self.assertEqual(samples, sorted(samples, key=lambda sample: sample['elapsed']))

    def test_long_session_keeps_its_beginning(self):
        state = self.step(percent=100)
        for i in range(1, 8 * 120 + 1):
            state = self.step(state, t=100 + i * 30, percent=100 - i / 12)
        samples = state['devices']['BAT0']['samples']
        gaps = [b['elapsed'] - a['elapsed'] for a, b in zip(samples, samples[1:])]
        self.assertLessEqual(max(gaps), 300)
        self.assertEqual(samples[0], {'elapsed': 0, 'percentage': 100})
        self.assertEqual(samples[-1]['elapsed'], 8 * 3600)

    def test_suspend_is_recorded_apart_from_usage(self):
        state = self.step(percent=53)
        state = self.step(state, t=130, asleep=5 * 3600, percent=46)
        session = state['devices']['BAT0']
        self.assertEqual(session['elapsed'], 30)
        self.assertEqual(session['suspends'], [
            {'elapsed': 30, 'seconds': 5 * 3600, 'from': 53, 'to': 46, 'drop': 7}])
        self.assertTrue(usage.validate(state))
        state = self.step(state, t=160, asleep=5 * 3600, percent=46)
        self.assertEqual(len(state['devices']['BAT0']['suspends']), 1)

    def test_clock_change_is_not_a_suspend(self):
        state = self.step(self.step(), t=130, wall=99999)
        self.assertEqual(state['devices']['BAT0']['suspends'], [])

    def test_reboot_does_not_record_a_suspend(self):
        state = self.step(self.step(), t=130, asleep=9000, boot='boot-b')
        self.assertEqual(state['devices']['BAT0']['suspends'], [])

    def test_small_rise_while_asleep_costs_nothing(self):
        state = self.step(self.step(percent=50), t=130, asleep=3600, percent=52)
        self.assertEqual(state['devices']['BAT0']['suspends'][0]['drop'], 0)
        self.assertTrue(state['devices']['BAT0']['active'])

    def test_charger_connected_while_asleep(self):
        state = self.step(self.step(percent=40), t=130, asleep=3600, percent=70, plugged=True)
        session = state['devices']['BAT0']
        self.assertFalse(session['active'])
        self.assertEqual(session['end_percentage'], 40)
        self.assertIsNone(session['suspends'][0]['drop'])
        self.assertTrue(usage.validate(state))

    def test_recharged_while_asleep_starts_a_partial_session(self):
        state = self.step(plugged=True, percent=60)
        state = self.step(state, t=130, percent=60)
        for t in range(190, 530, 60):
            state = self.step(state, t=t, percent=40)
        state = self.step(state, t=530, asleep=7200, percent=90)
        session = state['devices']['BAT0']
        self.assertTrue(session['active'] and session['partial'])
        self.assertEqual(session['start_percentage'], 90)
        self.assertEqual(session['history'][-1]['end_percentage'], 40)

    def test_suspends_stay_bounded_without_losing_consumption(self):
        state, asleep = self.step(percent=100), 0
        for i in range(1, 81):
            asleep += 600
            state = self.step(state, t=100 + i * 30, asleep=asleep, percent=100 - i)
        session = state['devices']['BAT0']
        self.assertEqual(len(session['suspends']), usage.MAX_SUSPENDS)
        self.assertEqual(usage.suspend_drop(session), 80)
        self.assertEqual(sum(item['seconds'] for item in session['suspends']), 80 * 600)
        self.assertTrue(usage.validate(state))

    def test_swapped_battery_keeps_its_own_history(self):
        state = self.step(ids={'BAT0': 'old'}, percent=50)
        state = self.step(state, t=130, ids={'BAT0': 'new'}, percent=90)
        self.assertFalse(state['devices']['old']['active'])
        self.assertEqual(state['devices']['new']['history'], [])
        self.assertEqual(state['batteries']['BAT0']['id'], 'new')
        state = self.step(state, t=160, ids={'BAT0': 'old'}, percent=50)
        self.assertEqual(state['devices']['old']['start_percentage'], 50)
        self.assertEqual(state['batteries']['BAT0']['id'], 'old')

    def test_one_incomplete_identity_reading_is_ignored(self):
        state = self.step(ids={'BAT0': 'full'})
        state = self.step(state, t=130, ids={'BAT0': 'half'}, fields=2)
        self.assertEqual(state['batteries']['BAT0']['id'], 'full')
        self.assertTrue(usage.validate(state))
        recovered = self.step(state, t=160, ids={'BAT0': 'full'})
        self.assertEqual(recovered['devices']['full']['elapsed'], 60)
        confirmed = self.step(state, t=160, ids={'BAT0': 'half'}, fields=2)
        self.assertEqual(confirmed['batteries']['BAT0']['id'], 'half')

    def test_external_power_time_includes_sleep_and_survives_reboot(self):
        state = self.step(plugged=True)
        state = self.step(state, t=160, plugged=True, asleep=36000)
        self.assertEqual(state['ac_seconds'], 36060)
        state = self.step(state, t=5, boot='boot-b', plugged=True, percent=79)
        self.assertEqual(state['ac_seconds'], 36060)
        state = self.step(state, t=500, boot='boot-b', plugged=True, percent=79)
        self.assertEqual(state['ac_seconds'], 36060)
        state = self.step(state, t=530, boot='boot-b', plugged=True, percent=79)
        self.assertEqual(state['ac_seconds'], 36090)
        self.assertEqual(self.step(state, t=560, boot='boot-b')['ac_seconds'], 0)

    def test_unobserved_battery_use_restarts_external_power_time(self):
        state = self.step(self.step(plugged=True), t=160, plugged=True)
        self.assertEqual(state['ac_seconds'], 60)
        self.assertEqual(self.step(state, t=5, boot='boot-b', plugged=True, percent=65)['ac_seconds'], 0)
        self.assertEqual(self.step(state, t=190, plugged=True, asleep=9000, percent=65)['ac_seconds'], 0)

    def test_calibration_discharge_keeps_external_power_time(self):
        state = self.step(self.step(plugged=True), t=160, plugged=True, forced=True)
        state = self.step(state, t=5, boot='boot-b', plugged=True, percent=5)
        self.assertEqual(state['ac_seconds'], 60)
        self.assertEqual(state['devices'], {})


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'sys'
        self.root.mkdir()
        self.state_path = Path(self.temp.name) / 'state' / 'usage-v2.json'
        for name, values in {
            'BAT0': {'type': 'Battery', 'capacity': 80, 'status': 'Not charging'},
            'AC': {'type': 'Mains', 'online': 1},
        }.items():
            device = self.root / name
            device.mkdir()
            for key, value in values.items():
                (device / key).write_text(str(value))

    def snapshot(self):
        return usage.snapshot(self.root, self.state_path)

    def test_ac_charge_limit_does_not_start_session(self):
        result = self.snapshot()
        self.assertEqual(result['devices'], {})
        (self.root / 'AC' / 'online').write_text('0')
        result = self.snapshot()
        self.assertTrue(result['devices']['BAT0']['active'])
        self.assertFalse(result['devices']['BAT0']['partial'])

    def test_fallback_to_discharging_when_adapter_has_no_online_reading(self):
        (self.root / 'AC' / 'online').unlink()
        (self.root / 'BAT0' / 'status').write_text('Discharging')
        self.assertTrue(self.snapshot()['devices']['BAT0']['active'])

    def test_atomic_persistence_and_reload(self):
        (self.root / 'AC' / 'online').write_text('0')
        self.assertFalse(self.snapshot()['storage_error'])
        saved = json.loads(self.state_path.read_text())
        self.assertEqual(saved['version'], usage.VERSION)
        self.assertEqual(saved['devices']['BAT0']['start_percentage'], 80)
        self.assertTrue(self.snapshot()['devices']['BAT0']['active'])
        self.assertEqual(list(self.state_path.parent.glob('*.tmp')), [])

    def test_corrupt_and_wrong_shape_state_recovers(self):
        self.state_path.parent.mkdir()
        for content in ['broken', '[]', '{"version":1,"devices":{"BAT0":null}}',
                        '{"version":1,"devices":{},"monotonic":"bad"}']:
            with self.subTest(content=content):
                self.state_path.write_text(content)
                self.assertEqual(self.snapshot()['devices'], {})
                self.assertIsInstance(json.loads(self.state_path.read_text()), dict)

    def test_huge_numeric_state_recovers(self):
        self.snapshot()
        state = json.loads(self.state_path.read_text())
        state['monotonic'] = 10 ** 500
        self.state_path.write_text(json.dumps(state))
        self.assertEqual(self.snapshot()['devices'], {})
        self.assertTrue(usage.validate(json.loads(self.state_path.read_text())))

    def test_concurrent_snapshots_cannot_resurrect_a_finished_session(self):
        (self.root / 'AC' / 'online').write_text('0')
        self.snapshot()
        first_ready = threading.Event()
        release_first = threading.Event()
        second_done = threading.Event()
        replace = usage.os.replace
        errors = []

        def delayed_replace(source, target):
            if threading.current_thread().name == 'discharge':
                first_ready.set()
                release_first.wait(3)
            replace(source, target)

        def run(done=None):
            try:
                self.snapshot()
            except Exception as error:
                errors.append(error)
            finally:
                if done:
                    done.set()

        with patch.object(usage.os, 'replace', delayed_replace):
            first = threading.Thread(target=run, name='discharge')
            first.start()
            try:
                self.assertTrue(first_ready.wait(3))
                (self.root / 'AC' / 'online').write_text('1')
                second = threading.Thread(target=run, args=(second_done,))
                second.start()
                second_done.wait(0.2)
            finally:
                release_first.set()
                first.join(3)
            second.join(3)
        self.assertEqual(errors, [])
        self.assertFalse(json.loads(self.state_path.read_text())['devices']['BAT0']['active'])

    def test_state_read_is_bounded(self):
        self.state_path.parent.mkdir()
        self.state_path.write_text(' ' * (usage.MAX_STATE_BYTES + 1))
        self.assertEqual(self.snapshot()['devices'], {})

    def test_write_failure_is_reported_instead_of_crashing(self):
        (self.root / 'AC' / 'online').write_text('0')
        self.state_path.parent.write_text('not a directory')
        result = self.snapshot()
        self.assertTrue(result['storage_error'])
        self.assertTrue(result['devices']['BAT0']['active'])

    def test_previous_version_file_is_left_alone(self):
        old = self.state_path.with_name('usage.json')
        old.parent.mkdir()
        old.write_text('{"version": 1, "devices": {}}')
        self.assertEqual(self.snapshot()['devices'], {})
        self.assertEqual(old.read_text(), '{"version": 1, "devices": {}}')

    def test_default_location_is_the_new_file(self):
        with patch.dict(usage.os.environ, {'XDG_STATE_HOME': str(self.state_path.parent)}):
            usage.snapshot(self.root)
        self.assertTrue((self.state_path.parent / 'omarchy-battery/usage-v2.json').exists())

    def test_invalid_history_is_set_aside(self):
        self.state_path.parent.mkdir()
        self.state_path.write_text('broken')
        self.assertFalse(self.snapshot()['storage_error'])
        self.assertEqual(self.state_path.with_name('usage-v2.invalid.json').read_text(), 'broken')

    def test_invalid_history_is_not_overwritten_when_it_cannot_be_set_aside(self):
        self.state_path.parent.mkdir()
        self.state_path.write_text('broken')
        with patch.object(usage.os, 'replace', side_effect=OSError):
            self.assertTrue(self.snapshot()['storage_error'])
        self.assertEqual(self.state_path.read_text(), 'broken')

    def test_serial_number_never_reaches_the_history(self):
        for key, value in dict(manufacturer='SMP', model_name='M1', serial_number='S3CR3T').items():
            (self.root / 'BAT0' / key).write_text(value)
        (self.root / 'AC' / 'online').write_text('0')
        result = self.snapshot()
        self.assertIn(result['batteries']['BAT0'], result['devices'])
        self.assertNotIn('S3CR3T', self.state_path.read_text() + json.dumps(result))

    def test_forced_discharge_is_external_power_without_an_online_reading(self):
        (self.root / 'BAT0' / 'status').write_text('Discharging')
        (self.root / 'BAT0' / 'charge_behaviour').write_text('auto inhibit-charge [force-discharge]')
        self.assertEqual(self.snapshot()['devices'], {})
        (self.root / 'AC' / 'online').unlink()
        self.assertEqual(self.snapshot()['devices'], {})
