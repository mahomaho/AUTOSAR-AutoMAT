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
import AutoMAT
import AUTOSAR
from AutoMAT import _model
from _collections import defaultdict

loggo='R0lGODdhMQApANUAAP/////VZv+qZsyqZv+qmczVZszVmf/Vmcyqmf+qM8yAZsyqM8yAM5mAM8zVzMyAAJmAAP/VzJlVAJlVM2YrAGZVAMxVAJmqZv//zJmqM/+AM8wAAJkrAJkAAJmAZswrM8wrAJkrM8xVM8wAM5kAM/8rAP8rM2ZVM/8AAP8AM8xVZv9VM////////////////////////////////////////////////////////////////////////////////ywAAAAAMQApAAAG/0CAcEgsGo/IpHLJbDqf0KgyIBAMCAGBVDoUFAoFw2EQKAQOA4IUWggECgZEQRAoBAICQkAgbRqAgkIgcAgIEIPEYCAQBA4BAhAgHA4RCiKRSBQGBIHDoSAYDASJwWIgSCQGAgKBKBwMBoxho0EkEgcIQWEgGCwEi8FAQCQCFgugAwAADAYDBgAAQDAGQIBwSBQIBoiFIDEYJBILIpFIHAwQC8VwwGAQicJBYbEQLASDxWLBeBCJxCFiMBBAhJHB4EEkCoGCxWIxWAwEi8UgIQEChENiETAQDAYTiWAweBiHg0ZjIRgIEovBYJFYSIzGIWIwGAwQiMJAYkwsBAoFQ/8gGAgEgsFgAFwMKBUgQDgkEgeDwaAwGBAKg2JgsGg0LAzGQ7AYDASDhYLRmEiKxWFhMBggDIPLoAgILBgMCARCXAwWwAFjwVAoKpIFECAcEgeDgWAwUBCJGMYi05hMiEQGo8FQMBgVyWCxGAwWguFAgBAMBkSiUMNYNCREokCwYTQYDSBDwZFwNpxOpzMQDAaDAWIwAAKEQyJg4WEwigBB4gMCgUAMhcLjqUg2G06ns+kMBoIBwrAYJBKDgaAIYDCKA80HtAF9Qp8OgwFkMBqNCojT6WwEg4FgMBhwNptNZ7BIJD5AgHAoXIg2IE5n8/mEPptOx9NoKAYSCqSzGQz/BojBoNPhdDqdxWAB6hABjoRoRAJtQB3Q5rP5dIAcDojBYDA8HAikMRgIDINBp7PpcBIJEGgUAgKEwlJpMUgMEqHRZ7MBgTgczobjaTQ4lAoE0hAMEIMOZ8MRDAYg0GfzGQpBIFOpBBIMBILBAAT8gDqcDqfD4EgkFY6IIRoMEBxORzAAbTgf0OYDBAiFoBLoUwKVSqVPabEQCBILTqcjkUgknJNEMoFANpyFILH5gEabzeYzFIJKJZDpYyqZSiVTCVgqgQSLgUCQAEqEQ4nIslgsRqDNB/TZfDYfIEAoLIFKJlPJBAJ9TJ9SqWT6lEqf0kKQGAwWEwlnMBhsQKAN/wjU4YA+oKHQZAKVSqUSqFQymUrAEupTKplKJdOmVGIIFoPBYMQBgTYb0IYDAm1AQIBQaCqZPiVQyfQplVKgEqhkKpVKJRPIVPqAPqUSCAQCfTigz4YDAoE+w6GpVAKZSp8PqGQCgYAlU6lUKqE+JdOmVCqlSh/Sh7MBfUCbEQc0AgKEQ0DJVDJ9QKZSCQRCgT6fEhAkFJZKoJIJVAKNQJvNR7gRbjhAgHAoLJlKpRIIVCqVUKVSqWQqfUygUqlkKoFMplJo09mAPhzQhgQiEoWl0gf0AZVMINAHhCp9gCVQyVQCgUogEAi0+YBApBFoE9pwgADhkEgElUqlD6hUApiZSp8SqFQybUqmUslUKo2AIOFw8wEChENikQgymUCmT6lUApVKpZKpBBqVSiUQiNMBbUAjo9FY3JQ+JhAIWBIOSyBQ6VMCjUCgDUgFBAiHxKLxCCwJh6aSSQj6lD6gDgcEBAiHxKLxWASBSiWQCVQCgT6j0OaDRCKRxVWpZAKVTKDRB4REIpFIIQgEMoFCSCQSiTSCQshiEAA7'
undo = []
redo = []

