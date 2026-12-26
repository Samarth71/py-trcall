# Changelog

## 0.6.0
- Concurrent cache misses now share one call.
- Fixed: a late success no longer closes an open circuit.
- Fixed: `explore` rejects async scenarios instead of passing them.
- Safer temporary files for tapes.

## 0.5.0
- Added `heal`.

## 0.4.0
- Added Chaos Explorer (`explore`).

## 0.3.0
- Code split into `resilience` and `replay` packages.
- Fixed: open circuits are no longer retried.
- Fixed: `guard` stats count errors hidden by `default`.
- Fixed: replayed exceptions keep their original arguments.
- Fixed: CLI reports non-executable commands.
