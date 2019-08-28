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

def CreateModel(files):
	import AutoMAT
	AutoMAT.autosar=AutoMAT.model_rootcontainer(files)
	return AutoMAT.autosar
_unset_refs=[]
_typedictionary=None
def UpdateRefs(root):
	import AutoMAT
	global _typedictionary
	_typedictionary=defaultdict(AutoMAT.ModelList)
	def recursive(element):
		_typedictionary[element.type_name()].append(element)
		if issubclass(type(element), AutoMAT.model_ref):
			element._dest=root.getRef(element.value())
			if element._dest.isNone():
				_unset_refs.append(element)
			else:
				element._dest._refs.append(element)
		elif issubclass(type(element), AutoMAT.model_container):
			for sub in element.siblings():
				recursive(sub)
	recursive(root)
#must be top level function to make it picklable
def _readFile(arg):
	(name, validate) = arg
	try:
		import gc
		gc.collect()
		print('parsing file ' + name)
		sys.setrecursionlimit(10000)
		#disable validation when reading
		#from AUTOSAR import Namespace as autosarnamespace
		#pyxb.utils.domutils.BindingDOMSupport.SetDefaultNamespace(autosarnamespace)
		pyxb.RequireValidWhenParsing(validate)
		#pyxb._SetXMLStyle(pyxb.XMLStyle_minidom)
		from AUTOSAR import CreateFromDocument
		#from AutoMAT import FileInfo
		txt = open(name).read()
		if txt.startswith('\xef\xbb\xbf'):
			txt=txt[3:] #remove BOM
		root = CreateFromDocument(txt,location_base=name)
		#root._fileInfo=FileInfo(name,root)
		#root._file = [name]
		#root._refs = []
		#root._parent = None
		#root._subs = OrderedDict()
		#for oc in root.orderedContent():
		#	_ModelLoader._setRoot([name], oc, root)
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
	except Exception as e:
		print('Failed to parse ' + name + ', error: ' + e.__str__())
		return name + e.__str__()
		
def _parent(parent):
	while 'UUID' not in parent._AttributeMap and parent._parent is not None:
		parent=parent._parent
	return parent

def _saveFile(content):
	print('Saving changes in ' + content._file[0])
	from AUTOSAR import Namespace as autosarnamespace
	from AutoMAT import _model
	pyxb.utils.domutils.BindingDOMSupport.SetDefaultNamespace(autosarnamespace)
	sys.setrecursionlimit(10000)
	_model(content).edit().save(content._file[0])

class _ModelLoader(object):
	model = None
	files = None
	typedictionary = None
	def __init__(self):
		sys.setrecursionlimit(10000)
		from AUTOSAR import Namespace as autosarnamespace
		pyxb.utils.domutils.BindingDOMSupport.SetDefaultNamespace(autosarnamespace)
	
	def saveChanges(self, processes=None):
		pool = _ThreadPool(processes=processes) 
		pool.map(_saveFile, self.files)
		pool.close()
		pool.join()
		
		
	def load(self, files, processes=None, disablevalidation=False):
		# disable sigint, ctrl-c, before pool is created to block sigint in the threads
		original_sigint_handler = signal.signal(signal.SIGINT, signal.SIG_IGN)
		pool = _ThreadPool(processes=processes)
		from itertools import repeat
		res = pool.map_async(_readFile, zip(files,repeat(not disablevalidation)))
		#restore sigint handler
		signal.signal(signal.SIGINT, original_sigint_handler)
		while(True):
			try:
				from time import sleep
				sleep(0.1)
				self.files = res.get(1)
				break
			except (KeyboardInterrupt, SystemExit):
				print('Cntrl-C pressed')
				pool.terminate()
				sys.exit(-1)
			except TimeoutError:
				pass
		pool.close()
		pool.join()
		
		print('merge model\n')
		y=[]
		for x,file in zip(self.files,files):
			if type(x) == str:
				print('Failed to convert file:' + x + '\n')
				#self.files.remove(x)
				#files.remove(file)
			else:
				y.append((x,file))
		self.files = y
		zz=CreateModel(y)
		UpdateRefs(zz)