mods = {
    0x0001: 'Shift',
    0x0002: 'Caps Lock',
    0x0004: 'Control',
    0x0008: 'Left-hand Alt',
    0x0010: 'Num Lock',
    0x0080: 'Right-hand Alt',
    0x0100: 'Mouse button 1',
    0x0200: 'Mouse button 2',
    0x0400: 'Mouse button 3'
}

try:
    import tkinter as tk #python3
    from tkinter import ttk
except ImportError:
    import Tkinter as tk #python2
    import ttk

class PopupWindow (tk.Toplevel):

    def __init__ (self, master, coords):
        tk.Toplevel.__init__ (self, master)
        self.geometry ("+%d+%d" % (coords [0], coords [1]))
        self.config (bg = "white")
        self.overrideredirect (True)
        self.update ()
        self.bind ("<Leave>", lambda event: self.destroy ())


class AutosarTree(ttk.Treeview, object):
	scroll_y = None
	xmlref = None
	
	def on_click_heading(self, col, reverse):
		self.heading(col,command=lambda: self.on_click_heading(col, not reverse))
		self.sort_column(col, reverse)
		
	def sort_column(self, col, reverse, parent=''):
		if col == '#0':
			l = [(self.item(k,option='text'), k) for k in self.get_children(parent)]
		else:
			l = [(self.set(k, col), k) for k in self.get_children(parent)]
		if len(l) > 1:
			l.sort(key=lambda t: t[0], reverse=reverse)
		    #      ^^^^^^^^^^^^^^^^^^^^^^^
		
			for index, (val, k) in enumerate(l):
				self.move(k, parent, index)
				self.sort_column(col, reverse, k)
		elif len(l) == 1:
			self.sort_column(col, reverse, l[0][1])

	def exand_row(self, item, expand=True):
		self.item(item, open=expand)
		for child in self.get_children(item):
			self.exand_row(child, expand)
		
	def on_expand_subtree(self, event):
		"""action in event of shift and double click"""
		# select row under mouse
		iid = self.identify_row(event.y)
		if iid:
			open = self.item(iid,option='open')
			self.exand_row(iid, open)
			# mouse pointer over item
		else:
#			# mouse pointer not over item
#			# occurs when items do not fill frame
#			# no action required
			pass
		return 'break'
		
	def nodeadder(self,parent,name,asr,openDepth):
		if openDepth == 0:
			openExpanded = False
		else:
			openExpanded = True
			openDepth -= 1
		numRows=0
		if hasattr(asr, 'DEFINITION_REF') and asr.DEFINITION_REF._dest is not None:
			ref = asr.DEFINITION_REF._dest
			conf = _model(asr).conf()
			if asr._ContentTypeTag is asr._CT_ELEMENT_ONLY and hasattr(asr, 'SHORT_NAME'):
				try:
					s = _model(asr).conf().SymbolicName()
					ny = self.insert(parent, "end", open=openExpanded, text=s[0], values=(s[1], _model(ref).abspath()), tags=('conf_cont',))
				except:
					ny = self.insert(parent, "end", open=openExpanded, text=name, values=("", _model(ref).abspath()), tags=('conf_cont',))
				self.xmlref[ny] = asr
				numRows += 1
			elif hasattr(ref, 'SYMBOLIC_NAME_VALUE') and _model(ref).SYMBOLIC_NAME_VALUE.value().toBool().default(False):
				# value showed together with symbolic name, hide this
				return numRows
			else:
				try:
					ny = self.insert(parent, "end", open=openExpanded, text=name, values=(str(_model(asr).conf().value()), _model(ref).abspath()), tags=('conf_param',))
					self.xmlref[ny] = asr
					numRows += 1
				except:
					return numRows
					# ignore parameter if value not set
			sortedsubs = OrderedDict()
			sortedproperties = OrderedDict()
			for name,val in conf.siblings().items():
				try:
					assert(val.config().SHORT_NAME.default(None) is not None)
					sortedsubs[name] = val
				except:
					sortedproperties[name] = val
			for name,sibling in sortedsubs.items():
				if issubclass(type(sibling), ModelList):
					nylist = self.insert(ny, "end", open=openExpanded, text=name+'[]', values=('', ''), tags=('readonly','conf_cont',))
					numRows+=1
					for s in sibling:
						numRows += self.nodeadder(nylist, s.name(), s._xml, openDepth)
				else:
					numRows += self.nodeadder(ny, sibling.config().SHORT_NAME.value(), sibling._xml, openDepth)
			for name,sibling in sortedproperties.items():
				if issubclass(type(sibling), ModelList):
					if len(sibling) == 0:
						try:
							if conf.upperMultiplicity(name) == 1:
								nylist = self.insert(ny, "end", open=openExpanded, text=name, values=('', ''), tags=('readonly','conf_param',))
						except:
							# probably an array named with 's'
							nylist = self.insert(ny, "end", open=openExpanded, text=name+'[]', values=('', ''), tags=('readonly','conf_param',))								
					else:
						nylist = self.insert(ny, "end", open=openExpanded, text=name+'[]', values=('', ''), tags=('readonly','conf_param',))
						numRows+=1
						for idx,s in enumerate(sibling):
							numRows += self.nodeadder(nylist, f'[{idx}]', s._xml, openDepth)
				else:
					numRows += self.nodeadder(ny, name, sibling._xml, openDepth)
				
			
