# Five-seed synthetic sensitivity

**Sensitivity on the same synthetic footprint data; not tuned performance.**
The baseline seed was 20261231. These are five additional independent
synthetic runs using the same generator, matching settings (10 m candidate
radius, 10% under-declaration threshold, 1 m ambiguity margin), and evaluation
procedure. Ground truth was used only by the evaluation stage.

| Seed | Correct / matched | Match accuracy | No-holding precision | No-holding recall | Under-declaration precision | Under-declaration recall |
|---:|---:|---:|---:|---:|---:|---:|
| 20261232 | 770/877 | 87.8% | 76.3% | 76.3% | 65.0% | 93.7% |
| 20261233 | 760/877 | 86.7% | 86.8% | 86.8% | 62.3% | 90.5% |
| 20261234 | 781/877 | 89.1% | 77.6% | 77.6% | 69.0% | 93.7% |
| 20261235 | 770/877 | 87.8% | 76.3% | 76.3% | 65.4% | 89.5% |
| 20261236 | 768/877 | 87.6% | 80.3% | 80.3% | 64.9% | 89.5% |

Ranges across the five added seeds:
- Match accuracy: 86.7% to 89.1%
- No-matching-holding precision / recall: 76.3% to 86.8% / 76.3% to 86.8%
- Possible-under-declaration precision / recall: 62.3% to 69.0% / 89.5% to 93.7%

Each seed's generation files, matcher outputs, evaluation report, and structured
evaluation summary are in its own `seed_*/` folder. All records are synthetic;
no real tax records or personal data are used.
