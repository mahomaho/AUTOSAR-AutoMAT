# AutoMAT Guide

## Introduction

AutoMAT is a Python framework for working with AUTOSAR configuration files
(ARXML). From the AUTOSAR XSD schema it generates a complete Pythonic object
model — one class per AUTOSAR element, with every aggregation and attribute
the schema defines — and loads ARXML files into a single merged model that
can be read, navigated, searched, validated and modified.

Highlights:

- **Schema-complete.** The classes are generated from the AUTOSAR schema
  (`AutoMAT2p0.py` regenerates them), so everything the schema allows is
  reachable as plain Python attributes.
- **Compact.** Chained attribute navigation, guard-free reads of optional
  content (`ModelNone`) and list projections compress typical arxml tasks
  into a few readable lines — `els.port.shortName.val()` is a complete
  query that would otherwise be nested loops, flattening and filtering.
- **Multi-file.** AUTOSAR containers may be split over several ARXML files
  (splitable containers). AutoMAT merges the contributions into one model
  object and writes each change back to the right file(s) on save.
- **Fast.** The runtime and the generated model are compiled with Cython;
  large configurations (hundreds of files) load in seconds.
- **Editable.** An editor layer (`obj.editor()`) creates, changes and
  deletes content with schema-correct XML ordering, validation against the
  ECUC parameter definitions, and cross-file consistency.

The model has a single root object, `autosar`. Loading files mounts their
content under it:

```python
from AutoMAT import autosar, LoadFile

LoadFile('EcuConfiguration.arxml')
swc = autosar.ComPkg.MySwc          # navigate by shortName
print(swc.shortName.val())          # read a leaf value -> 'MySwc'
```

Scripts are usually run through the loader, which loads the ARXML files
before the script starts: `python -m AutoMAT -s myscript.py *.arxml`.

The examples in this guide use two small running models: an application
component `swc = autosar.ComPkg.MySwc` with a port `Out`, and a BSW module
configuration `cfg = autosar.P.Cfg` whose containers (`cont`, `gen`) carry
parameters and references. Every shown output is real.

## Navigating the model

### Paths: `str()` and `repr()`

Every AutoMAT object knows two paths:

- `str(obj)` returns the **AUTOSAR path** of the container — the
  shortName path used by AUTOSAR references:

  ```python
  >>> str(swc)
  '/ComPkg/MySwc'
  ```

- `repr(obj)` returns the **AutoMAT path** — the Python expression that
  reaches the same object from the root. It can be pasted straight into a
  script or interactive session:

  ```python
  >>> repr(swc.port['Out'])
  'autosar.ComPkg.MySwc.Out'
  ```

This also means that printing model objects is self-documenting: a printed
list of containers is a list of AUTOSAR paths (or, with `repr`, runnable
access expressions).

### Reaching named containers

AUTOSAR containers that carry a `SHORT-NAME` (Referrables) are reachable in
two equivalent ways:

1. **As an attribute on their named parent** — the shortName becomes the
   attribute name:

   ```python
   autosar.ComPkg.MySwc.Out
   ```

2. **By subscripting the aggregation with the name** — spelling out the
   aggregation each container lives in:

   ```python
   autosar.arPackage['ComPkg'].element['MySwc'].port['Out']
   ```

Both return the same object. The attribute form is the shortest and reads
like the AUTOSAR path; the aggregation form is explicit about where in the
schema each child lives and is the one to use when a shortName collides
with a schema attribute name.

### Aggregations

Every child slot a container can have — each `Element`/`Elements` group of
the schema — is represented by an **aggregation**. The aggregation knows
its schema metadata (name, multiplicity, destination types) and holds the
actual children.

Ways to reach an aggregation:

- **From the parent:** `container.aggregations()` lists all aggregations
  the schema defines for it, and each is available by name:

  ```python
  >>> [a.name() for a in swc.aggregations()][:4]
  ['shortName', 'shortNameFragment', 'desc', 'category']
  >>> swc.aggregations().port
  /ComPkg/MySwc/port
  ```

- **From a child:** `child.binding()` returns the aggregation the child
  belongs to:

  ```python
  >>> b = swc.port['Out'].binding()
  >>> b.name(), b.upperMultiplicity(), repr(b.parent())
  ('port', 4294967295, 'autosar.ComPkg.MySwc')
  ```

Reading children through the parent depends on the aggregation's upper
multiplicity:

- **Upper multiplicity 1:** `parent.name` returns the child itself (or
  `ModelNone` when it is not set):

  ```python
  swc.desc          # the DESC container, or ModelNone
  ```

- **Upper multiplicity > 1:** `parent.name` returns the list of children —
  iterate it, index it, or subscript named children by shortName:

  ```python
  for port in swc.port: ...
  swc.port[0]
  swc.port['Out']
  ```

**Integer indexing and iteration order.** `aggregation[i]` (and iteration)
follows a well-defined order that does not depend on the order the
elements happened to have in the loaded files:

