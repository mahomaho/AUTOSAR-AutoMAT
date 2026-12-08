# AutoMAT — AUTOSAR ARXML object model + script runner

Distributed on PyPI as **`AUTOSAR-AutoMAT`** (the import name is **`AutoMAT`** — see
[Install](#install)).

`AutoMAT` provides a Pythonic interface to read, navigate, edit and save
AUTOSAR `.arxml` files. The object model is generated from the AUTOSAR XSD
schemas (4.2.2 / 00049 / 00052 / 00054 / 00055) so every class, attribute and
sub-container is a typed Python attribute — no XPath, no XML walking.

```python
from AutoMAT import autosar, LoadFile

LoadFile("MyModule_config.arxml")

# Walk the model with normal attribute access
ecu = autosar.MyEcuPackage.MyEcuc.MyContainer
for port in ecu.subContainer:
    print(port.shortName.val(), port.parameter['MyParam'].val())

# Edit through the Editor wrapper
autosar.editor().MyEcuPackage.MyEcuc.MyContainer.MyParam = 42
autosar.editor().save()
```

The [AutoMAT manual](https://github.com/mahomaho/AUTOSAR-AutoMAT/blob/master/AutoMAT/AutoMAT_guide.md) guides
through the object model, the editor and BSW (ECUC) configuration. It is also installed with the package, as
`AutoMAT_guide.md` in the `AutoMAT` package folder.

## Install

```sh
pip install AUTOSAR-AutoMAT
```

Import as `AutoMAT`; the distribution name is `AUTOSAR-AutoMAT` because the
shorter `automat` is taken on PyPI:

```python
from AutoMAT import autosar, LoadFile
```

pip downloads the source, generates the newest AUTOSAR release it ships
(00055) from its schema and compiles AutoMAT with Cython on your machine.
This needs a C++ compiler: gcc/g++ and the Python headers (python3-dev)
on Linux, the Xcode command line tools on macOS. On Windows the install
uses the Visual Studio Build Tools when they are there, else a MinGW
clang on PATH, else it installs the LLVM MinGW clang toolchain with
winget, for the current user and without admin rights. The first install
takes a while (add `-v` to follow it); pip keeps the built package for
later installs with the same Python.

GoMAT, the browser/editor, needs the GUI extra (PySide6):

```sh
pip install "AUTOSAR-AutoMAT[gui]"
GoMAT "configs/**/*.arxml"
```

pip puts the `AutoMAT` and `GoMAT` commands in Python's `Scripts` (Windows)
or `bin` folder, and warns if that folder is not on PATH.
[pipx](https://pipx.pypa.io) installs them in an environment of their own
and puts them on PATH: `pipx install "AUTOSAR-AutoMAT[gui]"`.

### From the repository

The repository holds no generated or compiled files. Generate the release
and compile in place:

```sh
pip install Cython setuptools
python setup.py build_ext --inplace
```

`AUTOSAR_RELEASE=AUTOSAR_00054` selects another release. The XML engine
(`_xmlbridge`) has no Python fallback, so a C++ compiler is always needed.

## Quick start

### Running a script against an `.arxml` set

```sh
python -m AutoMAT "configs/**/*.arxml" -s my_check_script.py
```

- Positional arguments are arxml files or recursive globs (`**`).
- `-s` runs a script; repeat `-s` to chain scripts.
- `-R AUTOSAR_00055.xsd` selects the schema (defaults to env
  `AUTOSAR_RELEASE` or AUTOSAR 00055).

`python -m AutoMAT --help` lists all flags. After `pip install`, the
command `AutoMAT` does the same:

```sh
AutoMAT "configs/**/*.arxml" -s my_check_script.py
```

### Programmatic use

```python
from AutoMAT import autosar, LoadFile, ModelNone

LoadFile("input.arxml")

# Read with `.val()` to coerce a leaf to its Python value.
for sig in autosar.MySwc.signals:
    print(sig.shortName.val(), sig.dataConstr.ref())

# Walk-up bindings (e.g. SwDataDefProps -> SwDataDefPropsConditional)
# are transparent: just read through the parent.
print(autosar.MySwc.mySignal.swDataDefProps.displayFormat.val())

# Missing children read as `ModelNone` (singleton); chain doesn't raise.
if autosar.MySwc.mySignal.swDataDefProps.invalidValue is ModelNone:
    print("no invalid-value configured")
```

### Editing through the Editor

```python
import AutoMAT
ed = AutoMAT.autosar.editor()

# Set a typed value
ed.MyPkg.MyEcuc.MyContainer.MyIntParam = 7

# Create a sub-container on demand
ed.MyPkg.MyEcuc.MyContainer["NewSub"]

# Persist
ed.save()
```

## What's in the box

| Module | Role |
| --- | --- |
| `AutoMAT.autosar_r4p0` | Generated AUTOSAR class hierarchy (typed) |
| `AutoMAT.complexbase` | Element / Elements / DictElements descriptors, the parser, `ContainerBase` |
| `AutoMAT.edit` | `Editor` wrapper for in-place mutation |
| `AutoMAT.simplebase` | Leaf value types (numbers, strings, enums, refs) |
| `AutoMAT.support` | `ModelNone`, `default`, `validator`, `aggregation_validator` |
| `AutoMAT.files` | File handle tracking + `unloadallfiles()` |

## CLI reference

```text
python -m AutoMAT [-s SCRIPT]... [-d] [-v] [-e] [-p PATH ...] [-P]
                  [-R AUTOSAR_<release>.xsd] [arxml ...]
```

| Flag | Meaning |
| --- | --- |
| *(positional)* | arxml files or globs (`some/**/*.arxml` recursive) |
| `-s SCRIPT` | run SCRIPT after load. Repeatable. Quote to pass args: `-s "foo.py a b"` |
| `-R` | AUTOSAR schema version |
| `-p PATH` | prepend PATH to `sys.path` so scripts can import from it |
| `-v` | verbose timing + debug prints |
| `-d` | enable `faulthandler` (segfaults show a Python traceback) |
| `-e` | stop on first failing script |
| `-P` | cProfile each script (writes `<script>.profile`) |
| `@argfile` | read additional args from `argfile` (one per line) |

## License

GPLv3 — see [`LICENSE`](LICENSE).