#		zz.__dir__()
#		k=zz.AR_PACKAGES
#		zz.AR_PACKAGES.__dir__()
#		zz.AR_PACKAGES.AR_PACKAGE
#		xx=zz.ACBD_pkg.ACBD_dt.COMPU_Boolean
#		yy=xx.edit(file='qwerty.xml').SHORT_NAME_PATTERN('ssdfdd')
#		yy.set('asdfgh')
#		yy.delete()
#		yy=zz.ACBD_pkg.edit(file='qwerty.xml')
#		yy.delete()
#		zz.edit().AR_PACKAGES().delete()
		self.model=zz
		#if len(self.files) > 1:
		#	self.model = self._mergeModel(self.files, None)
		#	# set the element binding for the root object since it gets its binding when it is assigned to an element, which the root object will not be
		#	bindning = self.files[0]._ElementBindingDeclForName(self.files[0]._element().name())
		#	self.model._setElement(bindning[0])
		#else:
		#	self.model = self.files[0]
		#self.model._parent = None
		print('create type dictionary\n')
		import AutoMAT
		self.typedictionary=AutoMAT.typedictionary
		print('merge done\n')
	
	def configureAutoMAT(self,argv):
		#from AutoMAT import typedictionary,autosar
		#global autosar
		import AutoMAT
		class TypeDictionaryT:
			_typedictionary = None
			def __init__(self, typedictionary):
				self._typedictionary = typedictionary
			def __getitem__(self, key):
				ret=AutoMAT.ModelList()
				for e in self._typedictionary[key]:
					ret.append(AutoMAT._model(e))
				return ret
		#global typedictionary
		AutoMAT.typedictionary = self.typedictionary
		AutoMAT.autosar = self.model
		def _getRef(self,path):
			from AutoMAT import autosar
			try:
				return eval('autosar'+path.replace('/','.'))
			except:
				return None
		AutoMAT.autosar.getRef = _getRef.__get__(AutoMAT.autosar)
		AutoMAT.argv = argv
		AutoMAT.delete_callback = None
		AutoMAT.create_callback = None
		AutoMAT.set_callback = None
		
	def getRef(self,path):
		path = path.strip('/').split('/')
		current = self.model
		for name in path:
			if name not in current._subs.keys():
				return None
			current = current._subs[name]
		return current
	
	def _createTypeDictionary(self, xml):
		if xml._ContentTypeTag == xml._CT_ELEMENT_ONLY:
			if 'UUID' in xml._AttributeMap:
				self.typedictionary[xml._ExpandedName.localName()].append(xml)
			for oc in xml.orderedContent():
				self._createTypeDictionary(oc.value)
		elif 'DEST' in xml._AttributeMap.keys():
			dest = self.getRef(xml.value())
			xml._dest = dest
			if dest is not None: dest._refs.append(xml)
	
