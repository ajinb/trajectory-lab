### p2_t1

| Corpus | Observations | Characters | Never referenced (count) | Never referenced (chars) | Mean later references |
|---|---:|---:|---:|---:|---:|
| SWE-agent | 2,115,623 | 3.14 B | 37.3% | 12.1% | 1.16 |
| OpenHands | 4,316,760 | 10.71 B | 37.6% | 12.9% | 2.09 |

### p2_t2

| Corpus | Observation kind | Share of chars | Never referenced | Identifier utilization | Line utilization | Median chars |
|---|---|---:|---:|---:|---:|---:|
| OpenHands | `bash_test` | 46.5% | 21.7% | 4.5% | 26.3% | 6,581 |
| OpenHands | `view` | 28.1% | 16.9% | 11.9% | 17.1% | 1,443 |
| OpenHands | `bash_python` | 9.7% | 31.6% | 13.7% | 19.9% | 880 |
| OpenHands | `bash_inspect` | 6.6% | 46.9% | 8.4% | 24.3% | 449 |
| OpenHands | `edit_result` | 5.1% | 7.3% | 32.8% | 27.8% | 1,250 |
| OpenHands | `bash_other` | 2.2% | 59.5% | 4.4% | 20.8% | 307 |
| OpenHands | `bash_git` | 1.3% | 36.7% | 9.3% | 19.5% | 754 |
| SWE-agent | `edit_result` | 45.1% | 14.1% | 15.2% | 17.7% | 1,975 |
| SWE-agent | `view` | 39.4% | 18.6% | 7.4% | 12.8% | 3,664 |
| SWE-agent | `bash_python` | 4.9% | 44.3% | 13.9% | 18.3% | 318 |
| SWE-agent | `search` | 4.4% | 38.9% | 16.2% | 30.1% | 206 |
| SWE-agent | `bash_other` | 2.4% | 74.1% | 6.8% | 9.5% | 147 |
| SWE-agent | `bash_inspect` | 2.1% | 69.2% | 6.4% | 9.0% | 145 |
| SWE-agent | `bash_test` | 1.3% | 28.1% | 5.8% | 19.3% | 1,282 |

### p2_t2b

| Corpus | Identifier utilization | Line utilization | Chars in never-used lines |
|---|---:|---:|---:|
| SWE-agent | 11.1% | 15.7% | 83.2% |
| OpenHands | 10.9% | 20.4% | 75.2% |

### p2_t3

| Corpus | References at distance 1 | Far references (≥2) | Far share | First-use distance p50 / p75 / p90 / p99 | Use span p50 / p75 / p90 / p99 |
|---|---:|---:|---:|---|---|
| SWE-agent | 1,230,009 | 1,226,827 | 49.9% | 1 / 1 / 1 / 6 | 1 / 2 / 5 / 28 |
| OpenHands | 1,697,924 | 7,337,901 | 81.2% | 1 / 3 / 9 / 39 | 8 / 23 / 42 / 77 |

### p2_t4

| Policy | OH 32k | OH 128k | OH 512k | SA 32k | SA 128k | SA 512k |
|---|---:|---:|---:|---:|---:|---:|
| FIFO | 42.7% | 4.3% | 0.0% | 15.2% | 0.0% | 0.0% |
| LRU | 41.9% | 2.9% | 0.0% | 3.2% | 0.0% | 0.0% |
| Clairvoyant (furthest next use) | 28.5% | 0.7% | 0.0% | 3.0% | 0.0% | 0.0% |
| LRU, tests transient | 33.3% | 9.7% | 9.4% | 3.6% | 0.6% | 0.6% |
| LRU, >8k chars transient | 31.5% | 18.7% | 18.6% | 3.6% | 1.1% | 1.1% |
| LRU, tests or >8k transient | 31.8% | 22.3% | 22.3% | 4.0% | 1.6% | 1.6% |
| LRU, executions transient | 40.8% | 22.2% | 22.0% | 13.3% | 10.7% | 10.7% |
| LRU, shell inspection transient | 48.1% | 16.5% | 14.7% | 10.7% | 8.0% | 8.0% |
| Last-1 observations (masking) | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| Last-3 observations (masking) | 82.3% | 82.3% | 82.3% | 61.0% | 61.0% | 61.0% |
| Last-10 observations (masking) | 52.6% | 52.6% | 52.6% | 32.5% | 32.5% | 32.5% |

