# November source record

The following is a historical account of the original selection. The current revision uses the published files as its baseline. Its [additional evidence register](PUBLIC_PROVENANCE.csv) identifies the source bytes used here.


The November selection considered 205 within-package unique items from two historical sources. It retained 59 items with recorded transformations. Their underlying source hashes were taken from the historical register. The present verification uses the published snapshot and does not reconstruct unavailable private inputs.

## Boltz-2 official sources (v2.2.1)

| File | Recorded Git blob SHA1 | Official source |
| --- | --- | --- |
| trunkv2.py | ebd7a2ec6160307076b226b0d7d3ef1bfb376c29 | https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/model/modules/trunkv2.py |
| transition.py | 8bab809375efe56fb8397af341db5af7cc39a071 | https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/model/layers/transition.py |
| outer_product_mean.py | 9a4a607d0f2da30539eb8a9bcf3a6d5b3f90f9db | https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/model/layers/outer_product_mean.py |

Official code retrieved on 4 November 2026 was inspected for the existing chunking branches and final-projection initialization calls. The Git blob hashes match the historical fingerprints when preserving the official single trailing newline; a text-tool-added extra terminal newline is a presentation artifact and is not called an exact downloaded source blob. The official `final_init_` calls and historical author-method excerpts identify why Step 3 zero outputs are insufficient and why Step 4 substituted test-only final weights. No official implementation is included in the public payload. License: https://github.com/jwohlwend/boltz/blob/v2.2.1/LICENSE (MIT).

## Microsoft semantics

- https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information — JobMemoryLimit and peak counters.
- https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information — job-wide committed-memory limit and kill-on-close flags.

The API definitions do not convert the small-worker saved tests into a production safety guarantee. The observed peak-counter/cap difference remains explicit.