#			for name,node in asr._subs.items():
#				if type(node) is pyxb.binding.content._PluralBinding or not hasattr(node, 'DEFINITION_REF'):
#					continue
#				ref = node.DEFINITION_REF._dest
#				if hasattr(node, 'SHORT_NAME'):
#					sortedsubs[ref].append((name,node))
#				else:
#					sortedproperties[ref].append(node)
#			for nodes in sortedsubs.values():
#				for name,node in nodes:
#					numRows += self.nodeadder(ny, name, node, openDepth)
#			for ref, nodes in sortedproperties.items():
#				if AutoMAT._modelbase_conf._upperMultiplicity(ref) == 1:
#					numRows += self.nodeadder(ny, ref.SHORT_NAME.value(), nodes[0], openDepth)
#				else:
#					for idx,node in enumerate(nodes):
#						numRows += self.nodeadder(ny, f'{ref.SHORT_NAME.value()}[{idx}]', node, openDepth)
		else:
			if asr._ContentTypeTag is asr._CT_ELEMENT_ONLY:
				ny = self.insert(parent, "end", open=openExpanded, text=name, values=("", _model(asr).type_name()), tags=('container',))
				self.xmlref[ny] = asr
			elif _model(asr).name() == 'SHORT_NAME':
				return numRows
			else:
				ny = self.insert(parent, "end", open=openExpanded, text=_model(asr).name(), values=(_model(asr).value().default(''), _model(asr).type_name()), tags=('parameter',))
				self.xmlref[ny] = asr
			numRows += 1
			if asr._ContentTypeTag is not asr._CT_SIMPLE:
				for idx,oc in enumerate(asr.orderedContent()):
					if type(oc) is not pyxb.binding.basis.NonElementContent:
						if hasattr(oc.value,'SHORT_NAME'):
							numRows += self.nodeadder(ny,oc.value.SHORT_NAME.value(),oc.value,openDepth)
						else:
							numRows += self.nodeadder(ny,oc.elementDeclaration.id(),oc.value,openDepth)
		return numRows

	def on_deletecb(self, xml):
		iid = list(self.xmlref.keys())[list(self.xmlref.values()).index(xml.pyxb())]
		parent = self.parent(iid)
		self.deltree(iid)
		self.see(parent)
	
	def on_setcb(self, xml):
		iid = list(self.xmlref.keys())[list(self.xmlref.values()).index(xml.pyxb())]
		parent = self.parent(iid)
		#index = self.index(iid)
		self.deltree(iid)
		self.nodeadder(parent, xml.name(), xml.pyxb(), 0)
		iid = list(self.xmlref.keys())[list(self.xmlref.values()).index(xml.pyxb())]
		oc = next(x for x in xml.pyxb()._parent.orderedContent() if x.value == xml.pyxb())
		index = xml.pyxb()._parent.orderedContent().index(oc)
		self.move(iid, parent, index)
		self.see(iid)
		self.update()
		self.focus(iid)
		self.selection_set(iid)

	def on_createcb(self, xml):
		parentxml=xml.parent()
		iid = list(self.xmlref.keys())[list(self.xmlref.values()).index(parentxml.pyxb())]
		parent = self.parent(iid)
		index = self.index(iid)
		self.deltree(iid)
		self.nodeadder(parent, parentxml.name(), parentxml.pyxb(), 1)
		iid = list(self.xmlref.keys())[list(self.xmlref.values()).index(parentxml.pyxb())]
		self.move(iid, parent, index)
		iidnew = list(self.xmlref.keys())[list(self.xmlref.values()).index(xml.pyxb())]
		self.see(iidnew)
		self.update()
		self.focus(iidnew)
		self.selection_set(iidnew)

	def __init__(self, parent, model, openDepth=1, **kwargs):
		
		self.xmlref = {}
		ttk.Treeview.__init__(self, parent, **kwargs)
		
		self["columns"]=("value","Type","file")
		self.column("#0", width=500, minwidth=200)
		self.column("value", width=300, minwidth=50)
		self.column("Type", width=250, minwidth=50)
		self.column("file", width=600, minwidth=50)
		self["displaycolumns"]=("value", "Type")
		
		self.heading("#0",text="Element",anchor=tk.W, command=lambda c="#0": self.on_click_heading(c, False))
		self.heading("value", text="value",anchor=tk.W, command=lambda c="value": self.on_click_heading(c, False))
		self.heading("Type", text="Type",anchor=tk.W, command=lambda c="Type": self.on_click_heading(c, False))
		self.heading("file", text="file",anchor=tk.W, command=lambda c="file": self.on_click_heading(c, False))
		
		numRows = self.nodeadder('','AUTOSAR',model.pyxb(), openDepth)
		self.item(self.identify_row(0), open=True)
		self['height']=numRows

		
		self.tag_configure('container', background='#F0F0F0')
		self.tag_configure('parameter', background='#DFDFDF', font=('Calibri', 10,'bold'))
		self.tag_configure('readonly', foreground='dim grey')
		#self.tag_configure('', foreground='black')
		self.tag_configure('conf_cont', background='#e0ffe0')
		self.tag_configure('conf_param', background='#d0ffd0', font=('Calibri', 10,'bold'))
		
		self.bind('<Triple-Button-1>', self.on_expand_subtree)		
		