### p2_t5

| Corpus | Budget | Rule chosen on half A | FIFO (B) | LRU (B) | Chosen rule (B) | Clairvoyant (B) | Share of LRU–clairvoyant gap closed |
|---|---:|---|---:|---:|---:|---:|---:|
| SWE-agent | 32k | transient_test | 15.4% | 3.3% | 3.6% | 3.0% | -160% |
| SWE-agent | 128k | transient_test | 0.0% | 0.0% | 0.6% | 0.0% | — |
| SWE-agent | 512k | transient_test | 0.0% | 0.0% | 0.6% | 0.0% | — |
| OpenHands | 32k | transient_large | 42.5% | 41.6% | 31.4% | 28.2% | 77% |
| OpenHands | 128k | transient_test | 4.3% | 2.8% | 9.5% | 0.7% | -308% |
| OpenHands | 512k | transient_test | 0.0% | 0.0% | 9.2% | 0.0% | — |

### p2_t6

| Corpus | Size | Observations | Never referenced | Chars |
|---|---|---:|---:|---:|
| OpenHands | <500 | 1,511,716 | 76.1% | 0.29 B |
| OpenHands | 500-2k | 1,722,383 | 20.7% | 1.86 B |
| OpenHands | 2k-8k | 773,249 | 11.2% | 2.92 B |
| OpenHands | 8k-32k | 309,412 | 9.2% | 5.64 B |
| SWE-agent | <500 | 1,041,133 | 62.7% | 0.20 B |
| SWE-agent | 500-2k | 425,775 | 19.9% | 0.47 B |
| SWE-agent | 2k-8k | 641,853 | 7.9% | 2.36 B |
| SWE-agent | 8k-32k | 6,288 | 12.1% | 0.08 B |
| SWE-agent | >32k | 574 | 13.1% | 0.03 B |

### p3_t1

| Corpus | Runs | Resolved | Mean input tokens / run | Mean output tokens / run | Mean cost / run (no cache) | Mean cost / run (prefix cache) | Cost per resolved (no cache) | Cost per resolved (prefix cache) | Failure tax | Cache saving |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OpenHands | 67,074 | 47.9% | 1,944,331 | 12,967 | $6.03 | $0.93 | $12.57 | $1.94 | 57.6% | 84.6% |
| SWE-agent | 80,035 | 16.7% | 299,920 | 2,970 | $0.94 | $0.18 | $5.64 | $1.05 | 92.0% | 81.3% |

### p3_t1b

| Corpus | Mean cost, resolved run | Mean cost, unresolved run | Ratio | Top-decile share of spend |
|---|---:|---:|---:|---:|
| OpenHands | $0.822 | $1.030 | 1.25× | 19.1% |
| SWE-agent | $0.085 | $0.195 | 2.30× | 34.2% |

### p3_t2

