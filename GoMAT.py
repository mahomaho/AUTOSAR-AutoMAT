# This file is part the GoMAT AUTOSAR viewer which is part of the
# AutoMAT product suite (https://bitbucket.com/mahomaho/AutoMAT).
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


from AutoMAT import *


loggo='R0lGODdhMQApANUAAP/////VZv+qZsyqZv+qmczVZszVmf/Vmcyqmf+qM8yAZsyqM8yAM5mAM8zVzMyAAJmAAP/VzJlVAJlVM2YrAGZVAMxVAJmqZv//zJmqM/+AM8wAAJkrAJkAAJmAZswrM8wrAJkrM8xVM8wAM5kAM/8rAP8rM2ZVM/8AAP8AM8xVZv9VM////////////////////////////////////////////////////////////////////////////////ywAAAAAMQApAAAG/0CAcEgsGo/IpHLJbDqf0KgyIBAMCAGBVDoUFAoFw2EQKAQOA4IUWggECgZEQRAoBAICQkAgbRqAgkIgcAgIEIPEYCAQBA4BAhAgHA4RCiKRSBQGBIHDoSAYDASJwWIgSCQGAgKBKBwMBoxho0EkEgcIQWEgGCwEi8FAQCQCFgugAwAADAYDBgAAQDAGQIBwSBQIBoiFIDEYJBILIpFIHAwQC8VwwGAQicJBYbEQLASDxWLBeBCJxCFiMBBAhJHB4EEkCoGCxWIxWAwEi8UgIQEChENiETAQDAYTiWAweBiHg0ZjIRgIEovBYJFYSIzGIWIwGAwQiMJAYkwsBAoFQ/8gGAgEgsFgAFwMKBUgQDgkEgeDwaAwGBAKg2JgsGg0LAzGQ7AYDASDhYLRmEiKxWFhMBggDIPLoAgILBgMCARCXAwWwAFjwVAoKpIFECAcEgeDgWAwUBCJGMYi05hMiEQGo8FQMBgVyWCxGAwWguFAgBAMBkSiUMNYNCREokCwYTQYDSBDwZFwNpxOpzMQDAaDAWIwAAKEQyJg4WEwigBB4gMCgUAMhcLjqUg2G06ns+kMBoIBwrAYJBKDgaAIYDCKA80HtAF9Qp8OgwFkMBqNCojT6WwEg4FgMBhwNptNZ7BIJD5AgHAoXIg2IE5n8/mEPptOx9NoKAYSCqSzGQz/BojBoNPhdDqdxWAB6hABjoRoRAJtQB3Q5rP5dIAcDojBYDA8HAikMRgIDINBp7PpcBIJEGgUAgKEwlJpMUgMEqHRZ7MBgTgczobjaTQ4lAoE0hAMEIMOZ8MRDAYg0GfzGQpBIFOpBBIMBILBAAT8gDqcDqfD4EgkFY6IIRoMEBxORzAAbTgf0OYDBAiFoBLoUwKVSqVPabEQCBILTqcjkUgknJNEMoFANpyFILH5gEabzeYzFIJKJZDpYyqZSiVTCVgqgQSLgUCQAEqEQ4nIslgsRqDNB/TZfDYfIEAoLIFKJlPJBAJ9TJ9SqWT6lEqf0kKQGAwWEwlnMBhsQKAN/wjU4YA+oKHQZAKVSqUSqFQymUrAEupTKplKJdOmVGIIFoPBYMQBgTYb0IYDAm1AQIBQaCqZPiVQyfQplVKgEqhkKpVKJRPIVPqAPqUSCAQCfTigz4YDAoE+w6GpVAKZSp8PqGQCgYAlU6lUKqE+JdOmVCqlSh/Sh7MBfUCbEQc0AgKEQ0DJVDJ9QKZSCQRCgT6fEhAkFJZKoJIJVAKNQJvNR7gRbjhAgHAoLJlKpRIIVCqVUKVSqWQqfUygUqlkKoFMplJo09mAPhzQhgQiEoWl0gf0AZVMINAHhCp9gCVQyVQCgUogEAi0+YBApBFoE9pwgADhkEgElUqlD6hUApiZSp8SqFQybUqmUslUKo2AIOFw8wEChENikQgymUCmT6lUApVKpZKpBBqVSiUQiNMBbUAjo9FY3JQ+JhAIWBIOSyBQ6VMCjUCgDUgFBAiHxKLxCCwJh6aSSQj6lD6gDgcEBAiHxKLxWASBSiWQCVQCgT6j0OaDRCKRxVWpZAKVTKDRB4REIpFIIQgEMoFCSCQSiTSCQshiEAA7'
undo = []
redo = []

