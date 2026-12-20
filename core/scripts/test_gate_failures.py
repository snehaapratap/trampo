import testenv
import json
from unittest import mock

import hooks
from test_run import Case


class GateFailures(Case):
    def call(self, tool, given):
        return hooks.gate_why({'tool_name': tool, 'tool_input': given,
                              'cwd': str(self.ws), 'session_id': 'c1'})

    def test_control_failure_does_not_skip_gated_command(self):
        with mock.patch.object(hooks, 'control_why', autospec=True, side_effect=RuntimeError('private input')):
            self.assertIn('gated action', self.call('Bash', {'command': 'release.sh'}))
        log = (self.ws / '.trampo/state/hook-log.jsonl').read_text()
        rows = [json.loads(line) for line in log.splitlines()]
        self.assertIn({'hook': 'gate', 'check': 'control_why', 'error': 'RuntimeError'},
                      [{k: v for k, v in row.items() if k != 'ts'} for row in rows])
        self.assertNotIn('private input', log)

    def test_records_failure_does_not_skip_control_file(self):
        with mock.patch.object(hooks, 'records_why', autospec=True, side_effect=ValueError('broken')):
            self.assertTrue(self.call('Write', {'file_path': str(self.ws / 'constitution.md'), 'content': 'x'}))

    def test_control_failure_does_not_skip_outside_write(self):
        cfg = hooks.approval.approved_config(self.ws)
        cfg['outside'] = 'ask-first'
        with mock.patch.object(hooks.approval, 'approved_config', return_value=cfg), \
             mock.patch.object(hooks, 'temp_dirs', return_value=[]), \
             mock.patch.object(hooks, 'areas', return_value=[]), \
             mock.patch.object(hooks, 'control_why', autospec=True, side_effect=RuntimeError('broken')):
            self.assertIn('outside the workspace', self.call('Write', {'file_path': str(self.code / 'report.txt'), 'content': 'x'}))

    def test_undecidable_check_does_not_block_an_otherwise_allowed_call(self):
        with mock.patch.object(hooks, 'control_why', autospec=True, side_effect=RuntimeError('broken')):
            self.assertIsNone(self.call('Bash', {'command': 'ls'}))

    def test_checks_before_workspace_lookup_do_not_skip_later_checks(self):
        for name in ('secret_why', 'read_only_why', 'declared_why'):
            with self.subTest(check=name), mock.patch.object(hooks, name, autospec=True, side_effect=RuntimeError('broken')):
                self.assertIn('gated action', self.call('Bash', {'command': 'release.sh'}))