- **Ordered collections** (the schema defines the sequence as meaningful,
  e.g. the `V` values of a `COMPU-NUMERATOR`): document order — `[0]` is
  the first element as written, and that order is preserved on save.
- **Unordered collections** (packages, elements, ports, ECUC values, ...):
  the elements are kept sorted by their merge key (shortName for named
  containers), which is exactly the order they will be written in when the
  file is saved. Loading `Zebra, Alpha, Mid` reads back as:

  ```python
  >>> [e.shortName.val() for e in pkg.element]
  ['Alpha', 'Mid', 'Zebra']       # == the order in the saved file
  ```

So `aggregation[i]` is stable across load/save round trips: what you index
is what the file will contain.

For BSW (ECUC) configuration values there is an ecuc-aware counterpart —
`container.ecucAggregations()` and `value.ecucBinding()` — which navigates
by the ECUC **definition** (the parameter/reference/container defs of the
module definition) rather than by the raw schema slots.

### Unset content reads as `ModelNone`

Anything not present in the loaded files reads as `ModelNone` — a falsy
None-with-extensions that lets chained reads run without guards
(`swc.desc.l2[0].val()` is safe when nothing of it exists). The dedicated
*ModelNone* chapter below explains the concept.

## Containers

Every AUTOSAR element is a **container** object. Containers with a
`SHORT-NAME` (Referrables — packages, SWCs, ports, ECUC containers, ...)
carry an AUTOSAR path and are navigable by name; plain content containers
(a `DESC`, a `PORTS` member's inner structure, ...) are reached through
their aggregation. Useful on every container:

```python
cont.parent()        # the owning container (ModelNone on the root)
cont.children()      # all existing children, across all aggregations
cont.aggregations()  # every child slot the schema defines (see above)
cont.binding()       # the aggregation this container lives in
cont.file()          # the arxml file(s) this container is defined in
cont.file_line()     # the same with line numbers
cont.validate()      # schema/rule validation; None, or the finding when it does not hold
```

### Content source: `file()` and `file_line()`

Where a container's content comes from is read with `file()` — the arxml
file(s) that define it — or `file_line()`, which appends the line number
of each contribution (`'<file>:<line>'`):

```python
>>> [f for f in cont.file()]
['C:/work/a.arxml', 'C:/work/b.arxml']
>>> [fl for fl in cont.file_line()]
['C:/work/a.arxml:3', 'C:/work/b.arxml:3']
```

Both work on every container, properties included — so
`cont.SomeParam.value.file()` tells which file holds the actual value.

`file()` returning more than one file means the container is **split**: two
or more arxml files contribute to the same logical container and AutoMAT
merged them. Edits are written back to the right contributor (see
*file-pinned editors* below).

### Mixed content: children in file order

Some containers hold their children as one free sequence instead of one
list per role: the atpMixed types (`HwPinGroupContent`,
`SwDataDependencyArgs`, `DocumentationBlock`, `TopicContent`), the value
arrays (`SwValues`, `ValueList`, ...) and the mixed texts (`L-2`
paragraphs, formulas, value variation points). For these, `children()`
lists the children in file order and indexes like any AutoMAT list; a role
list (`content.hwPin`) holds that role's children in the same order.
Indexing the container itself keeps the single-container behaviour of every
container (`content[0] is content`).

```python
>>> content = autosar.Hw.Ecu.G1.hwPinGroupContent
>>> [(type(c).__name__, c.shortName.val()) for c in content.children()]
[('HwPin', 'P1'), ('HwPinGroup', 'Sub'), ('HwPin', 'P2')]
>>> content.children()[-1].shortName.val(), content.children()['Sub'].shortName.val()
('P2', 'Sub')
>>> content.hwPin.shortName.val()
['P1', 'P2']
```

Reorder a child with `move(parent, index)` on its editor. It reorders inside
the same mixed container only; without an index the child moves last, and
in mixed text the text after an element moves with it. To insert at a
position, append and then move:

```python
content.children()['P2'].editor().move(content, 0)   # P2 first
new = content.editor().hwPin.append()                # appended last
new.shortName = 'P9'
new.move(content, 1)                                 # now second
```

A mixed container that several files contribute merges into one when every
file holds the same content. It is then held by all those files, and edits
and moves apply to each of them; a move pinned to one of the files is
refused. Differing content is reported as `split_different_content` and the
container is deleted, as for a property whose files disagree.

## Properties

A **property** is a leaf: a container whose content is a single typed value
(shortName, category, a VALUE element, a reference, ...).

- **Read** with `val()` — it returns the typed Python value (str, int,
  float, bool, enum, reference path), and `ModelNone` when unset, so it is
  always safe at the end of a chained read:

  ```python
  >>> swc.shortName.val()
  'MySwc'
  >>> swc.category.val()        # not set
  ModelNone
  ```

- **References** additionally resolve to their target with `ref()` — see
  *References* below.
- **Write** through an editor (see *The editor*). Writes are validated
  against the simple type (regex, documented min/max): an invalid value
  raises and leaves model and files untouched.

### Enum properties

#### Autosar model enums

Schema-defined enumerations (config variants, byte orders, sw impl
policies, ...) read as members of a generated Python `Enum` — the enum
classes live in `autosar_r4p0.SimpleTypes`:

```python
>>> variant = autosar.P.Def.supportedConfigVariant[0].val()
>>> variant
EcucConfigurationVariantEnum.VariantPreCompile
```

The member carries **both spellings** of the value:

- `.value` is the text as written in the **file** — the AUTOSAR XML
  literal: `'VARIANT-PRE-COMPILE'`;
- `.name` (and `str()`) is the **AUTOSAR model** spelling — the CamelCase
  member name: `'VariantPreCompile'`.

Compare against the enum class's members, and write with either a member
or the file literal (anything else is rejected):

```python
from AutoMAT import autosar_r4p0
E = autosar_r4p0.SimpleTypes.EcucConfigurationVariantEnum

variant == E.VariantPreCompile                    # True
prop.editor().set(E.VariantLinkTime)              # set with the member
prop.editor().set('VARIANT-POST-BUILD')           # set with the file literal
```

`dir(E)` lists all members the schema allows.

#### BSW configuration enums

ECUC enumeration parameters (`EcucEnumerationParamDef`) are different:
their literals are defined by the *module definition*, not by the schema,
so there is no generated Python enum. The value is the literal's shortName
as a plain string — file text and model text are the same:

```python
>>> gen.Mode.val()
'FAST'
>>> gen.editor().Mode = 'SLOW'          # validated against the literal set
>>> gen.editor().Mode = 'TURBO'
ValueError: 'TURBO' is not a literal of Mode, expected one of ['FAST', 'SLOW']
```

The allowed literals come from the definition —
`gen.ecucAggregations().Mode.values()` lists them (`['FAST', 'SLOW']`), or
walk the definition itself: `defn.literal.shortName.val()`.

### Attributes

XML attributes (`UUID`, the `L` language of an `L-*` element, `DEST` on
references, `S`/`T` checksum/timestamp, `INTERVAL-TYPE`, ...) are exposed
as plain properties on their container.

**Reading** — direct attribute access; the value is typed like a leaf
value: a plain value, or an enum member for enum-typed attributes
(`.value` is the file text, as in *Enum properties* above), and
`ModelNone` when the attribute is not set:

```python
>>> pkg.uuid                       # not set
ModelNone
>>> desc.l2[0].l                   # enum-typed attribute
LEnum.en
>>> ref.DEST.value                 # the text as written in the file
'ECUC-CONTAINER-VALUE'
```

**Editing** — assign through an editor; the write is validated by the
attribute's simple type (enum-typed attributes accept a member or the
file literal):

