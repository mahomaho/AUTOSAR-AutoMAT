# This file is part the GoMAT AUTOSAR viewer which is part of the
# AutoMAT product suite (https://bitbucket.com/mahomaho/AutoMAT).
# Copyright (c) 2021 Mattias Holmqvist.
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


from collections import defaultdict
from typing import *
import ctypes
import os
import sys

from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtWidgets import *
import PySide6

from AutoMAT import *
from AutoMAT.support.complexbase import ComplexTypeBase, ContainerBase

undo = []
redo = []

gomatpath=os.path.dirname(__file__)

PadLockIcon=QIcon(os.path.join(gomatpath,'padlock.svg'))
ErrorIcon=QIcon(os.path.join(gomatpath,'error.svg'))
WarnIcon=QIcon(os.path.join(gomatpath,'warning.svg'))
Qt.AddListRole=Qt.UserRole+1
Qt.CreateChildRole = Qt.AddListRole + 1


class Ddelegate(QStyledItemDelegate):

	def activatedCalled(self, index, editor):
		# self.parent().setCurrentIndex(index)
		self.commitData.emit(editor)
		self.closeEditor.emit(editor)

	def createEditor(self, parent, option, index):
		automat = index.internalPointer()
		if isinstance(automat, autosar_r4p0.Group.EcucIndexableValue):
			binding = automat.ecucBinding()
		elif isinstance(automat, ContainerBase):
			binding = automat.binding()
		else:
			binding = automat
			if automat and binding.upperMultiplicity() == 1:
				automat = automat[0]
		if not binding.isProperty():
			ret = QComboBox(parent)
			if isinstance(automat, support.complexbase.EcucAggregation):
				vals = automat.desttype()
			else:
				vals = list(t.__name__ for t in automat.desttype())
			ret.addItems(sorted((str(val) for val in vals), key=str.lower))
			ret.activated.connect(lambda i: self.activatedCalled(i, ret))
		elif hasattr(binding, 'values'):
			ret = QComboBox(parent)
			vals = binding.values()
			if len(vals) == 0:
				return None
			ret.addItems(sorted((str(val) for val in vals), key=str.lower))
			ret.activated.connect(lambda i: self.activatedCalled(i, ret))
		else:
			ret = QLineEdit(parent)
			if hasattr(binding, 'regex'):
				rx = QRegularExpression(binding.regex())
				validator = QRegularExpressionValidator(rx, parent)
				ret.setValidator(validator)
				ret.setToolTip(binding.regex())
			elif hasattr(binding, 'valuetype'):
				valuetype = binding.valuetype()
				if valuetype == float:
					lo = QLocale(QLocale.C)
					lo.setNumberOptions(QLocale.RejectGroupSeparator)
					validator = QDoubleValidator(ret)  # todo: min max
					validator.setLocale(lo)
					ret.setValidator(validator)
				elif valuetype == int:
					validator = QIntValidator(ret)  # todo: min max
					ret.setValidator(validator)
		ret.binding = binding
		ret.automat = automat
		return ret

	def setEditorData(self, editor, index):
		val = None
		if not isinstance(editor.automat, ContainerBase):
			# non existent
			if hasattr(editor.automat, 'defaultValue'):
				val = editor.automat.defaultValue()
		else:
			val = editor.automat.val()
		if val != None:
			if hasattr(editor, 'setCurrentText'):
				editor.setCurrentText(str(val))
			else:
				editor.setText(str(val))
		if isinstance(editor, QComboBox):
			editor.showPopup()

	def setModelData(self, editor, model, index):
		if hasattr(editor, 'currentText'):
			val = editor.currentText()
		else:
			val = editor.text()
			if hasattr(editor.binding, 'valuetype'):
				valuetype = editor.binding.valuetype()
				# if valuetype is int:
				# 	val = int(val, 0)
				# else:
				val = valuetype(val)
		model.setData(index, val, Qt.EditRole)
		self.parent().setExpanded(index, True)

	def updateEditorGeometry(self, editor, option, index):
		editor.setGeometry(option.rect)


