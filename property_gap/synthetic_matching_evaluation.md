# Synthetic matching evaluation

**Evaluation only; not tuned performance.** The step 4 matches and settings were read as the unchanged baseline. Ground truth was used only to score baseline and in-memory sensitivity assignments; the matching assignments themselves use footprints and the synthetic register.

## Baseline correct matches

Correct means the assigned synthetic holding's ground-truth footprint ID equals the matched building. Baseline holdings matched: 877 of 877.
Overall correct assignments: 755 of 877 (86.1%).

| Match type | Ambiguity | Holdings | Correct | Correct share |
|---|---|---:|---:|---:|
| Inside | not ambiguous | 440 | 396 | 90.0% |
| Inside | ambiguous | 71 | 54 | 76.1% |
| Nearby | not ambiguous | 177 | 167 | 94.4% |
| Nearby | ambiguous | 189 | 138 | 73.0% |

## Gap-flag evaluation by building

Non-ambiguous results exclude the 260 buildings whose baseline match was marked ambiguous; the remaining 693 eligible-building cases are scored. Unmatched buildings are included as non-ambiguous.

| Gap flag | Cases | Subset | Excluded ambiguous | TP | FP | FN | Precision | Recall |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| No matching holding | All eligible | 953 | 0 | 55 | 21 | 21 | 72.4% | 72.4% |
| No matching holding | Non-ambiguous | 693 | 260 | 55 | 21 | 10 | 72.4% | 84.6% |
| Possible under-declaration | All eligible | 953 | 0 | 81 | 56 | 14 | 59.1% | 85.3% |
| Possible under-declaration | Non-ambiguous | 693 | 260 | 57 | 23 | 8 | 71.2% | 87.7% |

Under-declaration false positives caused by a wrong holding-to-building assignment: **56** of 56 total under-declaration false positives.

## Distance check

At the baseline 10 m radius, 877 holdings were assigned. Of those, 40 assignments were farther than 5 m and 9 were farther than 8 m; maximum distance was 9.94 m and the empirical 95th-percentile distance was 4.70 m. The 10 m global assignment reproduced the saved baseline pairs exactly: **yes**.

## Sensitivity on the same synthetic data

The distance table changes only the candidate radius; under-declaration threshold does not affect matching. Maximum matches increase by 22 from 5 to 8 m, then by 1 from 8 to 10 m. Thus, extending the radius permits additional matches; this does not establish that each baseline edge over 5 m was individually necessary. No baseline matches or settings were changed.

| Candidate radius (m) | Matched holdings | Ambiguous matches | No-holding TP | FP | FN | Precision | Recall |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 854 | 244 | 58 | 41 | 18 | 58.6% | 76.3% |
| 8 | 876 | 258 | 56 | 21 | 20 | 72.7% | 73.7% |
| 10 | 877 | 260 | 55 | 21 | 21 | 72.4% | 72.4% |

| Radius (m) | Under-declaration threshold | Matched holdings | Ambiguous matches | TP | FP | FN | Precision | Recall |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 5% | 854 | 244 | 84 | 51 | 11 | 62.2% | 88.4% |
| 5 | 10% | 854 | 244 | 84 | 48 | 11 | 63.6% | 88.4% |
| 5 | 15% | 854 | 244 | 76 | 43 | 19 | 63.9% | 80.0% |
| 5 | 20% | 854 | 244 | 68 | 40 | 27 | 63.0% | 71.6% |
| 8 | 5% | 876 | 258 | 82 | 55 | 13 | 59.9% | 86.3% |
| 8 | 10% | 876 | 258 | 82 | 52 | 13 | 61.2% | 86.3% |
| 8 | 15% | 876 | 258 | 74 | 47 | 21 | 61.2% | 77.9% |
| 8 | 20% | 876 | 258 | 67 | 41 | 28 | 62.0% | 70.5% |
| 10 | 5% | 877 | 260 | 81 | 59 | 14 | 57.9% | 85.3% |
| 10 | 10% | 877 | 260 | 81 | 56 | 14 | 59.1% | 85.3% |
| 10 | 15% | 877 | 260 | 73 | 51 | 22 | 58.9% | 76.8% |
| 10 | 20% | 877 | 260 | 66 | 44 | 29 | 60.0% | 69.5% |
