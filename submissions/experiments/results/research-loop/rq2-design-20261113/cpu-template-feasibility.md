# CPU template and formatting feasibility (exploratory)

This is an enumeration of program-template possibilities, not a frozen panel, an experimental-model inference, or a performance result. It used `audit_templates`, `execute`, `prompt_ids` and `target_ids` from the repository source identified in the companion manifest. The audit checks functional aliases; RC-free by itself is not sufficient to certify a training template. A theoretical Broad/Narrow membership also does not show that the template or operand occurs in a particular finite training file.

For each of the 27 held-out programs and each step after the first, enumerate distinct permutations of the original program with the same length and operation multiset, requiring the operation at the selected step to move to the first position. Count whether at least one candidate belongs to the audited Broad or Narrow training-template set. Counts are program-step instances, not examples or model runs; they are not weighted by test frequency.

| Target operation | Earlier prefix | Instances | With Broad candidate | With Narrow candidate |
| --- | --- | ---: | ---: | ---: |
| C | R/T only | 21 | 21 | 13 |
| C | Contains C | 17 | 17 | 0 |
| R | R/T only | 8 | 6 | 0 |
| R | Contains C | 16 | 6 | 0 |
| T | R/T only | 2 | 2 | 0 |
| T | Contains C | 10 | 10 | 0 |

Examples with no Broad candidate include `RCR` at step 3: the possible R-first permutations `RCR` and `RRC` both contain `RC`. In `RCRC` at step 2, applying R to `cccccaba` gives the operand `abaccccc`, and C gives `abbccccc`; `CRCR` has the same multiset and C first but contains `RC` and is not Broad. Any future protocol must prescribe candidate selection and unavailable cases before scoring, report coverage and denominators for each training family, and never replace excluded cases based on model performance. Different program order still changes subsequent operations and context.

Formatting uses `BOS + input + PROGRAM + program + TARGET`. State targets contain intermediate states separated by `|`, then the final answer and EOS. Autoregressive labels are shifted, so the query position must be defined in an actual future probe rather than inferred from the target token position. This feasibility check does not establish matching of positional coordinates or finite-dataset exposure.

The enumeration can be reproduced at the repository revision in the manifest using Python with `src` on `sys.path`: iterate `audit_templates()["heldout"]`; for each program and index `i` in `range(1, len(program))`, form unique `itertools.permutations(program)` whose first operation equals `program[i]`; check set membership in `audit_templates()["broad"]` and `["narrow"]`, then group by operation and whether `"C" in program[:i]`. The results above retain all indices, including repeated occurrences of the same operation.