| Corpus | Run length (steps) | Share of runs | Resolve rate | Submit rate |
|---|---|---:|---:|---:|
| OpenHands | 21-30 | 0.3% | 66.3% | 77.6% |
| OpenHands | 31-40 | 6.4% | 67.5% | 97.6% |
| OpenHands | 41-50 | 19.2% | 62.5% | 99.3% |
| OpenHands | 51-60 | 23.0% | 54.8% | 99.6% |
| OpenHands | 61-70 | 18.3% | 45.6% | 99.5% |
| OpenHands | 71-80 | 12.1% | 40.0% | 99.1% |
| OpenHands | 81-100 | 20.6% | 27.1% | 57.5% |
| SWE-agent | 1-10 | 25.4% | 25.4% | 92.0% |
| SWE-agent | 11-20 | 32.0% | 23.7% | 94.0% |
| SWE-agent | 21-30 | 14.5% | 10.6% | 87.3% |
| SWE-agent | 31-40 | 11.3% | 4.8% | 87.9% |
| SWE-agent | 41-50 | 6.9% | 3.7% | 87.7% |
| SWE-agent | 51-60 | 3.3% | 4.8% | 87.8% |
| SWE-agent | 61-70 | 1.7% | 3.7% | 87.4% |
| SWE-agent | 71-80 | 1.0% | 4.8% | 86.8% |
| SWE-agent | 81-100 | 1.2% | 4.1% | 82.7% |
| SWE-agent | 101-150 | 1.6% | 1.8% | 69.5% |
| SWE-agent | 151-1000 | 1.2% | 1.5% | 71.2% |

### p3_t3

| Cap (steps) | OH resolve | OH mean cost | OH cost / resolved | SA resolve | SA mean cost | SA cost / resolved |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0.0% | $0.078 | — | 6.4% | $0.046 | $0.72 |
| 15 | 0.0% | $0.121 | — | 11.7% | $0.067 | $0.57 |
| 20 | 0.0% | $0.167 | — | 14.0% | $0.084 | $0.60 |
| 30 | 0.2% | $0.285 | $140.78 | 15.6% | $0.114 | $0.73 |
| 40 | 4.5% | $0.432 | $9.50 | 16.1% | $0.134 | $0.83 |
| 50 | 16.6% | $0.581 | $3.50 | 16.4% | $0.145 | $0.89 |
| 60 | 29.2% | $0.705 | $2.42 | 16.5% | $0.152 | $0.92 |
| 80 | 42.4% | $0.858 | $2.03 | 16.6% | $0.159 | $0.96 |
| 100 | 47.9% | $0.930 | $1.94 | 16.7% | $0.164 | $0.98 |
| 200 | — | — | — | 16.7% | $0.174 | $1.04 |

### p3_t4

| Value of a resolved issue | OH best cap | OH net / run at best cap | OH net / run uncapped | SA best cap | SA net / run at best cap | SA net / run uncapped |
|---:|---:|---:|---:|---:|---:|---:|
| $0.00 | 5 | $-0.042 | $-0.930 | 5 | $-0.024 | $-0.176 |
| $0.03 | 5 | $-0.042 | $-0.916 | 5 | $-0.024 | $-0.171 |
| $0.09 | 5 | $-0.042 | $-0.887 | 5 | $-0.023 | $-0.161 |
| $0.30 | 5 | $-0.042 | $-0.786 | 5 | $-0.021 | $-0.126 |
| $0.90 | 5 | $-0.042 | $-0.498 | 20 | $0.042 | $-0.026 |
| $3.00 | 100 | $0.508 | $0.508 | 30 | $0.353 | $0.326 |
| $9.00 | 100 | $3.385 | $3.385 | 90 | $1.338 | $1.329 |
| $30.00 | 100 | $13.455 | $13.455 | 200 | $4.843 | $4.842 |

### p3_t5

