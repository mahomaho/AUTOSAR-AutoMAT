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
from _collections import defaultdict
try:
    import tkinter as tk #python3
    from tkinter import ttk
except ImportError:
    import Tkinter as tk #python2
    import ttk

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
		
	def nodeadder(self,parent,asr,openDepth):
		if openDepth == 0:
			openExpanded = False
		else:
			openExpanded = True
			openDepth -= 1
		numRows=0
		if isinstance(asr, model_container):
			if isinstance(asr, model_mixed):
				ny=self.insert(parent, "end", open=openExpanded, text=asr.type_name(), iid=hash(asr), values=(asr.value, asr.type_name()), tags=('parameter',))
			elif isinstance(asr, model_namedcontainer):
				ny=self.insert(parent, "end", open=openExpanded, text=asr.name(), iid=hash(asr), values=('', asr.type_name()), tags=('container',))
			else:
				ny=self.insert(parent, "end", open=openExpanded, text=asr.type_name(), iid=hash(asr), values=('', asr.type_name()), tags=('container',))
		elif asr.type_name() == 'SHORT_NAME':
			return numRows
		else:
			ny=self.insert(parent, "end", open=openExpanded, text=asr.type_name(), iid=hash(asr),values=(asr.value.default(''), asr.type_name()), tags=('parameter',))
		numRows += 1
		self.xmlref[ny] = asr
		if isinstance(asr,model_container):
			for sibling in asr.siblings():
				numRows += self.nodeadder(ny,sibling,openDepth)
		return numRows

	def on_deletecb(self, xml):
		if xml.type_name()=='SHORT_NAME':
			return
		iid=str(hash(xml))
		parent = hash(xml.enclosing_container())
		del self.xmlref[iid]
		self.delete(iid)
		#self.deltree(iid)
		self.see(parent)
	
	def on_setcb(self, xml):
		if xml.type_name()=='SHORT_NAME':
			iid=hash(xml.enclosing_container())
			self.item(iid,text=xml.value)
		else:
			iid=hash(xml)
			values=self.item(iid)['values']
			values[0]=xml.value.default('')
			self.item(iid,values=values)
		#self.see(iid)
		#self.update()
		self.focus(iid)
		#self.selection_set(iid)

	def on_createcb(self, xml):
		typename=xml.type_name()
		if typename == 'SHORT_NAME':
			return
		else:
			iid=hash(xml)
			parentxml=xml.enclosing_container()
			iidparent=hash(parentxml)
			self.nodeadder(iidparent, xml, 1)
			index=parentxml.siblings().index(xml)
			self.move(iid,iidparent,index)
			self.see(iid)
			self.focus(iid)
			self.selection_set(iid)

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
		
		numRows = self.nodeadder('',model, openDepth)
		self.item(self.identify_row(0), open=True)
		self['height']=min(numRows,30)

		
		self.tag_configure('container', background='#F0F0F0')
		self.tag_configure('parameter', background='#DFDFDF', font=('Calibri', 10,'bold'))
		self.tag_configure('readonly', foreground='dim grey')
		#self.tag_configure('', foreground='black')
		
		self.bind('<Triple-Button-1>', self.on_expand_subtree)		
		
