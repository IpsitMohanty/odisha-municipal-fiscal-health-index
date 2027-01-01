# Seed run summary

**Sensitivity on the same synthetic footprint data; not tuned performance.**
These are independent synthetic runs using the same generator, matching settings (10 m candidate
radius, 10% under-declaration threshold, 1 m ambiguity margin), and evaluation
procedure. Ground truth was used only by the evaluation stage.

| Seed | Correct / matched | Match accuracy | No-holding precision | No-holding recall | Under-declaration precision | Under-declaration recall |
|---:|---:|---:|---:|---:|---:|---:|
| 20261231 | 755/877 | 86.1% | 72.4% | 72.4% | 59.1% | 85.3% |

Ranges across the requested seed run(s):
- Match accuracy: 86.1% to 86.1%
- No-matching-holding precision / recall: 72.4% to 72.4% / 72.4% to 72.4%
- Possible-under-declaration precision / recall: 59.1% to 59.1% / 85.3% to 85.3%

Each seed's generation files, matcher outputs, evaluation report, and structured
evaluation summary are in its own `seed_*/` folder. All records are synthetic;
no real tax records or personal data are used.
