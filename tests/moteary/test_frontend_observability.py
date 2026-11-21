"""Real controlled subprocess exits verify diagnostic/Actions outcome contract."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('diagnostic', ROOT / 'scripts/youji_frontend_diagnostic.py')
diag = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diag)


class ObservabilityTests(unittest.TestCase):
    def test_real_pass_and_nonzero_without_raw_output(self):
        real_run = subprocess.run
        for code, expected_category, expected_exit in [(0, 'passed', 0), (7, 'unknown', 1)]:
            with self.subTest(code=code), tempfile.TemporaryDirectory() as temp:
                sink = Path(temp) / 'output'
                def controlled_run(command, **kwargs):
                    return real_run([sys.executable, '-c', f'print("SYNTHETIC_DO_NOT_EXPORT"); raise SystemExit({code})'], **kwargs)
                stdout = io.StringIO()
                with patch.object(sys, 'argv', ['diagnostic', 'cli']), \
                     patch.dict(os.environ, {'GITHUB_OUTPUT': str(sink)}), \
                     patch.object(diag.subprocess, 'run', side_effect=controlled_run), \
                     contextlib.redirect_stdout(stdout):
                    self.assertEqual(diag.main(), expected_exit)
                values = dict(line.split('=', 1) for line in sink.read_text(encoding='utf-8').splitlines())
                self.assertEqual(values['exit_code'], str(code))
                self.assertEqual(values['category'], expected_category)
                self.assertNotIn('SYNTHETIC_DO_NOT_EXPORT', stdout.getvalue())

    def test_markers_use_raw_outcome_and_cover_not_run(self):
        workflow = (ROOT / '.github/workflows/youji-windows-validation.yml').read_text(encoding='utf-8')
        for ident in ['probe_cli', 'probe_rolldown', 'probe_oxide', 'probe_lightningcss', 'release_diag']:
            self.assertIn(f'id: {ident}\n', workflow)
            self.assertIn(f"if: always() && steps.{ident}.outcome == 'success'", workflow)
            self.assertIn(f"if: always() && steps.{ident}.outcome == 'failure'", workflow)
            self.assertIn(f"if: always() && steps.{ident}.outcome != 'success' && steps.{ident}.outcome != 'failure'", workflow)
        self.assertNotIn('.conclusion', workflow)


if __name__ == '__main__':
    unittest.main()
