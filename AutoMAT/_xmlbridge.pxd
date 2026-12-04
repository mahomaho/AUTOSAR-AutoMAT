# Cython type declarations for the pugixml-backed xml bridge (experiment).
#
# Storage is an opaque `void*` (a pugixml `xml_node_struct*`, or a heap
# `pugi::xml_document*` for `Doc`) so that the modules which cimport
# `XmlBase` — complexbase and every generated AUTOSAR type — keep
# compiling as plain C even though xmlbridge itself is C++. All pugixml
# C++ types are confined to xmlbridge.pyx; nothing C++ leaks through this
# .pxd.
#
# `Node` is the lxml-like handle; `XmlBase` is the AUTOSAR model-container
# base (compact pointer storage, never an xml node itself); `Doc` owns the
# `xml_document` for a parsed file.

cimport cython


@cython.final
cdef class Node:
    cdef void* _c_node

    cpdef attr_get(self, str name)
    cpdef attrib_dict(self)
    cpdef bint attribs_equal(self, Node other)
    cpdef Node getparent(self)
    cpdef Py_ssize_t child_count(self)
    cpdef str findtext_by_qname(self, str ns, str name)
    cpdef Node find_local(self, str name)
    cpdef str findtext_local(self, str name)
    cpdef str inner_text(self)
    cpdef set_text(self, value)
    cpdef set_tail(self, value)
    cpdef attr_set(self, str name, str value)
    cpdef Node make_subelement(self, str tag, dict attribs=*)
    cpdef Node make_subelement_local(self, str name, dict attribs=*)
    cpdef append_child(self, Node child)
    cpdef remove_from_parent(self)
    cpdef Node clone_subtree(self)
    cpdef addprevious(self, Node other)
    cpdef replace_children_with(self, Node other)
    cpdef bytes tostring(self)
    cpdef attr_del(self, str name)


cdef class XmlBase:
    cdef void* _c_node
    cdef public object _extras
    cdef public object _parent
    cdef public object _binding
    cdef public object _aggregations
    cdef public str _splitkey_cache

    # NOTE: these cannot be @cython.final — Cython only permits final
    # methods on final types, and XmlBase must stay subclassable (every
    # generated AUTOSAR type inherits it). They dispatch via the vtable.
    cpdef Node _node(self)
    cpdef _set_xml(self, val)
    cpdef _xmlcount(self)
    cpdef _xmlappend(self, xml)
    cpdef _xml_is_set(self)
    cpdef _xml_clear(self)


cdef class MixedXmlBase(XmlBase):
    cdef public object _children


@cython.final
cdef class Doc:
    cdef void* _c_doc
    cpdef Node root(self)
    cpdef bytes serialize(self)