class MainWindowTree(AutosarTree):
	popup_menu = None

	def __init__(self, parent, *args, **kwargs):
		AutoMAT.delete_callback = self.on_deletecb
		AutoMAT.create_callback = self.on_createcb
		AutoMAT.set_callback = self.on_setcb

		style = ttk.Style()
		style.configure("mystyle.Treeview", highlightthickness=0, bd=0, font=('Calibri', 11)) # Modify the font of the body
		style.configure("mystyle.Treeview.Heading", font=('Calibri', 13,'bold')) # Modify the font of the headings
		style.layout("mystyle.Treeview", [('mystyle.Treeview.treearea', {'sticky': 'nswe'})]) # Remove the borders
		
		AutosarTree.__init__(self, parent, autosar, *args, openDepth=2, style="mystyle.Treeview", height=30, **kwargs)

		self.bind("<ButtonRelease-3>", self.on_right_click)
		self.bind("<Control-z>", lambda event: self.on_undo())
		self.bind("<Control-y>", lambda event: self.on_redo())
		self.bind("<Delete>", lambda event: self.on_delete(self.focus()))
		scroll_y = tk.Scrollbar(parent, orient="vertical", command=self.yview)
		self.configure(yscrollcommand=scroll_y.set)
		scroll_y.pack(side='right', fill='y')
		self.bind("<Double-Button-1>", self.on_double_click)
		self.bind("<Button-1>", self.on_left_press)
		self.bind("<ButtonRelease-1>", self.on_left_release)
		
	left_press_timer = None
	left_press_window = None
	def on_left_press(self, event):
		self.left_press_timer = self.after(1000, self.on_left_press_delayed)
	def on_left_release(self, event):
		if self.left_press_timer is not None:
			self.after_cancel(self.left_press_timer)
			self.left_press_timer = None
		if self.left_press_window is not None:
			self.left_press_window.on_left_release(event)
			self.left_press_window = None
	def on_left_press_delayed(self):
		self.left_press_timer = None
		iid = self.focus()
		if iid:
			obj = _model(self.xmlref[iid])
			class Move(tk.Toplevel):
				_master = None
				_obj = None
				_iid=None
				def __init__ (self, master, obj,iid):
					self._master = master
					self._iid=iid
					tk.Toplevel.__init__(self, master)
					self._obj=obj
					self.geometry(f'+{master.winfo_pointerx()}+{master.winfo_pointery()}')
					self.config (bg = "white")
					master.bind("<B1-Motion>", self.on_movement)
				def on_movement(self, event):
					self.geometry(f'+{event.x_root}+{event.y_root}')
					iid = self._master.identify_row(event.y)
					if iid:
						obj = _model(self._master.xmlref[iid])
						if _model(self._obj.pyxb()._parent).type_name() == obj.type_name() or obj == self._obj:
							self._master.focus(iid)
							self._master.selection_set(iid)
							if(event.state & 4): # event number for control key
								self._master.config(cursor='plus')
							else:
								self._master.config(cursor='sb_right_arrow')
						else:
							self._master.selection_set('')
							self._master.config(cursor='X_cursor')
				def on_left_release(self, event):
					try:
						iid = self._master.identify_row(event.y)
						if iid:
							obj = _model(self._master.xmlref[iid])
							if _model(self._obj.pyxb()._parent).type_name() == obj.type_name() and _model(self._obj.pyxb()._parent) != obj:
								to = self._obj.copy_to(obj,undo=undo)
								#self._master.nodeadder(iid, to.name(), to.pyxb(), 0)
								redo=[]
								if((event.state & 4) == 0): # event number for control key
									self._master.on_delete(self._iid)
						self._master.config(cursor='')
					finally:
						self.destroy()
					
			wind = Move (self, obj, iid)
			ref = AutosarTree(wind, obj, openDepth=-1)
			ref.column("#0", width=300)
			ref.pack()
			self.left_press_window = wind
		

	def pack(self, *args, **kwargs):
		ttk.Treeview.pack(self, *args, side=tk.LEFT,fill=tk.BOTH, expand=True, **kwargs)

	def on_right_click(self, event):
		"""action in event of button 3 on tree view"""
		# select row under mouse
		iid = self.identify_row(event.y)
		fiid = self.focus()
		if iid and iid == fiid:
			# mouse pointer over item
			obj = _model(self.xmlref[iid])

			popup_menu = tk.Menu(self, tearoff=0)
			popup_menu.add_command(label="Info", command=lambda : self.show_help(iid))
			add_menu = tk.Menu(self, tearoff=0)
			for e in obj.pyxb()._ElementMap.values():
				if e.elementBinding().typeDefinition()._ExpandedName is None and e.elementBinding().typeDefinition()._ContentTypeTag == 'ELEMENT_ONLY':
					# add subcontainer
					add_submenu = tk.Menu(self, tearoff=0)
					sobj = getattr(obj,e.id())
					for se in e.elementBinding().typeDefinition()._ElementMap.values():
						if se.isPlural() or se.id() not in dir(sobj):
							add_submenu.add_command(label=se.id(), command=lambda id=iid, el=se, el1=e: self.on_add_container(id, el, el1))
					if add_submenu.index(0) is not None:
						add_menu.add_cascade(label=e.id(), menu=add_submenu)
					continue
				if not e.isPlural() and e.id() in obj.pyxb()._subs.keys():
					# already 
					continue
				elif e.elementBinding().typeDefinition()._ContentTypeTag == 'ELEMENT_ONLY':
					add_menu.add_command(label=e.id(), command=lambda id=iid, el=e: self.on_add_container(id, el, None))
				else:
					add_menu.add_command(label=e.id(), command=lambda id=iid, el=e: self.on_add_property(id, el))
			if add_menu.index(0) is not None:
				popup_menu.add_cascade(label="add", menu=add_menu)
			popup_menu.add_command(label="delete", command=lambda id=iid: self.on_delete(id))

			if hasattr(obj, 'dest') and obj.dest().default(None) is not None:
				popup_menu.add_command(label="Show reference", command=lambda o=obj: self.on_show_ref(o))
			
			if len(undo) > 0:
				popup_menu.add_command(label="undo", command=self.on_undo)
			if len(redo) > 0:
				popup_menu.add_command(label="redo", command=self.on_redo)
				
			popup_menu.tk_popup(event.x_root, event.y_root, 0)
	def deltree(self, iid):
		children = self.get_children(iid)
		for child in children:
			self.deltree(child)
		del self.xmlref[iid]
		self.delete(iid)
	def on_undo(self):
		if len(undo) > 0:
			u = undo.pop()
			u.redo(undo=redo)
	def on_redo(self):
		if len(redo) > 0:
			u = redo.pop()
			u.redo(undo=undo)
	def on_delete(self,iid):
		obj = self.xmlref[iid]
		parent = obj._parent
		_model(obj).delete(undo=undo)
		redo=[]
	
	def on_add_property(self,iid,element):
		obj = self.xmlref[iid]
		name = element.id()
		ny = self.insert(iid, "end", text=element.id(), values=('', element.elementBinding().name().localName()), tags=('parameter',))
		self.see(ny)
		self.update()
		w = self.edit_property(_model(obj),name,ny,'',element.elementBinding().typeDefinition(),'#1')
		w.add_property = True

	def on_add_container(self,iid,element,pluralelement):
		obj = self.xmlref[iid]
		name = element.id()
		if pluralelement is not None:
			if getattr(obj, pluralelement.id()) is not None:
				obj = getattr(obj,pluralelement.id())
				iid = list(self.xmlref.keys())[list(self.xmlref.values()).index(obj)]
			else:
				obj = _model(obj).create(pluralelement.id()).pyxb()
				iid = list(self.xmlref.keys())[list(self.xmlref.values()).index(obj)]
			self.see(iid)
			self.update()
		if not hasattr(element.elementBinding().typeDefinition(), 'SHORT_NAME'):
			# do not need to set a short name on container, just add it
			newobj = _model(obj).create(name)
			ny = self.insert(iid, "end", text=newobj.name(), values=('', newobj.type_name()), tags=('container',))
			self.see(ny)
			self.update()
			self.xmlref[ny] = newobj.pyxb()
		else:
			ny = self.insert(iid, "end", text=name, values=('', element.elementBinding().typeDefinition().__name__), tags=('container',))
			self.see(ny)
			self.update()
			w = self.edit_property(_model(obj),name,ny,element.id(),AUTOSAR.IDENTIFIER,'#0')
			w.add_container = True

	def on_show_ref(self, obj):
		wind = PopupWindow (self, (self.winfo_pointerx()-40, self.winfo_pointery()-40))
		ref = AutosarTree(wind, obj.dest(), openDepth=-1)
		ref.column("#0", width=300)
		ref.pack()

	def show_help (self, iid):
		#self.wind = PopupWindow ((self.winfo_rootx (), self.winfo_rooty () + self.winfo_height () + 20), "This is some additional information.")
		obj = _model(self.xmlref[iid])
		showtext = 'Element name: ' + self.item(iid,option='text')
		showtext += '\n\nFull Path: ' + obj.abspath()
		if obj.pyxb()._location() is None:
			showtext += '\n\nSource files:\n\t' + '\n\t'.join(obj.pyxb()._file)
		else:
			showtext += f'\n\nSource file: {obj.pyxb()._location().locationBase}[{obj.pyxb()._location().lineNumber},{obj.pyxb()._location().columnNumber}]'
		showtext += '\n\nObject type: ' + obj.pyxb()._diagnosticName()
		if obj.pyxb().__doc__ is not None:
			showtext += '\n\nObject type info:\n' + obj.pyxb().__doc__
		if 'DEST' in obj.pyxb()._AttributeMap:
			showtext += '\n\nValid destinations:\n\t' + '\n\t'.join(obj.pyxb()._AttributeMap['DEST'].dataType().values())
		
		wind = PopupWindow (self, (self.winfo_pointerx()-40, self.winfo_pointery()-40))
		tk.Label (wind, text = showtext, bg = "light yellow", relief = "ridge", borderwidth = 3, wraplength = 600, justify = "left").grid ()
		
	def edit_property(self, obj,name,iid,value,obj_type, column):
		# can get data element type for simple elements from: xml._element().typeDefinition()
		if obj_type._ContentTypeTag is obj_type._CT_MIXED:
			w=tk.Entry(self)
			w.insert(0, value)
		elif issubclass(obj_type._TypeDefinition, pyxb.binding.basis.enumeration_mixin): 
			w=ttk.Combobox(self, values=obj_type._TypeDefinition.values(), state="readonly")
			w.set(value)
			w.bind('<<ComboboxSelected>>', self.on_closeedit)
		elif issubclass(obj_type._TypeDefinition, AUTOSAR.BOOLEAN__SIMPLE): 
			w=ttk.Combobox(self, values=['true','false'], state="readonly")
			if value.lower() in ['0','false']:
				w.set('false')
			else:
				w.set('true')
			w.bind('<<ComboboxSelected>>', self.on_closeedit)
		elif issubclass(obj_type._TypeDefinition, AUTOSAR.REF__SIMPLE):
			values = []
			for t in _model(obj_type).dest_types():
				for dest in AutoMAT.typedictionary[t]:
					values.append(_model(dest).abspath())
			w=ttk.Combobox(self, values=values)
			w.set(value)
			w.bind('<<ComboboxSelected>>', self.on_closeedit)
		else:
			w=tk.Entry(self)
			w.insert(0, value)

		w.bind("<MouseWheel>", lambda e : 'break')
		w.obj = obj
		w.name = name
		w.iid = iid
		w.column = column
		#todoensure that line is visible
		x,y,width,height=self.bbox(iid, column)
		w.place(x=x, y=y, width=width, height=height)
		w.focus_set()
		w.bind('<Escape>', self.on_closeedit)
		w.bind('<Return>', self.on_closeedit)
		#w.bind('<FocusOut>', self.on_closeedit)
		w.bind('<Double-Button-1>', self.on_closeedit)
		w.grab_set()
		return w
		#event.widget.obj._element().compatibleValue('1.2')

	def on_double_click(self,event):
		iid = self.identify_row(event.y)
		fiid = self.focus()
		if iid and iid == fiid:
			column = self.identify_column(event.x)
			if column == '#0':
				obj = self.xmlref[iid]
				if not hasattr(obj,'SHORT_NAME'):
					return
				self.edit_property(_model(obj),None,iid,obj.SHORT_NAME.value(),type(obj.SHORT_NAME),column)
				return 'break'
			elif column == '#1':
				obj = self.xmlref[iid]
				if obj._ContentTypeTag is obj._CT_ELEMENT_ONLY:
					return
				self.edit_property(_model(obj),None,iid,_model(obj).value(),type(obj),column)
				return 'break'
				
			#w.configure(bbox=lambda x=iid, y=column : self.bbox(x, y))
	def on_closeedit(self,event):
		#print(f'Selected value:{event.widget.get()}')
		if hasattr(event.widget, 'add_property'):
			# remove the line
			self.delete(event.widget.iid)
		elif hasattr(event.widget, 'add_container'):
			# remove the line
			self.delete(event.widget.iid)
			# ensure that element exists
		try:
			if event.type != tk.EventType.KeyPress or event.keysym != 'Escape':
				if event.widget.column == '#0':
					if event.widget.name is not None:
						event.widget.obj = event.widget.obj.create(event.widget.name,undo=undo,**{'SHORT_NAME':event.widget.get()})
						redo=[]
						#self.xmlref[event.widget.iid] = event.widget.obj.pyxb()
					else:
						event.widget.obj.set(SHORT_NAME=event.widget.get(),undo=undo)
						redo=[]
					#self.item(event.widget.iid , text=event.widget.obj.SHORT_NAME.value())
				elif event.widget.column == '#1':
					if event.widget.name is None:
						event.widget.obj.set(event.widget.get(), undo=undo)
						redo=[]
					else:
						event.widget.obj = event.widget.obj.create(event.widget.name, event.widget.get(), undo=undo)
						redo=[]
						#self.xmlref[event.widget.iid] = event.widget.obj.pyxb()
					#self.set(event.widget.iid,'value',event.widget.obj.value())
		except Exception as e:
			print(f'Selected value not accepted by validation of {event.widget.get()}. error:\n\t{e}')
		finally:
			event.widget.destroy()
		

window = tk.Tk()
try:

	tree = MainWindowTree(window)
	
	window.title('GoMAT: An AUTOSAR model viewer from AutoMAT')
	try:
		import base64
		imgicon = tk.PhotoImage(data=base64.b64decode(loggo))
		tree.pack()
		window.tk.call('wm', 'iconphoto', window._w, imgicon)
	except:pass		
	# Code to add widgets will go here...
	window.mainloop()
finally:
	window.quit()