from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import *
from PySide6.QtUiTools import QUiLoader
import sys
import os
import ctypes


class TreeDataModel(QAbstractItemModel):
	enableNonExisting=False
	def existing_changed(self,show):
		self.beginResetModel()
		self.TreeNode.showNonExisting=show
		self.setRoot(autosar)
		self.endResetModel()
	def bswMode_changed(self,bswMode):
		self.beginResetModel()
		self.TreeNode.bswMode=bswMode
		self.setRoot(autosar)
		self.endResetModel()
	class TreeNode:
		modelValues=False
		modelContainers=True
		type=0
		isProperty=False
		root=False
		showNonExisting=True
		bswMode=True
		def __init__(self,parent,row,model):
			self.parent=parent
			self.row=row
			self.model=model
		@property
		def subnodes(self):
			if hasattr(self,'_subnodes'):
				return self._subnodes
			if self.bswMode and isinstance(self.model,(autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.Group.EcucModuleConfigurationValues)) and self.model.definition.ref()!=None:
				childs=[e for e in self.model.definition.ref().children() if isinstance(e,autosar_r4p0.Group.EcucDefinitionElement)]
				childs.sort(key=lambda e:str(e.shortName).lower())
				childs.sort(key=lambda e:isinstance(e,autosar_r4p0.Group.EcucCommonAttributes))
				self._subnodes=[]
				for child in childs:
					if isinstance(child,autosar_r4p0.Group.EcucCommonAttributes) and not self.modelValues or not isinstance(child,autosar_r4p0.Group.EcucCommonAttributes) and not self.modelContainers:
						continue
					childobj=getattr(self.model,str(child.shortName))
					if child.upperMultiplicity == 1:
						if childobj==None:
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
						if len(childobj)==0 and not self.showNonExisting:
							continue
						t=self.__class__(self,len(self._subnodes),self.model)
						t.type=3
						t._subnodes=[]
						subtype=2
						if len(childobj)>0 and isinstance(childobj[0],autosar_r4p0.Group.Identifiable):
							subtype=4
							childobj=sorted(childobj,key=lambda e:str(e.shortName))
						for obj in childobj:
							t2=self.__class__(t,len(t._subnodes),obj)
							t2.type=subtype
							t2.element=child
							if isinstance(child,autosar_r4p0.Group.EcucCommonAttributes):
								t2.isProperty=True
							t._subnodes.append(t2)
					if isinstance(child,autosar_r4p0.Group.EcucCommonAttributes):
						t.isProperty=True
					t.element=child
					self._subnodes.append(t)
			else:
				childs=[e for e in (getattr(type(self.model),d) for d in type.__dir__(type(self.model)) if hasattr(type(self.model),d) and d[0]!='_') if isinstance(e,(support.complexbase.Element,support.complexbase.Elements,support.complexbase.Attribute))]
				childs.sort(key=lambda e:e._name.lower())
				childs.sort(key=lambda e:e._property)
				self._subnodes=[]
				for child in childs:
					if child._property and not self.modelValues or not child._property and not self.modelContainers:
						continue
					childobj=child.__get__(self.model, None)
					if isinstance(child,(support.complexbase.Element,support.complexbase.Attribute)):
						if childobj==None:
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
						if len(childobj)==0 and not self.showNonExisting:
							continue
						t=self.__class__(self,len(self._subnodes),self.model)
						t.type=3
						t._subnodes=[]
						subtype=2
						if len(childobj)>0 and isinstance(childobj[0],autosar_r4p0.Group.Identifiable):
							subtype=4
							if len(child._splitkey) > 0:
								childobj=sorted(childobj,key=lambda e:str(e.shortName))
						for obj in childobj:
							t2=self.__class__(t,len(t._subnodes),obj)
							t2.type=subtype
							t2.element=child
							if child._property:
								t2.isProperty=True
							t._subnodes.append(t2)
					if child._property:
						t.isProperty=True
					t.element=child
					self._subnodes.append(t)
			return self._subnodes
			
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
		for e in self._root:
			e.root=True
				
	def index(self, row, column , parent):
		node=parent.internalPointer()
		if node is None:
			node=self._root[row]
		else:
			node=node.subnodes[row]
		return self.createIndex(row, column, node)
	def parent(self,child):
		node=child.internalPointer()
		if node.root:
			return QModelIndex()
		return self.createIndex(node.parent.row, 0, node.parent)
	def rowCount(self,parent):
		node=parent.internalPointer()
		if node is None:
			return len(self._root)
		return len(node.subnodes)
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
		ret=Qt.ItemIsSelectable
		if not (node.type==1 and not self.enableNonExisting or node.type==3 and len(node.subnodes)==0):
			ret |= Qt.ItemIsEnabled
		if index.column()==1:
			if node.type!=0 and node.isProperty:
				return ret | Qt.ItemIsEditable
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
		if role in (Qt.WhatsThisRole,Qt.ToolTipRole) and node.type!=0:
			if isinstance(node.model,(autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.Group.EcucModuleConfigurationValues)) and self.TreeNode.bswMode:
				try:
					return str(node.element.desc.l2[0])
				except:
					return None
			if index.column() == 0:
				return node.element.__doc__
			if index.column() in (1,2):
				if node.type in (0,2,4):
					return type(node.model).__doc__
				elif node.type==1:
					if hasattr(node.element,'_desttype'):
						return node.element._desttype.__doc__
					elif hasattr(node.element,'_valueType'):
						return node.element._valueType.__doc__
			return None
		#if role==Qt.ForegroundRole:
		#	if index.column() == 0:
		#		if node.type==1 or node.type==3 and len(node.subnodes)==0:
		#			return app.palette().color(QPalette.Disabled, QPalette.Text)
		if role!=Qt.DisplayRole:
			return None
		if index.column() == 0:
			#if hasattr(e,'shortName'):
			#	return f'{e.shortName}'
			if node.type==0:
				return 'autosar'
			elif node.type==4:
				return str(node.model.shortName)
			elif isinstance(node.model,(autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.Group.EcucModuleConfigurationValues)) and self.TreeNode.bswMode:
				if node.type in (1,2):
					return str(node.element.shortName)
				elif node.type==3:
					name=str(node.element.shortName)
					return name+('s[' if name[-1]!='s' else 'es[')+str(len(node.subnodes))+']'
			elif node.type in (1,2):
				return node.element._name
			elif node.type==3:
				return node.element._name+('s[' if node.element._name[-1]!='s' else 'es[')+str(len(node.subnodes))+']'
		if index.column() == 1:
			if node.isProperty:
				if node.type==2:
					return str(node.model)
				elif node.type==1:
					return '-'
			return None
		if index.column()==2:
			if node.type in (0,2,4):
				return type(node.model).__name__
			elif node.type==1:
				if hasattr(node.element,'_desttype'):
					return node.element._desttype.__name__
				elif hasattr(node.element,'_valueType'):
					return node.element._valueType.__name__
				else:
					return str(node.element.shortName)
			return ''
		if node.type in (0,2,4):
			try:
				return str(node.model.file())
			except:
				return None
		return ''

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
	def createEditor(self, parent, option, index):
		node=index.internalPointer()
		if isinstance(node.element,support.complexbase.Attribute):
			if hasattr(node.element._valueType,'values'):
				ret=QComboBox(parent)
				ret.addItems(node.element._valueType.values())
				ret.activated.connect(lambda i: self.activatedCalled(i,ret))
			else:
				ret=QLineEdit(parent)
				if hasattr(node.element._valueType,'_regex'):
					rx=QRegularExpression(node.element._valueType._regex)
					validator=QRegularExpressionValidator(rx,parent)
					ret.setValidator(validator)				
		elif hasattr(node.element._desttype,'values'):
			ret=QComboBox(parent)
			ret.addItems(node.element._desttype.values())
			#ret.cont=node.model
			ret.activated.connect(lambda i: self.activatedCalled(i,ret))
		else:
			ret=QLineEdit(parent)
			if hasattr(node.element._desttype._valueType,'_regex'):
				rx=QRegularExpression(node.element._desttype._valueType._regex)
				validator=QRegularExpressionValidator(rx,parent)
				ret.setValidator(validator)
		return ret
	def setEditorData(self, editor, index):
		node=index.internalPointer()
		if node.type==1:
			# non existent
			return
		else:
			if hasattr(editor,'setCurrentText'):
				editor.setCurrentText(str(node.model))
			else:
				editor.setText(str(node.model))
			if isinstance(editor,QComboBox):
				editor.showPopup()			
	def setModelData(self, editor, model, index):
		node=index.internalPointer()
		if hasattr(editor,'currentText'):
			val=editor.currentText()
		else:
			val=editor.text()
		if node.type==1:
			setattr(node.model.edit(),node.element._name,val)
			node.model=getattr(node.model,node.element._name)
			node.type=2
		else:
			setattr(node.parent.model.edit(),node.element._name,val)
			node.model=getattr(node.parent.model,node.element._name)
		#from enum import Enum
		#if issubclass(node.model.valuetype(),Enum):
		#	val=getattr(node.model.valuetype(),editor.currentText())
		#elif hasattr(editor,'currentText'):
		#	val=node.model.valuetype()(editor.currentText())
		#else:
		#	val=node.model.valuetype()(editor.text())
		#node.model.edit().set(val)
	def updateEditorGeometry(self, editor, option, index):
		editor.setGeometry(option.rect)
	