```python
pkg.editor().uuid = 'aaaa-bbbb'
desc.l2[0].editor().l = 'EN'
ref.editor().DEST = 'ECUC-CONTAINER-VALUE'
```

One restriction on split containers: an attribute write with a pinned
file is only allowed when the container lives in exactly that file —
attributes have a single value shared by all contributors, so a per-file
write cannot be honored otherwise.

### References

AUTOSAR references (`*-REF` elements) are properties whose value is the
target's AUTOSAR path, plus a `DEST` attribute naming the target's element
kind.

Reading — `cont` here is a BSW container whose `ComSignalRef` reference is
configured:

```python
>>> cont.ComSignalRef.val()      # the path, as written in the file
'/P/Cfg/Target'
>>> cont.ComSignalRef.ref()      # the resolved target object
autosar.P.Cfg.Target
```

`ref()` returns `ModelNone` when the target is not loaded (or the path
dangles), so it chains safely: `cont.SomeRef.ref().shortName.val()` needs
no guards.

Editing — assign either the target **object** or an absolute **path
string**:

```python
cont.editor().ComSignalRef = autosar.P.Cfg.Target      # object
cont.editor().ComSignalRef = '/P/Cfg/Target'           # path
```

- Assigning an **AutoMAT container** derives the `DEST` attribute from the
  target's type; an object that is not a valid destination for the
  reference is rejected.
