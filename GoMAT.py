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

try:
    import tkinter as tk #python3
    from tkinter import ttk
except ImportError:
    import Tkinter as tk #python2
    import ttk


top = tk.Tk()
#top.minsize(width=300, height=400)
#top.resizable(width=0, height=0)
top.title('GoMAT: An AUTOSAR model viewer from AutoMAT')


style = ttk.Style()
style.configure("mystyle.Treeview", highlightthickness=0, bd=0, font=('Calibri', 11)) # Modify the font of the body
style.configure("mystyle.Treeview.Heading", font=('Calibri', 13,'bold')) # Modify the font of the headings
style.layout("mystyle.Treeview", [('mystyle.Treeview.treearea', {'sticky': 'nswe'})]) # Remove the borders

tree=ttk.Treeview(top,style="mystyle.Treeview")

tree["columns"]=("one","two","three")
tree.column("#0", width=500, minwidth=250)
tree.column("one", width=300, minwidth=50)
tree.column("two", width=250, minwidth=10)
tree.column("three", width=800, minwidth=10)

tree.heading("#0",text="Element",anchor=tk.W)
tree.heading("one", text="value",anchor=tk.W)
tree.heading("two", text="Type",anchor=tk.W)
tree.heading("three", text="file",anchor=tk.W)

# Level 1
#n1=tree.insert("", 0, text="AUTOSAR", values=("","",""))

def nodeadder(tree,parent,asr):
	for name,node in asr._subs.items():
		if type(node) is pyxb.binding.content._PluralBinding or name=='SHORT_NAME':
			continue
		if node._ContentTypeTag is asr._CT_ELEMENT_ONLY:
			ny = tree.insert(parent, "end", text=name, values=("", node._diagnosticName().rsplit('}',1)[-1], node._file), tags=('container',))
		else:
			try:
				ny = tree.insert(parent, "end", text=name, values=(_model(node).value(), node._diagnosticName().rsplit('}',1)[-1], node._file), tags=('parameter',))
			except:
				ny = tree.insert(parent, "end", text=name, values=("", node._diagnosticName().rsplit('}',1)[-1], node._file), tags=('parameter',))
		nodeadder(tree,ny,node)



nodeadder(tree,"",autosar.pyxb())

tree.tag_configure('container', background='#F0F0F0')
tree.tag_configure('parameter', background='#DFDFDF', font=('Calibri', 10,'bold'))

scroll_y = tk.Scrollbar(top, orient="vertical", command=tree.yview)
scroll_y.pack(side='right', fill='y')

tree.configure(yscrollcommand=scroll_y.set)
tree.pack(side=tk.LEFT,fill=tk.BOTH)


# Code to add widgets will go here...
top.mainloop()