class ModelTree(QTreeView):
	_refModel=None
	def __init__(self,dataModel):
		super().__init__()
		self.datamodel=dataModel
		self.setModel(self.datamodel)
		self.delegate=Delegate()
		self.setItemDelegate(self.delegate)
		self.setEditTriggers(QTreeView.EditTrigger.DoubleClicked | QTreeView.EditTrigger.SelectedClicked | QTreeView.EditTrigger.AnyKeyPressed)

	def currentChanged(self, current, previous):
		if self._refModel:
			node=current.internalPointer()
			self._refModel.beginResetModel()
			if node.type in (2,4):
				self._refModel.setRoot(node.model,True)
			else:
				self._refModel.setRoot([])
			self._refModel.endResetModel()
		e=current.internalId()
		if e==0:
			e=None
		else:
			e=ctypes.cast(e, ctypes.py_object).value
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

class MainWindow(QMainWindow):
	def __init__(self):
		super().__init__()
		settings=QSettings()
		settings.beginGroup('MainWindow')
		self.resize(settings.value('size',QScreen().availableGeometry().size() * 0.7))
		self.move(settings.value('position',QPoint(200, 200)))
		self.setWindowTitle('GoMAT')
		
		#QMenuBar()
		filemenu=self.menuBar().addMenu('File')
		projmenu=self.menuBar().addMenu('Project')
		editprojaction=projmenu.addAction('edit')
		
		#toolbar
		toolbar = QToolBar(self)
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
		self.addToolBar(toolbar)
		self.action_bswMode=action_bswMode
		
		self.setTabPosition( Qt.TopDockWidgetArea , QTabWidget.North )
		self.setDockOptions( QMainWindow.AllowNestedDocks | QMainWindow.AllowTabbedDocks | QMainWindow.GroupedDragging)
		
		
		datamodel=TreeDataModel(autosar)
		self.mergedModelView2=DockWidget('Merged Model view',ModelTree(datamodel))
		self.mergedModelView2.widget.hideColumn(1)
		self.addDockWidget(Qt.TopDockWidgetArea, self.mergedModelView2)
		
		datamodel=PropertyDataModel()
		datamodel.enableNonExisting=True
		self.propertywindow2=DockWidget('properties',ModelTree(datamodel))
		self.addDockWidget(Qt.BottomDockWidgetArea, self.propertywindow2)

		self.mergedModelView2.widget._refModel=datamodel

		settings.beginGroup('Merged Model view')
		#mergedModelView.resize(settings.value('size',self.mergedModelView.size()))
		#mergedModelView.move(settings.value('position',self.mergedModelView.pos()))
		self.mergedModelView2.widget.setColumnWidth(0,settings.value('column0 width',250,int))
		self.mergedModelView2.widget.setColumnWidth(1,settings.value('column1 width',250,int))
		self.mergedModelView2.widget.setColumnWidth(2,settings.value('column2 width',250,int))
		settings.endGroup()
		settings.beginGroup('properties')
		#mergedModelView.resize(settings.value('size',self.mergedModelView.size()))
		#mergedModelView.move(settings.value('position',self.mergedModelView.pos()))
		self.propertywindow2.widget.setColumnWidth(0,settings.value('column0 width',250,int))
		self.propertywindow2.widget.setColumnWidth(1,settings.value('column1 width',250,int))
		self.propertywindow2.widget.setColumnWidth(2,settings.value('column2 width',250,int))
		settings.endGroup()
		
		self.restoreGeometry(settings.value("geometry",self.saveGeometry()))
		self.restoreState(settings.value("windowState",self.saveState()))
		
		settings.endGroup()
		action_showNonExisting.triggered.connect(lambda:self.mergedModelView2.widget.datamodel.existing_changed(self.action_showNonExisting.isChecked()))
		self.mergedModelView2.widget.datamodel.existing_changed(self.action_showNonExisting.isChecked())
		action_bswMode.triggered.connect(lambda:self.mergedModelView2.widget.datamodel.bswMode_changed(self.action_bswMode.isChecked()))
		self.mergedModelView2.widget.datamodel.bswMode_changed(self.action_bswMode.isChecked())
		#self.existing_changed()
				
	def closeEvent(self, *args, **kwargs):
		settings=QSettings()
		settings.beginGroup('MainWindow')
		settings.setValue('size',self.size())
		settings.setValue('position',self.pos())
		settings.setValue('show non-existing',self.action_showNonExisting.isChecked())
		settings.setValue('BSW Mode',self.action_bswMode.isChecked())

		settings.beginGroup('Merged Model view')
		settings.setValue('size',self.mergedModelView2.size())
		settings.setValue('position',self.mergedModelView2.pos())
		settings.setValue('column0 width',self.mergedModelView2.widget.columnWidth(0))
		settings.setValue('column1 width',self.mergedModelView2.widget.columnWidth(1))
		settings.setValue('column2 width',self.mergedModelView2.widget.columnWidth(2))
		settings.endGroup()
		settings.beginGroup('properties')
		settings.setValue('size',self.propertywindow2.size())
		settings.setValue('position',self.propertywindow2.pos())
		settings.setValue('column0 width',self.propertywindow2.widget.columnWidth(0))
		settings.setValue('column1 width',self.propertywindow2.widget.columnWidth(1))
		settings.setValue('column2 width',self.propertywindow2.widget.columnWidth(2))
		settings.endGroup()
		settings.setValue("geometry",self.saveGeometry())
		settings.setValue("windowState",self.saveState())
		settings.endGroup()

app = QApplication([])

QApplication.setOrganizationName('AutoMAT')
QApplication.setApplicationName('GoMAT')
QSettings.setDefaultFormat(QSettings.IniFormat)
#mainwindow=themain()
#loader = QUiLoader()
#path = os.path.join(os.path.dirname(__file__), "mainwindow.ui")
#ui_file = QFile(path)
#ui_file.open(QFile.ReadOnly)
#mainwindow=loader.load(ui_file)
#ui_file.close()
#mainwindow.treeView.setModel(DataModel())
mainWindow=MainWindow()
#mainwindow.treeView_2.setModel(TreeDataModel())
mainWindow.show()
sys.exit(app.exec_())


# def main(argv):
	#
 # #	window.title('GoMAT: An AUTOSAR model viewer from AutoMAT')
  # # try:
   # # import base64
   # # imgicon = tk.PhotoImage(data=base64.b64decode(loggo))
   # # tree.pack()
   # # window.tk.call('wm', 'iconphoto', window._w, imgicon)
