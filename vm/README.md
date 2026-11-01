# Host simulation support utilities

This directory contains two project-authored, standard-library Python utilities:

- `row_memory.py`: guarded logical byte buffers, tagged synthetic rows, validated row views, and three-plane row copying.
- `trace_stream.py`: ordered binary event digests with first/last samples and optional complete event retention.

These are host support components. Full camera simulation remains incomplete.
No vendor inputs, recorded camera traces, or executable camera images are included.

## Run the synthetic boundary suite

Python 3.9 or later is required. From this directory:

```sh
python3 -I -S -B -m unittest discover -s . -p 'test_row_memory.py' -v
```

The ten retained tests cover logical bounds, unsigned-address wrap, preflight rejection,
guard corruption, generated row bytes, independent copied data, padding, access metrics,
integrity-scan metrics, and resource limits. Their inputs are generated in memory.
No package installation or local research folder is required.

## Memory model scope

Addresses are logical unsigned 32-bit identifiers for Python-owned byte arrays.
They do not access hardware memory. Rows contain generated opaque bytes rather than
camera pixels. Guard bytes and hashes check consistency inside these objects;
they are not a process isolation boundary.

Crop-read metrics and integrity-hash scans are counted separately. A rejected copy
can have zero crop reads while integrity scans still read host memory.
The 40 MiB limits apply to the documented individual buffers and copy preflight,
not to every allocation or total interpreter memory usage.

## Event digest scope

`Stream.instruction(pc, size, registers)` encodes eighteen little-endian unsigned
32-bit words: the supplied address, size, and sixteen register values.
`Stream.memory(...)` encodes the supplied event fields followed by the caller's
raw before-value bytes. The caller must provide consistent sizes, flags, values,
and immutable samples.

The utility records caller-supplied data; it does not execute instructions or verify
that events actually occurred. Digests are not source signatures. Head and tail samples
are bounded, while the histogram grows with unique addresses and `full=True` retains
complete events. The row boundary suite does not separately validate this trace utility.

See `provenance.json` for source identities and the test extraction boundary.
The proposed release uses the project MIT license reproduced in `LICENSE`.
