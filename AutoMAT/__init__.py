
#from .AUTOSAR_4p2p2 import AutoMAT as autosar_r4p0
#from .AUTOSAR_4p2p2 import SimpleTypes as SimpleTypes
#from .AUTOSAR_4p2p2 import AutoMAT as autosar_r4p0
from .support.support import *
import lxml.etree as _ET
import os as _os
__path__.append(_os.path.join(_os.path.dirname(__file__), './AUTOSAR_4-2-2'))

from . import autosar_r4p0

autosar=autosar_r4p0.AUTOSAR()
autosar._parent=None
autosar._xml=[]
autosar._children=[]

#import re
#import itertools
#import sys

_ET.register_namespace('AR',"http://autosar.org/schema/r4.0")
_schema=_ET.XMLSchema(file=_os.path.join(_os.path.dirname(__file__), './AUTOSAR_4-2-2/AUTOSAR_4-2-2.xsd'))

def LoadFile(file):
	from . import files
	fileH=files.get(file)
	if hasattr(fileH,'_root'):
		return
	tree = _ET.parse(file)
	try:
		_schema.assertValid(tree)
	except _ET.DocumentInvalid:
		print(f"Error in  file {_schema.error_log[0].filename}:")
		for error in _schema.error_log:
			print(f"\tline {error.line}: Error {error.type},{error.type_name}: {error.message}")
	model=autosar_r4p0.AUTOSAR()
	model._setxml(tree.getroot(),None,None)
	autosar._merge(model)
	fileH=tree