| Policy | OH resolve (instance-weighted) | OH mean cost / instance | SA resolve (instance-weighted) | SA mean cost / instance |
|---|---:|---:|---:|---:|
| uncapped, up to 1 attempt | 45.7% | $0.929 | 10.5% | $0.191 |
| uncapped, up to 2 attempts | 47.7% | $1.063 | 10.7% | $0.217 |
| cap 100, up to 1 attempt | 45.9% | $0.931 | 10.4% | $0.181 |
| cap 75, up to 2 attempts | 43.5% | $1.091 | 10.7% | $0.201 |
| cap 75, up to 3 attempts | 45.1% | $1.261 | 10.6% | $0.209 |
| cap 50, up to 2 attempts | 21.8% | $1.016 | 10.9% | $0.192 |
| cap 50, up to 3 attempts | 24.5% | $1.400 | 10.6% | $0.205 |
| cap 30, up to 2 attempts | 0.3% | $0.571 | 11.1% | $0.170 |
| cap 30, up to 3 attempts | 0.4% | $0.854 | 11.2% | $0.203 |
| cap 20, up to 1 attempt | 0.0% | $0.167 | 8.8% | $0.086 |
| cap 20, up to 2 attempts | 0.0% | $0.335 | 10.8% | $0.135 |
| cap 20, up to 3 attempts | 0.0% | $0.502 | 11.2% | $0.166 |

### p4_t1

| Corpus | Mutating actions | Unwitnessed | Direct slice: actions p50 / p90 | Direct slice chars p50 / p90 | Closure chars p50 / p90 | Prefix chars p50 / p90 | Median direct / prefix | Median closure / prefix |
|---|---:|---:|---|---|---|---|---:|---:|
| SWE-agent | 493,047 | 28.0% | 1 / 3 | 2,068 / 8,257 | 9,161 / 50,571 | 17,970 / 59,142 | 9.9% | 82.3% |
| OpenHands | 766,809 | 6.8% | 5 / 11 | 19,524 / 55,991 | 61,765 / 132,363 | 95,994 / 171,889 | 21.4% | 74.2% |

### p4_t2

| Corpus | Action | In final patch | Test path | n | Unwitnessed | Median direct-slice chars |
|---|---|---|---|---:|---:|---:|
| OpenHands | edit | yes | no | 204,211 | 0.7% | 9,287 |
| OpenHands | create | no | yes | 181,364 | 1.0% | 33,921 |
| OpenHands | create | yes | yes | 145,611 | 1.4% | 30,151 |
| OpenHands | edit | yes | yes | 54,449 | 3.6% | 9,782 |
| OpenHands | edit | no | yes | 52,420 | 3.3% | 12,083 |
| OpenHands | bash | no | no | 43,370 | 44.4% | 1,188 |
| OpenHands | bash | no | yes | 29,723 | 73.6% | 0 |
| OpenHands | create | no | no | 24,721 | 2.8% | 33,779 |
| OpenHands | create | yes | no | 21,328 | 2.5% | 31,131 |
| OpenHands | edit | no | no | 7,210 | 2.7% | 8,882 |
| SWE-agent | edit | yes | no | 170,044 | 7.3% | 4,196 |
| SWE-agent | edit | yes | yes | 117,831 | 27.2% | 1,233 |
| SWE-agent | create | no | yes | 62,547 | 63.7% | 0 |
| SWE-agent | edit | no | yes | 62,038 | 37.0% | 968 |
| SWE-agent | bash | no | yes | 29,653 | 47.2% | 157 |
| SWE-agent | edit | no | no | 21,847 | 14.9% | 3,273 |
| SWE-agent | create | no | no | 14,007 | 48.4% | 123 |
| SWE-agent | bash | no | no | 9,786 | 44.4% | 178 |

### p4_t3

| Corpus | Action in final patch | Oldest evidence age p25 / p50 / p75 / p90 (steps) | Older than 5 | Older than 10 | Older than 20 | Older than 40 |
|---|---|---|---:|---:|---:|---:|
| OpenHands | no | 27 / 40 / 54 / 79 | 91.9% | 86.5% | 66.5% | 24.5% |
| OpenHands | yes | 25 / 42 / 60 / 88 | 83.8% | 77.2% | 59.5% | 26.6% |
| SWE-agent | no | 2 / 7 / 17 / 112 | 29.0% | 16.6% | 8.4% | 3.9% |
| SWE-agent | yes | 2 / 6 / 19 / 66 | 26.5% | 17.1% | 9.5% | 3.4% |

