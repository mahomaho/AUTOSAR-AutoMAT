# This file is part of the AutoMAT distribution (https://bitbucket.com/mahomaho/AutoMAT).
# Copyright (c) 2019 Mattias Holmqvist.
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

import pyxb
from collections import defaultdict, OrderedDict
from multiprocessing import Pool as _ThreadPool, TimeoutError
import sys
import xml
from pyxb.exceptions_ import ValidationError
import signal
import os

#must be top level function to make it picklable
def _readFile(arg):
	(name, validate,verbose) = arg
	try:
		#import gc
		#gc.collect()
		if verbose:
			print('parsing file ' + name)
		sys.setrecursionlimit(10000)
		#disable validation when reading
		#from AUTOSAR import Namespace as autosarnamespace
		#pyxb.utils.domutils.BindingDOMSupport.SetDefaultNamespace(autosarnamespace)
		pyxb.RequireValidWhenParsing(validate)
		from AUTOSAR import CreateFromDocument
		#from AutoMAT import FileInfo
		txt = open(name,encoding='utf-8').read()
		#if txt.startswith('\xef\xbb\xbf'):
		#	txt=txt[3:] #remove BOM
		root = CreateFromDocument(txt,location_base=name)
		return root
	except (pyxb.SimpleFacetValueError, pyxb.MissingAttributeError, pyxb.MixedContentError, pyxb.SimpleContentAbsentError) as e:
		if e.location is not None:
			name = e.location.__str__()
		print('Failed to parse ' + name + ', error: ' + e.__str__())
		return name + ', error: ' + e.__str__()
	except pyxb.NamespaceError as e:
		print('Failed to parse ' + name + ', error: ' + e.__str__())
		return name + e.__str__()
	except xml.sax._exceptions.SAXParseException as e:
		name += '['+str(e.getLineNumber())+','+str(e.getColumnNumber())+']'
		print('Failed to parse ' + name + ', error: ' + e.__str__())
		return name + e.__str__()
	except UnicodeDecodeError as e:
		print('Failed to parse ' + name + ', ' + e.__doc__ + ' ' + e.__str__())
		return name + ', ' + e.__doc__ + ' ' + e.__str__()
	except pyxb.ContentNondeterminismExceededError as e:
		if e.instance is not None:
			name=e.instance._location().__str__()
		print('Failed to parse ' + name + ', error: ' + e.__str__())
		return name + ', error: ' + e.__str__()
	except Exception as e:
		print('Failed to parse ' + name + ', error: ' + e.__str__())
		return name + e.__str__()
		
def _parent(parent):
	while 'UUID' not in parent._AttributeMap and parent._parent is not None:
		parent=parent._parent
	return parent

def _saveFile(content):
	vprint('Saving changes in ' + content._file[0])
	from AUTOSAR import Namespace as autosarnamespace
	from AutoMAT import _model
	pyxb.utils.domutils.BindingDOMSupport.SetDefaultNamespace(autosarnamespace)
	sys.setrecursionlimit(10000)
	_model(content).edit().save(content._file[0])

class _ModelClient():
	conn=None
	def __init__(self):
		sys.setrecursionlimit(10000)
		
	def connect(self):
		try:
			import rpyc
			if self.conn != None:
				self.conn.close()
			self.conn = rpyc.connect('localhost', 18811, config = {"allow_all_attrs" : True,'allow_pickle':True})
		except:
			pass

	def saveChanges(self, processes=None):
		print('todo')
	
	def configureAutoMAT(self):
		import AutoMAT
		AutoMAT.autosar = self.conn.root.exposed_autosar
		AutoMAT.autosar_r4p0 = self.conn.root.exposed_autosar_r4p0
		AutoMAT.delete_callbacks = []
		AutoMAT.create_callbacks = []
		AutoMAT.set_callbacks = []
	
