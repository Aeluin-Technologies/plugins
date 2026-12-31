# Private model and statistical snapshots

## Acceptance protocol

Verify the SHA-256 of the reviewed adapter file against all three manifest
entries. Before serving, compare the raw artifact with an independent pin.
Test a complete byte-for-byte authenticated GET, wrong-worker rejection,
malformed UTF-8, format substitution, empty input, over-limit input, altered
bytes and timestamp rejection. Repeat the GET on a real model and Eurostat
file outside the wheel. Require a matching SHA-256 and exact length. Keep
the original license and source retrieval records with each input.
Run downstream parser comparisons separately. Never infer provider
authorization, Gateway acceptance or Vision delivery from adapter tests.

## Deployment

`dynare-model-source`, `sdmx-source` and `ecb-rtd-source` declare `https` and
`economics-snapshot`. Their adapter bundle is the single
`acquisition/__init__.py` module in this wheel. Verify its exact bytes,
the full wheel, SDK, dependencies and runtime image independently. The
manifest hash alone cannot attest the running workload.

In the private WSGI server's composition root, choose exactly one factory
per instance. Supply bytes from a bounded read-only selection, the approved
artifact SHA-256, a unique secret from the worker credential domain and
the retrieval time from a trusted receipt. Do not copy these settings into
the manifest or Studio.

```python
from galadril_plugins.economics.acquisition import dynare_source, sdmx_source

model_app = dynare_source(model_bytes, model_sha256, model_token)
series_app = sdmx_source(
    csv_bytes, csv_sha256, series_token, acquired_at=receipt_time, structure=dsd
)
```

Serve each instance separately behind a hardened TLS proxy. Restrict its
peer to the corresponding worker. Enforce header, body and concurrency
limits, reject duplicate credentials and disable caching, compression and
request logging. Use the fixed `plugin` driver and `/snapshot` path,
empty username and the corresponding unpadded base64url token generated
from 32 random bytes. Reject files above the grant or 8 MiB, whichever
is lower. Provision separate grants and rotate snapshots together with
their approved selection and generation. Probe before activation.
Suspension and revocation remain Gateway operations.

- For Dynare, use a plain UTF-8 `.txt` destination with `text/plain` and
  Bronze parser `text`. Retain the original .mod digest and independently
  pin any included files. Only the [isolated parser](../dynare/README.md)
  may interpret the input. Acquisition checks text representation alone.
- For Eurostat, use `.csv` with `text/csv` and parser `csv` for tabular
  projection. Preserve the authorized original and retrieval receipt
  separately for [precision-sensitive SDMX replay](../sdmx/README.md).
  Bronze may infer numeric fields as floating point. Never reconstruct
  original data from those rows. Pass the reviewed DSD to enforce codelists
  and dimension order. No publication dates are inferred.

The worker captures only the bytes. Bind filename, media type, destination
and GOL revision in a matching published source. A capability declaration
does not activate a reader. Execute approved algorithms only downstream
under a fresh authorization. No plugin code runs inside Intake.

## Adapter qualification

On 2026-12-30 a loopback WSGI server served seven independent authenticated
GETs from the actual captures. Each returned HTTP 200 without compression or
partial content and matched the original length and SHA-256. All six CSVs
used their corresponding SDMX structure, with its digest independently
checked against the download receipt before parsing. The model check
compared with the local source file, without independent author attestation.
The [model](../dynare/README.md) and [series](../sdmx/README.md) owners
document retrieval and interpretation separately.

| Capture | Bytes | SHA-256 |
| --- | ---: | --- |
| Smets–Wouters model | 8870 | `cd2790c33f253d6b8e6205423935642bf9b103a9217bfa261eb75b55be5de9c8` |
| GDP EA21 + FR | 27482 | `7188d18a1dde6240a50dccd30cfce9901b494e5faf95e78a088cea38de6d288b` |
| Industry EA21 + FR | 68601 | `7b52b1deeb33fc38b599beaf440e7ed846e050f29ca4f90da8404cae63f169a5` |
| Unemployment | 65400 | `976561bab57476792af7d6a13b7aadf2f005901bf23a5cc6fca7efb79182fb37` |
| HICP index | 53138 | `010634f8872b2cb2afe1a5614a34f90dee5b91df8de248bc56b906bea1dc5579` |
| Inflation | 48744 | `6c9b4d84c8ccc59434931939e81d02e337b16cde34d94e99f294842f82d7bf00` |
| GDP EA20 + FR | 27482 | `32f7ef3e057b29a8d69d7d48b38dac278fe86033783417af34a6af2dfd0db12c` |

This used an HTTP client and temporary loopback ports. Private TLS, image
pinning, live worker leases, quarantine, Bronze preparation, downstream
service isolation and Vision delivery require a separate qualification.

## ECB archives

Use `rtd_source(payload, digest, credential, acquired_at=receipt_time)` for
a single ECB RTD CSV. Select a separate reviewed source and credential for
each period partition and preserve the original bytes and UTC capture
receipt. Apply the same CSV destination and Bronze controls as for Eurostat.
Do not split revision sequences or combine periods from different series.

Direct WSGI GET tests on the GDP archive and two industrial partitions
returned 200 with byte-identical responses of 7,262,852, 6,716,409 and
4,296,068 bytes respectively. [Source receipts](../sdmx/README.md)
document all three captures. The 11,012,121-byte industrial reference
download remains outside the adapter. The ECB check did not exercise a
network server or the Gateway.
