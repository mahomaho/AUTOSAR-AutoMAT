from lxml import etree as ET
from automat2p0.support.complexbase import *
from automat2p0.support.support import *

class Editor(object):
	def __init__(self,container,file=None,undo=None):
		self.__dict__['_cont']=container
		self.__dict__['_file']=file
		self.__dict__['_undo']=undo
	def _dirmembers(self):
		ret=set()
		for c in self._cont:
			ret.update((d for d in object.__dir__(c) if d[0]!='_'))
		return ret
	def _dirshortName(self):
		ret=set()
		for c in self._cont:
			ret.update(str(child.shortName) for child in c._children if isinstance(child,Group.Referrable))
		return ret
	def __dir__(self):
		return list(self._dirmembers() | self._dirshortName())
	def __str__(self):
		return str(self._cont)
	def __repr__(self):
		return 'Editor of '+repr(self._cont)
	def __delattr__(self, name):
		if self._undo:
			class Undo:
				_xml=tuple((xml.base,ET.tostring(xml)) for xml in self._cont._xml if xml.base in self._files)
				_file=self._file
				_path=self._cont.path()
				_name=name
				def redo(self,undo=None):
					if undo:
						class Redo:
							_path=self._path
							_files=self._files
							_name=self._name
							def redo(self,undo=None):
								Editor(eval(self._path),self._files,self._undo).__delattr__(self._name)
						undo.append(Redo())
			self._undo.append(Undo())
		def delcont(cont,file):
			if file:
				remaining=tuple((x for x in cont._xml if x.base!=file))
				if len(cont._xml)==len(remaining):
					return
			else:
				remaining=()
			if isinstance(cont,ComplexTypeBase):
				for element in cont._xmlchildren.values():
					parent=cont
					while not isinstance(parent,element._parenttype):
						parent=parent._parent
					children=element.__get__(parent,type(parent))
					for child in children:
						delcont(child,file)
			if len(remaining)==0:
				type(cont)._instances.remove(cont)
				if isinstance(cont,ReferenceBase):
					cont._dests[cont.DEST]._references[cont._value()].remove(cont.path())
				cont._parent._children.remove(cont)
				c=cont._parent.__dict__[cont._binding._childname]
				if isinstance(c,list):
					c.remove(cont)
				else:
					cont._parent.__dict__[cont._binding._childname]=ModelNone
				cont._parent=None
				cont._binding=None
			cont._xml=remaining
		for child in getattr(self._cont,name):
			xmls=child._xml
			delcont(child,self._file)
			for xml in xmls:
				if not self._file or xml.base==self._file:
					xml.getparent().remove(xml)
	def __setattr__(self,name,val):
		containers=list(self._cont)
		if name=='shortName':
			#todo: update all references
			pass
		for cont in containers:
			element=getattr(type(cont),name)
			child=cont.__dict__[element._childname]
			if not isinstance(child,list):
				if element._simple:
					val=element._desttype._simpleType(val)
					if child==ModelNone:
						parentlist=(cont,)
						while True:
							nextlist=[]
							for parent in parentlist:
								if isinstance(parent,ComplexTypeBase):
									xmlname=next((xmlname for xmlname,e in parent._xmlchildren.items() if e is element),None)
									if xmlname is not None:
										break
									nextlist.extend(parent._children)
							if xmlname is not None:
								break
							assert len(nextlist)>0,'Parent does not exist, create it first'
							parentlist=nextlist
						#todo: ensure file in parent
						newxml=[]
						for xml in parent._xml:
							newelement=ET.SubElement(xml,xmlname)
							newelement.text=str(val)
							newxml.append(newelement)
						newchild=element._desttype(cont)
						newchild._xml=tuple(newxml)
						newchild._binding=element
						cont.__dict__[element._childname]=newchild
						cont._children.append(newchild)
						newchild._setup()
					else:
						if val==child:
							# nothing to do. return
							return
						#childfiles=set((xml.base for xml in child._xml))
						#assert len(childfiles-self._file)==0, 'Not allowed to change different values in different files for unsplitable container'
						for xml in child._xml:
							xml.text=str(val)
	@property
	def __doc__(self):
		return self._cont.__doc__
	def __getattr__(self,name):
		if name in self._dirshortName():
			cont=getattr(self._cont,name)
			def generator():
				for i in cont:
					#todo: fill file
					yield i
			return Editor(ModelList(generator),self._file,self._undo)
		else:
			cont=list(self._cont)
			assert name in self._dirmembers(),f'No attribute named {name}'
			if self._file is not None:
				element=cont[0].__dict__[name]
			def generator():
				for i in cont:
					a=getattr(i,name)
					for aa in a:
						yield aa
			generator.__doc__=getattr(type(cont[0]),name).__doc__
			return Editor(ModelList(generator),self._file,self._undo)