#	@staticmethod
#	def _mergeModel(xml, parent):
#		if len(xml) == 1 and ('UUID' in xml[0]._AttributeMap is not None or xml[0]._ContentTypeTag == xml[0]._CT_SIMPLE):
#			# append to subs if has name or is simple content
#			xml[0]._parent = parent
#			return xml[0]
#		elif xml[0]._ContentTypeTag == xml[0]._CT_SIMPLE:
#			if len([x for x in xml if x.value() != xml[0].value()]) > 0:
#				from AutoMAT import _model
#				print('error: cannot merge container ' + _model(xml[0]).abspath() + ' since data is different: ')
#				print('\tvalues: ' + str([x.value() for x in xml]))
#				print('\tfrom files:' + str([x._file[0] for x in xml]))
#				print('\tWill use ' + xml[0].value())
#			ret = xml[0].Factory(xml[0].value())
#		else:
#			ret = xml[0].Factory()
#			if xml[0]._ContentTypeTag is xml[0]._CT_MIXED:
#				data = []
#				for x in xml:
#					content = list(oc.value for oc in x.orderedContent() if type(oc) is pyxb.binding.basis.NonElementContent)
#					if len(content) > 0:
#						data.append((content[0],xml))
#				if len(data) > 0:
#					if len([x for x in data[1:] if x[0] != data[0][0]]) > 1:
#						from AutoMAT import _model
#						print('error: cannot merge container ' + _model(xml[0]).abspath() + ' since data is different: ')
#						print('\tvalues: ' + str([x[0] for x in data[1:] if x[0] != data[0][0]]))
#						print('\tfrom files:' + str([x[1]._file[0] for x in data[1:] if x[0] != data[0][0]]))
#						print('\tWill use ' + data[0][0])
#					ret.orderedContent().append(pyxb.binding.basis.NonElementContent(data[0][0]))
#			elif 'UUID' in xml[0]._AttributeMap:
#				ret._refs = []
#		ret._file = []
#		for f in xml: ret._file.extend(f._file)
#		ret._parent = parent
#		ret._subs = OrderedDict()
#		for e in ret._ElementMap.values():
#			if 'UUID' in e.elementBinding().typeDefinition()._AttributeMap:
#				splitted = defaultdict(list)
#				for x in xml:
#					for n in getattr(x,e.id()):
#						splitted[n.SHORT_NAME.value()].append(n)
#				for x in sorted(splitted.keys()):
#					merged = _ModelLoader._mergeModel(splitted[x], ret)
#					e.append(ret, merged)
#					prevref = _parent(ret)
#					if merged.SHORT_NAME.value() in prevref._subs:
#						print(f'Error: element with name {merged.SHORT_NAME.value()} already exists')
#					prevref._subs[merged.SHORT_NAME.value()] = merged
#			elif e.isPlural():
#				mergelist = []
#				for x in xml:
#					if len(getattr(x,e.id())) > 0:
#						mergelist.append(x)
#				if len(mergelist) > 0:
#					if len(mergelist) > 1:
#						from AutoMAT import _model
#						print('error: merging unsplittable content, element ' + e.id() + ' of container ' + _model(xml[0]).abspath() + ' from files:\n\t' + '\n\t'.join(x._file[0] for x in mergelist))
#						print('\tWill use content from file' + mergelist[0]._file[0])
#					for n in getattr(mergelist[0],e.id()):
#						n._parent = ret
#						e.append(ret, n)
#			else:
#				tbm = []
#				for f in xml:
#					x = getattr(f, e.id())
#					if x is not None: tbm.append(x)
#				if len(tbm) > 0:
#					try:
#						merged = _ModelLoader._mergeModel(tbm, ret)
#						e.set(ret, merged)
#					except Exception as ex:
#						from AutoMAT import _model
#						print('error: cannot merge container ' + _model(tbm[0]).abspath())
#						print('\tfrom files:' + str([x._file[0] for x in tbm]))
#						print('\tData will be removed')					
#		return ret
#	
#	@staticmethod
#	def _xml2name(xml):
#		if 'UUID' in xml._AttributeMap:
#			return xml.SHORT_NAME.value()
#		#return xml._element().name().localName().replace('-', '_')
#		return xml._diagnosticName().split('}')[1].replace('-', '_')
#	@staticmethod
#	def _setRoot(file, orderedContent, parent):
#		xml = orderedContent.value
#		xml._file = file[:]
#		#xml._fileInfo=parent._fileInfo
#		xml._parent = parent
#		xml._subs = OrderedDict()
#		if xml._ContentTypeTag is xml._CT_SIMPLE:
#			return
#		elif 'UUID' in xml._AttributeMap:
#			xml._refs = []
#			name = xml.SHORT_NAME.value()
#			prevref = _parent(parent)
#			if name in prevref._subs:
#				print('Model error: SHORT_NAME is not unique:' + name)
#			prevref._subs[name] = xml
#		for oc in xml.orderedContent():
#			if type(oc) != pyxb.binding.basis.NonElementContent:
#				_ModelLoader._setRoot(file, oc, xml)

