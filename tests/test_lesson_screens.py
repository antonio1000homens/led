import copy
import json
from pathlib import Path
import sys
import types
import unittest

sys.modules.setdefault('board', types.SimpleNamespace(GP0=0))
from mqtt_screens import MqttScreenState, _epoch, lesson_policy, recycling_policy
from display import _lesson_layout
from publisher import Publisher, PublisherConfig
from runtime_config import default_runtime_config, validate_feed_patch, validate_runtime_config
from datetime import datetime, timezone

TOPIC = 'led/screens/homeassistant-next-lessons'

def sample():
    return {'schema_version': 1, 'event': 'upsert', 'published_at': '2027-02-04T12:00:00Z',
        'source': 'homeassistant', 'expires_at': '2027-02-06T12:00:00Z',
        'screen': {'id':'homeassistant-next-lessons', 'kind':'lesson_sessions', 'title':'NEXT LESSONS', 'duration_seconds':20,
            'sessions':[{'id':'swimming','label':'Swimming','starts_at':'2027-02-05T16:00:00Z','observed_at':'2027-02-04T12:00:00Z','stale':False},
                        {'id':'trampolining','label':'Trampolining','starts_at':'2027-02-06T16:00:00Z','observed_at':'2027-02-04T12:00:00Z','stale':True}]}}

def epoch(value):
    return _epoch(value) // 1000