- Assigning a **path string** resolves the target in the loaded model and
  then behaves like the object form. When the path does **not** resolve
  (the target's file is not loaded), only the path text is written and the
  reference dangles — set the type yourself through the `DEST` attribute:

  ```python
  cont.editor().ComSignalRef = '/Not/Loaded/Target'
  cont.ComSignalRef.ref()                       # ModelNone -- dangling
  cont.ComSignalRef.value.editor().DEST = 'ECUC-CONTAINER-VALUE'
  ```

  (`cont.ComSignalRef` is the ECUC reference value; its `.value` is the
  reference leaf carrying the `DEST` attribute. On a plain model reference
  such as a `TYPE-TREF`, the property itself is the leaf.)

The reverse direction also exists: on any named container,
`references()` returns all AutoMAT objects that refer **to** it — the
reference leaves throughout the loaded model whose value points at the
container. It is a ModelList, so projecting `.parent()` gives the
referring containers themselves:

```python
>>> target = autosar.P.Cfg.Target
>>> target.references()               # the reference leaves pointing here
[autosar.P.Cfg.MySignal.referenceValue[0].value]
>>> target.references().parent()      # the containers holding them
[autosar.P.Cfg.MySignal.ComSignalRef]
```

Use it for impact analysis before a rename or delete — every consumer of
the container is one query away.

### Instance references

A plain reference identifies **one model element by path**. That breaks
down for *prototypes*: a component type — with its ports and data — is
defined once but instantiated many times (as `SW-COMPONENT-PROTOTYPE`s in
compositions). The path of a port always names the port **on the type**;
it cannot express *"the `Out` port of instance `Inst1`"* as opposed to the
same port on `Inst2`.

An **instance reference** closes that gap: it identifies an element *in
its instantiation context* — a chain of `CONTEXT-...-REF`s (the prototypes
stepped through) plus the `TARGET-...-REF`. In the XML it is an `*-IREF`
element holding those references.

#### Reading: `iref()` and `val()`

`iref()` on an `*-IREF` container (including ECUC instance reference
values) assembles the context chain and target into an `InstanceRef`
value object; `val()` is its string form. That string is itself a
runnable AutoMAT expression:

```python
>>> cont.PortIref.iref()
autosar.P.Top.Inst1.isOfType().Out
>>> cont.PortIref.val()
'autosar.P.Top.Inst1.isOfType().Out'
```

read as: *the `Out` port of the type of prototype `Inst1` in composition
`Top`* — target `Out`, context `Inst1`.

#### Building: `isOfType()` and navigation

`isOfType()` on a prototype steps to the prototype's **type** while
keeping the prototype as context; attribute navigation then continues
into the type, carrying the context along:

```python
>>> inst1 = autosar.P.Top.Inst1          # a SW-COMPONENT-PROTOTYPE
>>> inst1.isOfType()                     # target = the component type
autosar.P.Top.Inst1.isOfType()
>>> iref = inst1.isOfType().Out          # target = the port, context = Inst1
autosar.P.Top.Inst1.isOfType().Out
```

For nested compositions, chain further `isOfType()` steps — each one adds
the traversed prototype to the context. `context()` peels the innermost
context back off (returning the enclosing instance, or the outermost
container when only one context remains):

```python
>>> iref.context()
autosar.P.Top.Inst1
```

#### Comparing and editing

Two `InstanceRef`s are equal only when the target **and** the whole
context chain match — the same port through different instances differs:

```python
>>> cont.PortIref.iref() == autosar.P.Top.Inst1.isOfType().Out
True
>>> cont.PortIref.iref() == autosar.P.Top.Inst2.isOfType().Out
False
```

Editing an ECUC instance reference value assigns an `InstanceRef` built by
that navigation; the editor writes the `CONTEXT-...-REF`s and
`TARGET-...-REF` accordingly:

```python
cont.editor().PortIref = autosar.P.Top.Inst1.isOfType().Out
```

## ModelNone

Everything that does not exist in the loaded model reads as `ModelNone` —
a singleton that behaves like `None` with extensions:

- it is **falsy** and **equal to `None`** (`ModelNone == None` is True) —
  but it is *not* `None`, so test with truthiness or `==`, never `is None`;
- **attribute access, subscripting and calls return `ModelNone` again**,
  so a chain keeps going instead of raising `AttributeError`;
- `str()` of it is the empty string, `repr()` is `ModelNone`;
- arithmetic with it raises a named error
  (`Cannot add ModelNone with object of type int`) instead of silently
  producing garbage.

Why this is a good concept: reading optional model content needs no guard
pyramids. Instead of

```python
if swc.desc and swc.desc.l2 and swc.desc.l2[0]:
    text = swc.desc.l2[0].val()
else:
    text = None
```

you write the read as if everything existed:

```python
text = swc.desc.l2[0].val()      # ModelNone when anything is missing
if text:
    ...
```

Every step of the chain — and `val()` at the end — is safe on unset
content. One truthiness test at the point where the value is *used*
replaces a test at every step of the way there. The same applies to
references: `ref()` on an unresolvable reference is `ModelNone`, so
`cont.SomeRef.ref().shortName.val()` is safe end to end.

The idiom to remember: **chain freely, test once, with truthiness.**

## AutoMAT lists: `ModelList`

Every collection AutoMAT hands out — aggregations, `children()`,
`file()`, projection results — is a **ModelList**: a lazy list that can
be iterated, indexed (`[0]`, `[-1]`, slices), subscripted by shortName
(`els['SwcB']`), measured (`len`), tested (`if els:`) and concatenated
(`+`).

Its two defining behaviors are what make model queries short:

### Attribute projection: `list.xx`

Accessing an attribute on a ModelList projects the access over every
member and returns a new ModelList of the results — and when the results
are methods, calling the list calls every member:

```python
>>> els = autosar.arPackage['ComPkg'].element
>>> els.shortName.val()
['SwcA', 'SwcB', 'SwcC']
>>> els.port.shortName.val()           # nested lists flatten
['In', 'Out']
```

The whole query is one expression: *the shortNames of the ports of every
element in the package*.

### Invalid and unset members drop out automatically

A projection silently skips members where the accessed content does not
exist (reads as `ModelNone`) — the result contains only real values, so
no filtering is needed. With `SwcB` having no `CATEGORY`:

```python
>>> els.category.val()
['APPLICATION', 'SENSOR']         # SwcB simply is not in the result
```

Together with the `ModelNone` chaining rules this means bulk reads over
heterogeneous content are safe by construction: project what you want,
and only the members that actually have it contribute.

### What a projection replaces

Spelled out in plain Python, a projection loops over the members,
evaluates the attribute (or call) on each, flattens list-valued results,
and filters away everything that is `ModelNone` or raised while
evaluating:

```python
names = els.port.shortName.val()          # the ModelList way
```

Note that each `e.port` is itself a ModelList (a multi-multiplicity
aggregation) — the manual version flattens it by iterating — and every
intermediate result of the chain (`els.port`, `els.port.shortName`) is
again a ModelList, so the projection composes. The one-liner is
equivalent to:

```python
names = []
for e in els:                       # every member
    for p in e.port:                # e.port is a list -> flatten by iterating
        try:
            v = p.shortName.val()
        except Exception:
            continue                # evaluation failed -> drop
        if v == ModelNone:          # unset -> drop
            continue
        if isinstance(v, ModelList):  # list result -> flatten
            names.extend(v)
        else:
            names.append(v)
```

Both produce `['In', 'Out']` — but the manual version repeats the
flattening, the exception handling and the ModelNone filtering at every
step of a deeper chain. The projection does all of that per `.attribute`
hop, which is why deep queries stay one readable line.

### Filtering and searching: `select`

`list.select` exposes the query methods (kept off the list itself so they
never collide with projected attribute names):

- **`findall(fn, *args)`** — the members where `fn(member)` is true:

  ```python
  >>> els.select.findall(lambda e: e.category.val() == 'APPLICATION')
  [autosar.ComPkg.SwcA]
  ```

- **`findfirst(fn, default=None, *args)`** — the first match; a member
  raising inside `fn` is skipped. Without a match it raises unless a
  `default` is given:

  ```python
  >>> els.select.findfirst(lambda e: e.shortName.val() == 'SwcC')
  autosar.ComPkg.SwcC
  >>> els.select.findfirst(lambda e: e.shortName.val() == 'Nope',
  ...                      default='none found')
  'none found'
  ```

- **`foreach(fn, *args)`** — maps `fn` over the members into a new list;
  `None` results are dropped and returned ModelLists flatten:

  ```python
  >>> els.select.foreach(lambda e: e.shortName.val().lower())
  ['swca', 'swcb', 'swcc']
  ```

- **`sorted(keyfn)`** — a sorted copy of the list.

`select` chains naturally with projection — e.g. the port names of the
APPLICATION-categorized components, in one expression:

```python
>>> els.select.findall(lambda e: e.category.val() == 'APPLICATION') ...    .port.shortName.val()
['In', 'Out']
```

## Default values: `default()`

Where `ModelNone` answers "read it if it is there", `default()` answers
"read it, and give me this value when it is not". It wraps any object so
that a chained read falls back to the given default whenever the chain
hits unset content — or anything else that would fail. Given a BSW
container `cont` whose `Count` parameter is set to 4:

```python
from AutoMAT import default

>>> int(default(0, cont).Count.val())      # Count is set to 4
4
>>> int(default(0, cont).Unset.val())      # Unset has no value
0
>>> default(0, cont).Unset.val() + 10      # usable directly in arithmetic
10
>>> str(default('n/a', cont).NoSuchThing.at.all.val())
'n/a'
```

`default(fallback, obj)` returns a wrapper: attribute access, calls and
subscripts keep wrapping as long as the chain succeeds, and collapse to
the fallback as soon as a step yields nothing. The end result compares,
converts (`int()`, `float()`, `str()`, `bool()`) and calculates like the
real value when the chain succeeded, and like the fallback when it did
not — convert with `int()`/`str()`/... when the raw Python value itself
is needed.

Use it for optional configuration with engineering defaults:

```python
timeout = float(default(0.02, cont).TxTimeout.val())
```

— one line, no presence checks, and the default is stated exactly where
it applies.

## The type system

All classes are generated from the AUTOSAR schema and live in the
version-selected generated package, always importable under the alias
`autosar_r4p0` regardless of which release is active (`AUTOSAR_RELEASE`
environment variable, or the newest shipped schema by default):

```python
from AutoMAT import autosar_r4p0
```

Three families:

### Container types: `autosar_r4p0.<Name>`

One concrete class per AUTOSAR element kind — `ApplicationSwComponentType`,
`EcucModuleConfigurationValues`, `PPortPrototype`, ... `type(obj)` on a
model object is the concrete class:

```python
>>> type(swc) is autosar_r4p0.ApplicationSwComponentType
True
```

Every class tracks its live objects: `instances()` returns every loaded
object of that kind — and it works on the base types (`Group` classes)
too, where it returns the instances of **all subclasses**:

```python
>>> autosar_r4p0.PPortPrototype.instances()
[autosar.ComPkg.MySwc.Out]
>>> autosar_r4p0.Group.PortPrototype.instances()    # base type: any port kind
[autosar.ComPkg.MySwc.Out, autosar.ComPkg.MySwc.In]
```

An aggregation's `desttype()` names the container type(s) it can hold (a
list when the schema allows a choice):

