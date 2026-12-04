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
#
# DEPRECATED: this standalone loader is superseded by the in-package entry
# point `python -m AutoMAT` (AutoMAT/__main__.py), which also generates and
# compiles the schema on demand. loader.py is kept for backward compatibility
# and still works, but its command line is NOT the same as `python -m AutoMAT`
# (that CLI drops -a/-l/-L in favour of positional globs and takes one -s per
# script), so it is not a drop-in redirect. New callers should migrate to
# `python -m AutoMAT` — run `python -m AutoMAT --help` for the current flags.

from collections import defaultdict, OrderedDict
import gc
import os
import signal
import sys

import argparse
import shlex
import glob

import time
start_time = time.time()


class MyArgumentParser(argparse.ArgumentParser):
	# split arguments in the file
    def convert_arg_line_to_args(self, arg_line):
        return shlex.split(arg_line)
parser = MyArgumentParser(
	description="AutoMat arxml script tool. DEPRECATED: superseded by the in-package "
	            "entry point 'python -m AutoMAT'. Its command line differs from loader.py "
	            "(arxml files are positional globs; -a/-l/-L are gone; one -s per script) -- "
	            "see 'python -m AutoMAT --help' when migrating.",
	fromfile_prefix_chars='@')
parser.add_argument('-s', '--scripts', nargs='*', help='script files to be executed. It is also possible to pass arguments to the script. To do so, surround the script and arguments with quotations', default=[])

parser.add_argument('-d', '--debug', action='store_true', help='debug mode, add more trace output e.g. call stack in case of segmentation fault', default=False)
parser.add_argument('-v', '--verbose', action='store_true', help='enable debug printouts', default=False)
parser.add_argument('-e', '--stop_on_error', action='store_true', help='return on first script error instead of finish all scripts', default=False)
parser.add_argument('-p', '--extra_paths', nargs='*', help='directories to be appended to the path environment variable when scripts are executed', default=[])
parser.add_argument('-P', '--profile', action='store_true', help='profile scripts and store results in <scripts>.profile', default=False)

parser.add_argument('-a', '--arxml', nargs='*', help='individual arxml files to load', default=[])
parser.add_argument('-l', '--dirs', nargs='*', help='dirs to search for arxmls to load', default=[])
parser.add_argument('-L', '--basedirs', nargs='*', help='dirs to search for arxmls recursively for files to load', default=[])

parser.add_argument('-R', '--autosar_release', choices=['AUTOSAR_4-2-2.xsd', 'AUTOSAR_00049.xsd', 'AUTOSAR_00052.xsd', 'AUTOSAR_00054.xsd', 'AUTOSAR_00055.xsd'], help='AUTOSAR schema version')

args = parser.parse_args()

# add the extra paths
for idx,path in enumerate(args.extra_paths):
	assert os.path.isdir(path), f'The specified path {path} is not a valid path'
	sys.path.insert(idx, os.path.abspath(path))

if args.autosar_release:
	os.environ['AUTOSAR_RELEASE']=args.autosar_release[:-4]
# make sure that the loader path is included in the system path to make it possible to load AutoMAT
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from AutoMAT import *

if args.debug:
	import faulthandler
	faulthandler.enable()

if args.verbose:
	import AutoMAT
	AutoMAT._vprint=print
from AutoMAT import _vprint as vprint

arxml_files = []
for arxml in args.arxml:
	# On Windows, glob treats '\' as an escape char, so backslash paths from
	# the command line are silently rejected. Normalize to '/'. On POSIX, '\'
	# is a legal filename character — leave it.
	if os.sep == '\\':
		arxml = arxml.replace('\\', '/')
	files = glob.glob(arxml, recursive=True)
	if not files:
		vprint(f'Specified file {arxml} does not exist\n')
	arxml_files.extend(files)

for dir in args.dirs:
	try:
		files = (os.path.join(dir, name) for name in os.listdir(dir) if name.endswith(".arxml"))
		arxml_files.extend(files)
	except FileNotFoundError:
		vprint(f'Specified path {dir} does not exist\n')
for dir in args.basedirs:
	files = (os.path.join(root, name) for root, dirs, files in os.walk(dir) for name in files if name.endswith(".arxml"))
	arxml_files.extend(files)

