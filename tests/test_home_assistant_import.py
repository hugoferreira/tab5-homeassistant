"""Check the Tab5 importer with temporary Home Assistant files."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import yaml

from tools.ha_import_remote import (CONFIG, DASHBOARD, JOURNEYS, PHOTO_SCRIPT, PHOTOS, SENSORS, TUBE, digest, install,
                                    read_files)
from tools.import_home_assistant import includes_config, replace_dashboard, ssh_command

UNUSED = {PHOTOS: None, PHOTO_SCRIPT: None}  # files these tests never install

OLD = """- id: 'before'
  alias: Other
  data: !secret another_automation_key
# Dashboard
-
  id: '1234'
  alias: Tab5 Dashboard
  actions: []
# Below this comment is a different automation.
- id: 'after'
  alias: Other
  actions: []
...
"""
SOURCE = "# Generated\nalias: Tab5 Dashboard\nactions:\n  - action: esphome.panel_forecast\n"
CORE = """automation: !include automations.yaml
homeassistant:
  packages:
    tab5_tube: !include packages/tab5-tube.yaml
logger: !include logging.yaml
"""


class DashboardImportTest(unittest.TestCase):
    def test_edits_only_the_dashboard_and_keeps_automation_id(self):
        updated, automation_id = replace_dashboard(OLD, SOURCE)
        self.assertEqual(automation_id, '1234')
        start = OLD.index('-\n  id:')
        tail = OLD.index('# Below')
        self.assertEqual(updated[:start], OLD[:start])
        self.assertTrue(updated.endswith(OLD[tail:]))
        changed = updated[start:updated.index('# Below')]
        self.assertEqual(yaml.safe_load(changed), [{'id': '1234', **yaml.safe_load(SOURCE)}])
        self.assertEqual(replace_dashboard(updated, SOURCE), (updated, automation_id))

    def test_does_not_reformat_a_matching_entry(self):
        original = "- {id: '1234', alias: Tab5 Dashboard, actions: [{action: esphome.panel_forecast}]}\n"
        self.assertEqual(replace_dashboard(original, SOURCE), (original, '1234'))

    def test_equal_looking_yaml_values_can_have_different_types(self):
        original = "- {id: '1234', alias: Tab5 Dashboard, actions: [{data: {count: true}}]}\n"
        source = "alias: Tab5 Dashboard\nactions: [{data: {count: 1}}]\n"
        updated, _ = replace_dashboard(original, source)
        self.assertIs(type(yaml.safe_load(updated)[0]['actions'][0]['data']['count']), int)

    def test_crlf_and_final_document_marker(self):
        original = "- id: '1234'\r\n  alias: Tab5 Dashboard\r\n  actions: []\r\n...\r\n"
        updated, _ = replace_dashboard(original, SOURCE)
        self.assertTrue(updated.endswith('\r\n...\r\n'))
        self.assertNotIn('\n', updated.replace('\r\n', ''))

    def test_discovers_the_configured_files(self):
        self.assertEqual(includes_config(CORE, [TUBE]), CORE)
        with self.assertRaisesRegex(ValueError, 'automation: !include'):
            includes_config(CORE.replace('automation: !include', 'automation: !include_dir_list'))

    def test_adds_a_missing_package_include_after_the_others(self):
        updated = includes_config(CORE, [TUBE, JOURNEYS])
        self.assertEqual(updated, CORE.replace('tab5-tube.yaml\n',
                                               'tab5-tube.yaml\n    tab5_journeys: !include packages/tab5-journeys.yaml\n'))
        self.assertEqual(includes_config(updated, [TUBE, JOURNEYS]), updated)
        with self.assertRaisesRegex(ValueError, 'block of homeassistant.packages'):
            includes_config('automation: !include automations.yaml\nhomeassistant: {packages: {}}\n', [JOURNEYS])

    def test_refuses_multiple_dashboard_entries(self):
        with self.assertRaisesRegex(ValueError, 'found 2'):
            replace_dashboard("- {id: 'duplicate', alias: Tab5 Dashboard}\n" + OLD, SOURCE)

    def test_ssh_settings_use_argument_boundaries(self):
        command = ssh_command({'ha_ssh_host': '::1', 'ha_ssh_user': 'admin', 'ha_ssh_port': 2200,
                               'ha_ssh_identity_file': '/tmp/key with spaces'})
        self.assertEqual(command[-4:], ['-i', '/tmp/key with spaces', '--', '::1'])
        for host in ('-oProxyCommand=example', 'user@example', 'https://example'):
            with self.subTest(host=host), self.assertRaisesRegex(ValueError, 'ha_ssh_host'):
                ssh_command({'ha_ssh_host': host, 'ha_ssh_user': 'admin'})


class ImportTransactionTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.original = {CONFIG: CORE, DASHBOARD: OLD, TUBE: 'original package\n'}
        for name, contents in self.original.items():
            path = self.directory / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(contents)
        self.payload = {
            'expected': {name: digest(value) for name, value in self.original.items()},
            'files': {DASHBOARD: replace_dashboard(OLD, SOURCE)[0], TUBE: 'updated package\n'},
        }
        self.check = Mock()
        self.reload = Mock()
        self.verify = Mock()

    def run_import(self):
        install(self.directory, self.payload, self.check, self.reload, self.verify)

    def test_successful_import_backs_up_and_reloads(self):
        self.run_import()
        self.assertEqual(read_files(self.directory), {CONFIG: CORE, JOURNEYS: None, SENSORS: None, **UNUSED, **self.payload['files']})
        backup, = self.directory.glob('.tab5-import-backup-*')
        self.assertEqual((backup / DASHBOARD).read_text(), OLD)
        self.assertEqual((backup / 'tab5-tube.yaml').read_text(), self.original[TUBE])
        self.check.assert_called_once()
        self.reload.assert_called_once()
        self.verify.assert_called_once()

    def test_validation_failure_restores_both_files_before_reload(self):
        self.check.side_effect = ValueError('config check failed')
        with self.assertRaisesRegex(ValueError, 'config check failed'):
            self.run_import()
        self.assertEqual(read_files(self.directory), {**self.original, JOURNEYS: None, SENSORS: None, **UNUSED})
        self.reload.assert_not_called()

    def test_failed_reload_restores_both_files_and_reloads_the_backup(self):
        self.reload.side_effect = [OSError('reload failed'), None]
        with self.assertRaisesRegex(OSError, 'reload failed'):
            self.run_import()
        self.assertEqual(read_files(self.directory), {**self.original, JOURNEYS: None, SENSORS: None, **UNUSED})
        self.assertEqual(self.reload.call_count, 2)

    def test_concurrent_edit_prevents_writes(self):
        (self.directory / DASHBOARD).write_text(OLD + '# Web editor change\n')
        with self.assertRaisesRegex(ValueError, 'changed during import'):
            self.run_import()
        self.assertEqual((self.directory / TUBE).read_text(), self.original[TUBE])
        self.check.assert_not_called()

    def test_edit_during_staging_is_preserved(self):
        path = self.directory / DASHBOARD
        modified = OLD + '# Concurrent edit\n'
        chmod = os.chmod

        def concurrent_edit(candidate, mode):
            chmod(candidate, mode)
            path.write_text(modified)

        with patch('tools.ha_import_remote.os.chmod', side_effect=concurrent_edit):
            with self.assertRaisesRegex(ValueError, 'changed before replacement'):
                self.run_import()
        self.assertEqual(path.read_text(), modified)
        self.assertEqual((self.directory / TUBE).read_text(), self.original[TUBE])
        self.reload.assert_not_called()

    def test_import_preserves_links_and_their_targets(self):
        path = self.directory / DASHBOARD
        target = self.directory / 'linked.yaml'
        path.rename(target)
        path.symlink_to(target)
        with self.assertRaisesRegex(ValueError, 'must be a regular file'):
            self.run_import()
        self.assertTrue(path.is_symlink())
        self.assertEqual(target.read_text(), OLD)

    def test_rollback_preserves_an_edit_made_after_activation(self):
        path = self.directory / DASHBOARD
        modified = self.payload['files'][DASHBOARD] + '# Concurrent edit\n'

        def failed_verification():
            path.write_text(modified)
            raise ValueError('verification failed')

        self.verify.side_effect = failed_verification
        with self.assertRaisesRegex(ValueError, 'verification failed'):
            self.run_import()
        self.assertEqual(path.read_text(), modified)
        self.assertEqual((self.directory / TUBE).read_text(), self.original[TUBE])
        self.assertEqual(self.reload.call_count, 2)

    def new_package(self):
        self.payload['files'][JOURNEYS] = 'journeys package: !secret tab5_journey_ana\n'
        self.payload['files'][CONFIG] = includes_config(CORE, [TUBE, JOURNEYS])
        self.payload['secrets'] = ['tab5_journey_ana']

    def test_a_new_package_is_created_and_included(self):
        self.new_package()
        (self.directory / 'secrets.yaml').write_text('tab5_journey_ana:\n  place: Somewhere\n')
        self.run_import()
        self.assertEqual(read_files(self.directory), self.payload['files'] | {TUBE: 'updated package\n', SENSORS: None, **UNUSED})
        backup, = self.directory.glob('.tab5-import-backup-*')
        self.assertEqual((backup / CONFIG).read_text(), CORE)

    def test_a_new_package_needs_its_secrets_first(self):
        self.new_package()
        (self.directory / 'secrets.yaml').write_text('other: 1\n')
        with self.assertRaisesRegex(ValueError, 'Add tab5_journey_ana'):
            self.run_import()
        self.assertEqual(read_files(self.directory), {**self.original, JOURNEYS: None, SENSORS: None, **UNUSED})
        self.check.assert_not_called()

    def test_a_failed_check_removes_the_new_package_and_its_include(self):
        self.new_package()
        (self.directory / 'secrets.yaml').write_text('tab5_journey_ana: x\n')
        self.check.side_effect = ValueError('config check failed')
        with self.assertRaisesRegex(ValueError, 'config check failed'):
            self.run_import()
        self.assertEqual(read_files(self.directory), {**self.original, JOURNEYS: None, SENSORS: None, **UNUSED})

    def test_matching_files_are_reloaded_without_new_backups(self):
        self.payload['files'] = {name: self.original[name] for name in (DASHBOARD, TUBE)}
        self.run_import()
        self.reload.assert_called_once()
        self.assertEqual(list(self.directory.glob('.tab5-import-backup-*')), [])


if __name__ == '__main__':
    unittest.main()
