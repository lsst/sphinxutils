# Sources of the cppapi test XML

The Doxygen XML in `tests/roots/test-cppapi/_doxygen/xml` is generated from
these files. To regenerate it, run Doxygen 1.13 in this directory and copy
`xml/*.xml` (except `Doxyfile.xml`) to `tests/roots/test-cppapi/_doxygen/xml`:

```sh
doxygen Doxyfile
```