from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=os.cpu_count() // 4) as pool:

	def _parse_and_validate(filepath):
		"""Parse a single ARXML file into an `xmlbridge.Doc`."""
		from AutoMAT import files as _files
		from AutoMAT import _xmlbridge
		# pugixml parses each document independently (no shared parser
		# state), so worker threads parse concurrently with no
		# per-thread parser object.
		fh = _files.get(filepath)
		if fh._root is not None:
			return None
		try:
			return _xmlbridge.parse_file(str(fh))
		except ValueError as e:
			# Unreadable / catastrophically malformed — build an empty-root
			# stub so downstream load can continue.
			print(f"Error in file {fh}: {e}", file=sys.stderr)
			from AutoMAT import autosar_r4p0
			xsi = "http://www.w3.org/2001/XMLSchema-instance"
			return _xmlbridge.make_doc_with_root(
				"{http://autosar.org/schema/r4.0}AUTOSAR",
				{"{" + xsi + "}schemaLocation": autosar_r4p0.schemaLocation},
				{'xsi': xsi, None: 'http://autosar.org/schema/r4.0'},
				base_url=str(fh))
	#pool.map(LoadFile, arxml_files)
	elements=[d for d in pool.map(_parse_and_validate, arxml_files) if d is not None]

elements.sort(key = lambda d: d.root().base)

# Cyclic GC passes over the growing model cost about a third of the load; freezing afterwards keeps the scripts' GC passes off the model too
gc.disable()
for doc in elements:
	LoadFile(doc)
gc.freeze()
gc.enable()

import traceback
numerrs=0
exitcode=0
for script in args.scripts:
	if exitcode and args.stop_on_error:
		break
	try:
		vprint('execute :' + script)
		script_start_time = time.time()
		script = shlex.split(script.replace('\\','/'))
		scriptpath=os.path.abspath(script[0])
		basepath = os.path.splitext(scriptpath)[0]
		scriptname=os.path.basename(basepath)
		sys.path.append(os.path.dirname(scriptpath))
		from importlib.machinery import EXTENSION_SUFFIXES
		for suffix in EXTENSION_SUFFIXES:
			if os.path.exists(basepath+suffix):
				scriptpath = basepath+suffix
				from importlib.machinery import ExtensionFileLoader
				fileLoader = ExtensionFileLoader
				break
		else:
			from importlib.machinery import SourceFileLoader
			fileLoader = SourceFileLoader
		if args.profile:
			import cProfile
			profile=cProfile.Profile()
			profile.enable()
		from importlib.util import module_from_spec, spec_from_loader
		scriptspec = spec_from_loader(scriptname, fileLoader(scriptname, scriptpath))
		mymodule = module_from_spec(scriptspec)
		sys.modules[scriptname] = mymodule
		scriptspec.loader.exec_module(mymodule)
		if hasattr(mymodule,'main'):
			ret=mymodule.main(script[1:])
			#if isinstance(ret,int) and ret > 0:
			if ret:
				sys.stdout.flush()
				print(f'Error: Script {scriptname} exited with error code: {ret}\n', file=sys.stderr)
				numerrs+=1
				if exitcode == 0:
					if isinstance(ret,int):
						exitcode = ret
					else:
						exitcode = 1
	except SystemExit as e:
		if e.code:
			sys.stdout.flush()
			print(f'Error: Script {scriptname} exited with error code: {e.code}\n', file=sys.stderr)
			numerrs+=1
			if exitcode == 0:
				exitcode = e.code
	except Exception as e:
		sys.stdout.flush()
		print(f'Script {scriptname} exited with error:', file=sys.stderr)
		if args.verbose:
			print(traceback.format_exc(), file=sys.stderr)
		else:
			print(str(e), file=sys.stderr)
		numerrs+=1
		if exitcode==0:
			exitcode=1
	vprint(f'Script {scriptname} executed in {time.time() - script_start_time}s')
	if args.profile:
		import cProfile, pstats, io
		from pstats import SortKey
		profile.disable()
		s = io.StringIO()
		sortby = SortKey.CUMULATIVE
		ps = pstats.Stats(profile, stream=s).sort_stats(sortby)
		ps.print_stats()
		with open(script[0]+'.profile', 'w') as f:
			f.write(s.getvalue())
			vprint(s.getvalue())
	try:
		sys.path.remove(os.path.dirname(scriptpath))
		del sys.modules[scriptname]
	except: pass
	sys.stdout.flush()

vprint("all scripts run, total execution time was %s seconds" % (time.time() - start_time))
if args.debug or args.profile:
	# call real exit, will slow down build but may be needed if debug or profiling
	from AutoMAT import files
	files.unloadallfiles()
	exit(exitcode)
else:
	# _exit is a fast exit that bypass garbage collect before killing the process, speeds up a build significantly
	os._exit(exitcode)
