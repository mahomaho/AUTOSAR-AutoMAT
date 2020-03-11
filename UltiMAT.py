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
import argparse
import itertools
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

def on_undo():
	if len(undo) > 0:
		u = undo.pop()
		u.redo(undo=redo)
def on_redo():
	if len(redo) > 0:
		u = redo.pop()
		u.redo(undo=undo)

class BswConfigTree(ttk.Treeview):
	popup_menu = None
	scroll_y = None
	xmlref = None
	frame=None
	
	def exand_row(self, item, expand=1):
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
		if hasattr(asr, 'DEFINITION_REF') and not asr.DEFINITION_REF.dest.isNone():
			conf = asr.conf()
			ref=conf.definition()
			if isinstance(asr,model_namedcontainer):
				try:
					s = conf.SymbolicName()
					ny = self.insert(parent, "end", open=openExpanded, iid=hash(asr), text=s[0]+':'+s[1], values=(ref.abspath(),), tags=('conf_cont',))
				except:
					ny = self.insert(parent, "end", open=openExpanded, iid=hash(asr), text=asr.name(), values=(ref.abspath(),), tags=('conf_cont',))
				self.xmlref[ny] = asr
				numRows += 1
			else:
				return numRows
			sortedbytypename=defaultdict(ModelList)
			for sibling in conf.siblings():
				sortedbytypename[sibling.type_name()].append(sibling)
			#sortedbytypename=list(sortedbytypename.items())
			#sortedbytypename.sort(key=lambda e:e[0])
			for type_name in conf.sibling_type_names().sort(lambda e:e):
				l=sortedbytypename[str(type_name)]