class Model(QAbstractItemModel):

	def __init__(self, object):
		super().__init__(object)
		autosar._modelrow = 0
		autosar._modelchildren = list(autosar.aggregations())
	def automat2index(self, automat):
		automat = self.automat2model(automat)
		if automat is None:
			return QModelIndex()
		return self.createIndex(automat._modelrow, 0, automat)
	@staticmethod
	def automat2model(automat):
		if hasattr(automat, '_modelchildren'):
			# this automat is the model
			return automat
		parent = Model.automat2model(automat.parent())
		if not isinstance(automat, ContainerBase):
			automat._modelparent = parent
			automat._modelrow = parent._modelchildren.index(automat)
			if automat and automat.upperMultiplicity() == 1:
				automat._modelchildren = list(automat[0].aggregations())
			else:
				automat._modelchildren = list(automat)
			return automat
		binding = automat.binding()
		if binding.upperMultiplicity() == 1:
			# update parent to get the binding
			return Model.automat2model(next(child for child in parent._modelchildren if child == binding))
		automat._modelparent = next(child for child in parent._modelchildren if child == binding)
		Model.automat2model(automat._modelparent)
		automat._modelchildren = list(automat.aggregations())
		automat._modelrow = automat._modelparent._modelchildren.index(automat)
		return automat
	def parent(self,child):
		automat=child.internalPointer()
		if automat is autosar:
			return QModelIndex()
		return self.createIndex(automat._modelparent._modelrow, 0, automat._modelparent)
	def index(self, row, column , parent):
		if not parent.isValid():
			if row != 0:
				return QModelIndex()
			# assert row == 0
			return self.createIndex(row, column, autosar)
		automat = parent.internalPointer()
		if row >= len(automat._modelchildren):
			return QModelIndex()
		return self.createIndex(row, column, self.automat2model(automat._modelchildren[row]))
	def rowCount(self,parent):
		if not parent.isValid():
			return 1
		automat=parent.internalPointer()
		return len(automat._modelchildren)
	def columnCount(self,parent):
		return 4

	def supportedDropActions(self):
		return Qt.CopyAction | Qt.MoveAction
	def supportedDragActions(self)->PySide6.QtCore.Qt.DropActions:
		return Qt.CopyAction | Qt.MoveAction
	def headerData(self,section, orientation,role):
		if role!=Qt.DisplayRole:
			return None
		if orientation!=Qt.Horizontal:
			return None
		if section==0:
			return 'Model element'
		if section==1:
			return 'value'
		if section==2:
			return 'type'
		if section==3:
			return 'file'

	def status(self, automat):
		try:
			automat.validate()
			if automat and isinstance(automat, support.complexbase.Aggregation) and automat.upperMultiplicity() == 1:
				automat[0].validate()
			return ''
		except AssertionError as e:
			return str(e)
	def data(self,index, role):
		automat=index.internalPointer()
		if role==Qt.UserRole:
			return automat
		if role in (Qt.WhatsThisRole,Qt.ToolTipRole):
			ret = ''
			if index.column() == 1:
				ret=automat.__doc__
			elif index.column() == 0:
				if hasattr(automat,'binding'):
					ret=automat.binding().__doc__
			else:
				return None
			status = self.status(automat)
			if status:
				if ret:
					ret += '\n'
				ret += f'Error {status}'
			return ret
		if role==Qt.DecorationRole:
			if index.column()==0:
				if self.status(automat):
					return ErrorIcon
				if (automat.editor().readonly() if isinstance(automat,ContainerBase) else automat.parent().editor().readonly()):
					return PadLockIcon
			return None
		if role==Qt.ForegroundRole:
			if not automat:
				return app.palette().color(QPalette.Disabled, QPalette.Text)
			return None
		if role==Qt.DisplayRole:
			if index.column() == 0:
				#if hasattr(e,'shortName'):
				#	return f'{e.shortName}'
				if isinstance(automat, autosar_r4p0.Group.Referrable):
					return automat.shortName.val()
				elif isinstance(automat,ContainerBase):
					return automat.binding().name()
				else:
					name=automat.name()
					if automat.upperMultiplicity()>1:
						return name+('s[' if name[-1]!='s' else 'es[')+str(len(automat))+']'
					elif automat and isinstance(automat[0],autosar_r4p0.Group.Referrable):
						name = automat[0].shortName.val()
					return name
			if index.column() == 1:
				if isinstance(automat,ContainerBase):
					if automat.binding().isProperty():
						return str(automat.val())
				elif automat.isProperty():
					if automat and automat.upperMultiplicity() == 1:
						return str(automat[0].val())
					return '-'
				return None
			if index.column()==2:
				if isinstance(automat, ContainerBase):
					return type(automat).__name__
				else:
					if automat and automat.upperMultiplicity() == 1:
						return type(automat[0]).__name__
					else:
						desttype=automat.desttype()
						return desttype.__name__ if not isinstance(desttype, list) else str(list(t.__name__ for t in desttype)) if len(desttype) > 1 else desttype[0].__name__
			if index.column()==3:
				files = automat.file() if isinstance(automat, ContainerBase) else automat.parent().file() if not automat or automat.upperMultiplicity() > 1 else automat[0].file()
				return str(files if len(files) > 1 else files[0])
		if role==Qt.AddListRole:
			if not isinstance(automat,ContainerBase):
				if automat.parent().editor().readonly() or automat.isProperty():
					return None
				if automat.upperMultiplicity() == 1:
					if automat:
						automat = automat[0]
					else:
						return True
				else:
					desttype=automat.desttype()
					if isinstance(desttype,list):
						return {t.__name__:None for t in desttype}
					return {desttype.__name__:None}
			ret={}
			for child in automat.aggregations():
				if child.isProperty():
					continue
				if child.upperMultiplicity() <= len(child):
					continue
				desttype = child.desttype()
				if isinstance(desttype,list):
					if len(desttype)==1:
						desttype=desttype[0]
					else:
						ret[child.name()] = [t.__name__ for t in desttype]
						continue
				ret[child.name()] = None
			return ret
		return None
	def canDropMimeData(self, data:PySide6.QtCore.QMimeData, action:PySide6.QtCore.Qt.DropAction, row:int, column:int, parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->bool:
		return False
	def dropMimeData(self, data:PySide6.QtCore.QMimeData, action:PySide6.QtCore.Qt.DropAction, row:int, column:int, parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->bool:
		return False
	def mimeData(self, indexes)->PySide6.QtCore.QMimeData:
		mimeData = QMimeData()
		data='\n'.join((idx.internalPointer().__repr__() for idx in indexes if idx.column() == 0))
		mimeData.setData("AutoMAT/row/AUTOSAR", QByteArray(data));
		return mimeData;
	def mimeTypes(self)->List[str]:
		return ['AutoMAT/row/AUTOSAR',]
	def flags(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->PySide6.QtCore.Qt.ItemFlags:
		automat=index.internalPointer()
		if automat is None:
			return Qt.NoItemFlags
		ret=Qt.ItemIsSelectable|Qt.ItemIsEnabled|Qt.ItemIsDragEnabled|Qt.ItemIsDropEnabled
		if index.column() == 1:
			container = isinstance(automat, ContainerBase)
			if container and automat.binding().isProperty() or not container and (automat.isProperty() or automat.desttype().__class__ is list and len(automat.desttype()) > 1):
				ret |= Qt.ItemIsEditable
		return ret
	def setData(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], value:Any, role:int=...)->bool:
		automat=index.internalPointer()
		if role==Qt.EditRole:
			if isinstance(automat, ContainerBase):
				automat.editor().set(value)
				self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(3))
			else:
				if not automat.isProperty():
					if automat.upperMultiplicity() == 1:
						assert not automat
						child = getattr(getattr(automat.parent().editor(), automat.name()), value).model()
						children = child.aggregations()
						self.beginInsertRows(index.siblingAtColumn(0), 0, len(children) - 1)
						automat._modelchildren.extend(children)
						self.endInsertRows()
					else:
						child = getattr(getattr(automat.parent().editor(), automat.name()), value).append().model()
						row = automat.index(child)
						self.beginInsertRows(index.siblingAtColumn(0), row, row)
						automat._modelchildren.insert(row, child)
						self.automat2model(child)
						self.endInsertRows()
					self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(3))
				elif automat.upperMultiplicity() > 1:
					child = getattr(automat.parent().editor(), automat.name()).append(value).model()
					self.beginInsertRows(index.siblingAtColumn(0), len(automat._modelchildren), len(automat._modelchildren))
					automat._modelchildren.append(child)
					self.automat2model(child)
					self.endInsertRows()
					self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(0))
				else:
					setattr(automat.parent().editor(),automat.name(),value)
					self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(3))
					if automat.desttype() is autosar_r4p0.Identifier:
						parent=self.parent(index)
						self.dataChanged.emit(parent.siblingAtColumn(0), parent.siblingAtColumn(3))
						parent=self.parent(parent)
						siblings=parent.internalPointer()
						if siblings.upperMultiplicity() > 1:
							for row, sibling in enumerate(siblings):
								if sibling._modelrow != row:
									self.beginMoveRows(parent, sibling._modelrow, sibling._modelrow, parent, row)
									siblings._modelchildren.remove(sibling)
									siblings._modelchildren.insert(row, sibling)
									for i in range(row, sibling._modelrow + 1):
										siblings._modelchildren[i]._modelrow = i
									self.endMoveRows()
			return True
		if role==Qt.CreateChildRole:
			if isinstance(automat, ContainerBase):
				if value is None:
					return False
				elif isinstance(value, str):
					automat = next(child for child in automat._modelchildren if child.name() == value)
					index = self.automat2index(automat)
				else:
					automat = next(child for child in automat._modelchildren if child.name() == value[0])
					index = self.automat2index(automat)
					return self.setData(index, value[1], Qt.CreateChildRole)
			else:
				if value is None:
					pass
				elif isinstance(value, str):
					if automat.upperMultiplicity() == 1:
						assert not automat
						child = getattr(getattr(automat.parent().editor(), automat.name()), value).model()
						children = child.aggregations()
						self.beginInsertRows(index.siblingAtColumn(0), 0, len(children) - 1)
						automat._modelchildren.extend(children)
						self.endInsertRows()
					else:
						child = getattr(getattr(automat.parent().editor(), automat.name()), value).append().model()
						row = automat.index(child)
						self.beginInsertRows(index.siblingAtColumn(0), row, row)
						automat._modelchildren.insert(row, child)
						self.automat2model(child)
						self.endInsertRows()
					self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(3))
					return True
				else:
					automat = next(child for child in automat._modelchildren if child.name() == value[0])
					index = self.automat2index(automat)
					return self.setData(index, value[1], Qt.CreateChildRole)
			if automat.isProperty():
				return False
			if automat.upperMultiplicity() > 1:
				child = getattr(automat.parent().editor(), automat.name()).append().model()
				parent = index.siblingAtColumn(0)
				row = automat.index(child)
				self.beginInsertRows(parent, row, row)
				automat._modelchildren.insert(row, child)
				for idx, c in enumerate(automat._modelchildren[row:], row):
					self.automat2model(c)
					c._modelrow = idx
				self.endInsertRows()
			else:
				assert not automat
				child = getattr(automat.parent().editor(), automat.name()).model()
				children = list(child.aggregations())
				self.beginInsertRows(index.siblingAtColumn(0), 0, len(children) - 1)
				automat._modelchildren = list(children)
				self.endInsertRows()
			self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(3))
			return True
		if role==Qt.UserRole:
			assert False
			if isinstance(automat, ContainerBase) or automat.isProperty():
				# cannot set data in userRole to existing containers
				return False
			if automat.upperMultiplicity() > 1:
				child = getattr(automat.parent().editor(), automat.name()).append().model()
				parent=index.siblingAtColumn(0)
				row = automat.index(child)
				self.beginInsertRows(parent, row, row)
				automat._modelchildren.insert(row, child)
				for idx, c in enumerate(automat._modelchildren[row:], row):
					self.automat2model(c)
					c._modelrow = idx
				self.endInsertRows()
			else:
				assert not automat
				child=getattr(automat.parent().editor(),automat.name())
				children = list(child.aggregations())
				self.beginInsertRows(index.siblingAtColumn(0), 0, len(children) - 1)
				automat._modelchildren = children
				self.endInsertRows()
			self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(3))
			return True
		return False
	def insertRows(self, row:int, count:int, parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex]=...)->bool:
		QAbstractItemModel.insertRows(self, row, count, parent=parent)
	def moveRows(self, sourceParent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], sourceRow:int, count:int, destinationParent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], destinationChild:int)->bool:
		QAbstractItemModel.moveRows(self, sourceParent, sourceRow, count, destinationParent, destinationChild)
	def removeRows(self, row:int, count:int, parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex]=...)->bool:
		automat=parent.internalPointer()
		if automat._aggr and automat._array:
			self.beginRemoveRows(parent, row, row+count-1)
			for child in automat._modelchildren[row:row+count]:
				automat._modelchildren.remove(child)
				child.editor().delete()
			for row,child in enumerate(automat._modelchildren[row+count:],row):
				child._modelrow=row
			self.endRemoveRows()
			return True
		# rows not removable,
		return False			
	def _addedModel(self,automat):
		parent = next(binding for binding in automat.parent()._modelchildren if binding == automat.binding())
		Model.automat2model(parent)
		parentidx=self.createIndex(parent._modelrow, 0, parent)
		row = list(parent).index(automat)
		self.beginInsertRows(parentidx, row, row)
		parent._modelchildren.insert(row, automat)
		for idx, child in enumerate(parent._modelchildren[row:], row):
			Model.automat2model(child)
			child._modelrow = idx
		self.endInsertRows()
		self.dataChanged.emit(parentidx, parentidx.siblingAtColumn(3))
	def hasChildren(self, parent):
		automat=parent.internalPointer()
		if automat is None:
			return True
		if isinstance(automat, ContainerBase):
			automat = self.automat2model(automat)
			return len(automat._modelchildren) > 0
		else:
			return not automat.isProperty() or automat.upperMultiplicity() > 1
			# return not automat.isProperty()
	def _delete(self,path):
		model=eval('autosar'+'.'.join(path.split('/')))
		if isinstance(model,ContainerBase):
			if model.binding().upperMultiplicity() > 1:
				index=self.automat2index(model).parent()
				row=model._modelrow
				parent=model._modelparent
				self.beginRemoveRows(index, row, row)
				parent._modelchildren.pop(row)
				model.editor().delete()
				for idx, sibling in enumerate(parent._modelchildren[row:],row):
					self.automat2model(sibling)
					sibling._modelrow=idx
				self.endRemoveRows()
			else:
				index=self.automat2index(model)
				model.editor().delete()
				if len(index.internalPointer()._modelchildren):
					c = index.internalPointer()
					self.beginRemoveRows(index, 0, len(c._modelchildren))
					c._modelchildren = []
					self.endRemoveRows()
			self.dataChanged.emit(index, index.siblingAtColumn(3))
		else:
			for child in model:
				self._delete(child.__str__())