```python
>>> [t.__name__ for t in swc.aggregations().port.desttype()]
['PPortPrototype', 'PRPortPrototype', 'RPortPrototype']
```

### Base types (groups): `autosar_r4p0.Group.<Name>`

The schema's groups — the abstract bases the concrete classes inherit,
mirroring the AUTOSAR class hierarchy:

```python
>>> [c.__name__ for c in type(swc).__mro__ if 'Group' in c.__module__][:4]
['ApplicationSwComponentType', 'AtomicSwComponentType', 'SwComponentType', 'AtpType']
```

Groups are the right level for `isinstance` checks that must cover a whole
family:

```python
isinstance(x, autosar_r4p0.Group.Referrable)        # anything with a SHORT-NAME
isinstance(d, autosar_r4p0.Group.EcucParameterDef)  # any ECUC parameter def kind
```

The schema's child-slot descriptors (`Element`/`Elements`/`Attribute`) are
defined on the group classes; the concrete container types inherit them.

### Data types (simple types): `autosar_r4p0.SimpleTypes.<Name>`

The leaf value types — `Identifier`, `Integer`, `Float`, `Boolean`, `Ref`,
`VerbatimString`, the schema's enumerations, ... This is where value
validation lives: constructing one with an invalid value raises, and every
editor write to a property goes through its simple type:

