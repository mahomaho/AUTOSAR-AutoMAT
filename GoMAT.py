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
from AutoMAT import _model

loggo='R0lGODdhMQApANUAAP/////VZv+qZsyqZv+qmczVZszVmf/Vmcyqmf+qM8yAZsyqM8yAM5mAM8zVzMyAAJmAAP/VzJlVAJlVM2YrAGZVAMxVAJmqZv//zJmqM/+AM8wAAJkrAJkAAJmAZswrM8wrAJkrM8xVM8wAM5kAM/8rAP8rM2ZVM/8AAP8AM8xVZv9VM////////////////////////////////////////////////////////////////////////////////ywAAAAAMQApAAAG/0CAcEgsGo/IpHLJbDqf0KgyIBAMCAGBVDoUFAoFw2EQKAQOA4IUWggECgZEQRAoBAICQkAgbRqAgkIgcAgIEIPEYCAQBA4BAhAgHA4RCiKRSBQGBIHDoSAYDASJwWIgSCQGAgKBKBwMBoxho0EkEgcIQWEgGCwEi8FAQCQCFgugAwAADAYDBgAAQDAGQIBwSBQIBoiFIDEYJBILIpFIHAwQC8VwwGAQicJBYbEQLASDxWLBeBCJxCFiMBBAhJHB4EEkCoGCxWIxWAwEi8UgIQEChENiETAQDAYTiWAweBiHg0ZjIRgIEovBYJFYSIzGIWIwGAwQiMJAYkwsBAoFQ/8gGAgEgsFgAFwMKBUgQDgkEgeDwaAwGBAKg2JgsGg0LAzGQ7AYDASDhYLRmEiKxWFhMBggDIPLoAgILBgMCARCXAwWwAFjwVAoKpIFECAcEgeDgWAwUBCJGMYi05hMiEQGo8FQMBgVyWCxGAwWguFAgBAMBkSiUMNYNCREokCwYTQYDSBDwZFwNpxOpzMQDAaDAWIwAAKEQyJg4WEwigBB4gMCgUAMhcLjqUg2G06ns+kMBoIBwrAYJBKDgaAIYDCKA80HtAF9Qp8OgwFkMBqNCojT6WwEg4FgMBhwNptNZ7BIJD5AgHAoXIg2IE5n8/mEPptOx9NoKAYSCqSzGQz/BojBoNPhdDqdxWAB6hABjoRoRAJtQB3Q5rP5dIAcDojBYDA8HAikMRgIDINBp7PpcBIJEGgUAgKEwlJpMUgMEqHRZ7MBgTgczobjaTQ4lAoE0hAMEIMOZ8MRDAYg0GfzGQpBIFOpBBIMBILBAAT8gDqcDqfD4EgkFY6IIRoMEBxORzAAbTgf0OYDBAiFoBLoUwKVSqVPabEQCBILTqcjkUgknJNEMoFANpyFILH5gEabzeYzFIJKJZDpYyqZSiVTCVgqgQSLgUCQAEqEQ4nIslgsRqDNB/TZfDYfIEAoLIFKJlPJBAJ9TJ9SqWT6lEqf0kKQGAwWEwlnMBhsQKAN/wjU4YA+oKHQZAKVSqUSqFQymUrAEupTKplKJdOmVGIIFoPBYMQBgTYb0IYDAm1AQIBQaCqZPiVQyfQplVKgEqhkKpVKJRPIVPqAPqUSCAQCfTigz4YDAoE+w6GpVAKZSp8PqGQCgYAlU6lUKqE+JdOmVCqlSh/Sh7MBfUCbEQc0AgKEQ0DJVDJ9QKZSCQRCgT6fEhAkFJZKoJIJVAKNQJvNR7gRbjhAgHAoLJlKpRIIVCqVUKVSqWQqfUygUqlkKoFMplJo09mAPhzQhgQiEoWl0gf0AZVMINAHhCp9gCVQyVQCgUogEAi0+YBApBFoE9pwgADhkEgElUqlD6hUApiZSp8SqFQybUqmUslUKo2AIOFw8wEChENikQgymUCmT6lUApVKpZKpBBqVSiUQiNMBbUAjo9FY3JQ+JhAIWBIOSyBQ6VMCjUCgDUgFBAiHxKLxCCwJh6aSSQj6lD6gDgcEBAiHxKLxWASBSiWQCVQCgT6j0OaDRCKRxVWpZAKVTKDRB4REIpFIIQgEMoFCSCQSiTSCQshiEAA7'