class ProxyModel(QAbstractProxyModel):
	def setSourceModel(self, sourceModel:PySide6.QtCore.QAbstractItemModel)->None:
		self.beginResetModel()
		super().setSourceModel(sourceModel)
		#self._source2proxy={autosar:self._root}
		sourceModel.rowsMoved.connect(self._modelRowsMoved)
		sourceModel.rowsInserted.connect(self._rowsInserted)
		sourceModel.rowsRemoved.connect(self._rowsRemoved)
		sourceModel.dataChanged.connect(self._dataChanged)
		self.endResetModel()

	def __init__(self, model):
		super().__init__(model)
		autosar._proxyrow = 0
		autosar._proxychildren = autosar._modelchildren[:]
		self.setSourceModel(model)
	def mapFromSource(self, sourceIndex:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->PySide6.QtCore.QModelIndex:
		automat=sourceIndex.internalPointer()
		if automat is None:
			return QModelIndex()
		elif isinstance(automat, support.complexbase.EcucAggregation):
			return QModelIndex()
			return sourceIndex
		model=ProxyModel.automat2model(automat)
		if model is None:
			return QModelIndex()
		return self.createIndex(model._proxyrow, sourceIndex.column(), model)
	def mapToSource(self, proxyIndex:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->PySide6.QtCore.QModelIndex:
		automat=proxyIndex.internalPointer()
		if automat is None:
			return QModelIndex()
		elif isinstance(automat, support.complexbase.EcucAggregation):
			return QModelIndex()
			return proxyIndex
		model = Model.automat2model(automat)
		return self.sourceModel().createIndex(model._modelrow, proxyIndex.column(), model)

	def automat2index(self, automat):
		automat = ProxyModel.automat2model(automat)
		if automat is None:
			return QModelIndex()
		return self.createIndex(automat._proxyrow, 0, automat)
	@staticmethod
	def automat2model(automat):
		if hasattr(automat, '_proxychildren'):
			# this automat is the model
			return automat
		if isinstance(automat, support.complexbase.EcucAggregation):
			parent = automat.parent()
			parent = ProxyModel.automat2model(parent)
			automat._proxyrow = parent._proxychildren.index(automat)
			automat._proxyparent = parent
			if automat and automat.upperMultiplicity() == 1:
				automat[0]._proxy = automat
				automat._proxychildren = list(automat[0].ecucAggregations())
				Model.automat2model(automat[0])
				if isinstance(automat[0], autosar_r4p0.Group.Referrable):
					shortName = next(child for child in automat[0]._modelchildren if child.name() == 'shortName')
					automat._proxychildren.insert(0, shortName)
			else:
				automat._proxychildren = list(automat)
			for row,child in enumerate(automat._proxychildren):
				child._proxyrow=row
				child._proxyparent=automat
			return automat
		elif isinstance(automat, autosar_r4p0.Group.EcucIndexableValue):
			if hasattr(automat, '_proxy'):
				return automat._proxy
			if not automat.definition.ref():
				return None
			if hasattr(automat, '_proxyparent'):
				# parent already configured
				Model.automat2model(automat)
			else:
				Model.automat2model(automat)
				parent = ProxyModel.automat2model(automat.parent())
				if parent is None:
					return None
				binding = automat.ecucBinding()
				if binding.upperMultiplicity() == 1:
					# update parent to get the binding
					ret = next(child for child in parent._proxychildren if child == binding)
					automat._proxy = ret
					ProxyModel.automat2model(ret)
					return ret
				automat._proxyparent = next(child for child in parent._proxychildren if child == binding)
				automat._proxyrow = automat._proxyparent._proxychildren.index(automat)
			automat._proxychildren = list(automat.ecucAggregations())
			if isinstance(automat, autosar_r4p0.Group.Referrable):
				shortName = next(child for child in automat._modelchildren if child.name() == 'shortName')
				automat._proxychildren.insert(0, shortName)
			return automat
		automat = Model.automat2model(automat)
		parent = ProxyModel.automat2model(automat._modelparent)
		if parent is None:
			return None
		automat._proxyparent = parent
		automat._proxyrow = automat._modelrow
		if isinstance(automat, autosar_r4p0.Group.EcucModuleConfigurationValues):
			automat._proxychildren = list(automat.ecucAggregations())
			shortName = next(child for child in automat._modelchildren if child.name() == 'shortName')
			automat._proxychildren.insert(0, shortName)
		else:
			automat._proxychildren = automat._modelchildren[:]
		return automat	
	def parent(self,child):
		automat=child.internalPointer()
		if automat is autosar:
			return QModelIndex()
		try:
			return self.createIndex(automat._proxyparent._proxyrow, 0, automat._proxyparent)
		except:
			QModelIndex()
	def index(self, row, column , parent):
		if not parent.isValid():
			if row != 0:
				return QModelIndex()
			# assert row == 0
			return self.createIndex(row, column, autosar)
		automat = parent.internalPointer()
		if row >= len(automat._proxychildren):
			return QModelIndex()
		return self.createIndex(row, column, ProxyModel.automat2model(automat._proxychildren[row]))
	def rowCount(self,parent):
		if not parent.isValid():
			return 1
		automat=parent.internalPointer()
		return len(automat._proxychildren)
	
	def _renumberChildren(self, parentidx):
		parent = parentidx.internalPointer()
		for row, sibling in enumerate(parent):
			if sibling._proxyrow != row:
				self.beginMoveRows(parentidx, sibling._proxyrow, sibling._proxyrow, parentidx, row)
				parent._proxychildren.remove(sibling)
				parent._proxychildren.insert(row, sibling)
				for i in range(row, sibling._proxyrow + 1):
					parent[i]._proxyrow = i
				self.endMoveRows()

	def _modelRowsMoved(self,index,start,end,destination,row):
		automat = index.internalPointer()
		automat = ProxyModel.automat2model(automat)
		if automat is None:
			return
		mapedIdx=self.mapFromSource(index)
		assert index==destination, 'only support move within same parent, use delete and insert instead'
		self.beginMoveRows(mapedIdx, start, end, mapedIdx, row)
		for child in automat._modelchildren:
			ProxyModel.automat2model(child)
			child._proxyrow = child._modelrow
		self.endMoveRows()

	def _rowsInserted(self, parent, first, last):
		automat = parent.internalPointer()
		if not isinstance(automat, ContainerBase) and isinstance(automat.parent(), (autosar_r4p0.Group.EcucIndexableValue, autosar_r4p0.Group.EcucModuleConfigurationValues)):
			parent = automat.parent()
			if hasattr(parent, '_proxyparent'):
				pass
			elif hasattr(parent, '_proxy'):
				parent = parent._proxy
			else:
				return
			# parent is referrable, i.e. child is container or property
			for idx in range(first, last + 1):
				child = automat._modelchildren[idx]
				binding = child.ecucBinding()
				binding = next(b for b in parent._proxychildren if b == binding)
				if not hasattr(binding, '_proxychildren'):
					continue
				parentidx = self.createIndex(binding._proxyrow, 0, binding)
				if binding.upperMultiplicity() > 1:
					row = list(binding).index(child)
					self.beginInsertRows(parentidx, row, row)
					binding._proxychildren.insert(row, child)
					for idx, m in enumerate(binding._proxychildren[row:], row):
						ProxyModel.automat2model(m)
						m._proxyrow = idx
					self.endInsertRows()
				elif isinstance(child, autosar_r4p0.Group.Referrable):
					aggregations = list(binding[0].ecucAggregations())
					aggregations.insert(0, Model.automat2model(child.shortName))
					if len(binding._proxychildren) == 0:
						self.beginInsertRows(parentidx, 0, len(aggregations) - 1)
						binding._proxychildren = aggregations
						for idx, m in enumerate(binding._proxychildren):
							ProxyModel.automat2model(m)
							m._proxyrow = idx
						self.endInsertRows()
				self.dataChanged.emit(parentidx.parent(), parentidx.parent().siblingAtColumn(3), Qt.EditRole)
			return
		if hasattr(automat, '_proxychildren'):
			parentidx = self.createIndex(automat._proxyrow, 0, automat)
			self.beginInsertRows(parentidx, first, last)
			for idx in range(first, last + 1):
				child = automat._modelchildren[idx]
				automat._proxychildren.insert(idx, child)
			for child in automat._proxychildren[first:]:
				ProxyModel.automat2model(child)
				child._proxyrow = child._modelrow
			self.endInsertRows()

	def _rowsRemoved(self, parent, first, last):
		automat=parent.internalPointer()
		if isinstance(automat, ContainerBase) or not isinstance(automat.parent(), (autosar_r4p0.Group.EcucIndexableValue, autosar_r4p0.Group.EcucModuleConfigurationValues)):
			if hasattr(automat, '_proxychildren'):
				self.beginRemoveRows(self.createIndex(automat._proxyrow, 0, automat), first, last)
				del automat._proxychildren[first:last+1]
				for idx, child in enumerate(automat._proxychildren[first:], first):
					child._proxyrow=idx
				self.endRemoveRows()
				self._dataChanged(parent, parent.siblingAtColumn(3), Qt.EditRole)
			return
		automat = automat.parent()
		if hasattr(automat, '_proxy'):
			automat = automat._proxy
		if not hasattr(automat, '_proxychildren'):
			return
		for child in automat._proxychildren:
			if hasattr(child, '_proxychildren'):
				index = self.createIndex(child._proxyrow, 0, child)
				if child.upperMultiplicity() > 1:
					for idx, c in enumerate(child):
						if c._proxyrow != idx:
							self.beginRemoveRows(index, idx, c._proxyrow - 1)
							del child._proxychildren[idx:c._proxyrow]
							for i, x in enumerate(child._proxychildren[idx:], idx):
								x._proxyrow = i
							self.endRemoveRows()
							self.dataChanged.emit(index, index.siblingAtColumn(3), Qt.EditRole)
					l = len(child)
					if l < len(child._proxychildren):
						self.beginRemoveRows(index, l, len(child._proxychildren) - 1)
						del child._proxychildren[l:]
						self.endRemoveRows()
						self.dataChanged.emit(index, index.siblingAtColumn(3), Qt.EditRole)
				elif not child:
					if len(child._proxychildren):
						self.beginRemoveRows(index, 0, len(child._proxychildren) - 1)
						child._proxychildren = []
						self.endRemoveRows()
					self.dataChanged.emit(index, index.siblingAtColumn(3), Qt.EditRole)
	@staticmethod
	def _clearProxy(parent):
		if hasattr(parent, '_proxyparent'):
			del parent._proxyparent
			del parent._proxyrow
			if hasattr(parent, '_proxychildren'):
				for child in parent._proxychildren:
					if isinstance(child, support.complexbase.EcucAggregation) and child and child.upperMultiplicity() == 1:
						try:
							del child[0]._proxy
						except:
							raise
					ProxyModel._clearProxy(child)
				del parent._proxychildren

	def _dataChanged(self, topLeft, bottomRight, roles):
		assert topLeft.row() == bottomRight.row()
		automat=topLeft.internalPointer()
		parent=automat.parent()
		if isinstance(parent, (autosar_r4p0.Group.EcucIndexableValue, autosar_r4p0.Group.EcucModuleConfigurationValues)):
			if automat.name() == 'definition':
				# check if wrong
				if hasattr(parent, '_proxy'):
					if parent._proxy[0] == parent:
						# nothing has changed return
						return
					proxy = parent._proxy
					parentidx = self.createIndex(proxy._proxyrow, 0, proxy)
					self.beginRemoveRows(parentidx, 0, len(proxy._proxychildren))
					del parent._proxy
					proxy._proxychildren.clear()
					self.endRemoveRows()
					# self._dataChanged.emit(parentidx, parentidx.siblingAtColumn(3), roles)
				elif hasattr(parent, '_proxyparent'):
					parentidx = self.createIndex(parent._proxyparent._proxyrow, 0, parent._proxyparent)
					row = parent._proxyparent._proxychildren.index(parent)
					self.beginRemoveRows(parentidx, row, row)
					children = parent._proxyparent._proxychildren
					ProxyModel._clearProxy(children.pop(row))
					for idx, child in enumerate(children[row:], row):
						child._proxyrow = idx
					self.endRemoveRows()
				if isinstance(parent, autosar_r4p0.Group.EcucModuleConfigurationValues):
					binding = parent.binding()
				else:
					binding = parent.ecucBinding()
					if binding is None:
						# this model is invalid, ignore it
						return
				try:
					binding = next(child for child in ProxyModel.automat2model(parent.parent())._proxychildren if child == binding)
				except:
					raise
				if not hasattr(binding, '_proxychildren'):
					return
				parentidx = self.createIndex(binding._proxyrow, 0, binding)
				# parent = ProxyModel.automat2model(parent.parent())
				if binding.upperMultiplicity() > 1:
					row = binding.index(parent)
					self.beginInsertRows(parentidx, row, row)
					parent._proxyparent = binding
					parent._proxyrow = row
					binding._proxychildren.insert(row, parent)
					for idx, child in enumerate(binding._proxychildren[row:], row):
						ProxyModel.automat2model(child)
						child._proxyrow = idx
					self.endInsertRows()
				else:
					parent._proxy = binding
				self.dataChanged.emit(parentidx, parentidx.siblingAtColumn(3), roles)
				return
			if hasattr(parent, '_proxychildren'):
				parentmodel = parent
			elif hasattr(parent, '_proxy'):
				parentmodel = parent._proxy
			else:
				return
			parentidx = self.createIndex(parentmodel._proxyrow, 0, parentmodel)
			if isinstance(parent, autosar_r4p0.Group.Referrable):
				if isinstance(automat, autosar_r4p0.Group.Referrable):
					# ignore event
					return
				if automat.name() == 'shortName':
					automatmodel = ProxyModel.automat2model(automat)
					idx = self.createIndex(automatmodel._proxyrow, 1, automatmodel)
					self.dataChanged.emit(idx, idx, roles)
					self.dataChanged.emit(parentidx,parentidx.siblingAtColumn(3),roles)
					if automat.ecucBinding().upperMultiplicity() > 1:
						self._renumberChildren(parentidx)
				return
			elif automat.name() == 'value':
				self.dataChanged.emit(parentidx, parentidx.siblingAtColumn(3), roles)
				return
			elif automat.name() == 'index':
				self._renumberChildren(parentidx.parent())
				return
			elif automat.name() == 'isAutoValue':
				self.dataChanged.emit(parentidx,parentidx.siblingAtColumn(3),roles)
				return
		else:
			self.dataChanged.emit(self.mapFromSource(topLeft),self.mapFromSource(bottomRight),roles)
			
	def moveRows(self, sourceParent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], sourceRow:int, count:int, destinationParent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], destinationChild:int)->bool:
		QAbstractItemModel.moveRows(self, sourceParent, sourceRow, count, destinationParent, destinationChild)
	def canDropMimeData(self, data:PySide6.QtCore.QMimeData, action:PySide6.QtCore.Qt.DropAction, row:int, column:int, parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->bool:
		d=data.data("AutoMAT/row/BSW")
		if not d:
			return super().canDropMimeData(data, action, row, column, parent)
		rows=d.split('\n')
		if len(rows) > 1:
			return False
		model=eval(d)
		dest=parent.internalPointer()
		if not dest:
			return False
		if not dest._aggr:
			return False
		if dest._ref.parent() is not model.parent():
			return False
		node=self._source2proxy[model]
		if node._modelrow <= row <=node._modelrow+1:
			return False
		return bool(model.definition.ref().requiresIndex.val())
	def dropMimeData(self, data, action, row, column, parent):
		d=data.data("AutoMAT/row/BSW")
		if not d:
			return super().canDropMimeData(data, action, row, column, parent)
		rows=d.split('\n')
		model=eval(d)
		node=self._source2proxy[model]
		dest=parent.internalPointer()
		childs=dest._modelchildren[:]
		childs.remove(node)
		childs.insert(row if row < node._modelrow else row-1, node)
		for i,child in enumerate(childs):
			if i!=child._ref.index.val():
				aggr=next(a for a in child._ref._modelchildren if a.name()=='index')
				self._source.setData(self._source.createIndex(aggr._modelrow,1,aggr),i,Qt.EditRole)
		return False
	def mimeData(self, indexes)->PySide6.QtCore.QMimeData:
		if not indexes[0].internalPointer().bsw:
			return super().mimeData(indexes)
		mimeData = QMimeData()
		data='\n'.join((idx.internalPointer()._ref.__repr__() for idx in indexes if idx.column() == 0))
		mimeData.setData("AutoMAT/row/BSW", QByteArray(data));
		return mimeData;
	def mimeTypes(self)->List[str]:
		return ('AutoMAT/row/AUTOSAR', 'AutoMAT/row/BSW')
	def supportedDropActions(self):
		return Qt.CopyAction | Qt.MoveAction
	def columnCount(self,parent):
		return 4
	def flags(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->PySide6.QtCore.Qt.ItemFlags:
		automat = index.internalPointer()
		if not isinstance(automat, (autosar_r4p0.Group.EcucIndexableValue, support.complexbase.EcucAggregation)):
			return super().flags(index)
		ret=Qt.ItemIsSelectable|Qt.ItemIsEnabled|Qt.ItemIsDragEnabled|Qt.ItemIsDropEnabled
		if index.column() == 1:
			container = isinstance(automat, autosar_r4p0.Group.EcucIndexableValue)
			if container and automat.ecucBinding().isProperty() or not container and (automat.isProperty() or automat.desttype().__class__ is list):
				ret |= Qt.ItemIsEditable
		return ret
	def status(self, automat):
		try:
			automat.validate()
			if automat and hasattr(automat, 'upperMultiplicity') and automat.upperMultiplicity() == 1:
				automat[0].validate()
			return ''
		except AssertionError as e:
			return str(e)
	def data(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], role:int=...)->Any:
		automat=index.internalPointer()
		if role == Qt.UserRole:
			return automat
		if isinstance(automat,support.complexbase.EcucAggregation):
			if automat and automat.upperMultiplicity() == 1:
				automat = automat[0]
			else:
				if automat.upperMultiplicity() == 1 and (defaultval := getattr(automat.parent(), automat.name())):
					if role == Qt.FontRole:
						if index.column() == 1:
							font = QFont()
							font.setItalic(True)
							font.setWeight(QFont.Weight.Thin)
							return font
					elif role == Qt.DecorationRole:
						return None
					elif role == Qt.DisplayRole:
						if index.column() == 1:
							return '<DEFAULT> ' + str(defaultval.val())
					elif role == Qt.ForegroundRole:
						return None
				if role in (Qt.WhatsThisRole,Qt.ToolTipRole):
					ret=''
					if index.column() == 1:
						ret=automat.__doc__
					else:
						return None
					status=self.status(automat)
					if status:
						if ret:
							ret+='\n'
						ret+='Error: '+status
					return ret
				elif role == Qt.DecorationRole:
					if index.column()==0:
						if self.status(automat):
							return ErrorIcon					
						if automat.parent().editor().readonly():
							return PadLockIcon
					return None
				elif role == Qt.DisplayRole:
					if index.column() == 0:
						name=automat.name()
						if automat.upperMultiplicity()>1:
							return name+('s[' if name[-1]!='s' else 'es[')+str(len(automat))+']'
						else:
							return name
					if index.column() == 1:
						if automat.isProperty():
							return '-'
						return None
					if index.column()==2:
						return str(automat.desttype())
					if index.column()==3:
						files = automat.parent().file()
						return str(files if len(files) > 1 else files[0])
				elif role == Qt.ForegroundRole:
					if not automat:
						return app.palette().color(QPalette.Disabled, QPalette.Text)
					return None
				elif role == Qt.AddListRole:
					if automat.parent().editor().readonly() or automat.isProperty():
						return None
					desttype = automat.desttype()
					if automat.upperMultiplicity() > len(automat):
						if isinstance(desttype, list):
							return {t:None for t in desttype}
						return True
					return None
				return None
		if role == Qt.AddListRole and isinstance(automat, (autosar_r4p0.Group.EcucIndexableValue, autosar_r4p0.Group.EcucModuleConfigurationValues)):
			ret = {}
			for child in automat.ecucAggregations():
				if child.isProperty():
					continue
				if child.upperMultiplicity() <= len(child):
					continue
				desttype = child.desttype()
				if isinstance(desttype, list):
					if len(desttype) == 1:
						desttype = desttype[0]
					else:
						ret[child.name()] = list(desttype)
						continue
				ret[child.name()] = None
			return ret
		elif isinstance(automat, autosar_r4p0.Group.EcucIndexableValue):
			if role in (Qt.WhatsThisRole, Qt.ToolTipRole):
				ret=''
				if index.column() == 1:
					ret=automat.__doc__
				elif index.column() == 0:
					ret = automat.ecucBinding().__doc__
				status=self.status(automat)
				if status:
					if ret:
						ret+='\n'
					ret+='Error: '+status
				return ret
			elif role == Qt.DecorationRole:
				if index.column()==0:
					if self.status(automat):
						return ErrorIcon					
					if automat.editor().readonly():
						return PadLockIcon
				return None
			elif role == Qt.DisplayRole:
				if index.column() == 0:
					if isinstance(automat,autosar_r4p0.Group.Referrable) and automat.ecucBinding().upperMultiplicity()>1:
						return automat.shortName.val()
					return automat.ecucBinding().name()
				if index.column() == 1:
					if isinstance(automat, support.complexbase.ValueTypeBase):
						return str(automat.val())
					return None
				if index.column()==2:
					return automat.definition.ref().shortName.val()
				if index.column()==3:
					files = automat.file()
					return str(files if len(files) > 1 else files[0])
			return None
		return super().data(index, role)

	def setData(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], value:Any, role:int=...) -> bool:
		automat=index.internalPointer()
		if isinstance(automat,support.complexbase.EcucAggregation):
			if automat and automat.upperMultiplicity() == 1:
				automat = automat[0]
			else:
				for child in automat.parent()._modelchildren:
					Model.automat2model(child)
				if role == Qt.EditRole:
					if automat.upperMultiplicity() == 1:
						setattr(automat.parent().editor(),automat.name(),value)
						newModel=automat[0]
					else:
						newModel = getattr(automat.parent().editor(), automat.name()).append(value).model()
					self.sourceModel()._addedModel(newModel)
					return True
				elif role == Qt.UserRole:
					assert value is None
					if automat.upperMultiplicity() > 1:
						newModel = getattr(automat.parent().editor(), automat.name()).append().model()
					else:
						assert len(automat)==0
						newModel = getattr(automat.parent().editor(), automat.name()).model()
					self.sourceModel()._addedModel(newModel)
					return True
				elif role == Qt.CreateChildRole:
					assert value is None
					if automat.upperMultiplicity() > 1:
						newModel = getattr(automat.parent().editor(), automat.name()).append().model()
					else:
						assert len(automat) == 0
						newModel = getattr(automat.parent().editor(), automat.name()).model()
					self.sourceModel()._addedModel(newModel)
					return True
				return False
		if role == Qt.CreateChildRole and isinstance(automat, (autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.Group.EcucModuleConfigurationValues)):
			child = getattr(automat.editor(), value)
			if isinstance(child, support.complexbase.EcucList):
				child = child.append()
			child = child.model()
			self.sourceModel()._addedModel(child)
			return True
		elif isinstance(automat, autosar_r4p0.Group.EcucIndexableValue):
			if role == Qt.EditRole:
				automat.editor().set(value)
				sourceModel = self.sourceModel()
				node=Model.automat2model(automat.value)
				sourceIdx = sourceModel.createIndex(node._modelrow, 0, node)
				sourceModel.dataChanged.emit(sourceIdx, sourceIdx.siblingAtColumn(3))
				return True
		else:
			return super().setData(index, value, role)
		return False
	def hasChildren(self, parent):
		automat = parent.internalPointer()
		if automat is None:
			return True
		if isinstance(automat, ContainerBase):
			automat = ProxyModel.automat2model(automat)
			if automat is None:
				return False
			return len(automat._proxychildren) > 0
		else:
			return not automat.isProperty() or automat.upperMultiplicity() > 1
	def buddy(self, idx):
		return idx
	def _delete(self,path):
		model=eval('autosar'+'.'.join(path.split('/')))
		if isinstance(model, ContainerBase):
			if model.binding().name() == 'shortName':
				# we do not allow delettion of shortNames
				print("Not allowed to delete a shortName")
				return
			self.sourceModel()._delete(path)
		elif isinstance(model, support.complexbase.DefaultValueType):
			return
		else:
			for child in model:
				self.sourceModel()._delete(child.__str__())


