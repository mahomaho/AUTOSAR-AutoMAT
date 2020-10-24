import os as _os

_loaded={}

class File:
	def __init__(self,file):
		self._file=file
	def __repr__(self):
		return self._file

def get(file):
	abspath=_os.path.abspath(_os.path.realpath(file))
	if abspath in _loaded:
		return _loaded[abspath]
	ret=File(file)
	_loaded[abspath]=ret
	return ret