try:
    import tkinter as tk #python3
    from tkinter import ttk
except ImportError:
    import Tkinter as tk #python2
    import ttk

class PopupWindow (tk.Toplevel):

    def __init__ (self, coords):
        tk.Toplevel.__init__ (self)
        self.geometry ("+%d+%d" % (coords [0], coords [1]))
        self.config (bg = "white")
        self.overrideredirect (True)
        self.update ()
        self.bind ("<Leave>", lambda event: self.destroy ())


class AutosarTree(ttk.Treeview, object):
	scroll_y = None
	
	def on_click_heading(self, col, reverse):
		self.heading(col,command=lambda: self.on_click_heading(col, not reverse))
		self.sort_column(col, reverse)
		
	def sort_column(self, col, reverse, parent=''):
		if col == '#0':
			l = [(self.item(k)['text'], k) for k in self.get_children(parent)]
		else:
			l = [(self.set(k, col), k) for k in self.get_children(parent)]
		if len(l) > 1:
			l.sort(key=lambda t: t[0], reverse=reverse)
		    #      ^^^^^^^^^^^^^^^^^^^^^^^
		
			for index, (val, k) in enumerate(l):
				self.move(k, parent, index)
				self.sort_column(col, reverse, k)
		elif len(l) == 1:
			self.sort_column(col, reverse, k)

	
	def nodeadder(self,parent,asr):
		for name,node in asr._subs.items():
			if type(node) is pyxb.binding.content._PluralBinding or name=='SHORT_NAME':
				continue
			if node._ContentTypeTag is asr._CT_ELEMENT_ONLY:
				ny = self.insert(parent, "end", text=name, values=("", node._diagnosticName().rsplit('}',1)[-1], node._file), tags=('container',))
			else:
				try:
					ny = self.insert(parent, "end", text=name, values=(_model(node).value(), node._diagnosticName().rsplit('}',1)[-1], node._file), tags=('parameter',))
				except:
					ny = self.insert(parent, "end", text=name, values=("", node._diagnosticName().rsplit('}',1)[-1], node._file), tags=('parameter',))
			self.nodeadder(ny,node)

	def __init__(self, parent, model, *args, **kwargs):
		
		ttk.Treeview.__init__(self, parent, *args, **kwargs)
		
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
		
		ny = self.insert("", "end", text=model.name(), open=True, values=("", model.pyxb()._diagnosticName().rsplit('}',1)[-1], model.pyxb()._file), tags=('container',))
		self.nodeadder(ny,model.pyxb())
		
		self.tag_configure('container', background='#F0F0F0')
		self.tag_configure('parameter', background='#DFDFDF', font=('Calibri', 10,'bold'))
		
		self.scroll_y = tk.Scrollbar(parent, orient="vertical", command=self.yview)
		
		self.configure(yscrollcommand=self.scroll_y.set)
	
	def pack(self, *args, **kwargs):
		self.scroll_y.pack(side='right', fill='y')
		ttk.Treeview.pack(self, *args, side=tk.LEFT,fill=tk.BOTH, expand=True, **kwargs)
		
		