class _ModelLoader():
	model = None
	#files = None
	def __init__(self):
		sys.setrecursionlimit(10000)
		from AUTOSAR import Namespace as autosarnamespace
		pyxb.utils.domutils.BindingDOMSupport.SetDefaultNamespace(autosarnamespace)
	
	def saveChanges(self, processes=None):
		pool = _ThreadPool(processes=processes) 
		pool.map(_saveFile, self.files)
		pool.close()
		pool.join()
		
		
	def load(self, files, processes=None, disablevalidation=False,verbose=False):
		import AutoMAT
		# disable sigint, ctrl-c, before pool is created to block sigint in the threads
		original_sigint_handler = signal.signal(signal.SIGINT, signal.SIG_IGN)
		if processes is None or processes > 1:
			pool = _ThreadPool(processes=processes)
			from itertools import repeat
			res = pool.map_async(_readFile, zip(files,repeat(not disablevalidation),repeat(verbose)))
			#restore sigint handler
			signal.signal(signal.SIGINT, original_sigint_handler)
			while(True):
				try:
					#self.files = res.get(1)
					for file,xml in zip(files,res.get(1)):
						if isinstance(xml,str):
							del AutoMAT.FileInfo._fileInfos[file]
						else:
							AutoMAT.FileInfo._fileInfos[file]._xml=xml
					#self.filenames=files
					break
				except (KeyboardInterrupt, SystemExit):
					print('Cntrl-C pressed')
					pool.terminate()
					sys.exit(-1)
				except TimeoutError:
					pass
			pool.close()
			pool.join()
		else:
			#self.files=[]
			for file in files:
				xml=_readFile((file, not disablevalidation,verbose))
				if isinstance(xml,str):
					del AutoMAT.FileInfo._fileInfos[file]
				else:
					AutoMAT.FileInfo._fileInfos[file]._xml=xml
			#self.filenames=files
			pyxb.RequireValidWhenParsing(True)
		
	def merge(self):
		#import AutoMAT
		vprint('merge model\n')
		import AutoMAT
		self.model=AutoMAT.autosar_r4p0.AUTOSAR()
		vprint('merge done\n')
	
	def configureAutoMAT(self):
		import AutoMAT
		#AutoMAT.FileInfo._fileInfos=self._fileInfos
		AutoMAT._vprint=vprint
		AutoMAT.autosar = self.model
		AutoMAT.delete_callbacks = []
		AutoMAT.create_callbacks = []
		AutoMAT.set_callbacks = []

def SetupServer():
	try:
		import rpyc
		from rpyc.utils.server import ThreadedServer # or ForkingServer
		import threading
		import AutoMAT
		class AutoMATService(rpyc.Service):
			exposed_autosar = AutoMAT.autosar
			exposed_autosar_r4p0 = AutoMAT.autosar_r4p0
		rpyc.core.protocol.DEFAULT_CONFIG['allow_pickle'] = True
		rpyc.core.protocol.DEFAULT_CONFIG['allow_all_attrs'] = True
		#server = ThreadedServer(AutoMATService, port=18811, hostname='localhost', protocol_config = rpyc.core.protocol.DEFAULT_CONFIG)
		#server.start()
		def _startserver():
			try:
				ThreadedServer(AutoMATService, port=18811, hostname='localhost', protocol_config = rpyc.core.protocol.DEFAULT_CONFIG).start()
			except:
				print('failed to start server')
		t = threading.Thread(target=_startserver)
		t.daemon=True
		t.start()
		t.AutoMATService=AutoMATService
	except:
		print('Failed to start server')
		class AutoMATService():
			pass
		t.AutoMATService=AutoMATService
	return t
#def Client():
#	import rpyc
#	conn = rpyc.connect('localhost', 18811, config = {"allow_all_attrs" : True,'allow_pickle':True})
#	return conn
#def setupClient():
#	#import subprocess
#	#process = subprocess.Popen(["grep", "hello"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
#	import readline
#	import rlcompleter
#	vars = globals()
#	vars.update(locals())
#	#readline.set_completer(rlcompleter.Completer(vars).complete)
#	readline.parse_and_bind("tab: complete")	
#	import code
#	code.interact(local=dict(globals(), **locals()))
	
