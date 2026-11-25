# Longer-program first RC: traceable examples

Each example is from the historical Narrow cohort, with an oracle-active C and an exactly correct generated previous segment. Earlier delimiter errors can make segment alignment ambiguous.

## Target step 2

| Field | Value |
| --- | --- |
| seed | `102` |
| id | `test_heldout:f007:n10:0:RCRR` |
| program | `RCRR` |
| input | `bdcdaabdca` |
| gold_previous | `acdbaadcdb` |
| generated_previous | `acdbaadcdb` |
| gold_c | `acdbbadcdb` |
| generated_c | `bbcbbabdca` |
| gold_answer | `acdbbadcdb` |
| generated_answer | `bbcbbabdca` |
| category | `other` |
| format_valid | `True` |
| output | `acdbaadcdb\|bbcbbabdca\|acdbabbcbb\|bbcbbabdca` |

## Target step 3

| Field | Value |
| --- | --- |
| seed | `102` |
| id | `test_heldout:f029:n8:0:TRC` |
| program | `TRC` |
| input | `cbbabacb` |
| gold_previous | `cbcababb` |
| generated_previous | `cbcababb` |
| gold_c | `cbcabbbb` |
| generated_c | `bbabacbc` |
| gold_answer | `cbcabbbb` |
| generated_answer | `bbabacbc` |
| category | `initial_or_R` |
| format_valid | `True` |
| output | `bbabacbc\|cbcababb\|bbabacbc` |

## Target step 4

| Field | Value |
| --- | --- |
| seed | `102` |
| id | `test_heldout:f007:n9:0:RRRC` |
| program | `RRRC` |
| input | `aabdadbdd` |
| gold_previous | `ddbdadbaa` |
| generated_previous | `ddbdadbaa` |
| gold_c | `ddbdadbba` |
| generated_c | `None` |
| gold_answer | `ddbdadbba` |
| generated_answer | `None` |
| category | `malformed_or_missing` |
| format_valid | `False` |
| output | `ddbdadbaa\|aabdadbdd\|ddbdadbaa` |
