# This file is part of the AutoMAT distribution (https://github.com/mahomaho/AUTOSAR-AutoMAT).
# Copyright (c) 2025 Mattias Holmqvist.
#
# AutoMAT is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# AutoMAT is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with AutoMAT.  If not, see <https://www.gnu.org/licenses/>.
"""AutoMAT CLI entry point — invoked as ``python -m AutoMAT``.

Replaces the historical ``loader.py``. CLI differences:

  - ``-a`` / ``--arxml`` is dropped. Pass arxml paths (or globs) as
    positional arguments. ``**`` globs are recursive.
  - ``-l`` / ``-L`` directory-recursion flags are dropped — use a glob
    like ``some/dir/**/*.arxml`` instead.
  - ``-s`` / ``--script`` is repeatable and must precede each script.
    Each value may itself contain script arguments (quoted as one
    shell token: ``-s 'myscript.py arg1 arg2'``).
"""

from collections import defaultdict, OrderedDict  # noqa: F401 — kept for script compat
import argparse
import gc
import glob
import os
import shlex
import signal  # noqa: F401 — kept for script compat
import sys
import time

start_time = time.time()


class _FileArgumentParser(argparse.ArgumentParser):
	"""Allow @file.txt to read additional arguments from a file."""
	def convert_arg_line_to_args(self, arg_line):
		return shlex.split(arg_line)


def _build_parser():
	parser = _FileArgumentParser(
		prog='python -m AutoMAT',
		description='AutoMAT arxml script tool',
		fromfile_prefix_chars='@')
	parser.add_argument('-s', '--script', action='append', default=[],
		help='Script file to execute (repeatable). Pass arguments to the '
		     'script by quoting the whole token, e.g. -s "myscript.py arg1 arg2".')
	parser.add_argument('-d', '--debug', action='store_true', default=False,
		help='enable faulthandler so a segfault prints a Python traceback')
	parser.add_argument('-v', '--verbose', action='store_true', default=False,
		help='enable debug printouts (AutoMAT._vprint -> print)')
	parser.add_argument('-e', '--stop_on_error', action='store_true', default=False,
		help='stop after the first failing script instead of running the rest')
	parser.add_argument('-p', '--extra_paths', nargs='*', default=[],
		help='directories prepended to sys.path so scripts can import them')
	parser.add_argument('-P', '--profile', action='store_true', default=False,
		help='cProfile each script; results written to <script>.profile')
	# Auto-discover schemas: any *.xsd next to this script (excluding the
	# generic xml.xsd helper). Sorted for stable --help output.
	_pkg_dir = os.path.dirname(__file__)
	_xsd_choices = sorted(
		os.path.basename(p) for p in glob.glob(os.path.join(_pkg_dir, '*.xsd'))
		if os.path.basename(p) != 'xml.xsd')
	parser.add_argument('-R', '--autosar_release',
		choices=_xsd_choices,
		help='AUTOSAR schema version (default: AUTOSAR_RELEASE env var or AUTOSAR_00055)')
	parser.add_argument('arxml', nargs='*',
		help='arxml files / globs to load. ** is recursive. ')
	return parser


def _have_c_compiler():
	"""Return True if a usable C compiler is on PATH. On Windows we look
	for MSVC's cl.exe (the only thing setuptools+cython will actually
	pick up); on POSIX we accept gcc or clang. Wheel-only installs
	(no compiler, no setup.py) silently skip the build step."""
	import shutil
	if os.name == 'nt':
		return shutil.which('cl') is not None
	return shutil.which('gcc') is not None or shutil.which('clang') is not None