if __name__ == '__main__':
	# freeze support must be called first in script when using thread pool
	from multiprocessing import freeze_support
	freeze_support()
	
	import argparse
	import time
	start_time = time.time()

	parser = argparse.ArgumentParser(description='AutoMat arxml script tool')
	parser.add_argument('-s', '--scripts', nargs='*', help='script files to be executed. It is also possible to pass arguments to the script. To do so, surround the script and arguments with quotations', default=[])

	parser.add_argument('-d', '--debug', action='store_true', help='debug mode, rerun scrips forever', default=False)
	parser.add_argument('-D', '--enironment_debug', action='store_true', help='debug mode, reload environment on every debug rerun', default=False)
	parser.add_argument('-v', '--verbose', action='store_true', help='enable debug printouts', default=False)
	parser.add_argument('-n', '--no_validation', action='store_true', help='disable arxml content schema validation', default=False)
	parser.add_argument('-e', '--stop_on_error', action='store_true', help='return on first script error instead of finish all scripts', default=False)

	parser.add_argument('-j', '--processes', nargs='?', type=int, help='max number of processes used to parse the model', default=None)
	parser.add_argument('-a', '--arxml', nargs='*', help='arxml files to load', default=[])
	parser.add_argument('-l', '--dirs', nargs='*', help='dirs to search for arxmls', default=[])
	parser.add_argument('-L', '--basedirs', nargs='*', help='dirs to search for arxmls recursively', default=[])

	parser.add_argument('-u', '--update', action='store_true', help='update file content with changes', default=False)
	parser.add_argument('-o', '--outputFile', nargs='?', help='file to save merged model to', default='')
	parser.add_argument('-p', '--path', nargs='?',help='merged model path to save', default='\\')
	parser.add_argument('-c', '--client_mode', action='store_true',help='connect to remote server instead of local model', default=False)
	parser.add_argument('-S', '--start_server', action='store_true',help='start remote connection server', default=False)
	parser.add_argument('-R', '--autosar_release', choices=['AUTOSAR_4-2-2.xsd', 'AUTOSAR_00046.xsd'],default='AUTOSAR_4-2-2.xsd',help='AUTOSAR release schema version')

	args = parser.parse_args()
	if args.enironment_debug:
		args.debug=True
		args.stop_on_error=False
	global vprint
	def dummyprint(*args,**kwargs):
		pass
	vprint=print if args.verbose else dummyprint
	sys.path.append(os.path.abspath(os.path.dirname(sys.argv[0])+'/'+args.autosar_release[:-4]))
	import AutoMAT
	if args.debug:
		import faulthandler
		faulthandler.enable()
	loader=None
	if args.client_mode is False:
		for dir in args.dirs:
			files = (os.path.join(dir, name)
	             for name in os.listdir(dir)
	             if name.endswith(".arxml"))
			args.arxml.extend(files)
		for dir in args.basedirs:
			files = (os.path.join(root, name)
	             for root, dirs, files in os.walk(dir)
	             for name in files
	             if name.endswith(".arxml"))
			args.arxml.extend(files)
		
		loader = _ModelLoader()
		for arxml in args.arxml:
			AutoMAT.FileInfo.get(arxml)
		loader.load(tuple(AutoMAT.FileInfo._fileInfos.keys()), processes=args.processes,disablevalidation=args.no_validation,verbose=args.verbose)
	else:
		loader = _ModelClient()
		loader.connect()
		
	from importlib.machinery import SourceFileLoader
	import traceback
	sys.path.append('')
	server = None
	numerrs=0
	merged=False
	exitcode=0
	while(True):
		try:
			import AutoMAT
			if args.client_mode is False:
				if not merged or args.enironment_debug:
					loader.merge()
					merged=True
					if args.start_server:
						if server is None:
							server = SetupServer()
						server.AutoMATService.exposed_autosar=AutoMAT.autosar
						server.AutoMATService.exposed_autosar_r4p0=AutoMAT.autosar_r4p0
			else:
				loader.connect()
			for script in args.scripts:
				#import gc
				#gc.collect()
				vprint('execute :' + script)
				script = script.split()
				loader.configureAutoMAT()
				scriptname=os.path.abspath(script[0])
				mymodule = SourceFileLoader('script', scriptname).load_module()
				if hasattr(mymodule,'main'):
					ret=mymodule.main(script[1:])
					if isinstance(ret,int) and ret > 0:
						numerrs+=1
						if ret>exitcode:
							exitcode=ret
						if args.stop_on_error:
							sys.exit(exitcode)
				del sys.modules['script']
		except SystemExit as e:
			raise
		except:
			print(traceback.format_exc())
			numerrs+=1
			if args.stop_on_error:
				sys.exit(1)
			elif exitcode==0:
				exitcode=1
		if args.debug:
			if args.enironment_debug:
				FileInfo=AutoMAT.FileInfo
				from importlib import reload
				reload(AutoMAT)
				AutoMAT.FileInfo=FileInfo
			continue
		break
	if exitcode>0:
		sys.exit(exitcode)
	if args.update:
		loader.saveChanges()
		
	vprint("all scripts run, total execution time was %s seconds" % (time.time() - start_time))
	sys.exit(exitcode)