class MainWindowTree(AutosarTree):
	popup_menu = None

	def quit(self):
		while self.on_deletecb in AutoMAT.delete_callbacks: AutoMAT.delete_callbacks.remove(self.on_deletecb)
		while self.on_createcb in AutoMAT.create_callbacks: AutoMAT.create_callbacks.remove(self.on_createcb)
		while self.on_setcb in AutoMAT.set_callbacks: AutoMAT.set_callbacks.remove(self.on_setcb)
		self._root().destroy()
		
	def __init__(self, parent, *args, **kwargs):
		AutoMAT.delete_callbacks.append(self.on_deletecb)
		AutoMAT.create_callbacks.append(self.on_createcb)
		AutoMAT.set_callbacks.append(self.on_setcb)
		parent.protocol("WM_DELETE_WINDOW", self.quit)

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
			obj = self.xmlref[iid]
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
	
	def on_view_in_UltiMAT(self,obj):
		from importlib.machinery import SourceFileLoader
		UltiMAT = SourceFileLoader('UltiMAT', 'UltiMAT.py').load_module()
		#wind = PopupWindow (self, (self.winfo_pointerx()-40, self.winfo_pointery()-40))
		wind=tk.Toplevel(self)
		ref = UltiMAT.MainWindowConfigTree(wind, obj)

	def on_right_click(self, event):
		"""action in event of button 3 on tree view"""
		# select row under mouse
		iid = self.identify_row(event.y)
		fiid = self.focus()
		if iid and iid == fiid:
			# mouse pointer over item
			obj = self.xmlref[iid]

			popup_menu = tk.Menu(self, tearoff=0)
			popup_menu.add_command(label="Info", command=lambda : self.show_help(obj))
			if hasattr(obj,'DEFINITION_REF'): 
				popup_menu.add_command(label="view in UltiMAT", command=lambda : self.on_view_in_UltiMAT(obj))
			add_menu = tk.Menu(self, tearoff=0)
			for e in obj._xml_type()._ElementMap.values():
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
				if not e.isPlural() and e.id() in obj.__dir__():
					# already 
					continue
				elif e.elementBinding().typeDefinition()._ContentTypeTag == 'ELEMENT_ONLY':
					add_menu.add_command(label=e.id(), command=lambda id=iid, el=e: self.on_add_container(id, el, None))
				else:
					add_menu.add_command(label=e.id(), command=lambda id=iid, el=e: self.on_add_property(id, el))
			if add_menu.index(0) is not None:
				popup_menu.add_cascade(label="add", menu=add_menu)
			popup_menu.add_command(label="delete", command=lambda id=iid: self.on_delete(id))

			if hasattr(obj, 'dest') and not obj.dest.isNone():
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
		obj.edit(undo=undo).delete()
		redo=[]
	def on_add_property(self,iid,element):
		obj = self.xmlref[iid]
		name = element.id()
		editor=obj.edit(undo=undo)
		getattr(editor, name).value=obj.default_val(name)

	def on_add_container(self,iid,element,pluralelement):
		obj = self.xmlref[iid]
		name = element.id()
		editor=obj.edit(undo=undo)
		if pluralelement is not None:
			editor=getattr(editor,pluralelement.id())()
		if not hasattr(element.elementBinding().typeDefinition(), 'SHORT_NAME'):
			# do not need to set a short name on container, just add it
			getattr(editor, name).type()
			redo=[]
		else:
			parent=obj
			while not isinstance(parent, model_namedcontainer):
				parent=parent.enclosing_container()
			shortname=name
			if shortname in parent.__dir__():
				idx=0
				while shortname+str(idx) in parent.__dir__():idx+=1
				shortname+=str(idx)
			getattr(editor, name)[shortname]
			redo=[]

	def on_show_ref(self, obj):
		wind = PopupWindow (self, (self.winfo_pointerx()-40, self.winfo_pointery()-40))
		ref = AutosarTree(wind, obj.dest, openDepth=-1)
		ref.column("#0", width=300)
		ref.pack()

	def show_help (self, obj):
		#self.wind = PopupWindow ((self.winfo_rootx (), self.winfo_rooty () + self.winfo_height () + 20), "This is some additional information.")
		try:
			showtext = 'Element name: ' + obj.name()
		except:
			showtext=''
		showtext += '\n\nFull Path: ' + obj.abspath()
		showtext += '\n\nSource files:'
		for fileInfo, content in obj._content.items():
			location=content.value._location()
			if location is None:
				showtext += '\n\t' + fileInfo.__str__()
			else:
				showtext += f'\n\t{location.locationBase}[{location.lineNumber},{location.columnNumber}]'
		element=ModelList(obj.enclosing_container()._content.values().__iter__().__next__().value._ElementMap.values()).next(lambda e:e.id() == obj.type_name())
		showtext += '\n\nElement details:\n' + element._description() 
		showtext += '\n\nObject type: ' + obj.type_name()
		if obj._xml_type().__doc__ is not None:
			showtext += '\nObject type info:\n' + obj._xml_type().__doc__
		if 'DEST' in obj._xml_type()._AttributeMap:
			showtext += '\n\nValid destinations:\n\t' + '\n\t'.join(obj._xml_type()._AttributeMap['DEST'].dataType().values())
		
		wind = PopupWindow (self, (self.winfo_pointerx()-40, self.winfo_pointery()-40))
		tk.Label (wind, text = showtext, bg = "light yellow", relief = "ridge", borderwidth = 3, wraplength = 600, justify = "left").grid ()
		
	def edit_property(self,obj,value,column):
		# can get data element type for simple elements from: xml._element().typeDefinition()
		iid=hash(obj)
		if isinstance(obj,model_mixed):
			w=tk.Entry(self)
			w.insert(0, value)
		elif isinstance(obj,model_enum): 
			w=ttk.Combobox(self, values=list(obj.values()), state="readonly")
			w.set(value)
			w.bind('<<ComboboxSelected>>', self.on_closeedit)
		elif isinstance(obj,model_boolean): 
			w=ttk.Combobox(self, values=['True','False'], state="readonly")
			if obj.value == False:
				w.set('False')
			else:
				w.set('True')
			w.bind('<<ComboboxSelected>>', self.on_closeedit)
		elif isinstance(obj,model_ref):
			values = []
			w=ttk.Combobox(self, values=list(obj.values().abspath()))
			w.set(value)
			w.bind('<<ComboboxSelected>>', self.on_closeedit)
		else:
			class EntryWidget(tk.Entry):
				obj=None
				def validate(self, action, index, value_if_allowed, prior_value, text, validation_type, trigger_type, widget_name):
					if value_if_allowed:
						try:
							if not isinstance(self.obj, model_mixed):
								self.obj._content.values().__iter__().__next__().elementDeclaration.elementBinding().compatibleValue(value_if_allowed)
							return True
						except Exception as e:
							return False
						#self.obj.
					return True
				def __init__(self,val,obj):
					self.obj=obj
					vcmd = (val.register(self.validate), '%d', '%i', '%P', '%s', '%S', '%v', '%V', '%W')
					tk.Entry.__init__(self,val, validate = 'key', validatecommand = vcmd)
			w=EntryWidget(self,obj)
			w.insert(0, value)

		w.bind("<MouseWheel>", lambda e : 'break')
		w.obj = obj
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
				if not isinstance(obj,model_namedcontainer):
					return
				self.edit_property(obj,obj.SHORT_NAME.value,column)
				return 'break'
			elif column == '#1':
				obj = self.xmlref[iid]
				if not isinstance(obj,modelbase_value):
					return
				self.edit_property(obj,obj.value,column)
				return 'break'
				
			#w.configure(bbox=lambda x=iid, y=column : self.bbox(x, y))
	def on_closeedit(self,event):
		try:
			if event.type == tk.EventType.KeyPress and event.keysym == 'Escape':
				raise Exception()
			if type(event.widget.obj) is model_namedcontainer:
				setattr(event.widget.obj.SHORT_NAME.edit(undo=undo),'undo',event.widget.get())
				redo=[]
			else:
				setattr(event.widget.obj.edit(undo=undo),'value',event.widget.get())
				redo=[]
		except ValueError as e:
			print(f'Selected value not accepted by validation of {event.widget.get()}. error:\n\t{str(e)}')
		finally:
			event.widget.destroy()