#			for type_name,l in sortedbytypename:
				if issubclass(conf.type(type_name),modelbase_conf_containerbase):
					if conf.upperMultiplicity(type_name) > 1:
						nygroup = self.insert(ny, "end", open=openExpanded,iid=hash(asr)+hash(type_name), text=str(type_name)+'s', tags=('conf_cont','conf_group'))
						for s in l.sort(lambda e:e.name()):
							numRows += self.nodeadder(nygroup,s.config(),openDepth)
					else:
						numRows += self.nodeadder(ny,l[0].config(),openDepth)
		return numRows

	def on_deletecb(self, xml):
		iid=str(hash(xml))
		if not self.exists(iid):
			return
		parent = hash(xml.enclosing_container())
		del self.xmlref[iid]
		self.delete(iid)
		self.see(parent)
	
	def on_setcb(self, xml):
		if xml.type_name()=='':
			iid=hash(xml.enclosing_container())
			self.item(iid,text=xml.value)
		else:
			iid=hash(xml)
			if not self.exists(iid):
				return
			values=self.item(iid)['values']
			values[0]=xml.value.default('')
			self.item(iid,values=values)
		self.see(iid)
		#self.update()
		#self.focus(iid)
		#self.selection_set(iid)

	def on_createcb(self, xml):
		typename=xml.type_name()
		if typename == 'SHORT_NAME':
			return
		elif typename == 'DEFINITION_REF':
			xml=xml.enclosing_container()
		elif hasattr(xml.enclosing_container(),'DEFINITION_REF'):
			# this container is not modelled in conf
			return
		if hasattr(xml,'DEFINITION_REF'):
			if xml.DEFINITION_REF.dest.isNone():
				return
			conf=xml.conf()
			if isinstance(conf,AutoMAT.model_conf_parambase) or isinstance(conf,AutoMAT.model_conf_referencebase):
				return
			#parent=conf.parent()
			#iidparent=hash(parent)
			iidparent=hash(xml.parent())
			if not self.exists(iidparent):
				return
			if conf.upperMultiplicity() == 1:
				self.nodeadder(iidparent, xml, 1)
			else:
				iidgroup=iidparent+hash(conf.type_name())
				if not self.exists(iidgroup):
					self.insert(iidparent, "end", open=True,iid=iidgroup, text=conf.type_name()+'s', values=('', ''), tags=('conf_cont','conf_group'))
				self.nodeadder(iidgroup, xml, 1)
				iid=hash(xml)
				self.see(iid)
				#self.focus(iid)
				#self.selection_set(iid)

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
						obj = self._master.xmlref[iid]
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
							obj = self._master.xmlref[iid]
							if self._obj.pyxb()._parent.type_name() == obj.type_name() and self._obj.pyxb()._parent != obj:
								to = self._obj.copy_to(obj,undo=undo)
								#self._master.nodeadder(iid, to.name(), to.pyxb(), 0)
								redo=[]
								if((event.state & 4) == 0): # event number for control key
									self._master.on_delete(self._iid)
						self._master.config(cursor='')
					finally:
						self.destroy()
					
			wind = Move (self, obj, iid)
			ref = BswConfigTree(wind, obj, openDepth=-1)
			ref.column("#0", width=300)
			ref.pack()
			self.left_press_window = wind
		
	def pack(self, *args, **kwargs):
		self.frame.pack(*args,**kwargs)

	def on_right_click(self, event):
		"""action in event of button 3 on tree view"""
		# select row under mouse
		iid = self.identify_row(event.y)
		fiid = self.focus()
		if iid and iid == fiid:
			# mouse pointer over item
			obj = self.xmlref[iid]

			popup_menu = tk.Menu(self, tearoff=0)
			conf=obj.conf()
			popup_menu.add_command(label="Info", command=lambda : self.show_conf_help(conf))
			add_menu = tk.Menu(self, tearoff=0)
			for name in conf.sibling_type_names():
				if issubclass(conf.type(name),modelbase_conf_containerbase):
					uppermult=conf.upperMultiplicity(name)
					if uppermult > conf.count(name):
						add_menu.add_command(label=name, command=lambda c=conf,n=name: self.on_add_conf(c, n))
			if add_menu.index(0) is not None:
				popup_menu.add_cascade(label="add", menu=add_menu)
			popup_menu.add_command(label="delete", command=lambda id=iid: self.on_delete(id))

			if len(undo) > 0:
				popup_menu.add_command(label="undo", command=on_undo)
			if len(redo) > 0:
				popup_menu.add_command(label="redo", command=on_redo)
				
			popup_menu.tk_popup(event.x_root, event.y_root, 0)
	def on_delete(self,iid):
		obj = self.xmlref[iid]
		parent = obj._parent
		obj.edit(undo=undo).delete()
		redo=[]
	def on_add_conf(self,parent,name):
		edit=getattr(parent.edit(undo=undo),name)
		subtype=parent.type(name)
		parentconf=parent.config()
		if subtype.upperMultiplicity()==1:
			edit.__dir__()
		#if issubclass(subtype, modelbase_conf_containerbase):
		#if isinstance(edit,modeleditorlist_conf):
		else:
			shortname=name
			if shortname in parentconf.__dir__():
				idx=0
				while shortname+str(idx) in parentconf.__dir__():idx+=1
				shortname+=str(idx)
			edit[shortname]