```python
>>> autosar_r4p0.SimpleTypes.Identifier('Ok_1')
'Ok_1'
>>> autosar_r4p0.SimpleTypes.Identifier('1bad')   # Identifier regex violation
AssertionError
```

`val()` returns plain Python values (str/int/float/bool) after that
coercion. A property aggregation's `desttype()` names its simple type:

```python
>>> swc.aggregations().shortName.desttype().__name__
'Identifier'
```

## The editor

All modification goes through the **editor**: `obj.editor()` wraps any
container (or aggregation) in an `Editor`. Reads through an editor chain
like the model but return editors, so a whole write path can be spelled in
one line; `model()` unwraps back to the model object.

```python
ed = swc.editor()
ed.category = 'APPLICATION'          # set (creates the leaf if unset)
ed.desc.l2.append('An overview.')    # creates DESC and L-2 in one go
ed.category = None                   # delete the property
```

Creating containers:

```python
new_pkg = autosar.editor().arPackage['NewPkg']      # find-or-create by name
new_swc = new_pkg.element.ApplicationSwComponentType.append()
new_swc.shortName = 'Other'                         # name it afterwards
new_port = new_swc.port.PPortPrototype.append()     # auto-named PPortPrototype_0
```

- `[name]` on a list editor returns the existing child or creates it.
- `append()` creates a new member; created Referrables are auto-named
  `<TypeName>_<n>` until you assign `shortName`.
- Addressing a subcontainer on an editor returns a new `Editor` for that
  subcontainer (`new_pkg` and `new_port` above are editors), so any point
  of a write chain can be kept in a variable and written through later.
- Subcontainers with upper multiplicity 1 are never created explicitly:
  addressing one returns its editor even before the container exists, and
  the container is autogenerated when the first write through it lands —
  `ed.desc.l2.append('Overview')` creates both `DESC` and `L-2`.
- Deleting: `ed.child = None`, or `ed.child.delete()`; with a file pinned,
  only that file's contribution is removed.

Invalid writes raise (`AssertionError`/`ValueError`) and change nothing —
neither the model nor any file.

**File-pinned editors.** `obj.editor(file=path)` pins every write to one
file. This matters on split containers:

- creating new content puts it in the pinned file. If that file does not
  contribute to the parent container yet, the whole parent chain up to the
  tree root is complemented — cloned — into it, each ancestor with its
  splitkeys (`SHORT-NAME`, the ECUC `DEFINITION-REF`, ...). The splitkeys
  are what makes the containers merge back into one when the complemented
  file is saved and later loaded together with the rest of the files;
- assigning a value **equal** to the current one complements the property
  into the pinned file, so it then resides in both files;
