"""Discover and run every AutoMAT test suite, with coverage.

Each immediate subdirectory is treated as one suite; its `test.py` is
discovered and its `unittest.TestCase` subclasses are collected into the
overall run. Invoke with:

	python -m automattests.test

If `coverage` is importable, the run is wrapped in a coverage measurement
of the non-generated `AutoMAT/*.py` files and an HTML report is written to
`<repo-root>/htmlcov/index.html` after the tests finish. Pass
`--no-coverage` to skip the coverage instrumentation.
"""
import os
import sys
import unittest


# Files we *do* care about; everything else (generated AUTOSAR_xxxxx
# directories, the autosar_r4p0 alias, __main__, .orig backups) is
# excluded so the report focuses on the hand-written runtime.
_COV_SOURCE = ['AutoMAT']
_COV_OMIT   = [
	'AutoMAT/AUTOSAR_*/*',
	'AutoMAT/autosar_r4p0/*',
	'AutoMAT/__main__.py',
	'AutoMAT/*.orig',
]


def _build_suite():
	here = os.path.dirname(os.path.abspath(__file__))
	loader = unittest.TestLoader()
	suite = unittest.TestSuite()
	for entry in sorted(os.listdir(here)):
		sub = os.path.join(here, entry)
		if not os.path.isdir(sub) or entry.startswith(('_', '.')):
			continue
		# top_level_dir is the parent of `automattests` (the repo root) so
		# `from AutoMAT...` resolves when the suite is run directly.
		suite.addTests(loader.discover(start_dir=sub, pattern='test.py',
				top_level_dir=os.path.dirname(here)))
	return suite


def _start_coverage():
	"""Try to start `coverage` measurement. Returns the started Coverage
	object on success, or None if the package isn't installed or the user
	asked to skip it."""
	if '--no-coverage' in sys.argv:
		sys.argv.remove('--no-coverage')
		return None
	try:
		import coverage
	except ImportError:
		return None
	cov = coverage.Coverage(source=_COV_SOURCE, omit=_COV_OMIT)
	cov.start()
	return cov


def _finalise_coverage(cov):
	"""Stop, save, and write HTML+text reports for the active coverage run."""
	cov.stop()
	cov.save()
	htmldir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'htmlcov')
	cov.html_report(directory=htmldir, omit=_COV_OMIT)
	print(f'\nCoverage HTML written to {os.path.join(htmldir, "index.html")}')
	# Also emit the short table to the console for quick inspection.
	print()
	cov.report(omit=_COV_OMIT)


if __name__ == '__main__':
	cov = _start_coverage()
	runner = unittest.TextTestRunner(verbosity=2)
	result = runner.run(_build_suite())
	if cov is not None:
		_finalise_coverage(cov)
	sys.exit(0 if result.wasSuccessful() else 1)