class ModelView(QTreeView):

	class SelectionModel(QItemSelectionModel):
		def select(self, indexes, command):
			if 0 == (QItemSelectionModel.Select & command):
				#unselect
				return QItemSelectionModel.select(self, indexes, command)
			if not isinstance(indexes, QItemSelection):
				idxs = (indexes,)
			else:
				idxs = indexes.indexes()
			rows = self.selectedRows()
			if rows and 0 == (command & QItemSelectionModel.Clear):
				try:
					refnode = rows[0].internalPointer()
					command = QItemSelectionModel.Select | QItemSelectionModel.Rows
				except:
					return
			else:
				try:
					refnode = idxs[0].internalPointer()
					command = QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows
				except:
					QItemSelectionModel.select(self, indexes, command)
					return
			for idx in idxs:
				if idx in rows:
					continue
				automat = idx.internalPointer()
				if not automat:
					continue
				equal=False
				if isinstance(automat,ContainerBase):
					if isinstance(refnode,ContainerBase):
						if automat.binding().desttype() == refnode.binding().desttype():
							if isinstance(automat,autosar_r4p0.Group.EcucIndexableValue) and isinstance(refnode,autosar_r4p0.Group.EcucIndexableValue):
								if automat.ecucBinding().desttype() == refnode.ecucBinding().desttype():
									equal=True
							else:
								equal=True
				elif not isinstance(refnode, ContainerBase) and automat.desttype() == refnode.desttype():
					equal=True						
				if equal:
					QItemSelectionModel.select(self, QItemSelection(idx, idx), command)
					command = QItemSelectionModel.Select | QItemSelectionModel.Rows

	def __init__(self, object, model, settings):
		super().__init__(object)
		self.setModel(model)
		self.settings = settings
		#self.delegate=Delegate()
		#self.setItemDelegate(self.delegate)
		self.setEditTriggers(QTreeView.EditTrigger.DoubleClicked | QTreeView.EditTrigger.SelectedClicked | QTreeView.EditTrigger.AnyKeyPressed)
		self.expanded.connect(self.onExpanded)
		#self._selectionModel=self.SelectionModel(model)
		self.setSelectionModel(self.SelectionModel(model))
		self.setSelectionMode(QAbstractItemView.ExtendedSelection)
		self.setSelectionBehavior(QAbstractItemView.SelectRows)
		# drag drop
		self.setDragEnabled(True);
		self.setAcceptDrops(True);
		self.setDropIndicatorShown(True);
		self.setColumnWidth(0, self.settings.value('column0 width', 250, int))
		self.setColumnWidth(1, self.settings.value('column1 width', 250, int))
		self.setColumnWidth(2, self.settings.value('column2 width', 250, int))
		selections = self.settings.value('selection', '', str).split(',')
		for selection in selections:
			selection = eval('autosar' + '.'.join(selection.split('/')))
			if isinstance(selection, ModelList):
				selection = selection.binding()
			elif not selection:
				continue
			idx = model.automat2index(selection)
			self.selectionModel().select(QItemSelection(idx, idx.siblingAtColumn(3)), QItemSelectionModel.SelectCurrent)
			# self.selectionChanged(QItemSelection(idx, idx.siblingAtColumn(3)), QItemSelection())
			self.scrollTo(idx)
	def onExpanded(self,index):
		d = index.internalPointer()
		if isinstance(d,autosar_r4p0.Group.Referrable):
			for i in range(0, self.model().rowCount(index)):
				idx = self.model().index(i, 0, index)
				self.setExpanded(idx, True)

	def closeEvent(self, *args, **kwargs):
		self.settings.setValue('column0 width', self.columnWidth(0))
		self.settings.setValue('column1 width', self.columnWidth(1))
		self.settings.setValue('column2 width', self.columnWidth(2))
		self.settings.setValue('selection', ','.join(str(idx.internalPointer()) for idx in self.selectedIndexes()))
		self.settings.sync()
		return QTreeView.closeEvent(self, *args, **kwargs)
	def mouseDoubleClickEvent(self, event):
		idx = self.indexAt(event.pos())
		automat = idx.internalPointer()
		if idx.column() == 1 and not isinstance(automat, ContainerBase) and not automat.isProperty() and not (automat and automat.upperMultiplicity() == 1) and (not isinstance(automat.desttype(), list) or len(automat.desttype()) == 1):
			self.model().setData(idx, None, Qt.CreateChildRole)
			self.setExpanded(idx, True)
		else:
			QTreeView.mouseDoubleClickEvent(self, event)

	def contextMenuEvent(self, event):
		idx = self.indexAt(event.pos())
		if idx.column()==0:
			selectedrows = self.selectionModel().selectedRows()
			menu = QMenu(self)
			if len(selectedrows) == 1:
				addlist = self.model().data(idx, Qt.AddListRole)
				if addlist:
					if addlist is True:
						menu.addAction('add').triggered.connect(lambda:self.model().setData(idx, None, Qt.CreateChildRole))
					else:
						addmenu = menu.addMenu('add')
						for menuitem, subs in sorted(addlist.items(), key=lambda e:e[0].lower()):
							if subs:
								cmenu = addmenu.addMenu(menuitem)
								for sub in subs:
									cmenu.addAction(sub).triggered.connect(lambda *, val=(menuitem, sub),:self.model().setData(idx, val, Qt.CreateChildRole))
							else:
								addmenu.addAction(menuitem).triggered.connect(lambda *, menuitem=menuitem:self.model().setData(idx, menuitem, Qt.CreateChildRole))
			menu.addAction('delete').triggered.connect(lambda: self._delete(selectedrows))
			menu.exec_(event.globalPos())

  # return
  # if idx.column()!=0:
  # 	return
  # automat=idx.internalPointer()
  # if automat.editor().readonly():
  # 	return
  # menu=QMenu(self)
  # selectedrows=self.selectionModel().selectedRows()
  # if len(selectedrows) == 1:
  # 	if not isinstance(automat,ContainerBase):
  # 		if automat.upperMultiplicity() > len(automat):
  # 			if isinstance(automat.desttype(),list):
  # 				pass
  # 			else:
  # 				menu.addAction('add').triggered.connect(lambda :self.isDoubleClicked(idx))
  # 	else:
  # 		pass
  #
  # if len(selectedrows) == 1:
  # 	if node.type==1:
  # 		menu.addAction('add').triggered.connect(lambda :self.isDoubleClicked(idx))
  # 	else:
  # 		creatableChildren=node.creatableChildren()
  # 		if len(creatableChildren)>0:
  # 			addmenu=menu.addMenu('add')
  # 			#addmenu.setStyleSheet("QMenu { menu-scrollable: 1; }")
  # 			def create_lambda(idx,name,groupname=None):
  # 				return lambda : node.createnode(idx,name,groupname,self)# add(t.__name__)
  # 			char=None
  # 			submenu=addmenu
  # 			for child,subtypes in creatableChildren:
  # 				if len(creatableChildren) > 50 and child[0].upper()!=char:
  # 					char=child[0].upper()
  # 					submenu=addmenu.addMenu(char)
  # 				if node.type==3:
  # 					submenu.addAction(child).triggered.connect(create_lambda(idx,child,node.element.name()))
  # 				elif subtypes==None:
  # 					submenu.addAction(child).triggered.connect(create_lambda(idx,None,child))
  # 				else:
  # 					groupmenu=submenu.addMenu(child)
  # 					#groupmenu.setStyleSheet("QMenu { menu-scrollable: 1; }")
  # 					if len(subtypes) < 50:
  # 						for name in subtypes:
  # 							groupmenu.addAction(name).triggered.connect(create_lambda(idx,name,child))
  # 					else:
  # 						character=None
  # 						for name in subtypes:
  # 							if name[0].upper()!=character:
  # 								character=name[0].upper()
  # 								chargroupmenu=groupmenu.addMenu(character)
  # 							chargroupmenu.addAction(name).triggered.connect(create_lambda(idx,name,child))
  # if len(selectedrows) > 1 or node.type in (2,4) or (node.type==3 and len(node.subnodes)>0):
  # 	menu.addAction('delete').triggered.connect(lambda: self._delete(selectedrows))
  # menu.exec_(event.globalPos())

 # def currentChanged(self, current, previous):
 # 	if self._refModel:
 # 		node=current.internalPointer()
 # 		self._refModel.beginResetModel()
 # 		if node.type in (2,4):
 # 			self._refModel.setRoot(node.model,True)
 # 			self._refModel._widget.setWindowTitle(f'properties of {str(node.model)}')
 # 		else:
 # 			self._refModel.setRoot([])
 # 			self._refModel._widget.setWindowTitle(f'properties')
 # 		self._refModel.endResetModel()
 # 		for i in range(0,self._refModel.rowCount(QModelIndex())):
 # 			self._refModel._widget.widget.setExpanded(self._refModel.index(i, 0, QModelIndex()),True)
 # def focusInEvent(self,event):
 # 	if event.gotFocus() and self._refModel:
 # 		for idx in self.selectedIndexes():
 # 			if idx.column()==0:
 # 				self.currentChanged(idx,idx)
 # 				return
 # 		self._refModel.beginResetModel()
 # 		self._refModel.setRoot([])
 # 		self._refModel._widget.setWindowTitle(f'properties')
 # 		self._refModel.endResetModel()

	def _delete(self,indexes):
		paths=[idx.internalPointer().__str__() for idx in indexes]
		for path in paths:
			self.model()._delete(path)
		return
				
	def keyPressEvent(self, event:PySide6.QtGui.QKeyEvent)->None:
		if event.key()==Qt.Key_Delete:
			self._delete(self.selectionModel().selectedRows())
		else:
			super().keyPressEvent(event)

	
