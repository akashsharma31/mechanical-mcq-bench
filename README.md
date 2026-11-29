# mechanical-mcq-bench

[![tests](https://github.com/akashsharma31/mechanical-mcq-bench/actions/workflows/tests.yml/badge.svg)](https://github.com/akashsharma31/mechanical-mcq-bench/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.9%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)

A bank of 40 original mechanical-engineering multiple-choice questions for evaluating language models, with tools that lint the item writing, score responses and run classical item analysis.

I care about multiple-choice benchmarks being built from real mistakes. A distractor that nobody could believe tells you nothing: a model that skips it has not shown anything. A distractor that stands for a specific error, such as using gauge pressure in the ideal gas law or forgetting to convert rpm to rad/s, tells you what kind of wrong answer a model gives. So every item here records, for each wrong option, the mistake it represents, and every numeric option is computed from the stem by code, so the key and the distractors cannot drift from the arithmetic.

I also think a question bank should be checked the way a test is checked. Item analysis shows which items everyone gets right, which ones nobody does, which ones the stronger respondents miss more often than the weaker ones, and which distractors are never picked. Those items are the ones to rewrite. `mcq-bench` does the lint before the questions are used and the item analysis after, with no dependencies beyond the standard library.

## The bank

`data/questions.jsonl` holds 40 questions, 8 in each of five topics. Every question was written for this repository.

| Topic | Easy | Medium | Hard | Numeric | Conceptual |
| --- | --- | --- | --- | --- | --- |
| thermodynamics | 2 | 4 | 2 | 5 | 3 |
| fluid mechanics | 3 | 3 | 2 | 5 | 3 |
| strength of materials | 2 | 3 | 3 | 5 | 3 |
| machine design | 3 | 3 | 2 | 5 | 3 |
| manufacturing processes | 3 | 3 | 2 | 5 | 3 |
| total | 13 | 16 | 11 | 25 | 15 |

Each record has an `id`, `topic`, `difficulty`, `stem`, four `options`, the `answer`, a worked `explanation` and a `distractor_rationale` that says which mistake each wrong option stands for. Numeric items also carry a `calc` record that names the formula, its inputs as printed in the stem, and the named mistake behind each distractor. The correct answer letters are balanced, 10 each.

### Two sample questions

**TD-02** (thermodynamics, medium)

A reversible heat engine receives 500 kW of heat from a reservoir at 527 °C and rejects heat to a reservoir at 27 °C. Use T(K) = T(°C) + 273. What is the maximum power the engine can deliver?

- A. 187.5 kW
- B. 474.4 kW
- C. 800 kW
- D. 312.5 kW

Answer: D. The Carnot limit uses kelvin: T_H = 527 + 273 = 800 K and T_L = 27 + 273 = 300 K. The efficiency is 1 − 300/800 = 0.625, so the maximum power is 0.625 × 500 kW = 312.5 kW.

- A: Took T_L/T_H as the efficiency, which is the fraction of the heat that is rejected.
- B: Used the Celsius temperatures directly in the Carnot efficiency, 1 − 27/527, instead of kelvin.
- C: Multiplied the heat input by the heat pump COP, T_H/(T_H − T_L), instead of the engine efficiency.

**SM-07** (strength of materials, medium)

A beam with a T-shaped cross-section is bent elastically about a horizontal axis by a pure bending moment. Where does the neutral axis lie?

- A. At mid-depth of the cross-section
- B. At the geometric centre of the web alone
- C. At the outer fibre of the flange
- D. Through the centroid of the cross-section

Answer: D. In pure elastic bending the neutral axis passes through the centroid of the section. A T-section is not symmetric about a horizontal axis, so its centroid is not at mid-depth. The stress is zero on the neutral axis and largest at the outer fibres.

- A: Assumed the neutral axis is always halfway up the section, which holds only for a section symmetric about that axis.
- B: Looked at the web by itself and ignored the flange when locating the axis.
- C: Confused the neutral axis, where the stress is zero, with the fibre of greatest stress.

## Example: lint the bank

```console
$ mcq-bench lint data/questions.jsonl
40 items checked, 0 errors, 0 warnings
```

The exit code is 0 when there are no errors, 1 when there are, and 2 when a file cannot be read. `--strict` also fails on warnings and `--json` prints machine-readable output.

## Example: recompute the numeric answers

`scripts/build_numeric.py` recomputes the correct value of each of the 25 numeric items from the inputs in its `calc` record, using standard textbook formulas, and checks that the keyed option matches within 1 %. It also recomputes each named mistake and checks that the distractor it is attached to matches that wrong calculation. The constants (g = 9.81 m/s², water at 1000 kg/m³, air R = 287 J/(kg·K), steel E = 200 GPa and so on) are stated in the stems. The same check runs in the test suite, next to a table of values worked out by hand.

```console
$ python scripts/build_numeric.py
TD-01    key B = 2.32 kg                    recomputed 2.3229     off by  0.12%
           A: gauge_pressure           option 1.74       mistake value 1.7422    
           C: celsius_as_kelvin        option 25.8       mistake value 25.81     
           D: universal_gas_constant   option 80.2       mistake value 80.186    
...
25 numeric items checked, 0 problems
```

## Example: score responses

`examples/responses.jsonl` holds 240 responses from six respondents, `model-a` to `model-f`, over all 40 items. The responses are invented. `scripts/make_example_responses.py` writes them from a seeded random generator, with a few items set by hand so that the analysis has something to find. They are not the output of any real model.

```console
$ mcq-bench score data/questions.jsonl examples/responses.jsonl
Overall
model-a      35/40    87.5%
model-b      31/40    77.5%
model-c      26/40    65.0%
model-d      21/40    52.5%
model-e      19/40    47.5%
model-f      12/40    30.0%

By topic
                     fluid         machine   manufacturing        strength  thermodynamics
model-a          8/8  100%       7/8   88%       6/8   75%       6/8   75%       8/8  100%
model-b          7/8   88%       6/8   75%       7/8   88%       5/8   62%       6/8   75%
model-c          4/8   50%       6/8   75%       6/8   75%       4/8   50%       6/8   75%
model-d          4/8   50%       6/8   75%       4/8   50%       4/8   50%       3/8   38%
model-e          4/8   50%       4/8   50%       5/8   62%       2/8   25%       4/8   50%
model-f          2/8   25%       4/8   50%       4/8   50%       1/8   12%       1/8   12%

By difficulty
                      easy          medium            hard
model-a        13/13  100%     14/16   88%      8/11   73%
model-b        13/13  100%     13/16   81%      5/11   45%
model-c        12/13   92%     13/16   81%      1/11    9%
model-d        11/13   85%      7/16   44%      3/11   27%
model-e        10/13   77%      7/16   44%      2/11   18%
model-f         9/13   69%      3/16   19%      0/11    0%
```

## Example: item analysis

For each item the analysis reports the proportion who answered it correctly (`diff`), the point-biserial correlation between getting the item right and the respondent's score on the other items (`disc`), and how many chose each option, with `*` marking the key. It flags an item when its difficulty is above 0.95 or below 0.2, when its discrimination is negative, or when some distractor was never chosen.

With only six respondents, nearly every item has a distractor nobody chose, so that flag is noise here. `--ignore distractors` leaves it out and `--flagged` shows only the flagged items:

```console
$ mcq-bench analyse data/questions.jsonl examples/responses.jsonl --flagged --ignore distractors
id          n  diff  disc    A   B   C   D  flags
TD-04       6  0.17  0.61   1*   2   1   2  too hard
TD-05       6  1.00  n/a     0   0  6*   0  too easy
FM-02       6  1.00  n/a     0   0  6*   0  too easy
FM-04       6  1.00  n/a     0   0  6*   0  too easy
FM-07       6  0.17  0.61    2  1*   3   0  too hard
SM-05       6  0.00  n/a     3   1  0*   2  too hard
SM-07       6  0.50  -0.88   3   0   0  3*  negative discrimination
MD-01       6  1.00  n/a    6*   0   0   0  too easy
MD-04       6  0.00  n/a    0*   0   4   2  too hard
MD-07       6  1.00  n/a     0   0   0  6*  too easy
MD-08       6  0.83  -0.45   0   1  5*   0  negative discrimination
MP-01       6  1.00  n/a     0   0  6*   0  too easy
MP-04       6  0.17  0.61    2   3   0  1*  too hard
MP-08       6  1.00  n/a     0   0  6*   0  too easy
40 items, 6 respondents, 14 flagged (* marks the key)
```

The seven items with difficulty 1.00 are ones everybody got right, and SM-07 is a planted trap: in the example data the stronger respondents pick the mid-depth distractor, so its discrimination is negative. The exit code is 1 when anything is flagged. Without `--ignore` the same command lists all 40 items, for example:

```console
$ mcq-bench analyse data/questions.jsonl examples/responses.jsonl
id          n  diff  disc    A   B   C   D  flags
TD-01       6  0.50  0.85    1  3*   2   0  unchosen distractor D
TD-02       6  0.67  0.66    2   0   0  4*  unchosen distractor B, C
TD-03       6  0.67  0.66   4*   2   0   0  unchosen distractor C, D
SM-07       6  0.50  -0.88   3   0   0  3*  negative discrimination; unchosen distractor B, C
SM-08       6  0.50  0.61    2  3*   1   0  unchosen distractor D
MD-01       6  1.00  n/a    6*   0   0   0  too easy; unchosen distractor B, C, D
...
40 items, 6 respondents, 40 flagged (* marks the key)
```

A responses file has one JSON object per line with `model` (or `respondent`), `id` and `choice`. A blank choice counts as skipped.

## Item-writing rules

`mcq-bench lint` checks each question against these rules. Errors fail the run, warnings do not unless `--strict` is set.

| Rule | Severity | What it checks |
| --- | --- | --- |
| `option-count` | error | exactly four options, A to D, none empty |
| `answer-not-option` | error | the answer is one of A to D |
| `duplicate-options` | error | no two options are the same, including numbers written differently such as `2.5 kg` and `2.50 kg` |
| `all-none-of-above` | error | no "all of the above" or "none of the above" |
| `stem-form` | error | the stem ends with a question mark, or is a full instruction such as "Calculate ..." |
| `negative-case` | error | "NOT" and "EXCEPT" in a stem are written in capitals |
| `numeric-units` | error | numeric options share one unit, and numbers are not mixed with text |
| `missing-explanation` | error | a worked explanation is present |
| `missing-rationale`, `bad-rationale-key` | error | every wrong option has a rationale, and no rationale names a letter that is not an option |
| `missing-field`, `bad-difficulty` | error | required fields are present, difficulty is easy, medium or hard |
| `duplicate-id` | error | ids are unique |
| `option-length` | warning | for text options, the longest is at most twice the shortest |
| `key-balance` | warning | no answer letter is the key for more than 40 % of the items |

## Limits

Forty items are a showcase, not a leaderboard benchmark. There are too few per topic to compare models on one topic, and the item statistics need many more respondents than six: with a handful of respondents the point-biserial and the unchosen-distractor counts move a lot from one respondent to the next. Multiple-choice also tests recognition, not derivation. A model can pick the right option by elimination without being able to set up the problem, so this kind of bank complements worked-solution grading and does not replace it. The numeric checks show that the keys and distractors agree with the formulas stated in `numeric.py`. They do not show that a stem is free of ambiguity, which still needs a human reader.

## Development

```bash
pip install -e ".[test]"
pytest
python scripts/build_numeric.py
```

MIT licence.