- assigning a **different** value through a file that does not hold the
  property is refused ("Cannot assign a different value to splitted
  container ...") — overwrite through an unpinned editor instead.

**Saving.** `autosar.editor().save()` writes every modified file back to
disk. Only files whose content actually changed are written.

**Using editors efficiently:**

- Do the *reading* on model objects and take an editor only at the point
  of mutation — model reads are cheaper and cannot mutate anything.
- Reuse one editor for several writes on the same container
  (`ed = cont.editor()` … several assignments) instead of re-wrapping.
- Write through chains instead of creating intermediate containers by
  hand: assignment auto-creates everything missing along the way.

## BSW configuration

ECUC content (module configurations) has an extra navigation layer: values
are reached by the shortName of their **definition** (the
`EcucModuleDef`'s parameter/reference/container defs), and the editor uses
the definitions to create schema-correct values with `DEFINITION-REF`s.

### Configuration containers

A module configuration lives under its package like any Referrable
(`autosar.BSW_pkg.Com`). Its containers are reached by their own shortName
— or, when you know the definition, by the *definition's* name:

```python
cfg = autosar.P.Cfg
cfg.General                 # container(s) whose definition is .../General
cfg.Channel                 # multi container def -> list of containers
```

Creating containers through the editor sets the `DEFINITION-REF`
automatically — address them by definition name:

```python
gen = cfg.editor().General.model()          # auto-named General_0
cha = cfg.editor().Channel['Channel_A']     # named create (multi def)
chb = cfg.editor().Channel.append()         # auto-named Channel_0
sub = gen.editor().Sub                      # sub-container, same pattern
```

### Properties (parameter values)

Parameters are read by their definition name and behave like plain
properties — here `Count`'s definition carries `DEFAULT-VALUE` 7:

```python
>>> gen.Count.val()           # not configured -> the definition's default
7
>>> gen.editor().Count = 5
>>> int(gen.Count.val())
5
```

- An **unset** parameter whose definition carries a `DEFAULT-VALUE` reads
  as that default (a `DefaultValueType`); without a default it reads as
  `ModelNone`.
- A parameter value element **without a VALUE child** is treated as
  non-existing throughout (reads as unset, hidden from `dir()` and the
  ecuc aggregations).
- Writing creates the right value kind (`ECUC-NUMERICAL-PARAM-VALUE`,
  `ECUC-TEXTUAL-PARAM-VALUE`, ...) with its `DEFINITION-REF`, and validates
  against the definition — MIN/MAX for numericals, the literal set for
  enumerations, REGULAR-EXPRESSION for strings:

  ```python
  gen.editor().Count = 5        # ok (MIN 1, MAX 10)
  gen.editor().Count = 99       # ValueError: 99 is above MAX 10 of Count
  gen.editor().Mode = 'TURBO'   # ValueError: not a literal of Mode
  ```

- A definition with upper multiplicity > 1 reads as a list
  (`for v in gen.Multi: ...`).

### Reference values

Reference values are set with the target object (or its absolute path) and
read back with `val()` (the path) or `ref()` (the target):

```python
gen.editor().Buddy = cfg.Channel[0]       # or '/P/Cfg/Channel_A'
gen.Buddy.ref()                           # -> the target container
```

Instance references (`ECUC-INSTANCE-REFERENCE-VALUE`) resolve with
`iref()` instead, which carries the context chain.

### ecucAggregations and ecucBinding

`container.ecucAggregations()` is the definition-driven counterpart of
`aggregations()`: one entry per parameter/reference/sub-container **def**
of the container's definition, whether configured or not. For the signal
container `cont` from the *References* section:

```python
>>> [a.name() for a in cont.ecucAggregations()]
['ComSignalLength', 'ComSignalRef']
>>> a = cont.ecucAggregations().ComSignalLength
>>> a.lowerMultiplicity(), a.upperMultiplicity()
(0, 1)
>>> a.definition()          # the EcucParameterDef itself
>>> a.__doc__               # the definition's DESC text
```

`value.ecucBinding()` is the ecuc counterpart of `binding()`: the
definition-driven aggregation a configured value belongs to. For reference
defs, `aggregation.values()` lists the candidate targets the definition
admits.

## Validation rules

### Executing validation: `validate()`

Every container and every aggregation has `validate()`. It returns `None`
when everything holds, and otherwise a *finding*: an `Error` (the model is
not valid), a `Warning` (the model is usable as it is) or an `Info`. A
finding has the description in `descr` and the requirements it rests on in
`reqs`; `str()` gives the text to show. When several checks have a finding
for the same item, the most severe one is returned.

- **Containers.** For ECUC values, `validate()` first checks the
  definition wiring (definition resolvable, the value's definition really
  a child of the parent's definition, `withAuto` consistency), then the
  definition's built-in constraints (value type, MIN/MAX, literals,
  regular expression) — the first of these that fails is the `Error`
  returned — then every rule registered for the definition:

  ```python
  @validator(autosar.P.Def.General.Count)
  def count_must_be_even(val):
      if int(val.val()) % 2:
          return Error('Count must be even')

  >>> gen.editor().Count = 4
  >>> gen.Count.validate()           # holds -> None
  >>> gen.editor().Count = 5
  >>> gen.Count.validate()
  Error('Count must be even')
  ```

- **Schema aggregations** (`container.aggregations().x`): `validate()`
  checks the schema multiplicities (`'multiplicity low'` /
  `'multiplicity to high'`) and runs the rules registered for that
  binding.

- **Ecuc aggregations** (`container.ecucAggregations().X`): `validate()`
  checks the multiplicities of the ECUC definition — lenient when the
  definition carries a `DEFAULT-VALUE` or `withAuto` — and runs the
  grouped rules registered for the definition.

Validating a whole configuration is a walk that calls `validate()` on
every container and every aggregation and collects the findings:

```python
>>> if finding := gen.Count.validate():
...     print(type(finding).__name__, 'in', gen.Count, ':', finding)
Error in /P/Cfg/General_0/Count : Count must be even
```

### Implementing rules

Rules are plain Python functions in ordinary modules, registered with two
decorators exported by AutoMAT. A rule returns nothing when its condition
holds, and otherwise the finding: `Error`, `Warning` or `Info`, all three
exported by AutoMAT. The first argument is the text to show; any further
arguments name the requirements the finding rests on, for a tool to match
on. The docstring documents the rule.

```python
@validator(autosar_r4p0.Group.SwBaseType)
def base_type_size(basetype):
    if basetype.category.val() == 'FIXED_LENGTH' and not basetype.baseTypeSize.val():
        return Error('baseTypeSize must be set when SwBaseType.category is set to FIXED_LENGTH', 'constr_1012')

>>> finding = autosar.P.uint8.validate()
>>> finding
Error('baseTypeSize must be set when SwBaseType.category is set to FIXED_LENGTH', 'constr_1012')
>>> print(finding)
[constr_1012] baseTypeSize must be set when SwBaseType.category is set to FIXED_LENGTH
```

A rule written with `assert` still works: the assert it fails is an
`Error` with the assert message as its text.

`Warning` is also the name of a Python builtin. In a plain Python rule
file `from AutoMAT import *` replaces the builtin, but a rule file compiled
with Cython keeps the builtin for a name it only gets from a star import.
`return Warning(...)` then returns a Python exception object, which is no
finding, so the rule seems to hold. A rule file that is compiled imports
the class by name:

```python
from AutoMAT import *
from AutoMAT import Warning
```

- **`@validator(path.to.definition)`** — a rule for one ECUC definition.
  The function receives the configured value (or container) each time one
  is validated:

  ```python
  from AutoMAT import *

  SecOCDef = autosar.T.EcucDefs.SecOC

  @validator(SecOCDef.SecOCRxPduProcessing.SecOCUseAuthDataFreshness)
  def SecOCAuthDataFreshness(val):
      """Freshness range must fit inside the authentic PDU."""
      position = val.parent().SecOCAuthDataFreshnessStartPosition.val()
      length = val.parent().SecOCAuthDataFreshnessLen.val()
      pdu_len = val.parent().SecOCRxAuthenticPduLayer.SecOCRxAuthenticLayerPduRef.ref().PduLength.val()
      if (position + length) > pdu_len * 8:
          return Error("Sum of start position and length must not exceed PduLength.")
  ```

- **`@validator(autosar_r4p0.SomeType)`** — the same, scoped to a model
  *class* instead of an ECUC definition: the rule runs for every instance
  of that type.

- **`@aggregation_validator(path.to.definition)`** — a rule for an ECUC
  group (container/parameter/reference def). The function receives the
  ecuc aggregation, e.g. to check relations between the members:

  ```python
  @aggregation_validator(SecOCDef.SecOCRxPduProcessing)
  def rx_pdus_consistent(aggregation):
      if len(list(aggregation)) >= 100:
          return Warning('too many Rx PDUs')
  ```

- **`@aggregation_validator(autosar_r4p0.SomeType.binding_name)`** — the
  schema-aggregation variant; this one receives two arguments, the owning
  container and the aggregation:

  ```python
  @aggregation_validator(autosar_r4p0.ARPackage.element)
  def limit_elements(container, aggregation):
      if len(aggregation) >= 100:
          return Error('too many elements')
  ```

Registration happens when the decorator runs — importing a rule module is
what installs its rules.

### Loading rules

Rule modules are tied to their BSW module through the implementation: the
`BswImplementation` referenced by the module configuration's
`MODULE-DESCRIPTION-REF` lists them in `USED-CODE-GENERATOR` as
comma-separated `RULE:<file>` entries, resolved relative to the directory
of the arxml file that defines the implementation.

Tools that want a module's rules follow that chain — module configuration
→ `moduleDescription.ref()` → `usedCodeGenerator.val()` → each `RULE:`
entry — import the file as a module and call its `main('')` if it defines
one. In a build, the rule files simply run as loader scripts
(`python -m AutoMAT -s the_rules.py ...`); any way of importing the module
registers its rules, after which `validate()` picks them up everywhere.