### p4_t4

| Corpus | Runs with a patch | Median patch mutations | Median slice tokens | Median trace tokens | Median slice / trace | p90 slice / trace |
|---|---:|---:|---:|---:|---:|---:|
| OpenHands | 66,960 | 4 | 17,109 | 55,198 | 31.5% | 147.6% |
| SWE-agent | 69,707 | 2 | 1,758 | 10,833 | 18.2% | 51.8% |

### p4_t5

| Corpus | Runs | Instances (informative) | β unwitnessed in-patch share | SE | z | Mean share, resolved | Mean share, unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|
| OpenHands | 66,960 | 6,306 (1,735) | -0.012 | 0.014 | -0.9 | 1.5% | 1.2% |
| SWE-agent | 69,707 | 3,573 (799) | -0.063 | 0.007 | -9.3 | 12.8% | 19.6% |

### p5_t1

| Capability used | OH runs | OH resolved runs | SA runs | SA resolved runs |
|---|---:|---:|---:|---:|
| `net_pkg_install` | 28.11% | 26.79% | 4.16% | 2.07% |
| `net_fetch` | 1.79% | 1.50% | 1.44% | 0.78% |
| `net_python_http` | 0.36% | 0.32% | 0.01% | 0.01% |
| `delete` | 59.08% | 62.32% | 36.10% | 63.94% |
| `delete_recursive` | 2.15% | 1.79% | 0.83% | 0.82% |
| `git_history` | 7.44% | 6.82% | 0.04% | 0.00% |
| `privilege` | 0.53% | 0.49% | 1.27% | 0.55% |
| `env_mutation` | 2.43% | 1.68% | 0.63% | 0.77% |
| `process_control` | 0.26% | 0.18% | 0.03% | 0.03% |
| `system_path_write` | 0.01% | 0.00% | 0.02% | 0.01% |

### p5_t2

| Corpus | Policy | Runs violating | Resolved runs violating | Median first-violation position | Solvable instances lost | FE β (SE) |
|---|---|---:|---:|---:|---:|---|
| OpenHands | Deny network | 29.3% | 28.0% | 0.12 | 741 (19.5%) | +0.003 (0.005) |
| OpenHands | Deny package install | 28.1% | 26.8% | 0.12 | 722 (19.0%) | +0.002 (0.005) |
| OpenHands | Deny delete | 59.1% | 62.3% | 0.94 | 654 (17.2%) | +0.011 (0.002) |
| OpenHands | Deny recursive delete | 2.1% | 1.8% | 0.79 | 10 (0.3%) | -0.012 (0.008) |
| OpenHands | Deny git history rewrite | 7.4% | 6.8% | 0.71 | 38 (1.0%) | -0.001 (0.005) |
| OpenHands | Deny privilege / system paths | 1.1% | 0.8% | 1.00 | 6 (0.2%) | -0.011 (0.009) |
| OpenHands | Strict (all but delete) | 37.5% | 35.1% | 0.14 | 807 (21.3%) | -0.000 (0.003) |
| SWE-agent | Deny network | 5.4% | 2.8% | 0.18 | 2 (0.2%) | -0.008 (0.006) |
| SWE-agent | Deny package install | 4.2% | 2.1% | 0.18 | 1 (0.1%) | -0.006 (0.005) |
| SWE-agent | Deny delete | 36.1% | 63.9% | 0.85 | 167 (19.9%) | +0.084 (0.005) |
| SWE-agent | Deny recursive delete | 0.8% | 0.8% | 0.75 | 2 (0.2%) | +0.035 (0.022) |
| SWE-agent | Deny git history rewrite | 0.0% | 0.0% | 0.03 | 0 (0.0%) | -0.032 (0.029) |
| SWE-agent | Deny privilege / system paths | 1.4% | 0.6% | 0.12 | 0 (0.0%) | +0.011 (0.006) |
| SWE-agent | Strict (all but delete) | 7.6% | 4.7% | 0.18 | 4 (0.5%) | +0.001 (0.005) |