def SetupServer():
	try:
		import rpyc
		from rpyc.utils.server import ThreadedServer # or ForkingServer
		import threading
		import AutoMAT
		class AutoMATService(rpyc.Service):
			exposed_autosar = AutoMAT.autosar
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
	except:
		print('Failed to start server')
		t=None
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
	parser.add_argument('-u', '--update', action='store_true', help='update file content with changes', default=False)
	parser.add_argument('-d', '--debug', action='store_true', help='debug mode, rerun scrips forever', default=False)
	parser.add_argument('-v', '--verbose', action='store_true', help='enable debug printouts', default=False)
	parser.add_argument('-n', '--no_validation', action='store_true', help='disable arxml content schema validation', default=False)
	parser.add_argument('-o', '--outputFile', nargs='?', help='file to save merged model to', default='')
	parser.add_argument('-p', '--path', nargs='?',help='merged model path to save', default='\\')
	parser.add_argument('-j', '--processes', nargs='?', type=int, help='max number of processes used to parse the model', default=None)
	parser.add_argument('-a', '--arxml', nargs='*', help='arxml files to load', default=[])
	parser.add_argument('-l', '--dirs', nargs='*', help='dirs to search for arxmls', default=[])
	parser.add_argument('-L', '--basedirs', nargs='*', help='dirs to search for arxmls recursively', default=[])
	args = parser.parse_args()
	#files = ['ACBD.arxml','ComConfiguration.arxml','ArcCore_EcucDefs_Com.arxml']
	#args.arxml = ['ECUConfigurationParameters.arxml','ArcCore_EcucDefs_Rte.arxml','RteConfiguration.arxml','../../Utilities/BswTypes/src/AUTOSAR_Blueprint_addons.arxml','../swc/BswM2DcmIf.arxml','../../Application_Code_Files/SWU_ACBD_CodeFiles/ACBD.arxml','../../Application_Code_Files/SWU_ACCP_CodeFiles/ACCP.arxml','../../Application_Code_Files/SWU_ACLC_CodeFiles/ACLC.arxml','../../Application_Code_Files/SWU_ACOD_CodeFiles/ACOD.arxml','artext.arxml','../../Application_Code_Files/SWU_ACPD_CodeFiles/ACPD.arxml','../../Application_Code_Files/SWU_ACRD_CodeFiles/ACRD.arxml','../../Application_Code_Files/SWU_ACTC_CodeFiles/ACTC.arxml','../../Application_Code_Files/SWU_ADCI_CodeFiles/ADCI.arxml','../../Application_Code_Files/SWU_AILM_CodeFiles/AILM.arxml','../../Application_Code_Files/SWU_AJTC_CodeFiles/AJTC.arxml','../../Application_Code_Files/SWU_APSS_CodeFiles/APSS.arxml','../../Application_Code_Files/SWU_ARES_CodeFiles/ARES.arxml','../../Application_Code_Files/SWU_ATLC_CodeFiles/ATLC.arxml','../../Application_Code_Files/SWU_BARD_CodeFiles/BARD.arxml','../../Application_Code_Files/SWU_BOCD_CodeFiles/BOCD.arxml','../../Application_Code_Files/SWU_BOCO_CodeFiles/BOCO.arxml','../../Application_Code_Files/SWU_BPPD_CodeFiles/BPPD.arxml','../../Application_Code_Files/SWU_CABD_CodeFiles/CABD.arxml','../../Application_Code_Files/SWU_CACD_CodeFiles/CACD.arxml','../../Application_Code_Files/SWU_CACE_CodeFiles/CACE.arxml','../../Application_Code_Files/SWU_CAMD_CodeFiles/CAMD.arxml','../../Application_Code_Files/SWU_CAND_CodeFiles/CAND.arxml','../../Application_Code_Files/SWU_CASD_CodeFiles/CASD.arxml','../../Application_Code_Files/SWU_CATC_CodeFiles/CATC.arxml','../../Application_Code_Files/SWU_CATD_CodeFiles/CATD.arxml','../../Application_Code_Files/SWU_CBNM_CodeFiles/CBNM.arxml','../../Application_Code_Files/SWU_CCPD_CodeFiles/CCPD.arxml','../../Application_Code_Files/SWU_CCVD_CodeFiles/CCVD.arxml','../../Application_Code_Files/SWU_CECD_CodeFiles/CECD.arxml','../../Application_Code_Files/SWU_CFMN_CodeFiles/CFMN.arxml','../../Application_Code_Files/SWU_CIDI_CodeFiles/CIDI.arxml','../../Application_Code_Files/SWU_COLD_CodeFiles/COLD.arxml','../../Application_Code_Files/SWU_COMA_CodeFiles/COMA.arxml','../../Application_Code_Files/SWU_CPPD_CodeFiles/CPPD.arxml','../../Application_Code_Files/SWU_CRAD_CodeFiles/CRAD.arxml','../../Application_Code_Files/SWU_CRSC_CodeFiles/CRSC.arxml','../../Application_Code_Files/SWU_CSED_CodeFiles/CSED.arxml','../../Application_Code_Files/SWU_CSIN_CodeFiles/CSIN.arxml','../../Application_Code_Files/SWU_CTDI_CodeFiles/CTDI.arxml','../../Application_Code_Files/SWU_CWTD_CodeFiles/CWTD.arxml','../../Application_Code_Files/SWU_DCWT_CodeFiles/DCWT.arxml','../../Application_Code_Files/SWU_DIPR_CodeFiles/DIPR.arxml','../../Application_Code_Files/SWU_DOSR_CodeFiles/DOSR.arxml','../../Application_Code_Files/SWU_DPSC_CodeFiles/DPSC.arxml','../../Application_Code_Files/SWU_DTOS_CodeFiles/DTOS.arxml','../../Application_Code_Files/SWU_DYNO_CodeFiles/DYNO.arxml','../../Application_Code_Files/SWU_EARS_CodeFiles/EARS.arxml','../../Application_Code_Files/SWU_ECOM_CodeFiles/ECOM.arxml','../../Application_Code_Files/SWU_ECPC_CodeFiles/ECPC.arxml','../../Application_Code_Files/SWU_EGCD_CodeFiles/EGCD.arxml','../../Application_Code_Files/SWU_EGRC_CodeFiles/EGRC.arxml','../../Application_Code_Files/SWU_EGRD_CodeFiles/EGRD.arxml','../../Application_Code_Files/SWU_EGTD_CodeFiles/EGTD.arxml','../../Application_Code_Files/SWU_EITC_CodeFiles/EITC.arxml','../../Application_Code_Files/SWU_ENTC_CodeFiles/ENTC.arxml','../../Application_Code_Files/SWU_EOLT_CodeFiles/EOLT.arxml','../../Application_Code_Files/SWU_EOTD_CodeFiles/EOTD.arxml','../../Application_Code_Files/SWU_ERIC_CodeFiles/ERIC.arxml','../../Application_Code_Files/SWU_ESDI_CodeFiles/ESDI.arxml','../../Application_Code_Files/SWU_ETME_CodeFiles/ETME.arxml','../../Application_Code_Files/SWU_EVCD_CodeFiles/EVCD.arxml','../../Application_Code_Files/SWU_EVLD_CodeFiles/EVLD.arxml','../../Application_Code_Files/SWU_EVPC_CodeFiles/EVPC.arxml','../../Application_Code_Files/SWU_EVPD_CodeFiles/EVPD.arxml','../../Application_Code_Files/SWU_EWPD_CodeFiles/EWPD.arxml','../../Application_Code_Files/SWU_EXPE_CodeFiles/EXPE.arxml','../../Application_Code_Files/SWU_EXTC_CodeFiles/EXTC.arxml','../../Application_Code_Files/SWU_FAND_CodeFiles/FAND.arxml','../../Application_Code_Files/SWU_FCDI_CodeFiles/FCDI.arxml','../../Application_Code_Files/SWU_FDMA_CodeFiles/FDMA.arxml','../../Application_Code_Files/SWU_FEQR_CodeFiles/FEQR.arxml','../../Application_Code_Files/SWU_FHPC_CodeFiles/FHPC.arxml','../../Application_Code_Files/SWU_FINT_CodeFiles/FINT.arxml','../../Application_Code_Files/SWU_FLSD_CodeFiles/FLSD.arxml','../../Application_Code_Files/SWU_FPCD_CodeFiles/FPCD.arxml','../../Application_Code_Files/SWU_FPCR_CodeFiles/FPCR.arxml','../../Application_Code_Files/SWU_FRPD_CodeFiles/FRPD.arxml','../../Application_Code_Files/SWU_FTPD_CodeFiles/FTPD.arxml','../../Application_Code_Files/SWU_FUEL_CodeFiles/FUEL.arxml','../../Application_Code_Files/SWU_FUID_CodeFiles/FUID.arxml','../../Application_Code_Files/SWU_FUPC_CodeFiles/FUPC.arxml','../../Application_Code_Files/SWU_FUSD_CodeFiles/FUSD.arxml','../../Application_Code_Files/SWU_FUTE_CodeFiles/FUTE.arxml','../../Application_Code_Files/SWU_FUTR_CodeFiles/FUTR.arxml','../../Application_Code_Files/SWU_GELC_CodeFiles/GELC.arxml','../../Application_Code_Files/SWU_GERC_CodeFiles/GERC.arxml','../../Application_Code_Files/SWU_GPFC_CodeFiles/GPFC.arxml','../../Application_Code_Files/SWU_GPFD_CodeFiles/GPFD.arxml','../../Application_Code_Files/SWU_HAMF_CodeFiles/HAMF.arxml','../../Application_Code_Files/SWU_HETE_CodeFiles/HETE.arxml','../../Application_Code_Files/SWU_HOOD_CodeFiles/HOOD.arxml','../../Application_Code_Files/SWU_HPFD_CodeFiles/HPFD.arxml','../../Application_Code_Files/SWU_HPUD_CodeFiles/HPUD.arxml','../../Application_Code_Files/SWU_IASH_CodeFiles/IASH.arxml','../../Application_Code_Files/SWU_ICOE_CodeFiles/ICOE.arxml','../../Application_Code_Files/SWU_ICPC_CodeFiles/ICPC.arxml','../../Application_Code_Files/SWU_IGCD_CodeFiles/IGCD.arxml','../../Application_Code_Files/SWU_ITCC_CodeFiles/ITCC.arxml','../../Application_Code_Files/SWU_KNOD_CodeFiles/KNOD.arxml','../../Application_Code_Files/SWU_KOCO_CodeFiles/KOCO.arxml','../../Application_Code_Files/SWU_LDMN_CodeFiles/LDMN.arxml','../../Application_Code_Files/SWU_LVBM_CodeFiles/LVBM.arxml','../../Application_Code_Files/SWU_LVCO_CodeFiles/LVCO.arxml','../../Application_Code_Files/SWU_MAPD_CodeFiles/MAPD.arxml','../../Application_Code_Files/SWU_MATD_CodeFiles/MATD.arxml','../../Application_Code_Files/SWU_MAVS_CodeFiles/MAVS.arxml','../../Application_Code_Files/SWU_MILD_CodeFiles/MILD.arxml','../../Application_Code_Files/SWU_MSFD_CodeFiles/MSFD.arxml','../../Application_Code_Files/SWU_NGSD_CodeFiles/NGSD.arxml','../../Application_Code_Files/SWU_O2FD_CodeFiles/O2FD.arxml','../../Application_Code_Files/SWU_O2RD_CodeFiles/O2RD.arxml','../../Application_Code_Files/SWU_OCTA_CodeFiles/OCTA.arxml','../../Application_Code_Files/SWU_OIPD_CodeFiles/OIPD.arxml','../../Application_Code_Files/SWU_OPEC_CodeFiles/OPEC.arxml','../../Application_Code_Files/SWU_OSHD_CodeFiles/OSHD.arxml','../../Application_Code_Files/SWU_OXYS_CodeFiles/OXYS.arxml','../../Application_Code_Files/SWU_PAPD_CodeFiles/PAPD.arxml','../../Application_Code_Files/SWU_PATD_CodeFiles/PATD.arxml','../../Application_Code_Files/SWU_PDLS_CodeFiles/PDLS.arxml','../../Application_Code_Files/SWU_PICD_CodeFiles/PICD.arxml','../../Application_Code_Files/SWU_PICO_CodeFiles/PICO.arxml','../../Application_Code_Files/SWU_POLC_CodeFiles/POLC.arxml','../../Application_Code_Files/SWU_PORS_CodeFiles/PORS.arxml','../../Application_Code_Files/SWU_PRCD_CodeFiles/PRCD.arxml','../../Application_Code_Files/SWU_PUCO_CodeFiles/PUCO.arxml','../../Application_Code_Files/SWU_PWRM_CodeFiles/PWRM.arxml','../../Application_Code_Files/SWU_RATD_CodeFiles/RATD.arxml','../../Application_Code_Files/SWU_RDSC_CodeFiles/RDSC.arxml','../../Application_Code_Files/SWU_RGDI_CodeFiles/RGDI.arxml','../../Application_Code_Files/SWU_SCAV_CodeFiles/SCAV.arxml','../../Application_Code_Files/SWU_SILT_CodeFiles/SILT.arxml','../../Application_Code_Files/SWU_SPAR_CodeFiles/SPAR.arxml','../../Application_Code_Files/SWU_SPRK_CodeFiles/SPRK.arxml','../../Application_Code_Files/SWU_SRCD_CodeFiles/SRCD.arxml','../../Application_Code_Files/SWU_SSDI_CodeFiles/SSDI.arxml','../../Application_Code_Files/SWU_SSDL_CodeFiles/SSDL.arxml','../../Application_Code_Files/SWU_SSSC_CodeFiles/SSSC.arxml','../../Application_Code_Files/SWU_SSSD_CodeFiles/SSSD.arxml','../../Application_Code_Files/SWU_SSSM_CodeFiles/SSSM.arxml','../../Application_Code_Files/SWU_SSTD_CodeFiles/SSTD.arxml','../../Application_Code_Files/SWU_STCW_CodeFiles/STCW.arxml','../../Application_Code_Files/SWU_STOC_CodeFiles/STOC.arxml','../../Application_Code_Files/SWU_SWIN_CodeFiles/SWIN.arxml','../../Application_Code_Files/SWU_SYVD_CodeFiles/SYVD.arxml','../../Application_Code_Files/SWU_TCAP_CodeFiles/TCAP.arxml','../../Application_Code_Files/SWU_TCTC_CodeFiles/TCTC.arxml','../../Application_Code_Files/SWU_TIRC_CodeFiles/TIRC.arxml','../../Application_Code_Files/SWU_TISC_CodeFiles/TISC.arxml','../../Application_Code_Files/SWU_TMMD_CodeFiles/TMMD.arxml','../../Application_Code_Files/SWU_TPSC_CodeFiles/TPSC.arxml','../../Application_Code_Files/SWU_TPSD_CodeFiles/TPSD.arxml','../../Application_Code_Files/SWU_TQMS_CodeFiles/TQMS.arxml','../../Application_Code_Files/SWU_TTSS_CodeFiles/TTSS.arxml','../../Application_Code_Files/SWU_TUPD_CodeFiles/TUPD.arxml','../../Application_Code_Files/SWU_TUTD_CodeFiles/TUTD.arxml','../../Application_Code_Files/SWU_TUVD_CodeFiles/TUVD.arxml','../../Application_Code_Files/SWU_TWPD_CodeFiles/TWPD.arxml','../../Application_Code_Files/SWU_UHRA_CodeFiles/UHRA.arxml','../../Application_Code_Files/SWU_V5RD_CodeFiles/V5RD.arxml','../../Application_Code_Files/SWU_VAVM_CodeFiles/VAVM.arxml','../../Application_Code_Files/SWU_VGTC_CodeFiles/VGTC.arxml','../../Application_Code_Files/SWU_VGTD_CodeFiles/VGTD.arxml','../../Application_Code_Files/SWU_VLOT_CodeFiles/VLOT.arxml','../../Application_Code_Files/SWU_VODO_CodeFiles/VODO.arxml','../../Application_Code_Files/SWU_VOPD_CodeFiles/VOPD.arxml','../../Application_Code_Files/SWU_VSPE_CodeFiles/VSPE.arxml','../../Application_Code_Files/SWU_VSSD_CodeFiles/VSSD.arxml','../../Application_Code_Files/SWU_VTAR_CodeFiles/VTAR.arxml','../../Application_Code_Files/SWU_WSSD_CodeFiles/WSSD.arxml','../../Application_Code_Files/SWU_WTDA_CodeFiles/WTDA.arxml','NetworkSpecification.arxml']
	if args.debug:
		import faulthandler
		faulthandler.enable()
	arxml = args.arxml
	for dir in args.dirs:
		import os
		files = [os.path.join(dir, name)
             for name in os.listdir(dir)
             if name.endswith(".arxml")]
		arxml.extend(files)
	for dir in args.basedirs:
		import os
		files = [os.path.join(root, name)
             for root, dirs, files in os.walk(dir)
             for name in files
             if name.endswith(".arxml")]
		arxml.extend(files)
	
	loader = _ModelLoader()
	loader.load(args.arxml[:], processes=args.processes,disablevalidation=args.no_validation)
	from importlib.machinery import SourceFileLoader
	import traceback
	server = None
	numerrs=0
	while(True):
		for script in args.scripts:
			import gc
			gc.collect()
			print('execute :' + script)
			script = script.split()
			loader.configureAutoMAT(script[1:])
			if server is None:
				server = SetupServer()
			try:
				mymodule = SourceFileLoader('script', script[0]).load_module()
			except:
				print(traceback.format_exc())
				numerrs+=1
		if args.debug:
			from importlib import reload
			import AutoMAT
			#reload(AutoMAT)
			continue
		break
	if args.update:
		loader.saveChanges()
		
	print("all scripts run, total execution time was %s seconds" % (time.time() - start_time))