# 		else:
# 			#todo not correct
# 			if isinstance(parent,model_conf_ECUC_REFERENCE_DEF):
# 				edit(parent.default_val(name),DEST=parent.dest_types()[0])
# 			else:
# 				edit(parent.default_val(name))

	def show_conf_help (self, obj):
		#self.wind = PopupWindow ((self.winfo_rootx (), self.winfo_rooty () + self.winfo_height () + 20), "This is some additional information.")
		showtext = 'Element name: ' + obj.name()
		showtext += '\n\nFull Path: ' + obj.abspath()
		showtext += '\n\nSource files:'
		for fileInfo, content in obj.config()._content.items():
			location=content.value._location()
			if location is None:
				showtext += '\n\t' + fileInfo.__str__()
			else:
				showtext += f'\n\t{location.locationBase}[{location.lineNumber},{location.columnNumber}]'
		_def=obj.definition()
		showtext += '\n\nObject type: ' + obj.type_name()
		if not _def.DESC.L_2[0].value.isNone():
			showtext += '\nObject type info:\n' + _def.DESC.L_2[0].value
		#if 'DEST' in obj._xml_type()._AttributeMap:
		#	showtext += '\n\nValid destinations:\n\t' + '\n\t'.join(obj._xml_type()._AttributeMap['DEST'].dataType().values())
		
		wind = PopupWindow (self, (self.winfo_pointerx()-40, self.winfo_pointery()-40))
		tk.Label (wind, text = showtext, bg = "light yellow", relief = "ridge", borderwidth = 3, wraplength = 600, justify = "left").grid ()
		
	def __init__(self, parent, rootelement, openDepth=1, **kwargs):
		
		self.xmlref = {}
		self.frame=ttk.Frame(parent, **kwargs)
		ttk.Treeview.__init__(self, self.frame, **kwargs)
		
		self["columns"]=("Type",)
		self.column("#0", width=500, minwidth=200)
		#self.column("value", width=300, minwidth=50)
		self.column("Type", width=700, minwidth=50)
		#self.column("file", width=600, minwidth=50, stretch=True)
		#self["displaycolumns"]=("value", "Type")
		
		self.heading("#0",text="Element",anchor=tk.W)
		#self.heading("value", text="value",anchor=tk.W, command=lambda c="value": self.on_click_heading(c, False))
		self.heading("Type", text="Type",anchor=tk.W)
		#self.heading("file", text="file",anchor=tk.W, command=lambda c="file": self.on_click_heading(c, False))
		
		numRows = self.nodeadder('',rootelement, openDepth)
		self.item(self.identify_row(0), open=True)
		self['height']=30#numRows

		self.tag_configure('readonly', foreground='dim grey')
		#self.tag_configure('', foreground='black')
		self.tag_configure('conf_cont', background='#e0ffe0')
		self.tag_configure('conf_param', background='#d0ffd0', font=('Calibri', 10,'bold'))
		self.tag_configure('conf_group', font=('Calibri', 10,'italic'))
		
		self.bind('<Triple-Button-1>', self.on_expand_subtree)		
		self.bind("<ButtonRelease-3>", self.on_right_click)
		self.bind("<Control-z>", lambda event: on_undo())
		self.bind("<Control-y>", lambda event: on_redo())
		self.bind("<Delete>", lambda event: self.on_delete(self.focus()))
		scroll_y = tk.Scrollbar(self.frame, orient="vertical", command=self.yview)
		self.configure(yscrollcommand=scroll_y.set)
		scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
		ttk.Treeview.pack(self,side=tk.LEFT,fill=tk.BOTH, expand=1)
		self.bind("<Button-1>", self.on_left_press)
		self.bind("<ButtonRelease-1>", self.on_left_release)
		
class BswConfigParamsTree(ttk.Treeview):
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
		
		#import tkinter.font
		#self.headingfont=tkinter.font.Font(parent,'Calibri')
		#self.headingfont.configure(size=9,weight='bold')
		#self.paramfont=tkinter.font.Font(parent,'Calibri')
		#self.paramfont.configure(size=10,weight='bold')
		#self.groupfont=tkinter.font.Font(parent,'Calibri')
		#self.groupfont.configure(size=10,slant='italic')