### p5_t3

| Corpus | Deletes of agent-created files | Deletes of pre-existing files | Unknown | Runs deleting anything | Runs deleting a pre-existing file |
|---|---:|---:|---:|---:|---:|
| SWE-agent | 33,689 | 6,873 | 222 | 36.5% | 2.6% |
| OpenHands | 171,618 | 5,926 | 9,823 | 59.2% | 4.0% |

### p5_t4

| Corpus | Installs of the repository itself | Installs after a missing-module error | Unprompted installs | Runs installing anything | Runs with an unprompted install |
|---|---:|---:|---:|---:|---:|
| OpenHands | 19,853 | 4,057 | 1,197 | 28.0% | 1.3% |
| SWE-agent | 138 | 5,755 | 1,544 | 4.0% | 0.9% |

### p5_t5

| Corpus | Policy | Runs violating | Resolved runs violating | Solvable instances lost | FE β (SE) |
|---|---|---:|---:|---:|---|
| OpenHands | Deny any delete | 57.1% | 60.7% | 553 (14.6%) | +0.010 (0.002) |
| OpenHands | Deny deleting pre-existing files | 4.0% | 3.6% | 23 (0.6%) | +0.000 (0.006) |
| OpenHands | Deny any install | 28.0% | 26.7% | 720 (19.0%) | +0.003 (0.005) |
| OpenHands | Deny installs except the repository itself | 5.9% | 5.3% | 62 (1.6%) | +0.005 (0.007) |
| OpenHands | Deny unprompted installs only | 1.3% | 1.1% | 7 (0.2%) | +0.010 (0.011) |
| SWE-agent | Deny any delete | 36.5% | 64.0% | 169 (20.2%) | +0.082 (0.005) |
| SWE-agent | Deny deleting pre-existing files | 2.6% | 2.6% | 6 (0.7%) | +0.012 (0.011) |
| SWE-agent | Deny any install | 4.0% | 2.0% | 1 (0.1%) | -0.006 (0.006) |
| SWE-agent | Deny installs except the repository itself | 3.9% | 2.0% | 1 (0.1%) | -0.005 (0.006) |
| SWE-agent | Deny unprompted installs only | 0.9% | 0.6% | 0 (0.0%) | -0.011 (0.011) |

### p1_model_target

| Model | Target | Fresh | Stale, shifted | Stale, unshifted | Blind |
|---|---|---|---|---|---|
| Llama 8B | source | 23.0% [22.2, 23.8] (n=10,160) | 25.6% [19.6, 32.7] (n=168) | 53.0% [47.2, 58.8] (n=279) | 29.7% [25.6, 34.2] (n=427) |
| Llama 8B | scratch | 11.2% [10.6, 11.8] (n=11,992) | 0.9% [0.2, 3.1] (n=228) | 7.1% [1.3, 31.5] (n=14) | 69.5% [63.8, 74.7] (n=269) |
| Llama 70B | source | 20.8% [20.6, 20.9] (n=165,218) | 39.5% [37.8, 41.2] (n=3,253) | 47.1% [45.6, 48.6] (n=4,038) | 38.3% [37.0, 39.6] (n=5,499) |
| Llama 70B | scratch | 10.7% [10.5, 10.9] (n=151,921) | 4.1% [3.3, 5.1] (n=1,828) | 20.3% [14.2, 28.3] (n=123) | 53.9% [52.4, 55.4] (n=4,126) |
| Llama 405B | source | 20.2% [18.9, 21.6] (n=3,405) | 13.8% [8.9, 20.8] (n=130) | 69.0% [57.5, 78.6] (n=71) | 26.1% [19.0, 34.6] (n=119) |
| Llama 405B | scratch | 10.1% [9.3, 11.1] (n=4,225) | 81.1% [68.6, 89.4] (n=53) | — | 42.1% [27.9, 57.8] (n=38) |