class ModelParamsTree(ttk.Treeview):
	scroll_y = None
	scroll_x = None
	frame=None
	parents=None
	pending_update=False
	
	def pack(self, *args, **kwargs):
		self.frame.pack(*args, **kwargs)

	def nodeadder(self,parents):
		if isinstance(parents[0].config(),model_namedcontainer):
			self.insert('', "end", open=True, text='SHORT_NAME', values=list(parents.name()), tags=('param',))
		siblings=list(parent.siblings() for parent in parents)
		for sname in parents[0].sibling_type_names().sort(lambda e:e):
			stype=getattr(parents[0].definition(),sname)
			if not stype.type_name().endswith('PARAM_DEF') and not stype.type_name().endswith('_REFERENCE_DEF'):
				continue
			uppermult=parents[0].upperMultiplicity(sname)
			params=list(s.select(lambda e:e.type_name()==sname).value for s in siblings)
			if uppermult > 1:
				#loopcnt=max((len(p) for p in params))
				iid=self.insert('', "end", open=True, text=sname+'s', values=('',), tags=('group',))
				for sibling in itertools.zip_longest(*params, fillvalue='-'):
					self.insert(iid, "end", open=True, text=sname, values=sibling, tags=('param',))
			else:
				self.insert('', "end", open=True, text=sname, values=list(p[0].default('-') for p in params), tags=('param',))

	def on_closeedit(self,event):
		try:
			if event.type == tk.EventType.KeyPress and event.keysym == 'Escape':
				pass
			else:
				if event.widget.typename=='SHORT_NAME':
					self.parents[event.widget.column-1].edit(undo=undo).rename(event.widget.get())
				else:
					if event.widget.column==0:
						cols=range(0,len(self.parents))
					else:
						cols=range(event.widget.column-1,event.widget.column)
					if issubclass(self.parents[0].type(event.widget.typename),model_conf_parambase):
						if event.widget.index is not None:
							for col in cols:
								getattr(self.parents[col].edit(undo=undo),event.widget.typename)[event.widget.index].value=event.widget.element_type._string2value(event.widget.get())
						else:
							for col in cols:
								getattr(self.parents[col].edit(undo=undo),event.widget.typename).value=event.widget.element_type._string2value(event.widget.get())
					else:
						if event.widget.index is not None:
							for col in cols:
								getattr(self.parents[col].edit(undo=undo),event.widget.typename)[event.widget.index].dest=event.widget.element_type._string2value(event.widget.get())
						else:
							for col in cols:
								getattr(self.parents[col].edit(undo=undo),event.widget.typename).dest=event.widget.element_type._string2value(event.widget.get())
				redo=[]
		except ValueError as e:
			print(f'Selected value not accepted by validation of {event.widget.get()}. error:\n\t{e}')
		finally:
			event.widget.destroy()
			self.w=None
		
	def on_double_click(self,event):
		iid = self.identify_row(event.y)
		fiid = self.focus()
		if not iid or iid != fiid:
			return
		column = int(self.identify_column(event.x)[1:])
		typename=self.item(iid,'text')
		index=None
		if typename=='SHORT_NAME':
			if column==0:
				return
			w=tk.Entry(self)
			w.insert(0,self.parents[0].name())
		else:
			if not hasattr(self.parents[0],typename):
				# this is the group line for upper mult > 1 parameters, create new object, remove the plural s
				typename=typename[:-1]
				element_type=self.parents[0].type(typename)
				if len(self.get_children(iid)) >= element_type.upperMultiplicity():
					return
				oldval=element_type.default_val()
				index=-1
			else:
				element_type=self.parents[0].type(typename)
				if element_type.upperMultiplicity() > 1:
					index=self.index(iid)
					oldval=element_type.default_val() if column == 0 else getattr(self.parents[column-1],typename)[index].value.default('')
				else:
					oldval=element_type.default_val() if column == 0 else getattr(self.parents[column-1],typename).value.default('')
			if issubclass(element_type,model_conf_ECUC_ENUMERATION_PARAM_DEF):
				literals=getattr(self.parents[0].definition(),typename).LITERALS.ECUC_ENUMERATION_LITERAL_DEF.name()
				w=ttk.Combobox(self, values=list(literals), state="readonly")
				w.set(oldval)
				w.bind('<<ComboboxSelected>>', self.on_closeedit)
			elif issubclass(element_type,model_conf_ECUC_BOOLEAN_PARAM_DEF): 
				w=ttk.Combobox(self, values=['True','False'], state="readonly")
				w.set(oldval)
				w.bind('<<ComboboxSelected>>', self.on_closeedit)
			#elif issubclass(element_type,model_conf_ECUC_INSTANCE_REFERENCE_DEF):
			#	literals=getattr(self.parents[0].definition(),typename).ecuc.values()
			#	w=ttk.Combobox(self, values=list(literals), state="readonly")
			#	w.set(oldval)
			#	w.bind('<<ComboboxSelected>>', self.on_closeedit)
			elif issubclass(element_type,model_conf_referencebase):
				literals=getattr(self.parents[0].definition(),typename).ecuc.values()
				w=ttk.Combobox(self, values=list(literals.abspath()), state="readonly")
				if isinstance(oldval,str):
					w.set(oldval)
				else:
					w.set(oldval.abspath())
				w.bind('<<ComboboxSelected>>', self.on_closeedit)
			else:
				class EntryWidget(tk.Entry):
					def validate(self, action, index, value_if_allowed, prior_value, text, validation_type, trigger_type, widget_name):
						if value_if_allowed:
							try:
								self.element_type._string2value(value_if_allowed)
								return True
							except Exception as e:
								return False
							#self.obj.
						return True
					def __init__(self,val):
						vcmd = (val.register(self.validate), '%d', '%i', '%P', '%s', '%S', '%v', '%V', '%W')
						tk.Entry.__init__(self,val, validate = 'key', validatecommand = vcmd)
				w=EntryWidget(self)
				w.insert(0, oldval)
			w.element_type=element_type

		w.typename=typename
		w.index=index
		w.column=column
		w.bind("<MouseWheel>", lambda e : 'break')
		w.iid=iid
		#todoensure that line is visible
		if column==0:
			x,y,width,height=self.bbox(iid)
			x0,y0,width0,height0=self.bbox(iid,'#0')
			x+=width0
			width-=width0
			width=min(width,self.winfo_width()-x)
		else:
			x,y,width,height=self.bbox(iid, f'#{column}')
		w.place(x=x, y=y, width=width, height=height)
		self.w=w
		w.grab_set()
		w.update()
		w.focus()
		w.bind('<Escape>', self.on_closeedit)
		w.bind('<Return>', self.on_closeedit)
		#w.bind('<FocusOut>', self.on_closeedit)
		w.bind('<Double-Button-1>', self.on_closeedit)
		#w.grab_set()
		return 'break'
		#event.widget.obj._element().compatibleValue('1.2')
		
	def on_resize(self,event):
		if self.w is None:
			return
		self.update()
		if self.w.column==0:
			x,y,width,height=self.bbox(self.w.iid)
			x0,y0,width0,height0=self.bbox(self.w.iid,'#0')
			x+=width0
			width-=width0
			width=min(width,self.winfo_width()-x)
		else:
			x,y,width,height=self.bbox(self.iid, f'#{self.w.column}')
		self.w.place(x=x, y=y, width=width, height=height)		

	def on_deletecb(self, xml):
		if not self.pending_update:
			self.pending_update=True
			self.after_idle(self.update_content)
	
	def on_setcb(self, xml):
		if not self.pending_update:
			self.pending_update=True
			self.after_idle(self.update_content)

	def on_createcb(self, xml):
		if not self.pending_update:
			self.pending_update=True
			self.after_idle(self.update_content)
		
	def on_click_heading(self,column):
		pass

	def update_content(self):
		# remove old content
		self.pending_update=False
		children=self.get_children('')
		for child in children:
			self.delete(child)
		for idx,name in enumerate(self.parents.name()):
			self.heading('#'+str(idx+1), text=name,anchor=tk.W,command=lambda: self.on_click_heading(name))
		self.nodeadder(self.parents)
		
	def set_container(self, container):
		self.parents=container
		self.frame.pack_propagate(0)
		self.heading("#0",text=container[0].type_name())
		self["columns"]=tuple(container.name())
		self.column("#0", width=300, minwidth=20)
		self.update_content()
		for name in container.name():
			self.column(name, minwidth=20)
		
	def on_right_click(self, event):
		"""action in event of button 3 on tree view"""
		# select row under mouse
		iid = self.identify_row(event.y)
		fiid = self.focus()
		if iid and iid == fiid:
			# mouse pointer over item
			column = 1 if len(self.parents)==1 else int(self.identify_column(event.x)[1:])
			typename=self.item(iid,'text')
			if typename=='SHORT_NAME':
				return
			element_type=self.parents[0].type(typename)

			popup_menu = tk.Menu(self, tearoff=0)
			if element_type.upperMultiplicity() > 1:
				index=self.index(iid)
				if column==0:
					conf=ModelList(getattr(x,typename)[index] for x in self.parents)
				else:
					conf=getattr(self.parents[column-1],typename)[index]
			else:
				if column==0:
					conf=ModelList(getattr(x,typename) for x in self.parents)
				else:
					conf=getattr(self.parents[column-1],typename)
			if column!=0:
				popup_menu.add_command(label="Info", command=lambda : self.show_help(element_type,conf))
			#if element_type.lowerMultiplicity() < 
			popup_menu.add_command(label="delete", command=lambda id=iid: self.on_delete(conf))

			if column!=0 and isinstance(conf, model_conf_referencebase) and not conf.dest.isNone():
				popup_menu.add_command(label="Show reference", command=lambda o=conf: self.on_show_ref(conf))
			
			if len(undo) > 0:
				popup_menu.add_command(label="undo", command=on_undo)
			if len(redo) > 0:
				popup_menu.add_command(label="redo", command=on_redo)
				
			popup_menu.tk_popup(event.x_root, event.y_root, 0)

	def on_show_ref(self, conf):
		print('todo')
		#wind = PopupWindow (self, (self.winfo_pointerx()-40, self.winfo_pointery()-40))
		#ref = BswConfigTree(wind, obj.dest, openDepth=-1)
		#ref.column("#0", width=300)
		#ref.pack()

	def on_delete(self,conf):
		conf.edit(undo=undo).delete()
		redo=[]

	def show_help (self, element_type, obj):
		#self.wind = PopupWindow ((self.winfo_rootx (), self.winfo_rooty () + self.winfo_height () + 20), "This is some additional information.")
		showtext=''
		if not obj.isNone():
			showtext += f'''Element name: {obj.name()}
Full Path: {obj.abspath()}

Source files:'''
			for fileInfo, content in obj.config()._content.items():
				location=content.value._location()
				if location is None:
					showtext += '\n\t' + fileInfo.__str__()
				else:
					showtext += f'\n\t{location.locationBase}[{location.lineNumber},{location.columnNumber}]'
			showtext+='\n\n'
		showtext += f'''Object type: {element_type.type_name()}
Full Path: {element_type.definition().abspath()}
multiplicity: from {element_type.lowerMultiplicity()} to {element_type.upperMultiplicity()}'''
		try:
			if issubclass(element_type, model_conf_parambase):
				if not element_type.default_val().isNone():
					showtext += f'\nDefault val: {element_type.default_val()}'
			if issubclass(element_type, model_conf_ECUC_FLOAT_PARAM_DEF):
				if not element_type.min().isNone():
					showtext += f'\nmin: {element_type.min()}'
				if not element_type.max().isNone():
					showtext += f'\nmax: {element_type.max()}'
		except:
			pass
		showtext += '\n\nObject type info:\n' + element_type.__doc__
			
		#if 'DEST' in obj._xml_type()._AttributeMap:
		#	showtext += '\n\nValid destinations:\n\t' + '\n\t'.join(obj._xml_type()._AttributeMap['DEST'].dataType().values())
		
		wind = PopupWindow (self, (self.winfo_pointerx()-40, self.winfo_pointery()-40))
		tk.Label (wind, text = showtext, bg = "light yellow", relief = "ridge", borderwidth = 3, wraplength = 600, justify = "left").grid ()
		

	def __init__(self, parent, **kwargs):
		self.frame=ttk.Frame(parent, **kwargs)
		ttk.Treeview.__init__(self, self.frame, **kwargs)
		
		self.heading("#0",text="Parameter",anchor=tk.W)
		self['height']=10

		self.tag_configure('unset', foreground='dim grey')
		#self.tag_configure('', foreground='black')
		self.tag_configure('param', background='#d0ffd0', font=('Calibri', 10,'bold'))
		self.tag_configure('group', font=('Calibri', 10,'italic'))

		self.bind("<Double-Button-1>", self.on_double_click)
		self.bind("<ButtonRelease-3>", self.on_right_click)		
		self.bind("<Configure>", self.on_resize)
		self.w=None

		scroll_y = tk.Scrollbar(self.frame, orient="vertical", command=self.yview)
		self.configure(yscrollcommand=scroll_y.set)
		
		scroll_x = tk.Scrollbar(self.frame, orient="horizontal", command=self.xview)
		self.configure(xscrollcommand=scroll_x.set)
		scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
		scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
		ttk.Treeview.pack(self,side=tk.LEFT,fill=tk.BOTH, expand=1)
		
