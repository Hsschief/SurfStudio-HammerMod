# Third-party components

The source contains a subset of cs2-map-mcp 1.5.1 by Rmgs123. It provides DMX, VMAP and mesh support. The standalone subset omits the backup-dependent save method. See [the MIT notice](cs2map/LICENSE).

The Windows build includes the following runtime components. Keep the licenses directory in distributed copies.

- [CPython 3.14.10 and included notices](licenses/python.txt), including libffi
- [NumPy 2.5.3 and wheel notices](licenses/numpy.txt), including OpenBLAS and GCC runtime terms
- [Tcl](licenses/tcl.txt) and [Tk](licenses/tk.txt) 9.0.4
- [LibTomMath](licenses/libtommath.txt) and [zlib](licenses/zlib.txt)
- [OpenSSL 3.5.9](licenses/openssl.txt)
- [PyInstaller 6.22.3](licenses/pyinstaller.txt), including its bootloader exception and runtime hook terms

Microsoft Visual C++ runtime files are included with the Python and NumPy Windows distributions. CS2, Workshop Tools, Steam and Valve map templates are supplied by the user. No game installation files are included in this release.
