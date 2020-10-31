# This file is part of the AutoMAT distribution (https://bitbucket.com/mahomaho/AutoMAT).
# Copyright (c) 2020 Mattias Holmqvist.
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

import os as _os

_loaded={}

class File:
	def __init__(self,file):
		self._file=file
		self._abspath=_os.path.abspath(_os.path.realpath(self._file))
	def __repr__(self):
		return self._file
	def __eq__(self,other):
		if isinstance(other,File):
			return self is other
		return _os.path.abspath(_os.path.realpath(str(other)))==self._abspath
	def __ne__(self,other):
		if isinstance(other,File):
			return self is not other
		return _os.path.abspath(_os.path.realpath(str(other)))!=self._abspath
	def delete(self):
		_os.remove(self._abspath)
		_loaded.pop(self._abspath)

def get(file):
	abspath=_os.path.abspath(_os.path.realpath(str(file)))
	if abspath in _loaded:
		return _loaded[abspath]
	ret=File(file)
	_loaded[abspath]=ret
	return ret

def deleteallfiles():
	for file in tuple(_loaded.values()):
		file.delete()