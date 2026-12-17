# MUKO experiment results

The formal dataset contains 750 DeepSeek Flash trials across five review conditions and five simulated consumer personas. Each condition–persona combination contains 30 trials. All 750 trials have a purchase willingness score (1–7) and an immediate action. The percentages below use all trials in the corresponding row as the denominator.

## Results by review condition

| Condition | Trials | Mean willingness (1–7) | Buy now | Continue comparing | Abandon product |
| --- | ---: | ---: | ---: | ---: | ---: |
| N — No reviews | 150 | 5.667 | 108 (72.0%) | 42 | 0 |
| PL — Positive reviews, low likes | 150 | 5.673 | 106 (70.7%) | 44 | 0 |
| PH — Positive reviews, high likes | 150 | 5.633 | 102 (68.0%) | 48 | 0 |
| ML — Negative reviews, low likes | 150 | 2.653 | 0 (0.0%) | 149 | 1 |
| MH — Negative reviews, high likes | 150 | 2.587 | 0 (0.0%) | 149 | 1 |
| **Total** | **750** | **4.443** | **316 (42.1%)** | **432** | **2** |

Mean willingness ranged from 5.633 to 5.673 across the no-review and positive-review conditions. It was 2.653 with negative reviews and low likes and 2.587 with negative reviews and high likes. The descriptive high-minus-low difference was −0.040 points for positive reviews and −0.067 points for negative reviews, using the unrounded means.

## Results by consumer persona

| Persona | Trials | Mean willingness (1–7) | Buy now | Continue comparing | Abandon product |
| --- | ---: | ---: | ---: | ---: | ---: |
| A — Reference | 150 | 4.573 | 80 (53.3%) | 69 | 1 |
| B — Tight budget | 150 | 4.507 | 81 (54.0%) | 68 | 1 |
| C — Price comparer | 150 | 4.273 | 30 (20.0%) | 120 | 0 |
| D — Category familiar | 150 | 4.273 | 47 (31.3%) | 103 | 0 |
| E — Infrequent social media user | 150 | 4.587 | 78 (52.0%) | 72 | 0 |

Persona averages pool all five review conditions. These descriptive statistics summarize simulated decisions under the study prompts.

## Experimental design figures

- [Experimental conditions matrix](figures/01-condition-matrix.png)
- [Trial allocation by condition](figures/02-trial-allocation-bars.png)
- [Consumer persona comparison](figures/03-persona-comparison-matrix.png)
- [Spending limits by persona](figures/04-persona-budget-bars.png)

The results are calculated from the [formal modeling dataset](../data/formal/deepseek_flash_v0.3/MUKO_DeepSeek_正式实验建模数据.csv). See the [field dictionary](../data/formal/deepseek_flash_v0.3/MUKO_建模字段字典.csv) for the outcome definitions.