### p1_lint

| Class | First attempts | Failure | Fails and repeats a line just outside the range | Fails and reasoning names another file | Fails with neither sign |
|---|---:|---:|---:|---:|---:|
| Fresh | 178,783 | 20.9% | 5.8% | 1.2% | 14.0% |
| Stale, shifted | 3,551 | 37.9% | 17.7% | 0.3% | 19.9% |
| Stale, unshifted | 4,388 | 47.8% | 5.0% | 19.5% | 23.7% |
| Partly seen | 1,502 | 25.4% | 7.3% | 1.9% | 16.4% |
| Blind | 6,045 | 37.5% | 2.7% | 8.9% | 25.9% |

### p2_batched

| Budget | Policy | OH miss ratio | OH evictions / run | OH re-read uncached | SA miss ratio | SA evictions / run | SA re-read uncached |
|---:|---|---:|---:|---:|---:|---:|---:|
| 32k | LRU, evict every step | 41.9% | 17.2 | 25.4% | 3.2% | 5.5 | 31.1% |
| 32k | LRU, compact to 75% of budget | 46.5% | 6.4 | 7.8% | 4.8% | 1.6 | 7.4% |
| 32k | LRU, compact to 50% of budget | 51.0% | 4.7 | 3.4% | 8.2% | 1.0 | 3.4% |
| 128k | LRU, evict every step | 2.9% | 4.9 | 10.1% | 0.0% | 0.0 | 0.2% |
| 128k | LRU, compact to 75% of budget | 5.3% | 1.2 | 2.4% | 0.0% | 0.0 | 0.0% |
| 128k | LRU, compact to 50% of budget | 9.0% | 0.9 | 1.2% | 0.0% | 0.0 | 0.0% |

### p3_weighting

| Corpus | Runs | Run-weighted | Instance-weighted | Instances with 5–20 runs | Instances with more than 20 runs |
|---|---:|---:|---:|---:|---:|
| OpenHands | 66,589 | 47.9% | 47.6% | 47.4% (5,970) | 52.1% (178) |
| SWE-agent | 79,328 | 16.9% | 10.3% | 3.4% (2,332) | 26.5% (1,007) |

### p4_dedup

| Corpus | Runs with a patch | Median patch mutations | Median trace tokens | Median slice tokens | Slice / trace, median | Slice / trace, p90 | Closure / trace, median |
|---|---:|---:|---:|---:|---:|---:|---:|
| OpenHands | 66,960 | 4 | 55,198 | 11,873 | 22.5% | 47.9% | 37.7% |
| SWE-agent | 69,707 | 2 | 10,833 | 1,727 | 17.8% | 42.8% | 33.5% |

### p5_cleanup

| Corpus | Policy | Runs denied | Resolved runs denied | Solvable instances lost |
|---|---|---:|---:|---:|
| OpenHands | Deny any delete | 59.2% | 62.4% | 659 (17.4%) |
| OpenHands | Deny any delete, cleanup set aside | 3.3% | 2.5% | 16 (0.4%) |
| OpenHands | Deny deleting pre-existing files | 4.0% | 3.6% | 23 (0.6%) |
| OpenHands | Deny deleting pre-existing files, cleanup set aside | 1.4% | 1.1% | 11 (0.3%) |
| SWE-agent | Deny any delete | 36.5% | 64.1% | 169 (20.2%) |
| SWE-agent | Deny any delete, cleanup set aside | 4.7% | 0.7% | 5 (0.6%) |
| SWE-agent | Deny deleting pre-existing files | 2.6% | 2.6% | 6 (0.7%) |
| SWE-agent | Deny deleting pre-existing files, cleanup set aside | 0.9% | 0.3% | 3 (0.4%) |

