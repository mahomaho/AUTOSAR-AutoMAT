# Changelog

## 1.0.2

### Bugs

- On Windows without the Visual Studio Build Tools, the install stopped with "Microsoft Visual C++ 14.0 or greater is
  required" instead of compiling with clang.

## 1.0.1

### Enhancements

- Integer values beyond 2**53, such as 64-bit unsigned maximums, are read and written exactly.
- Limits are read in every notation of the AUTOSAR Limit type, octal and binary included.
- An open limit beyond 2**53 excludes only the bound itself.
- A limit given as a formula, which AutoMAT does not evaluate, or as AUTOSAR's blueprint placeholder `undefined`
  reads as unbounded and stays in the file; a formula is reported with a warning.
- Any other limit that is no number is reported and deleted when saved, like any other invalid value; it read as
  unbounded before.
- Scripts written for AutoMAT before 1.0 can name the reference of a ...RefConditional after its target type, as in
  `implementedEntry.append().BswModuleEntry = entry`.
- GoMAT no longer needs lxml: the `gui` extra installs PySide6 only.
- The AutoMAT manual is installed with the package, as `AutoMAT_guide.md` in the `AutoMAT` package folder.
- On Windows without the Visual Studio Build Tools, the install compiles with clang, installing the LLVM MinGW
  toolchain with winget when it is missing.
- The validator is installed with the package, as `AutoMAT/validate.py`, to run with `AutoMAT -s`.

### Bugs

- Raising a value read through `default()` to a power rounded large results, rejected a modulus, and as exponent
  raised the base to itself.

## 1.0.0

- First release on PyPI as `AUTOSAR-AutoMAT`: `pip install AUTOSAR-AutoMAT` generates AUTOSAR R26-11 (00055) from
  its schema and compiles AutoMAT on your machine.
- The commands `AutoMAT` and `GoMAT`; GoMAT needs the `gui` extra.
