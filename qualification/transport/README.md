# Local runtime distribution experiment

See the [technical library and PackageCompiler review](libraries.md) for
source revisions and the proposed admission criteria.

## Protocol declared before execution

Run `//qualification/transport:distribution` explicitly, uncached on one
Linux x86_64 executor with external networking blocked. Keep all test images
inside a temporary directory, with no publication. Use the same [Python and
Julia scalar workload](../julia/README.md#follow-up-timing-protocol) and
the existing Bazel runtime inputs. Compare portable application archives
on the same OS, not containers. Include each interpreter and standard
library with its script, using Julia's supplied runtime tree and CPython
3.13's interpreter, shared library and standard library. Exclude Python's
third-party packages and bytecode caches. Normalize tar owner and timestamps
and use gzip level 1 for both. Keep each archive below 384 MiB.

Record packaging wall time once per engine. Alternate order over five pairs
of independent empty destination directories. In each, measure a cold local
Unix socket delivery, fsync, SHA-256 verification, extraction and execution.
Reuse the archive and extracted directory for one warm delivery and execution.
Each exchange sends a 32-byte digest and one-byte hit or miss response.
Record actual application payload bytes separately. Reject a corrupted hit,
a short transfer, inconsistent identity or numerical disagreement. Check all
27 result triples, finite at relative or absolute tolerance 1e-10. Enforce
fresh interpreter processes for both states. Cold and warm refer to the
destination cache. OS pages and source archives may already be resident.

Record logical and allocated regular-file bytes at the destination after
extraction. Deduplicate hard links, skip symlinks and count the archive
separately. Report median and range. No WAN, remote cache, registry,
container layering, billing or physical disk inference follows. Host
system libraries and kernel stay outside both images. No elapsed time or
size is a promotion criterion.

## Results

[BuildBuddy 7de9f8c5](https://app.buildbuddy.io/invocation/7de9f8c5-58d5-4e00-9376-5a95ab930c7d)
passed the transport checks and all 540 numerical rows across 20 workers.
Each row contained three outputs checked against the first Python process.
The [raw observations](results.txt) use nanoseconds and bytes. PACK gives
engine and packaging time. DELIVERY gives engine, pair, state, sent payload,
archive logical and allocated bytes, tree logical and allocated bytes,
transfer with integrity checking, extraction and worker time, in that order.
Tree counts precede the worker so the second Python count includes its
3,416-byte explicitly compiled workload file. The warm directory belongs to
the same test and trust domain. Only the archive digest is checked again.

Packaging took 3.407 s in Python and 5.216 s for Julia, both using the Python
harness. Values below are medians [minimum, maximum] in milliseconds.

| Operation | Python 3.13.13 | Julia 1.10.14 |
|---|---:|---:|
| Cold delivery | 164.220 [163.806, 170.935] | 253.895 [247.312, 260.370] |
| Cold extraction | 1183.770 [1168.957, 1218.003] | 2241.292 [2233.712, 2316.856] |
| Cold worker | 378.273 [373.458, 440.699] | 230.032 [227.880, 254.697] |
| Warm delivery | 141.468 [140.874, 158.456] | 220.704 [220.311, 222.996] |
| Warm worker | 375.440 [367.502, 378.713] | 233.416 [228.414, 256.977] |

Byte counts were constant over all five pairs.

| Destination bytes | Python | Julia |
|---|---:|---:|
| Cold payload and archive logical size | 125,466,213 | 197,309,879 |
| Warm payload | 0 | 0 |
| Archive allocated | 125,468,672 | 197,312,512 |
| Cold tree logical | 382,893,989 | 627,705,880 |
| Cold tree allocated | 384,471,040 | 632,934,400 |
| Warm tree logical | 382,897,405 | 627,705,880 |
| Warm tree allocated | 384,475,136 | 632,934,400 |

A cache hit avoided payload retransmission, but retained the 33 control
bytes and two complete archive reads for integrity. On this host the Julia
worker ran faster while the larger Julia package took longer to deliver and
extract. This exercise measures one archive construction choice, a local
data path and the three scalar kernels. It does not rank production engines.