class MainWindowTree(AutosarTree):
	popup_menu = None

	def __init__(self, parent, *args, **kwargs):

		style = ttk.Style()
		style.configure("mystyle.Treeview", highlightthickness=0, bd=0, font=('Calibri', 11)) # Modify the font of the body
		style.configure("mystyle.Treeview.Heading", font=('Calibri', 13,'bold')) # Modify the font of the headings
		style.layout("mystyle.Treeview", [('mystyle.Treeview.treearea', {'sticky': 'nswe'})]) # Remove the borders
		
		AutosarTree.__init__(self, parent, autosar, *args, style="mystyle.Treeview", **kwargs)

		super(AutosarTree, self).bind("<Button-3>", self.popup)
		#self.bind ("<Enter>", self.start_help)
		#self.bind ("<Leave>", self.end_help)

	def popup(self, event):
		"""action in event of button 3 on tree view"""
		# select row under mouse
		iid = self.identify_row(event.y)
		if iid:
			# mouse pointer over item
			popup_menu = tk.Menu(tearoff=0)
			popup_menu.add_command(label="Info", command=lambda : self.show_help(event.x_root, event.y_root, iid))
			popup_menu.add_command(label="Select All", command=self.select_all)

			parent = iid
			abspath = []
			while(parent != ''):
				abspath.append(self.item(parent)['text'])
				parent = self.parent(parent)
			path = '/' + '/'.join(reversed(abspath[:-1]))
			obj = autosar.getRef(path)
			if hasattr(obj, 'dest') and obj.dest()._xml is not None:
				popup_menu.add_command(label="Show reference", command=lambda : self.on_show_ref(event.x_root, event.y_root, obj))
				
			#self.selection_set(iid)
			#popup_menu.entryconfig(0, command=lambda : self.show_help(event.x_root, event.y_root, iid))
			popup_menu.tk_popup(event.x_root+60, event.y_root+20, 0)
		else:
			# mouse pointer not over item
			# occurs when items do not fill frame
			# no action required
			pass

#	def on_show_info(self):
#		pass
		#for i in self.curselection()[::-1]:
			#self.delete(i)
	def on_show_ref(self, x, y, obj):
		wind = PopupWindow ((x, y))
		ref = AutosarTree(wind, obj.dest())
		ref.pack()

	def select_all(self):
		pass
		#self.selection_set(0, 'end')
		
	def show_help (self, x, y, iid):
		#self.wind = PopupWindow ((self.winfo_rootx (), self.winfo_rooty () + self.winfo_height () + 20), "This is some additional information.")
		abspath = []
		parent = iid
		while(parent != ''):
			abspath.append(self.item(parent)['text'])
			parent = self.parent(parent)
		path = '/' + '/'.join(reversed(abspath[:-1]))
		obj = autosar.getRef(path)
		showtext = 'Element name: ' + self.item(iid)['text']
		showtext += '\n\nFull Path: ' + path
		showtext += '\n\nSource file(s):\n\t' + '\n\t'.join(obj.pyxb()._file)
		showtext += '\n\nObject type: ' + obj.pyxb()._diagnosticName()
		if obj.pyxb().__doc__ is not None:
			showtext += '\n\nObject type info:\n' + obj.pyxb().__doc__
		
		wind = PopupWindow ((x, y))
		tk.Label (wind, text = showtext, bg = "light yellow", relief = "ridge", borderwidth = 3, wraplength = 600, justify = "left").grid ()
		
	def start_help (self,event):
		# Create a new help timer
		#self.start_help_timer = self.after(1000, self.show_help)
		pass

	def end_help (self,event):
		# If therre is one, end the help timer
		#self.after_cancel(self.start_help_timer)
		pass

		
			       
			

window = tk.Tk()
#self.window.minsize(width=300, height=400)
#self.window.resizable(width=0, height=0)
#window.geometry('800x800')

tree = MainWindowTree(window)

window.title('GoMAT: An AUTOSAR model viewer from AutoMAT')
import base64
imgicon = tk.PhotoImage(data=base64.b64decode(loggo))
tree.pack()
window.tk.call('wm', 'iconphoto', window._w, imgicon)
		
# Code to add widgets will go here...
window.mainloop()