class TreeDataModel(QAbstractItemModel):
	enableNonExisting=False
	def existing_changed(self,show,modelView):
		self.beginResetModel()
		self.TreeNode.showNonExisting=show
		for e in self._root:
			if hasattr(e,'_subnodes'):
				del e._subnodes
		#self.setRoot(autosar)
		self.endResetModel()
		for i in range(0,self.rowCount(QModelIndex())):
			modelView.setExpanded(self.index(i, 0, QModelIndex()),True)

	def bswMode_changed(self,bswMode,modelView):
		self.beginResetModel()
		self.TreeNode.bswMode=bswMode
		for e in self._root:
			if hasattr(e,'_subnodes'):
				del e._subnodes
		#self.setRoot(autosar)
		self.endResetModel()
		for i in range(0,self.rowCount(QModelIndex())):
			modelView.setExpanded(self.index(i, 0, QModelIndex()),True)
	def showAttributes_changed(self,show,modelView):
		self.beginResetModel()
		self.TreeNode.showAttributes=show
		for e in self._root:
			if hasattr(e,'_subnodes'):
				del e._subnodes
		#self.setRoot(autosar)
		self.endResetModel()
		for i in range(0,self.rowCount(QModelIndex())):
			modelView.setExpanded(self.index(i, 0, QModelIndex()),True)
	def supportedDropActions(self):
		return Qt.CopyAction | Qt.MoveAction
	def mimeTypes(self):
		return ["AutoMAT/row/list",]
	def mimeData(self, indexes):
		mimeData = QMimeData()
		data='\n'.join((idx.internalPointer().model.__repr__() for idx in indexes if idx.column() == 0))
		mimeData.setData("AutoMAT/row/list", QByteArray(data));
		return mimeData;
	def canDropMimeData(self, data, action, row, column, parent):
		node=parent.internalPointer()
		model=eval(data.data("AutoMAT/row/list").split('\n')[0])
		if row>=0:
			if node.element.sortable() and node.element.parent().definition.ref() is model.parent().definition.ref():
				subnode=next((n for n in node._subnodes if n.model is model))
				if subnode.row in (row-1,row):
					return False
				return True
			if row < len(node.subnodes):
				node=node.subnodes[row]
			if node.type not in (1,2):
				# can only select index if array type without name
				return False
		return model.binding().name()==node.element.name()
	def dropMimeData(self, data, action, row, column, parent):
		node=parent.internalPointer()
		model=eval(data.data("AutoMAT/row/list").split('\n')[0])
		if row>=0:
			if node.element.sortable() and node.element.parent().definition.ref() is model.parent().definition.ref():
				if node.element.parent() is model.parent():
					destrow=row
					if row > list(node.element).index(model):
						row-=1
					model.editor().move(model.parent(),row)
					subnode=next((n for n in node._subnodes if n.model is model))
					if subnode.row==destrow:
						return False
					self.beginMoveRows(parent,subnode.row,subnode.row,parent,destrow)
					node._subnodes.remove(subnode)
					node._subnodes.insert(row,subnode)
					for idx,s in enumerate(node._subnodes):
						s.row=idx
					self.endMoveRows()
					return True
			if row < len(node.subnodes):
				node=node.subnodes[row]
			if node.type not in (1,2):
				# can only select index if array type without name
				return False
		model=eval(data.data("AutoMAT/row/list").split('\n')[0])
		if model.binding().name()!=node.element.name():
			return False
		if node.type==1:
			setattr(node.model.editor(),node.element.name(),model)
		elif node.type==2:
			setattr(node.model().editor(),node.model.binding().name(),model)
		else:
			pass
		return False
	class TreeNode:
		modelValues=False
		modelContainers=True
		type=0 # type 0: root element, type 1: non existing, type 2: single container, type 3: array container, type 4: named array container
		isProperty=False
		showNonExisting=True
		showAttributes = False
		bswMode=True
		def __init__(self,parent,row,model):
			self.parent=parent
			self.row=row
			self.model=model
		@property
		def subnodes(self):
			if hasattr(self,'_subnodes'):
				return self._subnodes
			if self.type==3:
				self._subnodes=[]
				subtype=2
				objs=self.element[:]
				if len(objs)>0 and isinstance(objs[0],autosar_r4p0.Group.Identifiable):
					subtype=4
					if not isinstance(objs[0],autosar_r4p0.Group.EcucIndexableValue):
						objs=sorted(objs,key=lambda e:e.shortName.val())
				for obj in objs:
					t=self.__class__(self,len(self._subnodes),obj)
					t.type=subtype
					t.element=self.element
					t.isProperty=self.isProperty
					self._subnodes.append(t)
				if self.isProperty and self.showNonExisting:
					t=self.__class__(self,len(self._subnodes),self.model)
					t.type=1
					t.element=self.element
					t.isProperty=self.isProperty
					self._subnodes.append(t)					
				
			elif not isinstance(self.model,(support.complexbase.ContainerBase,support.complexbase.ValueTypeBase)):
				self._subnodes=[]
			else:
				if self.isProperty:
					self._subnodes=[]
					return self._subnodes
				if self.bswMode and isinstance(self.model,(autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.Group.EcucModuleConfigurationValues)) and self.model.definition.ref()!=None:
					childs=self.model.ecucAggregations()
					if hasattr(self.model,'shortName'):
						childs.insert(0,self.model.shortName.binding())
				else:
					childs=self.model.aggregations()
				self._subnodes=[]
				for child in childs:
					if child.isProperty() and not self.modelValues or not child.isProperty() and not self.modelContainers:
						continue
					if child.upperMultiplicity() == 1:
						childobj=getattr(self.model, child.name())
						if not childobj:
							if not self.showNonExisting:
								continue
							# this is a single container non existing
							t=self.__class__(self,len(self._subnodes),self.model)
							t.type=1
							t._subnodes=[]
						else:
							# this is a single container existing
							t=self.__class__(self,len(self._subnodes),childobj)
							t.type=2
					else:
						if not child and not self.showNonExisting: # check if empty list
							continue
						t=self.__class__(self,len(self._subnodes),self.model)
						t.type=3
					t.isProperty=child.isProperty()
					t.element=child
					self._subnodes.append(t)
			return self._subnodes
		def creatableChildren(self):
			if self.type==3:
				if self.isProperty and not self.modelValues or not self.isProperty and not self.modelContainers:
					return []
				if self.element.upperMultiplicity()<=len(self.element):
					return []
				desttype=self.element.desttype()
				if isinstance(desttype,list):
					ret=list(((e.__name__,None) for e in desttype))
					ret.sort(key=lambda e:e[0])
					return ret
				else:
					return [(self.element.name(),None),]
			assert self.type!=1
			ret=[]
			if self.isProperty:
				return ret
			if self.bswMode and isinstance(self.model,(autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.Group.EcucModuleConfigurationValues)) and self.model.definition.ref()!=None:
				aggregations=self.model.ecucAggregations()
				if isinstance(self.model.definition.ref(),autosar_r4p0.Group.EcucChoiceContainerDef) and len(self.model.subContainer)>0:
					return ()
			else:
				aggregations=self.model.aggregations()
			for aggregation in aggregations:
				if aggregation.isProperty() and not self.modelValues or not aggregation.isProperty() and not self.modelContainers:
					continue
				if aggregation.upperMultiplicity()<=len(aggregation):
					continue
				aggregation_destType=aggregation.desttype()
				if isinstance(aggregation_destType,list):
					ret.append((aggregation.name(),list((e.__name__ for e in aggregation_destType))))						
				else:
					ret.append((aggregation.name(),None))
					
			ret.sort(key=lambda e:e[0])
			return ret
			return ret
		def createnode(self,parentidx,name,groupname,treemodel):
			if self.type==3:
				# this is the group node
				group=self
				desttype=group.element.desttype()
			else:
				group=next((child for child in self.subnodes if child.element.name()==groupname),None)
				if group==None:
					if self.bswMode and isinstance(self.model,(autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.Group.EcucModuleConfigurationValues)) and self.model.definition.ref()!=None:
						aggregations=self.model.ecucAggregations()
					else:
						aggregations=self.model.aggregations()
					aggregation=next(iter(aggregation for aggregation in aggregations if aggregation.name()==groupname))
					if aggregation.upperMultiplicity()>1:
						group=self.__class__(self,0,self.model)
						group.type=3
					else:
						model=getattr(self.model.editor(),groupname).model()
						group=self.__class__(self,0,model)
						group.type=2
						if hasattr(model,'shortName'):
							model.editor().shortName=groupname
					group.element=aggregation
					group.subnodes
					pos=next((i for i,child in enumerate(self.subnodes) if groupname.lower() < child.element.name().lower()),len(self.subnodes))
					self.subnodes.insert(pos,group)
					for i,child in enumerate(self.subnodes[pos:],pos):
						child.row=i
					parentidx.model().rowsInserted.emit(parentidx, pos, pos)
				group.subnodes
				parentidx=parentidx.model().index(group.row,0,parentidx)	
				desttype=group.element.desttype()
			if group.type==3:
				if isinstance(desttype,list):
					if name is None:
						name=desttype[0].__name__
					newItem=getattr(getattr(group.model.editor(),groupname),name).append()
				else:
					if name is None:
						name=groupname
					newItem=getattr(group.model.editor(),groupname).append()
				newNode=group.__class__(group,0,newItem.model())
				if hasattr(newItem,'shortName'):
					pos=next((i for i,child in enumerate(group.subnodes) if newItem.shortName.val().lower() < child.model.shortName.val().lower()),len(group.subnodes))
					newNode.type=4
				else:
					pos=len(group.element)-1
					newNode.type=2
				newNode.element=group.element
				group.subnodes.insert(pos,newNode)
				for i,child in enumerate(group.subnodes[pos:],pos):
					child.row=i
				parentidx.model().rowsInserted.emit(parentidx, pos, pos)
				parentidx=parentidx.model().index(pos, 0, parentidx)
			treemodel.scrollTo(parentidx)
			treemodel.setCurrentIndex(parentidx)
			
	def __init__(self,root=None):
		super().__init__()
		self.setRoot(root)
	
	def setRoot(self,root,hideroot=False):
		if not root:
			self._root=[]
		elif hideroot:
			self._root=self.TreeNode(None,0,root).subnodes
		else:
			self._root=[self.TreeNode(None,0,root),]
				
	def index(self, row, column , parent):
		node=parent.internalPointer()
		if node is None:
			node=self._root[row]
		else:
			try:
				node=node.subnodes[row]
			except:
				return QModelIndex()
		return self.createIndex(row, column, node)
	def parent(self,child):
		node=child.internalPointer()
		if node.parent is None:
			return QModelIndex()
		return self.createIndex(node.parent.row, 0, node.parent)
	def rowCount(self,parent):
		node=parent.internalPointer()
		if node is None:
			return len(self._root)
		return len(node.subnodes)
	def hasChildren(self, parent):
		node=parent.internalPointer()
		if node is None:
			return len(self._root)
		if len(node.subnodes)>0 or node.type==3:
			return True
		return False
	def columnCount(self,parent):
		return 4
	def headerData(self,section, orientation,role):
		if role!=Qt.DisplayRole:
			return None
		if orientation!=Qt.Horizontal:
			return None
		if section==0:
			return 'Model element'
		if section==1:
			return 'value'
		if section==2:
			return 'type'
		if section==3:
			return 'file'

	def flags(self,index):
		node=index.internalPointer()
		if not node:
			return Qt.NoItemFlags
		ret=Qt.ItemIsSelectable
		if not (node.type==1 and not self.enableNonExisting):# or node.type==3 and len(node.subnodes)==0):
			ret |= Qt.ItemIsEnabled
		if index.column()==1:
			if node.type!=0 and node.isProperty and not (node.model.editor().readonly() if not isinstance(node.model,support.complexbase.DefaultValueType) else node.model.parent().editor().readonly()):
				ret |= Qt.ItemIsEditable
		if node.type in (2,4):
			ret |= Qt.ItemIsDragEnabled
		elif node.type != 2 or node.element.upperMultiplicity() > 1:
			ret |= Qt.ItemIsDropEnabled
		return ret
	def data(self,index, role):
		node=index.internalPointer()
		if role==Qt.FontRole:
			if index.column() == 0:
				font=QFont()
				if node.type==3:
					pass
					#font.setItalic(True)
				if node.type in (1,2) and node.isProperty:
					pass
					#font.setBold(True)
				return font
			if index.column()==1 and isinstance(node.model,support.complexbase.DefaultValueType):
				font=QFont()
				font.setItalic(True)
				font.setWeight(QFont.Weight.Thin)
				return font
		if role in (Qt.WhatsThisRole,Qt.ToolTipRole) and node.type!=0:
			ret=None
			if isinstance(node.model,(autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.Group.EcucModuleConfigurationValues)) and self.TreeNode.bswMode:
				try:
					ret=node.element.__doc__
				except:
					ret=None
			if index.column() == 0:
				ret=node.element.__doc__
			if index.column() in (1,2):
				if node.type in (0,2,4):
					ret=type(node.model).__doc__
				elif node.type==1:
					ret=node.element.desttype().__doc__
				else:
					ret=node.element.__doc__
			try:
				if node.type in (1,3):
					node.element.validate()
				else:
					node.model.validate()
			except AssertionError as e:
				if ret is None:
					return 'Error: '+str(e)
				else:
					return ret+'\n\nError: '+str(e)
			return ret
		#if role==Qt.ForegroundRole:
		#	if index.column() == 0:
		#		if node.type==1 or node.type==3 and len(node.subnodes)==0:
		#			return app.palette().color(QPalette.Disabled, QPalette.Text)
		if role==Qt.DecorationRole:
			if index.column()==0:
				try:
					if node.type in (1,3):
						node.element.validate()
					elif node.type in (2,4):
						node.model.validate()
				except AssertionError as e:
					return ErrorIcon					
				if (node.model.editor().readonly() if not isinstance(node.model,support.complexbase.DefaultValueType) else node.model.parent().editor().readonly()):
					return PadLockIcon
			return None
		if role!=Qt.DisplayRole:
			return None
		if index.column() == 0:
			#if hasattr(e,'shortName'):
			#	return f'{e.shortName}'
			if node.type==0:
				return 'autosar'
			elif node.type==4:
				return node.model.shortName.val()
			elif node.type in (1,2):
				return node.element.name()
			elif node.type==3:
				name=node.element.name()
				return name+('s[' if name[-1]!='s' else 'es[')+str(sum(1 for e in node.subnodes if e.type!=1))+']'
		if index.column() == 1:
			if node.isProperty:
				if node.type==2:
					obj=node.model
					if isinstance(obj,support.complexbase.DefaultValueType):
						return '<DEFAULT> '+str(obj.val())
					return str(obj.val())
				elif node.type==1:
					return '-'
			return None
		if index.column()==2:
			if node.type in (0,2,4):
				return type(node.model).__name__
			elif node.type==1:
				return str(node.element.desttype())
			return None
		if node.type in (0,2,4):
			try:
				return str(node.model.file())
			except:
				return None
		return None
