# Product note: field verification of synthetic property-gap flags

## Purpose

This demonstration prioritizes buildings for human review; it is not an
automated tax assessment. Google Open Buildings V3 outlines are screening
geometry, not legal boundaries or floor area. Every holding, declared area,
and tax record in the demonstration is synthetic.

## Who verifies

A municipal property-tax assessment officer should own each case. A trained
field-survey worker can confirm the structure and entrance location, while a
second officer reviews ambiguous matches, disputed records, and any proposed
correction. The map and tiered list support verification; neither tier should
trigger a bill, penalty, or enforcement action by itself.

## How disputes work

Show the resident or authorized representative the specific record and
measurement basis, invite corrections, and record the response. A disputed
case should be marked pending, reviewed by a second officer, and revisited
when evidence or location is unclear. Keep the original value, proposed
correction, reason, date, and reviewer in an auditable change log. Allow a
clear route to contest the result and do not treat silence as agreement.

## Privacy rules

This study uses synthetic register and tax data only. A real deployment should
collect only fields necessary for verification, provide appropriate notice,
restrict access by role, encrypt data in transit and at rest, set retention
and deletion rules, and avoid publishing names, contact details, account
numbers, or individual holding locations. Public outputs should be aggregated
and should not expose a household or taxpayer. Do not copy real data into this
synthetic demonstration.

## Why surveys should capture holding ID and entrance location

A stable municipal holding ID lets the survey join a field observation to the
correct register row without relying on a building-shape guess. A surveyed
entrance point is more useful for access and routing than a polygon centroid,
and can distinguish adjacent buildings whose footprints overlap or whose
centroids are close. Record the point's accuracy, capture time, and verifier
so later users can judge whether it is suitable for matching.

## Current demonstration results

| Metric | Original run (seed 20261231) | Five additional seeds |
|---|---:|---:|
| Correct building match accuracy | 86.1% | 86.7–89.1% |
| No-matching-holding precision | 72.4% | 76.3–86.8% |
| No-matching-holding recall | 72.4% | 76.3–86.8% |
| Possible-under-declaration precision | 59.1% | 62.3–69.0% |
| Possible-under-declaration recall | 85.3% | 89.5–93.7% |

These are sensitivity results from artificial data on the same footprint
sample, not tuned performance or estimates of real-world accuracy. The
field-verification list includes only buildings with at least one matcher gap
flag; confidence, overlap, and large-size source flags are retained as
context columns and do not by themselves put a building on the list.
