"""The generated release __init__ imports the linker-merged `_combined`
extension and falls back to the Python source batches when that is not
possible. Two distinct cases:

  - `_combined` does not exist for this interpreter (raw/dev mode): the
    fallback is silent -- that is normal operation.
  - `_combined` EXISTS but cannot be loaded (truncated/corrupt deployment
    copy, missing dependency DLL, wrong architecture): the fallback must
    NAME the real reason on stderr. Swallowing it surfaces later as a
    misleading error (the source batches need the cython module), as a
    2 MiB zero-stub _combined.pyd in a real deployment demonstrated.

The tests build a synthetic package reusing the REAL generated header (so
the contract under test is the shipped one) plus a marker line, and import
it with/without a corrupt `_combined` extension next to it.
"""
import contextlib
import importlib
import importlib.machinery
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from AutoMAT import autosar_r4p0


def _generated_header():
	"""The try/except `_combined` header of the real generated __init__."""
	path = os.path.join(os.path.dirname(autosar_r4p0.__file__), '__init__.py')
	lines = []
	with open(path, encoding='utf-8') as f:
		for line in f:
			if line.startswith('from .. import complexbase'):
				break
			lines.append(line)
	return ''.join(lines)


class CombinedFallbackSuite(unittest.TestCase):

	def setUp(self):
		self.dir = tempfile.mkdtemp()
		self.pkg = os.path.join(self.dir, 'fake_release_pkg')
		os.makedirs(self.pkg)
		header = _generated_header()
		self.assertIn('_combined', header, 'generated header not found')
		with open(os.path.join(self.pkg, '__init__.py'), 'w', encoding='utf-8') as f:
			f.write(header + 'LOADED_FROM_SOURCE = True\n')
		sys.path.insert(0, self.dir)

	def tearDown(self):
		sys.path.remove(self.dir)
		sys.modules.pop('fake_release_pkg', None)
		sys.modules.pop('fake_release_pkg._combined', None)
		shutil.rmtree(self.dir, ignore_errors=True)

	def test_missing_combined_falls_back_silently(self):
		buf = io.StringIO()
		with contextlib.redirect_stderr(buf):
			mod = importlib.import_module('fake_release_pkg')
		self.assertTrue(mod.LOADED_FROM_SOURCE)
		self.assertEqual(buf.getvalue(), '', 'raw mode (no pyd) must stay silent')

	def test_corrupt_combined_warns_and_falls_back(self):
		# A zero-filled stub, like the truncated deployment copy: the loader
		# rejects it with "%1 is not a valid Win32 application".
		suffix = importlib.machinery.EXTENSION_SUFFIXES[0]
		with open(os.path.join(self.pkg, '_combined' + suffix), 'wb') as f:
			f.write(b'\0' * 4096)
		buf = io.StringIO()
		with contextlib.redirect_stderr(buf):
			mod = importlib.import_module('fake_release_pkg')
		self.assertTrue(mod.LOADED_FROM_SOURCE, 'fallback to source must still happen')
		self.assertIn('_combined exists but failed to load', buf.getvalue(),
				'a corrupt _combined must be reported, not silently skipped')


class XmlbridgeMissingSuite(unittest.TestCase):
	"""xmlbridge is a compiled C++ extension with no pure-Python fallback.
	When it is not built for the running interpreter (e.g. a fresh checkout
	on Linux), importing AutoMAT must fail with an actionable message naming
	the build command -- not Python's misleading "cannot import name
	'xmlbridge' ... (most likely due to a circular import)"."""

	def test_missing_xmlbridge_reports_build_instruction(self):
		# A fresh interpreter with AutoMAT._xmlbridge blocked simulates the
		# unbuilt extension; must run in a subprocess since this process
		# already has AutoMAT loaded.
		code = (
			"import sys\n"
			"class Block:\n"
			"    def find_spec(self, name, path=None, target=None):\n"
			"        if name == 'AutoMAT._xmlbridge':\n"
			"            raise ImportError('extension not built (simulated)')\n"
			"        return None\n"
			"sys.meta_path.insert(0, Block())\n"
			"import AutoMAT\n")
		root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
		env = dict(os.environ, PYTHONPATH=root)
		proc = subprocess.run([sys.executable, '-c', code],
				capture_output=True, text=True, cwd=root, env=env)
		self.assertNotEqual(proc.returncode, 0)
		self.assertIn('build_ext --inplace', proc.stderr,
				'the failure must tell the user how to build the extension:\n' + proc.stderr)
		self.assertNotIn('circular import', proc.stderr,
				'the misleading circular-import message must not surface')


if __name__ == '__main__':
	unittest.main()