#	def removeRows(self,row,count,parent):
#		node=parent.internalPointer()
#		if row < 0 or len(node.subnodes) < row+count:
#			return False
#		for i in range(count):
#			node._subnodes.pop(row)
#			node.model.editor().delete()
#		for i,child in enumerate(node._subnodes[row:],row):
#			child.row=i
#		return True
class PropertyDataModel(TreeDataModel):
	class TreeNode(TreeDataModel.TreeNode):
		modelValues=True
		modelContainers=False
		showNonExisting=True

class Delegate(QStyledItemDelegate):
	def activatedCalled(self,index,editor):
		#self.parent().setCurrentIndex(index)
		self.commitData.emit(editor)
		self.closeEditor.emit(editor)
	def destroyEditor(self,editor, index):
		node=index.internalPointer()
	def createEditor(self, parent, option, index):
		node=index.internalPointer()
		if hasattr(node.element,'values'):
			ret=QComboBox(parent)
			vals=node.element.values()
			if len(vals)==0:
				return None
			ret.addItems(sorted((str(val) for val in vals)))
			ret.activated.connect(lambda i: self.activatedCalled(i,ret))
		else:
			ret=QLineEdit(parent)
			if hasattr(node.element,'regex'):
				rx=QRegularExpression(node.element.regex())
				validator=QRegularExpressionValidator(rx,parent)
				ret.setValidator(validator)
			elif hasattr(node.element,'valuetype'):
				valuetype=node.element.valuetype()
				if valuetype==float:
					lo=QLocale(QLocale.C)
					lo.setNumberOptions(QLocale.RejectGroupSeparator)
					validator=QDoubleValidator(ret)# todo: min max
					validator.setLocale(lo)
					ret.setValidator(validator)
				elif valuetype==int:
					validator=QIntValidator(ret) # todo: min max
					ret.setValidator(validator)
		return ret
	def setEditorData(self, editor, index):
		node=index.internalPointer()
		val=None
		if node.type==1:
			# non existent
			if hasattr(node.element,'defaultValue'):
				val=node.element.defaultValue()
		else:
			val=node.model.val()
		if val != None:
			if hasattr(editor,'setCurrentText'):
				editor.setCurrentText(str(val))
			else:
				editor.setText(str(val))
		if isinstance(editor,QComboBox):
			editor.showPopup()
	def setModelData(self, editor, model, index):
		node=index.internalPointer()
		if hasattr(editor,'currentText'):
			val=editor.currentText()
		else:
			val=editor.text()
			if hasattr(node.element,'valuetype'):
				valuetype=node.element.valuetype()
				if valuetype is int:
					val=int(val,0)
				else:
					val=valuetype(val)
		if node.type==1:
			if node.element.upperMultiplicity()==1:
				setattr(node.model.editor(),node.element.name(),val)
				node.model=getattr(node.model,node.element.name())
			else:
				row=len(node.parent.subnodes)
				t=node.__class__(node.parent,row,node.model)
				t.type=node.type
				t.element=node.element
				t.isProperty=node.isProperty
				node.model=getattr(node.model.editor(),node.element.name()).append(val).model()
				model.beginInsertRows(index.parent(),row,row)
				node.parent.subnodes.append(t)
				model.endInsertRows()
			node.type=2
		else:
			editor=node.model.editor()
			try:
				editor.set(val)
			except AssertionError as e:
				print("error when trying to set value to model: " + str(e))
				pass
			else:
				node.model=editor.model()
		#from enum import Enum
		#if issubclass(node.model.valuetype(),Enum):
		#	val=getattr(node.model.valuetype(),editor.currentText())
		#elif hasattr(editor,'currentText'):
		#	val=node.model.valuetype()(editor.currentText())
		#else:
		#	val=node.model.valuetype()(editor.text())
		#node.model.editor().set(val)
	def updateEditorGeometry(self, editor, option, index):
		editor.setGeometry(option.rect)
	