class LessonScreensTest(unittest.TestCase):
    def test_independent_expiry_and_clock_sync(self):
        state = MqttScreenState()
        msg = sample()
        self.assertTrue(state.accept(TOPIC, msg, None))
        self.assertEqual(state.effective_screens(None, ''), [])
        now = epoch('2027-02-05T15:59:59Z')
        self.assertEqual(len(state.effective_screens(now, '2027-02-05')[0]['sessions']), 2)
        self.assertTrue(state.lesson_visibility_changed(now, '2027-02-05'))
        self.assertTrue(state.lesson_visibility_changed(now + 1, '2027-02-05'))
        self.assertEqual([i['id'] for i in state.effective_screens(now + 1, '2027-02-05')[0]['sessions']], ['trampolining'])
        self.assertEqual(state.effective_screens(epoch('2027-02-06T12:00:00Z'), '2027-02-06'), [])

    def test_invalid_and_out_of_order_never_replace_cache(self):
        state = MqttScreenState(); msg = sample(); now = epoch('2027-02-04T12:00:00Z')
        self.assertTrue(state.accept(TOPIC, msg, now))
        for update in ('deadline', 'bad_time', 'duplicate', 'older', 'equal', 'source'):
            bad = copy.deepcopy(msg)
            if update == 'deadline': bad['expires_at'] = '2027-02-07T12:00:00Z'
            if update == 'bad_time': bad['screen']['sessions'][0]['starts_at'] = 'not-a-date'
            if update == 'duplicate': bad['screen']['sessions'][1]['id'] = 'swimming'
            if update == 'older': bad['published_at'] = '2027-02-04T11:59:59Z'
            if update == 'equal': bad['screen']['title'] = 'OTHER'
            if update == 'source': bad['source'] = 'other'
            self.assertFalse(state.accept(TOPIC, bad, now), update)
        self.assertEqual(state.screens(now), [msg['screen']])

    def test_real_ha_template_output_and_reserved_slot(self):
        payload = json.loads((Path(__file__).parent / 'fixtures/ha_lessons_rendered.json').read_text())
        state = MqttScreenState()
        now = epoch('2027-03-27T12:00:00Z')
        self.assertTrue(state.accept(TOPIC, payload, now))
        visible = state.effective_screens(now, '2027-03-27')[0]
        self.assertEqual(_lesson_layout(visible)[0][3], 'SAT 27/03 20:00')
        self.assertEqual(_lesson_layout(visible)[1][3], 'TUE 30/03 13:00')
        other = copy.deepcopy(payload)
        other['published_at'] = '2027-03-27T12:00:01Z'
        other['screen'] = {'id':'homeassistant-next-lessons','kind':'bin_collection',
            'title':'NEXT COLLECTION','duration_seconds':20,'slide_speed':15,
            'collection_date':'2027-03-30','collections':[{'id':'paper','label':'Paper'}]}
        self.assertFalse(state.accept(TOPIC, other, now))
        other = copy.deepcopy(payload)
        other['screen']['id'] = 'another-slot'
        self.assertFalse(state.accept('led/screens/another-slot', other, now))
        self.assertEqual(state.screens(now), [payload['screen']])

    def test_observation_order_survives_partial_snapshots_and_clear(self):
        state = MqttScreenState(); msg = sample(); now = epoch('2027-02-04T12:00:00Z')
        self.assertTrue(state.accept(TOPIC, msg, now))

        # A newer publication cannot roll one activity back or change its
        # session at the same observation time, even if the other is newer.
        older = copy.deepcopy(msg)
        older['published_at'] = '2027-02-04T12:01:00Z'
        older['screen']['sessions'][0]['observed_at'] = '2027-02-04T11:59:00Z'
        self.assertFalse(state.accept(TOPIC, older, now))
        conflict = copy.deepcopy(msg)
        conflict['published_at'] = '2027-02-04T12:01:00Z'
        conflict['screen']['sessions'][0]['starts_at'] = '2027-02-05T17:00:00Z'
        self.assertFalse(state.accept(TOPIC, conflict, now))
        self.assertEqual(state.screens(now), [msg['screen']])

        # Identical observations may be republished with a changed stale flag.
        stale = copy.deepcopy(msg)
        stale['published_at'] = '2027-02-04T12:01:00Z'
        stale['screen']['sessions'][0]['stale'] = True
        self.assertTrue(state.accept(TOPIC, stale, now))

        # A single-activity snapshot and a clear do not forget the other
        # activity's watermark; neither carries an absence observation.
        partial = copy.deepcopy(stale)
        partial['published_at'] = '2027-02-04T12:02:00Z'
        partial['screen']['sessions'] = [partial['screen']['sessions'][1]]
        self.assertTrue(state.accept(TOPIC, partial, now))
        older['published_at'] = '2027-02-04T12:03:00Z'
        self.assertFalse(state.accept(TOPIC, older, now))
        clear = {'schema_version': 1, 'event': 'clear', 'source': 'homeassistant',
                 'published_at': '2027-02-04T12:04:00Z'}
        self.assertTrue(state.accept(TOPIC, clear, now))
        # Repeated clear before clock synchronization keeps the same barrier.
        repeated_clear = dict(clear, published_at='2027-02-04T12:04:30Z')
        self.assertTrue(state.accept(TOPIC, repeated_clear, None))
        conflict['published_at'] = '2027-02-04T12:05:00Z'
        self.assertFalse(state.accept(TOPIC, conflict, now))
        replay = copy.deepcopy(msg)
        replay['published_at'] = '2027-02-04T12:05:00Z'
        self.assertFalse(state.accept(TOPIC, replay, None))
        self.assertEqual(state.screens(now), [])

        # A genuinely newer observation can replace a prior lesson.
        fresh = copy.deepcopy(msg)
        fresh['published_at'] = '2027-02-04T12:06:00Z'
        fresh['screen']['sessions'][0]['observed_at'] = '2027-02-04T12:05:00Z'
        fresh['screen']['sessions'][0]['starts_at'] = '2027-02-05T17:00:00Z'
        fresh['screen']['sessions'][1]['observed_at'] = '2027-02-04T12:05:00Z'
        fresh['expires_at'] = '2027-02-06T12:05:00Z'
        self.assertTrue(state.accept(TOPIC, fresh, None))
        self.assertEqual(state.effective_screens(None, ''), [])
        self.assertEqual(state.effective_screens(now, '2027-02-04')[0]['sessions'], fresh['screen']['sessions'])

    def test_observation_order_survives_slot_expiry(self):
        state = MqttScreenState(); msg = sample(); now = epoch('2027-02-04T12:00:00Z')
        self.assertTrue(state.accept(TOPIC, msg, now))
        self.assertEqual(state.screens(epoch('2027-02-06T12:00:00Z')), [])
        later = copy.deepcopy(msg)
        later['published_at'] = '2027-02-06T12:00:01Z'
        later['expires_at'] = '2027-02-07T12:00:00Z'
        later['screen']['sessions'] = [dict(later['screen']['sessions'][0],
            starts_at='2027-02-08T16:00:00Z', observed_at='2027-02-05T12:00:00Z')]
        self.assertTrue(state.accept(TOPIC, later, epoch('2027-02-06T12:00:01Z')))
        old = copy.deepcopy(later)
        old['published_at'] = '2027-02-06T12:00:02Z'
        old['screen']['sessions'][0]['observed_at'] = '2027-02-04T12:00:00Z'
        old['expires_at'] = '2027-02-06T12:00:00Z'
        # Even while the clock is unavailable (and expiry cannot be checked),
        # an old observation cannot replace the newer retained value.
        self.assertFalse(state.accept(TOPIC, old, None))
        self.assertEqual(state.screens(epoch('2027-02-06T12:00:01Z')), [later['screen']])

    def test_lesson_order_preserves_ha_microsecond_precision(self):
        state = MqttScreenState()
        message = sample()
        now = epoch('2027-02-04T12:00:00Z')
        message['published_at'] = '2027-02-04T12:00:00.123200Z'
        message['screen']['sessions'][0]['observed_at'] = '2027-02-04T12:00:00.123100Z'
        message['screen']['sessions'][0]['starts_at'] = '2027-02-08T16:00:00Z'
        message['expires_at'] = '2027-02-06T12:00:00.123100Z'
        self.assertTrue(state.accept(TOPIC, message, now))

        # Two valid HA publications and observations can share one millisecond.
        newer = copy.deepcopy(message)
        newer['published_at'] = '2027-02-04T12:00:00.123500Z'
        newer['screen']['sessions'][0]['observed_at'] = '2027-02-04T12:00:00.123400Z'
        newer['screen']['sessions'][0]['starts_at'] = '2027-02-08T17:00:00Z'
        newer['expires_at'] = '2027-02-06T12:00:00.123400Z'
        self.assertTrue(state.accept(TOPIC, newer, now))

        older = copy.deepcopy(newer)
        older['published_at'] = '2027-02-04T12:00:00.123600Z'
        older['screen']['sessions'][0]['observed_at'] = '2027-02-04T12:00:00.123300Z'
        older['expires_at'] = '2027-02-06T12:00:00.123300Z'
        self.assertFalse(state.accept(TOPIC, older, now))
        future_observation = copy.deepcopy(newer)
        future_observation['published_at'] = '2027-02-04T12:00:00.123800Z'
        future_observation['screen']['sessions'][0]['observed_at'] = '2027-02-04T12:00:00.123900Z'
        future_observation['expires_at'] = '2027-02-06T12:00:00.123900Z'
        self.assertFalse(state.accept(TOPIC, future_observation, now))

        # A later publication can carry a stale-only update at the same
        # observation, while a replay or conflicting equal observation cannot.
        stale = copy.deepcopy(newer)
        stale['published_at'] = '2027-02-04T12:00:00.123501Z'
        stale['screen']['sessions'][0]['stale'] = True
        self.assertTrue(state.accept(TOPIC, stale, now))
        self.assertFalse(state.accept(TOPIC, newer, now))
        conflict = copy.deepcopy(stale)
        conflict['published_at'] = '2027-02-04T12:00:00.123502Z'
        conflict['screen']['sessions'][0]['starts_at'] = '2027-02-08T18:00:00Z'
        self.assertFalse(state.accept(TOPIC, conflict, now))
        self.assertEqual(state.screens(now), [stale['screen']])

    def test_policy_and_dst_layout(self):
        state = MqttScreenState(); msg = sample(); now = epoch('2027-02-04T12:00:00Z')
        state.accept(TOPIC, msg, now)
        state.configure_lessons({'enabled':False})
        self.assertEqual(state.effective_screens(now, '2027-02-04'), [])
        state.configure_lessons({'visibility_days':0})
        self.assertEqual(state.effective_screens(now, '2027-02-04'), [])
        state.configure_lessons({'visibility_days':7, 'screen_duration_seconds':33})
        self.assertEqual(state.effective_screens(now, '2027-02-04')[0]['duration_seconds'], 33)
        data = {'sessions':[{'id':'swimming','starts_at':'2027-03-28T01:30:00Z'}]}
        self.assertEqual(_lesson_layout(data)[0][3], 'SUN 28/03 02:30')
        data['sessions'][0]['starts_at'] = '2027-10-31T01:30:00Z'
        self.assertEqual(_lesson_layout(data)[0][3], 'SUN 31/10 01:30')

    def test_admin_policy_reaches_board_without_affecting_recycling(self):
        # Exercise the actual backend validation and publisher envelope, not a
        # hand-built board configuration. These are independent MQTT feeds.
        config = default_runtime_config({})
        config['feeds']['lessons'].update(validate_feed_patch('lessons', {
            'enabled': True, 'screen_duration_seconds': 33, 'visibility_days': 1,
            'schedule_windows': [{'cron': '0 8 * * *', 'duration_minutes': 90}],
        }))
        config['feeds']['recycling']['screen_duration_seconds'] = 17
        config = validate_runtime_config(config)
        publisher = Publisher(PublisherConfig(bucket='test', national_rail_token='test',
                              thorpe_park_source='off', weather_source='off'), None)
        payload = publisher._screens({}, datetime(2027, 2, 5, 12, tzinfo=timezone.utc), config)
        state = MqttScreenState()
        state.configure_lessons(lesson_policy(payload))
        state.configure_recycling(recycling_policy(payload))
        now = epoch('2027-02-05T12:00:00Z')
        self.assertTrue(state.accept(TOPIC, sample(), now))
        recycling = {'schema_version': 1, 'event': 'upsert', 'published_at': '2027-02-04T12:00:00Z',
                     'source': 'homeassistant', 'screen': {'id': 'recycling', 'kind': 'bin_collection',
                     'title': 'NEXT COLLECTION', 'duration_seconds': 8, 'slide_speed': 20,
                     'collection_date': '2027-02-06', 'collections': [{'id': 'mixed', 'label': 'Mixed'}],
                     'source': 'homeassistant', 'stale': False}}
        self.assertTrue(state.accept('led/screens/recycling', recycling, now))
        visible = {screen['id']: screen for screen in state.effective_screens(now, '2027-02-05')}
        self.assertEqual([item['id'] for item in visible['homeassistant-next-lessons']['sessions']], ['swimming'])
        self.assertEqual(visible['homeassistant-next-lessons']['duration_seconds'], 33)
        self.assertEqual(visible['homeassistant-next-lessons']['schedule_windows'],
                         [{'cron': '0 8 * * *', 'duration_minutes': 90}])
        self.assertEqual(visible['recycling']['duration_seconds'], 17)
        state.configure_lessons(dict(lesson_policy(payload), enabled=False))
        self.assertEqual([screen['id'] for screen in state.effective_screens(now, '2027-02-05')], ['recycling'])

if __name__ == '__main__': unittest.main()