class MainWindowTree_():
	_modelTree=None
	_modelParamsTree=None
	_separator=None
	_selectiontype=''
	_rootelement=None
	_master=None
	
	def on_deletecb(self, xml):
		self._modelTree.on_deletecb(xml)
		self._modelParamsTree.on_deletecb(xml)
	
	def on_save(self):
		#self._master.config(cursor="wait")
		#self._master.update()
		self._rootelement.edit().save()
		#self._master.config(cursor="")

	def on_setcb(self, xml):
		self._modelTree.on_setcb(xml)
		self._modelParamsTree.on_setcb(xml)

	def on_createcb(self, xml):
		self._modelTree.on_createcb(xml)
		self._modelParamsTree.on_createcb(xml)
		
	def on_selectcb(self,event):
		selection=self._modelTree.selection()
		conf=ModelList(self._modelTree.xmlref[sel] for sel in selection).conf()
		selectiontype=conf[0].type_name()
		for c in conf[1:]:
			if c.type_name() != selectiontype:
				# different types selexted, change back to previous selection
				selectiontype=self._selectiontype
				newselection=[]
				newconf=ModelList()
				for sel,c in zip(selection,conf):
					if c.type_name() == selectiontype:
						newselection.append(sel)
						newconf.append(c)
				conf=newconf
				self._modelTree.selection_set(newselection)
				break
		self._selectiontype=selectiontype
		self._modelParamsTree.set_container(conf)
	
	def on_separator_pressed(self,event):
		#print(f'[{event.x},{event.y}]\n')
		if event.y != 0:
			newh=event.y_root - self._modelTree.winfo_rooty()
			oldh=self._modelTree.frame.winfo_height()
			#self._modelTree.frame.configure(height=self._modelTree.frame.winfo_height()+event.y,width=self._modelTree.frame.winfo_width())
			self._modelTree.frame.configure(height=newh,width=self._modelTree.frame.winfo_width())
			self._modelTree.frame.pack_propagate(0)
			self._modelParamsTree.frame.configure(height=self._modelParamsTree.frame.winfo_height()-newh+oldh)
			self._modelParamsTree.frame.pack_propagate(0)
		
	def quit(self,master):
		while self.on_deletecb in AutoMAT.delete_callbacks: AutoMAT.delete_callbacks.remove(self.on_deletecb)
		while self.on_createcb in AutoMAT.create_callbacks: AutoMAT.create_callbacks.remove(self.on_createcb)
		while self.on_setcb in AutoMAT.set_callbacks: AutoMAT.set_callbacks.remove(self.on_setcb)
		master.destroy()
		
	def __init__(self, master, path):
		self._master=master
		self._rootelement=path
		
		AutoMAT.delete_callbacks.append(self.on_deletecb)
		AutoMAT.create_callbacks.append(self.on_createcb)
		AutoMAT.set_callbacks.append(self.on_setcb)
		master.protocol("WM_DELETE_WINDOW", lambda : self.quit(master))
		
		menubar = tk.Menu(master)
		filemenu = tk.Menu(menubar, tearoff=0)
		#filemenu.add_command(label="New", command=donothing)
		#filemenu.add_command(label="Open", command=donothing)
		filemenu.add_command(label="Save", command=self.on_save)
		filemenu.add_separator()
		filemenu.add_command(label="Exit", command=master.quit)
		menubar.add_cascade(label="File", menu=filemenu)
		master.config(menu=menubar)

		style = ttk.Style()
		style.configure("mystyle.Treeview", highlightthickness=0, bd=0, font=('Calibri', 11)) # Modify the font of the body
		style.configure("mystyle.Treeview.Heading", font=('Calibri', 13,'bold')) # Modify the font of the headings
		style.layout("mystyle.Treeview", [('mystyle.Treeview.treearea', {'sticky': 'nsew'})]) # Remove the borders
		
		self._modelTree=AutosarTree(master, path, openDepth=2, style="mystyle.Treeview", height=30)
		self._separator=ttk.Separator(master,orient='horizontal',cursor='size_ns')
		self._separator.bind("<B1-Motion>", self.on_separator_pressed)

		
		style.configure("myconfstyle.Treeview", highlightthickness=0, bd=0, font=('Calibri', 11)) # Modify the font of the body
		style.configure("myconfstyle.Treeview.Heading", font=('Calibri', 9,'bold')) # Modify the font of the headings
		style.layout("myconfstyle.Treeview", [('myconfstyle.Treeview.treearea', {'sticky': 'nsew'})]) # Remove the borders
		self._modelParamsTree=AutosarParamsTree(master, style="myconfstyle.Treeview")

		self._modelTree.bind("<<TreeviewSelect>>", self.on_selectcb)
		
		self._modelTree.pack(fill=tk.BOTH,expand=1)
		self._separator.pack(fill=tk.BOTH)
		self._modelParamsTree.pack(fill=tk.BOTH,expand=1)
		master.title('UltiMAT: A AUTOSAR BSW Configuration viewer from AutoMAT')
		try:
			import base64
			_imgicon = tk.PhotoImage(data=base64.b64decode(loggo))
			master.tk.call('wm', 'iconphoto', master._w, _imgicon)
		except:pass		



def main(argv):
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