class ModelTree(QTreeView):
	
	class SelectionModel(QItemSelectionModel):
		def select(self, indexes, command):
			if 0==(QItemSelectionModel.Select & command):
				return QItemSelectionModel.select(self,indexes, command)
			if not isinstance(indexes, QItemSelection):
				idxs=(indexes,)
			else:
				idxs=indexes.indexes()
			rows=self.selectedRows()
			if rows and 0==(command & QItemSelectionModel.Clear):
				try:
					refnode=rows[0].internalPointer()
					command=QItemSelectionModel.Select | QItemSelectionModel.Rows
				except:
					return
			else:
				try:
					refnode=idxs[0].internalPointer()
					command=QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows
				except:
					QItemSelectionModel.select(self,indexes, command)
					return
			for idx in idxs:
				if idx in rows:
					continue
				node=idx.internalPointer()
				if not node:
					continue
				if node.type == refnode.type and (node.type==0 or node.element.name() == refnode.element.name()):
					QItemSelectionModel.select(self,QItemSelection(idx,idx), command)
					command=QItemSelectionModel.Select | QItemSelectionModel.Rows
	_refModel=None

	def onExpanded(self,index):
		node=index.internalPointer()
		if node.type!=3:
			for i in range(0,self.datamodel.rowCount(index)):
				idx=self.datamodel.index(i, 0, index)
				if idx.internalPointer().type==3:
					self.setExpanded(idx,True)
		pass	
	def __init__(self,dataModel):
		super().__init__()
		self.datamodel=dataModel
		self.setModel(self.datamodel)
		self.delegate=Delegate()
		self.setItemDelegate(self.delegate)
		self.setEditTriggers(QTreeView.EditTrigger.DoubleClicked | QTreeView.EditTrigger.SelectedClicked | QTreeView.EditTrigger.AnyKeyPressed)
		self.doubleClicked.connect(self.isDoubleClicked)
		self.expanded.connect(self.onExpanded)
		self._selectionModel=self.SelectionModel(dataModel)
		self.setSelectionMode(QAbstractItemView.ExtendedSelection)
		self.setSelectionBehavior(QAbstractItemView.SelectRows)
		self.setSelectionModel(self._selectionModel)
		# drag drop
		self.setDragEnabled(True);
		self.setAcceptDrops(True);
		self.setDropIndicatorShown(True);

	def isDoubleClicked(self,idx):
		node=idx.internalPointer()
		if idx.column()!=0 or node.type!=1 or node.isProperty:
			return
		newcont=getattr(node.model.editor(),node.element.name())
		node.type=2
		node.model=newcont.model()
		self.update(idx)
		self.setCurrentIndex(idx)

	def focusInEvent(self,event):
		if event.gotFocus() and self._refModel:
			for idx in self.selectedIndexes():
				if idx.column()==0:
					self.currentChanged(idx,idx)
					return
			self._refModel.beginResetModel()
			self._refModel.setRoot([])
			self._refModel._widget.setWindowTitle(f'properties')
			self._refModel.endResetModel()
			
	
	def _delete(self,indexes):
		sorted=defaultdict(list)
		for idx in indexes:
			sorted[idx.parent().internalPointer().model.__str__()].append(idx)
		deleted=[]
		for parentpath,idxlist in sorted.items():
			for d in deleted:
				if parentpath.startswith(d):
					# already deleted
					break
			else:
				idxlist.sort(key=lambda e:e.row(),reverse=True)
				for idx in idxlist:
					node=idx.internalPointer()
					deleted.append(node.model.__str__())
					if node.type==3:
						rows=len(node.subnodes)
						if rows:
							delattr(node.model.editor(),node.element.name())
							self.datamodel.beginRemoveRows(idx, 0, rows-1)	
							node._subnodes=[]
							self.datamodel.endRemoveRows()
							self.update(idx)
					elif node.type in (0,2,4):
						if self._refModel:
							self._refModel.beginResetModel()
							self._refModel.setRoot([])
							self._refModel._widget.setWindowTitle(f'properties')
							self._refModel.endResetModel()
						parentidx=idx.parent()
						if node.type==2 and node.showNonExisting and node.element.upperMultiplicity()==1:
							node.type=1
							parent=node.model.parent()
							node.model.editor().delete()
							node.model=parent
							rows=self.datamodel.rowCount(idx)
							if rows:
								self.datamodel.beginRemoveRows(idx, 0, rows-1)
								node._subnodes=[]
								self.datamodel.endRemoveRows()
							self.update(idx)
							self.clearSelection()
						else:
							self.datamodel.beginRemoveRows(parentidx, node.row, node.row)
							node.model.editor().delete()
							node.parent._subnodes.pop(node.row)
							for i,child in enumerate(node.parent._subnodes[node.row:],node.row):
								child.row=i
							self.datamodel.endRemoveRows()
				
	def keyPressEvent(self, event:PySide6.QtGui.QKeyEvent)->None:
		if event.key()==Qt.Key_Delete:
			self._delete(self.selectionModel().selectedRows())
		else:
			QTreeView.keyPressEvent(self, event)
	def contextMenuEvent(self, event):
		idx=self.indexAt(event.pos())
		if idx.column()!=0:
			return
		node=idx.internalPointer()
		if node.model.editor().readonly():
			return
		menu=QMenu(self)
		selectedrows=self.selectionModel().selectedRows()
		if len(selectedrows) == 1:
			if node.type==1:
				menu.addAction('add').triggered.connect(lambda :self.isDoubleClicked(idx))
			else:
				creatableChildren=node.creatableChildren()
				if len(creatableChildren)>0:
					addmenu=menu.addMenu('add')
					#addmenu.setStyleSheet("QMenu { menu-scrollable: 1; }")
					def create_lambda(idx,name,groupname=None):
						return lambda : node.createnode(idx,name,groupname,self)# add(t.__name__)
					char=None
					submenu=addmenu
					for child,subtypes in creatableChildren:
						if len(creatableChildren) > 50 and child[0].upper()!=char:
							char=child[0].upper()
							submenu=addmenu.addMenu(char)
						if node.type==3:
							submenu.addAction(child).triggered.connect(create_lambda(idx,child,node.element.name()))
						elif subtypes==None:
							submenu.addAction(child).triggered.connect(create_lambda(idx,None,child))
						else:
							groupmenu=submenu.addMenu(child)
							#groupmenu.setStyleSheet("QMenu { menu-scrollable: 1; }")
							if len(subtypes) < 50:
								for name in subtypes:
									groupmenu.addAction(name).triggered.connect(create_lambda(idx,name,child))
							else:
								character=None
								for name in subtypes:
									if name[0].upper()!=character:
										character=name[0].upper()
										chargroupmenu=groupmenu.addMenu(character)
									chargroupmenu.addAction(name).triggered.connect(create_lambda(idx,name,child))
		if len(selectedrows) > 1 or node.type in (2,4) or (node.type==3 and len(node.subnodes)>0):
			menu.addAction('delete').triggered.connect(lambda: self._delete(selectedrows))
		menu.exec_(event.globalPos())

	def currentChanged(self, current, previous):
		if self._refModel:
			node=current.internalPointer()
			self._refModel.beginResetModel()
			if node.type in (2,4):
				self._refModel.setRoot(node.model,True)
				self._refModel._widget.setWindowTitle(f'properties of {str(node.model)}')
			else:
				self._refModel.setRoot([])
				self._refModel._widget.setWindowTitle(f'properties')
			self._refModel.endResetModel()
			for i in range(0,self._refModel.rowCount(QModelIndex())):
				self._refModel._widget.widget.setExpanded(self._refModel.index(i, 0, QModelIndex()),True)
		#e=current.internalPointer()
		#self._parent._propertywindow._itemmodel.beginResetModel()
		#self._parent._propertywindow._itemmodel._base=e
		#self._parent._propertywindow._itemmodel.endResetModel()