def _ensure_schema_generated(release, *, compile_after, vprint):
	"""If ``<pkg>/AUTOSAR_<release>/__init__.py`` is missing, run
	``AutoMAT2p0.py`` to generate it.

	Whether the schema was just generated or already discovered, fall
	through to a Cython in-place build when:
	  * ``compile_after`` is True (i.e. ``-d`` was NOT passed), AND
	  * ``setup.py`` is present (source tree, not a wheel-only install), AND
	  * a C compiler is detected on PATH.

	If any of those are False we silently skip the build — wheel-only
	installs already ship the extensions, and an explicit ``-d`` (debug)
	means the user wants to run from .py source. setuptools build_ext
	is incremental, so the no-op case (everything already compiled) is
	cheap.
	"""
	import subprocess
	import importlib.util
	spec = importlib.util.find_spec('AutoMAT')
	if not (spec and spec.origin):
		return
	pkg_dir = os.path.dirname(spec.origin)
	# The generated schema package for a release lives directly in
	# <pkg>/<release>/ (AutoMAT/__init__.py imports its __init__.py under the
	# alias name `AutoMAT.autosar_r4p0`) — there is no autosar_r4p0/ subdir.
	release_init = os.path.join(pkg_dir, release, '__init__.py')
	repo_root = os.path.dirname(pkg_dir)
	gen_script = os.path.join(repo_root, 'AutoMAT2p0.py')
	setup_script = os.path.join(repo_root, 'setup.py')

	if not os.path.isfile(release_init):
		# Schema tree is missing — generate it.
		if not os.path.isfile(gen_script):
			vprint(f'Schema {release} not generated and AutoMAT2p0.py not '
			       f'found at {gen_script}; reinstall AutoMAT or run the '
			       f'generator manually.')
			return

		# The generated pure-mode sources import cython, which AutoMAT itself does not depend on: point at the extra instead of failing deep in the generator
		if importlib.util.find_spec('cython') is None:
			sys.exit(f'Schema {release} is not generated, and generating '
			         f'it needs cython. Install the generator dependencies: '
			         f'pip install "AUTOSAR-AutoMAT[generate]"')

		vprint(f'Schema {release} missing - running {gen_script}')
		env = dict(os.environ, AUTOSAR_RELEASE=release)
		# Determine the default release the same way AutoMAT/__init__.py
		# does — max numeric AUTOSAR_<N>.xsd. The default schema owns
		# the .pyi type stubs; any other release we generate here must
		# keep its hands off them, so we pass --no-pyi to the generator.
		import re as _re, glob as _glob
		_re_numeric = _re.compile(r'^AUTOSAR_(\d+)\.xsd$')
		_xsds = []
		for _p in _glob.glob(os.path.join(pkg_dir, 'AUTOSAR_*.xsd')):
			_m = _re_numeric.match(os.path.basename(_p))
			if _m:
				_xsds.append((int(_m.group(1)), os.path.basename(_p)[:-4]))
		default_release = max(_xsds)[1] if _xsds else 'AUTOSAR_00055'
		gen_args = [sys.executable, gen_script]
		if release != default_release:
			gen_args.append('--no-pyi')
		subprocess.check_call(gen_args, cwd=repo_root, env=env)

	# Build step — runs whether the schema was just generated or already
	# present, so a freshly-edited .py source gets rebuilt without the
	# caller having to run setup.py themselves.
	if not compile_after:
		return
	if not os.path.isfile(setup_script):
		return  # wheel-only install — extensions already shipped
	if not _have_c_compiler():
		vprint('No C compiler on PATH — skipping cython build (extensions '
		       'will load from .py source).')
		return
	vprint('Compiling Cython extensions in-place (pass -d to skip)')
	subprocess.check_call([sys.executable, setup_script,
	                       'build_ext', '--inplace'],
	                      cwd=repo_root)


def _expand_arxml_args(patterns, vprint):
	"""Expand each positional into a list of concrete arxml paths."""
	expanded = []
	for pattern in patterns:
		# On Windows the shell passes paths with '\'; glob treats '\' as
		# an escape character, so backslash paths are silently rejected.
		# Normalise to '/' on Windows; leave POSIX paths alone since '\'
		# is a valid filename character there.
		if os.sep == '\\':
			pattern = pattern.replace('\\', '/')
		files = glob.glob(pattern, recursive=True)
		if not files:
			vprint(f'Specified pattern {pattern} matched no files\n')
		expanded.extend(files)
	return expanded


