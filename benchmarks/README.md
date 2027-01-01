# Performance checks

Every PR runs the required **Blood checks** job. Compare the proposed merge with the exact PR base on the same Ubuntu x86-64 runner. Both builds use release mode. Look in the Actions summary for the comparison and download the `performance` artifact for raw samples, commit IDs and compiler details. Main builds record standalone results. Artifacts expire after 90 days or earlier under repository policy.

When a GitHub release is published, a separate job attaches `performance.json` to that release for longer-term history. It runs without checking out code. Release publication must trigger Actions and permit adding assets. Compare records only for matching workloads and platforms. Runner hardware and load vary across runs.

## Startup v1

Measure a new CLI process from spawn through exit with closed input from the null device and output redirected to temporary files. Verify the exact development line, successful exit and empty stderr every time. Exclude setup and verification from timing. After five warm-ups per binary, alternate order across three rounds of 50 pairs. The summary combines all 150 samples per binary.

A metric fails when its round median increases by **more than both** limits in at least two rounds. Binary size uses the file size directly. These initial limits allow for shared runner noise. Revisit them using repeated measurements on unchanged code.

| Metric | Relative | Absolute |
| --- | ---: | ---: |
| Median elapsed time | 25% | 0.15 ms |
| Median process peak RSS | 25% | 512 KiB |
| Release executable size | 10% | 32 KiB |

P95 is informational. A positive delta means a higher cost. RSS comes from child resource usage and includes runtime overhead. The initial [Mac baseline](https://github.com/danjdewhurst/glyphbolt/commit/c321d9822f2c53b193eb43abd655cc08a2d987a0) measured 1.141 ms median over 300 warm pipe launches on an M4 Pro. Its destination and OS differ from CI. Never use it as a Linux threshold.

## Reproduce locally

Use Python 3.10+ on macOS or Linux and the pinned Blood compiler. Build each trusted revision in its own checkout. From the candidate root run the following, replacing the base path.

```sh
blood build cli.main --release -o ./glyphbolt
python3 -m unittest discover -s benchmarks
python3 benchmarks/compare.py ./glyphbolt --base /path/to/base/glyphbolt
```

Omit `--base` for a standalone measurement. The command overwrites `performance.json`. Keep it outside version control. For a regression, reproduce with the same builds and inspect individual rounds before changing code. The gate covers startup only. Measure builds, rendering, sustained memory use and throughput separately when relevant. When the CLI contract changes, update the workload and its expected output for both revisions and version any incompatible series.