class DockWidget(QDockWidget):
	def __init__(self, name, widget):
		super().__init__(name)
		self.setObjectName(name)
		self.widget=widget
		self.setWidget(widget)
		self.setAllowedAreas(Qt.AllDockWidgetAreas)

	def closeEvent(self, *args, **kwargs):
		self.widget.close()
		return QDockWidget.closeEvent(self, *args, **kwargs)
		

class MainWindow(QMainWindow):
	def __init__(self):
		super().__init__()
		settings=QSettings()
		settings.beginGroup('MainWindow')
		self.resize(settings.value('size',QScreen().availableGeometry().size() * 0.7))
		self.move(settings.value('position',QPoint(200, 200)))
		self.setWindowTitle('GoMAT')
		
		#QMenuBar()
		#filemenu=self.menuBar().addMenu('File')
		#projmenu=self.menuBar().addMenu('Project')
		#editprojaction=projmenu.addAction('edit')
		
		#toolbar
		toolbar = QToolBar(self)
		toolbar.setObjectName('toolbar')
		action_save = QAction('save',toolbar)
		action_save.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton))

		action_save.triggered.connect(lambda:autosar.editor().save())
		toolbar.addAction(action_save)
		
		action_showNonExisting = QAction("show non-existing", toolbar)
		action_showNonExisting.setCheckable(True)
		action_showNonExisting.setChecked(settings.value('show non-existing',True,bool))
		#action_showNonExisting.triggered.connect(self.existing_changed)
		toolbar.addAction(action_showNonExisting)
		self.action_showNonExisting=action_showNonExisting

		action_bswMode = QAction("BSW Mode", toolbar)
		action_bswMode.setCheckable(True)
		action_bswMode.setChecked(settings.value('BSW Mode',True,bool))
		#action_bswMode.triggered.connect(self.existing_changed)
		toolbar.addAction(action_bswMode)
		self.action_bswMode=action_bswMode
		
		# action_showAttributes = QAction("show attributes", toolbar)
		# action_showAttributes.setCheckable(True)
		# action_showAttributes.setChecked(settings.value('show attributes',True,bool))
		#action_showAttributes.triggered.connect(self.existing_changed)
		# toolbar.addAction(action_showAttributes)
		# self.action_showAttributes=action_showAttributes

		self.addToolBar(toolbar)
		
		#self.setTabPosition( Qt.TopDockWidgetArea , QTabWidget.North )
		self.setDockOptions( QMainWindow.AllowNestedDocks | QMainWindow.AllowTabbedDocks | QMainWindow.GroupedDragging)
		
		model = Model(self)
		def addnewmerged():
			settings = QSettings()
			settings.beginGroup('MainWindow')
			settings.beginGroup('new Merged Model view')
			view = ModelView(self, model, settings)
			view.setItemDelegate(Ddelegate(view))
			self.newmergedModelView = DockWidget('new Merged Model view', view)
			self.addDockWidget(Qt.TopDockWidgetArea, self.newmergedModelView)

		addnewmerged()

		def addproxy():
			settings = QSettings()
			settings.beginGroup('MainWindow')
			settings.beginGroup('Merged ProxyModel view')
			view = ModelView(self, ProxyModel(model), settings)
			view.setItemDelegate(Ddelegate(view))
			self.proxyModelView = DockWidget('Merged ProxyModel view', view)
			self.addDockWidget(Qt.TopDockWidgetArea, self.proxyModelView)

		addproxy()
		
		datamodel=TreeDataModel(autosar)
		self.mergedModelView=DockWidget('Merged Model view',ModelTree(datamodel))
		self.mergedModelView.widget.hideColumn(1)
		self.addDockWidget(Qt.TopDockWidgetArea, self.mergedModelView)
		
		datamodel=PropertyDataModel()
		datamodel.enableNonExisting=True
		self.propertywindow=DockWidget('properties',ModelTree(datamodel))
		self.addDockWidget(Qt.BottomDockWidgetArea, self.propertywindow)

		basmatmodel=TreeDataModel()
		basmatmodel._root=sorted(list(TreeDataModel.TreeNode(None,idx,e) for idx,e in enumerate(autosar_r4p0.EcucModuleConfigurationValues.instances())), key=lambda e:e.model.shortName.val())
		for e in basmatmodel._root:
			e.type=4
			e.isProperty=False
			e.element=e.model.binding()
		self.bswModelView=DockWidget('BasMAT BSW Configuration view',ModelTree(basmatmodel))
		self.bswModelView.widget.hideColumn(1)
		self.addDockWidget(Qt.TopDockWidgetArea, self.bswModelView)
		
		self.mergedModelView.widget._refModel=datamodel
		self.bswModelView.widget._refModel=datamodel
		datamodel._widget=self.propertywindow

		settings.beginGroup('Merged Model view')
		self.mergedModelView.widget.setColumnWidth(0,settings.value('column0 width',250,int))
		self.mergedModelView.widget.setColumnWidth(1,settings.value('column1 width',250,int))
		self.mergedModelView.widget.setColumnWidth(2,settings.value('column2 width',250,int))
		settings.endGroup()
		settings.beginGroup('BasMAT Model view')
		self.bswModelView.widget.setColumnWidth(0,settings.value('column0 width',250,int))
		self.bswModelView.widget.setColumnWidth(1,settings.value('column1 width',250,int))
		self.bswModelView.widget.setColumnWidth(2,settings.value('column2 width',250,int))
		settings.endGroup()
		settings.beginGroup('properties')
		self.propertywindow.widget.setColumnWidth(0,settings.value('column0 width',250,int))
		self.propertywindow.widget.setColumnWidth(1,settings.value('column1 width',250,int))
		self.propertywindow.widget.setColumnWidth(2,settings.value('column2 width',250,int))
		settings.endGroup()
		
		self.restoreGeometry(settings.value("geometry",self.saveGeometry()))
		self.restoreState(settings.value("windowState",self.saveState()))
		
		settings.endGroup()
		action_showNonExisting.triggered.connect(lambda:self.mergedModelView.widget.datamodel.existing_changed(self.action_showNonExisting.isChecked(),self.mergedModelView.widget))
		self.mergedModelView.widget.datamodel.existing_changed(self.action_showNonExisting.isChecked(),self.mergedModelView.widget)
		action_showNonExisting.triggered.connect(lambda:self.bswModelView.widget.datamodel.existing_changed(self.action_showNonExisting.isChecked(),self.bswModelView.widget))
		self.bswModelView.widget.datamodel.existing_changed(self.action_showNonExisting.isChecked(),self.bswModelView.widget)
		action_bswMode.triggered.connect(lambda:self.mergedModelView.widget.datamodel.bswMode_changed(self.action_bswMode.isChecked(),self.mergedModelView.widget))
		self.mergedModelView.widget.datamodel.bswMode_changed(self.action_bswMode.isChecked(),self.mergedModelView.widget)
		# action_showAttributes.triggered.connect(lambda:self.mergedModelView.widget.datamodel.showAttributes_changed(self.action_showAttributes.isChecked(),self.mergedModelView.widget))
		# self.mergedModelView.widget.datamodel.showAttributes_changed(self.action_showAttributes.isChecked(),self.mergedModelView.widget)
		# action_showAttributes.triggered.connect(lambda:self.bswModelView.widget.datamodel.showAttributes_changed(self.action_showAttributes.isChecked(),self.bswModelView.widget))
		# self.bswModelView.widget.datamodel.showAttributes_changed(self.action_showAttributes.isChecked(),self.bswModelView.widget)
		#self.existing_changed()
				
	def closeEvent(self, *args, **kwargs):
		settings=QSettings()
		settings.beginGroup('MainWindow')
		settings.setValue('size',self.size())
		settings.setValue('position',self.pos())
		settings.setValue('show non-existing',self.action_showNonExisting.isChecked())
		settings.setValue('BSW Mode',self.action_bswMode.isChecked())
		# settings.setValue('show attributes',self.action_showAttributes.isChecked())

		settings.beginGroup('Merged Model view')
		settings.setValue('size',self.mergedModelView.size())
		settings.setValue('position',self.mergedModelView.pos())
		settings.setValue('column0 width',self.mergedModelView.widget.columnWidth(0))
		settings.setValue('column1 width',self.mergedModelView.widget.columnWidth(1))
		settings.setValue('column2 width',self.mergedModelView.widget.columnWidth(2))
		settings.endGroup()
		settings.beginGroup('BasMAT Model view')
		settings.setValue('size',self.bswModelView.size())
		settings.setValue('position',self.bswModelView.pos())
		settings.setValue('column0 width',self.bswModelView.widget.columnWidth(0))
		settings.setValue('column1 width',self.bswModelView.widget.columnWidth(1))
		settings.setValue('column2 width',self.bswModelView.widget.columnWidth(2))
		settings.endGroup()
		settings.beginGroup('properties')
		settings.setValue('size',self.propertywindow.size())
		settings.setValue('position',self.propertywindow.pos())
		settings.setValue('column0 width',self.propertywindow.widget.columnWidth(0))
		settings.setValue('column1 width',self.propertywindow.widget.columnWidth(1))
		settings.setValue('column2 width',self.propertywindow.widget.columnWidth(2))
		settings.endGroup()
		settings.setValue("geometry",self.saveGeometry())
		settings.setValue("windowState",self.saveState())
		settings.endGroup()
		settings.sync()
		super().closeEvent(*args, **kwargs)
		self.newmergedModelView.close()
		self.proxyModelView.close()


app = QApplication([])

QApplication.setOrganizationName('AutoMAT')
QApplication.setApplicationName('GoMAT')

myappid = 'GoMAT' # arbitrary string
ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid) # must tell windows that it should use my app icon and not python icon
app.setWindowIcon(QIcon(os.path.join(gomatpath,'automat.svg')))

QSettings.setDefaultFormat(QSettings.IniFormat)
mainWindow=MainWindow()
mainWindow.show()
sys.exit(app.exec())