def _load_arxmls(arxml_files, vprint):
	"""Parallel-parse + sequential-mount of the arxml file set."""
	from AutoMAT import LoadFile, files as _files, autosar_r4p0
	from AutoMAT import _xmlbridge
	from concurrent.futures import ThreadPoolExecutor

	def _parse_and_validate(filepath):
		# pugixml parses each document independently (no shared parser
		# state), so worker threads parse without a per-thread parser
		# object.
		fh = _files.get(filepath)
		if fh._root is not None:
			return None
		try:
			return _xmlbridge.parse_file(str(fh))
		except ValueError as e:
			# Unreadable / catastrophically malformed — build an empty-root
			# stub so downstream load can continue.
			print(f"Error in file {fh}: {e}", file=sys.stderr)
			xsi = "http://www.w3.org/2001/XMLSchema-instance"
			return _xmlbridge.make_doc_with_root(
				"{http://autosar.org/schema/r4.0}AUTOSAR",
				{"{" + xsi + "}schemaLocation": autosar_r4p0.schemaLocation},
				{'xsi': xsi, None: 'http://autosar.org/schema/r4.0'},
				base_url=str(fh))

	with ThreadPoolExecutor(max_workers=max(1, os.cpu_count() // 4)) as pool:
		docs = [d for d in pool.map(_parse_and_validate, arxml_files) if d is not None]

	# Deterministic order, mount sequentially.
	docs.sort(key=lambda d: d.root().base)
	# Cyclic GC passes over the growing model cost about a third of the load; freezing afterwards keeps the scripts' GC passes off the model too
	gc.disable()
	try:
		for doc in docs:
			LoadFile(doc)
	finally:
		gc.freeze()
		gc.enable()


def _run_script(script_token, args, vprint):
	"""Run a single -s value (which may carry its own arguments)."""
	import traceback
	# Normalise backslashes for shlex on Windows.
	parts = shlex.split(script_token.replace('\\', '/'))
	scriptpath = os.path.abspath(parts[0])
	basepath   = os.path.splitext(scriptpath)[0]
	scriptname = os.path.basename(basepath)
	sys.path.append(os.path.dirname(scriptpath))

	# Prefer a compiled extension if a sibling .pyd / .so exists.
	from importlib.machinery import (EXTENSION_SUFFIXES,
	                                  ExtensionFileLoader, SourceFileLoader)
	fileLoader = SourceFileLoader
	for suffix in EXTENSION_SUFFIXES:
		if os.path.exists(basepath + suffix):
			scriptpath = basepath + suffix
			fileLoader = ExtensionFileLoader
			break

	profile = None
	if args.profile:
		import cProfile
		profile = cProfile.Profile()
		profile.enable()

	try:
		vprint('execute :' + script_token)
		script_start = time.time()
		from importlib.util import module_from_spec, spec_from_loader
		scriptspec = spec_from_loader(scriptname, fileLoader(scriptname, scriptpath))
		mymodule = module_from_spec(scriptspec)
		sys.modules[scriptname] = mymodule
		scriptspec.loader.exec_module(mymodule)
		ret = 0
		if hasattr(mymodule, 'main'):
			ret = mymodule.main(parts[1:])
		if ret:
			sys.stdout.flush()
			print(f'Error: Script {scriptname} exited with error code: {ret}\n',
				file=sys.stderr)
			return ret if isinstance(ret, int) else 1
		return 0
	except SystemExit as e:
		if e.code:
			sys.stdout.flush()
			print(f'Error: Script {scriptname} exited with error code: {e.code}\n',
				file=sys.stderr)
			return e.code
		return 0
	except Exception as e:
		sys.stdout.flush()
		print(f'Script {scriptname} exited with error:', file=sys.stderr)
		if args.verbose:
			print(traceback.format_exc(), file=sys.stderr)
		else:
			print(str(e), file=sys.stderr)
		return 1
	finally:
		vprint(f'Script {scriptname} executed in {time.time() - script_start}s')
		if profile is not None:
			import io, pstats
			from pstats import SortKey
			profile.disable()
			buf = io.StringIO()
			pstats.Stats(profile, stream=buf).sort_stats(SortKey.CUMULATIVE).print_stats()
			with open(parts[0] + '.profile', 'w') as f:
				f.write(buf.getvalue())
			vprint(buf.getvalue())
		try:
			sys.path.remove(os.path.dirname(scriptpath))
			del sys.modules[scriptname]
		except Exception:
			pass
		sys.stdout.flush()


def main(argv=None):
	args = _build_parser().parse_args(argv)

	# Prepend script-import paths before importing AutoMAT (some -p
	# entries supply auxiliary modules used by scripts).
	for idx, path in enumerate(args.extra_paths):
		assert os.path.isdir(path), f'The specified path {path} is not a valid path'
		sys.path.insert(idx, os.path.abspath(path))

	if args.autosar_release:
		os.environ['AUTOSAR_RELEASE'] = args.autosar_release[:-4]
	# When running `python -m AutoMAT`, the package directory is on
	# sys.path already; the explicit insert from the old loader.py
	# (which used __file__) is no longer needed.

	# Generate schema tree (and compile, unless -d) before AutoMAT loads.
	release = os.environ.get('AUTOSAR_RELEASE', 'AUTOSAR_00055')
	_ensure_schema_generated(release,
		compile_after=not args.debug,
		vprint=(print if args.verbose else (lambda *a, **kw: None)))

	if args.debug:
		import faulthandler
		faulthandler.enable()
	if args.verbose:
		import AutoMAT as _AutoMAT
		_AutoMAT._vprint = print
		vprint = print

	from AutoMAT import _vprint as vprint
	vprint(f'After AutoMAT load {time.time() - start_time}s')

	arxml_files = _expand_arxml_args(args.arxml, vprint)
	_load_arxmls(arxml_files, vprint)

	exitcode = 0
	for script in args.script:
		if exitcode and args.stop_on_error:
			break
		ret = _run_script(script, args, vprint)
		if ret and exitcode == 0:
			exitcode = ret

	vprint(f"all scripts run, total execution time was {time.time() - start_time} seconds")
	sys.stdout.flush()
	sys.stderr.flush()
	if args.debug or args.profile:
		# Full exit so atexit hooks / file unload run — slower but
		# needed when debugging or profiling.
		from AutoMAT.files import unloadallfiles
		unloadallfiles()
		sys.exit(exitcode)
	else:
		# _exit bypasses garbage collection — speeds up batch builds.
		os._exit(exitcode)


def gomat():
	"""Entry of the GoMAT command: run GoMAT.py as a program, as `python GoMAT.py` does."""
	import importlib.util
	import runpy
	# GoMAT's packages are the optional gui extra: name it instead of failing on the first import
	missing = [m for m in ('PySide6', 'lxml') if importlib.util.find_spec(m) is None]
	if missing:
		sys.exit(f'GoMAT needs {" and ".join(missing)}: pip install "AUTOSAR-AutoMAT[gui]"')
	runpy.run_module('GoMAT', run_name='__main__', alter_sys=True)


if __name__ == '__main__':
	main()
