# R94 completed — Q02 Linux cache-cleared process readiness (2026-12-24 Asia/Shanghai)

Main 163c15a3eadb3fc55364e03513e9b9e03bb46fbb; archive HEAD before report 6adf5331dc914008069e973b55bdd4c827d49cae. [Run 51368607729](https://github.com/tims-SP/github-actions-lab/actions/runs/51368607729): native and persist jobs both successful. Read all 6,719 lines returned by native-job log endpoint, archived [paired.json](../runs/51368607729-1/paired-native-cold-r94-linux/paired.json) and [probe](../runs/51368607729-1/paired-native-cold-r94-linux/paired_probe.py). Independently recomputed medians; 16/16 actual launches passed; all recorded initial and final center colors exactly red and blue, 320x240 windows. Eight cold trials have post-clear Cached 324660–325232 kB; sudo cache clear checked by driver. ABBA repeated twice, each block cold then warm, same runner, same pins, fresh per-block XDG_CACHE_HOME.

| engine | mode | n | observed readiness ms (raw) | median ms | median CPU s | median RSS MiB | median threads |
|---|---|---:|---|---:|---:|---:|---:|
| Rune | cold | 4 | 601.750, 555.786, 353.856, 350.222 | 454.821 | 0.160 | 122.699 | 21 |
| GPUI | cold | 4 | 817.650, 752.468, 907.709, 981.593 | 862.680 | 0.395 | 127.068 | 26 |
| Rune | warm | 4 | 133.827, 133.360, 117.869, 119.111 | 126.236 | 0.145 | 117.340 | 21 |
| GPUI | warm | 4 | 222.396, 221.573, 223.285, 223.717 | 222.841 | 0.160 | 119.660 | 27 |

GPUI/Rune median observed readiness ratios 1.897 cold, 1.765 warm; Rune 47.3% and 43.4% lower observed latency respectively in this fixture. Four samples per cell; cold dispersion substantial, no population claim. CPU and RSS measured after readiness observation, not peak or total idle cost. Linux Xvfb software Vulkan; window polling, moving and screenshot subprocess overhead included. Not exact first frame/physical scanout, reboot cold start, production app startup, or mobile/Web performance. Screenshots archived, not independently decoded this audit. Q02 advances, full Q02 gate remains partial. Do not repeat same bounded R94 workload. No upstream/Cavetto edits.