class MainWindowConfigTree():
	_BswConfigTree=None
	_BswConfigParamsTree=None
	_separator=None
	_selectiontype=''
	_rootelement=None
	_master=None
	
	def on_deletecb(self, xml):
		self._BswConfigTree.on_deletecb(xml)
		self._BswConfigParamsTree.on_deletecb(xml)
	
	def on_save(self):
		self._rootelement.edit().save()

	def on_setcb(self, xml):
		self._BswConfigTree.on_setcb(xml)
		self._BswConfigParamsTree.on_setcb(xml)

	def on_createcb(self, xml):
		self._BswConfigTree.on_createcb(xml)
		self._BswConfigParamsTree.on_createcb(xml)
		
	def on_selectcb(self,event):
		selection=self._BswConfigTree.selection()
		try:
			conf=ModelList(self._BswConfigTree.xmlref[sel] for sel in selection).conf()
		except Exception as e:
			if len(selection) is 1:
				containertype=self._BswConfigTree.item(selection[0],'text')[:-1]
				parent=self._BswConfigTree.xmlref[self._BswConfigTree.parent(selection[0])]
				conf=getattr(parent.conf(),containertype)
			else:
				raise e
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
				self._BswConfigTree.selection_set(newselection)
				break
		self._selectiontype=selectiontype
		self._BswConfigParamsTree.set_container(conf)
	
	def on_separator_pressed(self,event):
		if event.y != 0:
			newh=event.y_root - self._BswConfigTree.winfo_rooty()
			oldh=self._BswConfigTree.frame.winfo_height()
			self._BswConfigTree.frame.configure(height=newh,width=self._BswConfigTree.frame.winfo_width())
			self._BswConfigTree.frame.pack_propagate(0)
			self._BswConfigParamsTree.frame.configure(height=self._BswConfigParamsTree.frame.winfo_height()-newh+oldh)
			self._BswConfigParamsTree.frame.pack_propagate(0)
		
	def quit(self,master):
		while self.on_deletecb in AutoMAT.delete_callbacks: AutoMAT.delete_callbacks.remove(self.on_deletecb)
		while self.on_createcb in AutoMAT.create_callbacks: AutoMAT.create_callbacks.remove(self.on_createcb)
		while self.on_setcb in AutoMAT.set_callbacks: AutoMAT.set_callbacks.remove(self.on_setcb)
		master.destroy()
		
	def __init__(self, master, rootelement):
		self._master=master
		self._rootelement=rootelement
		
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
		
		self._BswConfigTree=BswConfigTree(master, rootelement, openDepth=2, style="mystyle.Treeview", height=30)
		self._separator=ttk.Separator(master,orient='horizontal',cursor='size_ns')
		self._separator.bind("<B1-Motion>", self.on_separator_pressed)

		
		style.configure("myconfstyle.Treeview", highlightthickness=0, bd=0, font=('Calibri', 11)) # Modify the font of the body
		style.configure("myconfstyle.Treeview.Heading", font=('Calibri', 9,'bold')) # Modify the font of the headings
		style.layout("myconfstyle.Treeview", [('myconfstyle.Treeview.treearea', {'sticky': 'nsew'})]) # Remove the borders
		self._BswConfigParamsTree=BswConfigParamsTree(master, style="myconfstyle.Treeview")

		self._BswConfigTree.bind("<<TreeviewSelect>>", self.on_selectcb)
		
		self._BswConfigTree.pack(fill=tk.BOTH,expand=1)
		self._separator.pack(fill=tk.BOTH)
		self._BswConfigParamsTree.pack(fill=tk.BOTH,expand=1)
		master.title('UltiMAT: A AUTOSAR BSW Configuration viewer from AutoMAT')
		try:
			import base64
			_imgicon = tk.PhotoImage(data=base64.b64decode(loggo))
			master.tk.call('wm', 'iconphoto', master._w, _imgicon)
		except:pass		


def main(argv):
	_window = tk.Tk()
	_parser = argparse.ArgumentParser(description='BSW Configuration editor from AutoMAT')
	_parser.add_argument('-c', '--config_path', help='AUTOSAR path to the BSW Configuration')
	_args = _parser.parse_args(argv)
	try:
	
		_tree = MainWindowConfigTree(_window,eval('autosar'+_args.config_path.replace('/','.')))
		# Code to add widgets will go here...
		_window.mainloop()
	finally:
		_window.quit()
