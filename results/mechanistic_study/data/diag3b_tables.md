# Checkpoint-specific intervention and generalization

Rates are weighted within their indicated panels; counts are the unweighted case counts. The training-template seen score uses only seen programs occurring in each model’s training data. Follow and next refer to the supplied-state intervention; relevant refers to held-out answer-relevant cases. Common support is checked by case ID, replacement, donor, suffix, input, program, and weight. All 42 original seen templates occur in every corrected-mixture arm and have no late C, so this intervention tests suffix R/T execution from a supplied state, not held-out C. Associations are exploratory and not cross-validated predictions. Original-three-seed sensitivity selects seeds 102, 103, and 104 across 12 doses (36 unique checkpoints); primary is not the cohort selector.

| Cohort | Dose | Seed | Seen N | Seen | Intervention N | Follow | Next exact | Held-out N | Held-out | Relevant N | Relevant | Common N | Common follow | Common next |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| corrected_mixture | 0.0050 | 102 | 24192 | 0.9287 | 3672 | 0.6418 | 0.6541 | 15552 | 0.5483 | 6173 | 0.5127 | 3672 | 0.6418 | 0.6541 |
| corrected_mixture | 0.0050 | 103 | 24192 | 0.9999 | 3672 | 0.5252 | 0.5252 | 15552 | 0.0031 | 6173 | 0.0023 | 3672 | 0.5252 | 0.5252 |
| corrected_mixture | 0.0050 | 104 | 24192 | 0.9608 | 3672 | 0.7204 | 0.7284 | 15552 | 0.6871 | 6173 | 0.5915 | 3672 | 0.7204 | 0.7284 |
| corrected_mixture | 0.0100 | 102 | 24192 | 0.9567 | 3672 | 0.7002 | 0.7007 | 15552 | 0.6890 | 6173 | 0.6720 | 3672 | 0.7002 | 0.7007 |
| corrected_mixture | 0.0100 | 103 | 24192 | 1.0000 | 3672 | 0.8181 | 0.8181 | 15552 | 0.5600 | 6173 | 0.5108 | 3672 | 0.8181 | 0.8181 |
| corrected_mixture | 0.0100 | 104 | 24192 | 0.9999 | 3672 | 0.8230 | 0.8236 | 15552 | 0.9615 | 6173 | 0.9245 | 3672 | 0.8230 | 0.8236 |
| corrected_mixture | 0.0200 | 102 | 24192 | 0.9924 | 3672 | 0.6805 | 0.6829 | 15552 | 0.8899 | 6173 | 0.8631 | 3672 | 0.6805 | 0.6829 |
| corrected_mixture | 0.0200 | 103 | 24192 | 0.9927 | 3672 | 0.7030 | 0.7033 | 15552 | 0.3682 | 6173 | 0.3470 | 3672 | 0.7030 | 0.7033 |
| corrected_mixture | 0.0200 | 104 | 24192 | 0.9995 | 3672 | 0.5777 | 0.5156 | 15552 | 0.1171 | 6173 | 0.0055 | 3672 | 0.5777 | 0.5156 |
| corrected_mixture | 0.0500 | 102 | 24192 | 1.0000 | 3672 | 0.6071 | 0.6071 | 15552 | 0.9972 | 6173 | 0.9934 | 3672 | 0.6071 | 0.6071 |
| corrected_mixture | 0.0500 | 103 | 24192 | 1.0000 | 3672 | 0.5573 | 0.5573 | 15552 | 0.9135 | 6173 | 0.9042 | 3672 | 0.5573 | 0.5573 |
| corrected_mixture | 0.0500 | 104 | 24192 | 1.0000 | 3672 | 0.7588 | 0.7588 | 15552 | 0.9995 | 6173 | 0.9989 | 3672 | 0.7588 | 0.7588 |
| corrected_mixture | 0.1000 | 102 | 24192 | 1.0000 | 3672 | 0.6868 | 0.6868 | 15552 | 0.9994 | 6173 | 0.9991 | 3672 | 0.6868 | 0.6868 |
| corrected_mixture | 0.1000 | 103 | 24192 | 0.9770 | 3672 | 0.6426 | 0.6458 | 15552 | 0.6264 | 6173 | 0.6084 | 3672 | 0.6426 | 0.6458 |
| corrected_mixture | 0.1000 | 104 | 24192 | 1.0000 | 3672 | 0.8106 | 0.8106 | 15552 | 0.9998 | 6173 | 0.9994 | 3672 | 0.8106 | 0.8106 |
| corrected_mixture | 0.1659 | 102 | 24192 | 1.0000 | 3672 | 0.6034 | 0.6034 | 15552 | 0.9995 | 6173 | 0.9986 | 3672 | 0.6034 | 0.6034 |
| corrected_mixture | 0.1659 | 103 | 24192 | 0.9586 | 3672 | 0.5808 | 0.5849 | 15552 | 0.6215 | 6173 | 0.5554 | 3672 | 0.5808 | 0.5849 |
| corrected_mixture | 0.1659 | 104 | 24192 | 1.0000 | 3672 | 0.8061 | 0.8061 | 15552 | 0.9991 | 6173 | 0.9988 | 3672 | 0.8061 | 0.8061 |
| corrected_mixture | 0.2000 | 102 | 24192 | 0.9593 | 3672 | 0.6245 | 0.6397 | 15552 | 0.9578 | 6173 | 0.9505 | 3672 | 0.6245 | 0.6397 |
| corrected_mixture | 0.2000 | 103 | 24192 | 0.8303 | 3672 | 0.5586 | 0.5865 | 15552 | 0.5613 | 6173 | 0.5540 | 3672 | 0.5586 | 0.5865 |
| corrected_mixture | 0.2000 | 104 | 24192 | 0.9999 | 3672 | 0.7614 | 0.7622 | 15552 | 0.9992 | 6173 | 0.9983 | 3672 | 0.7614 | 0.7622 |
| corrected_mixture | 0.2500 | 102 | 24192 | 1.0000 | 3672 | 0.5667 | 0.5667 | 15552 | 0.9996 | 6173 | 0.9994 | 3672 | 0.5667 | 0.5667 |
| corrected_mixture | 0.2500 | 103 | 24192 | 1.0000 | 3672 | 0.7589 | 0.7592 | 15552 | 0.6616 | 6173 | 0.6588 | 3672 | 0.7589 | 0.7592 |
| corrected_mixture | 0.2500 | 104 | 24192 | 0.9856 | 3672 | 0.8109 | 0.8138 | 15552 | 0.9745 | 6173 | 0.9697 | 3672 | 0.8109 | 0.8138 |
| corrected_mixture | 0.3334 | 102 | 24192 | 0.9873 | 3672 | 0.9833 | 0.9840 | 15552 | 0.9446 | 6173 | 0.9607 | 3672 | 0.9833 | 0.9840 |
| corrected_mixture | 0.3334 | 103 | 24192 | 0.9999 | 3672 | 0.7312 | 0.7312 | 15552 | 0.7406 | 6173 | 0.7404 | 3672 | 0.7312 | 0.7312 |
| corrected_mixture | 0.3334 | 104 | 24192 | 0.9999 | 3672 | 0.7906 | 0.7908 | 15552 | 0.9963 | 6173 | 0.9906 | 3672 | 0.7906 | 0.7908 |
| corrected_mixture | 0.4000 | 102 | 24192 | 0.9998 | 3672 | 0.9967 | 0.9970 | 15552 | 0.9481 | 6173 | 0.9471 | 3672 | 0.9967 | 0.9970 |
| corrected_mixture | 0.4000 | 103 | 24192 | 0.9999 | 3672 | 0.5950 | 0.5950 | 15552 | 0.9995 | 6173 | 0.9990 | 3672 | 0.5950 | 0.5950 |
| corrected_mixture | 0.4000 | 104 | 24192 | 0.9998 | 3672 | 0.5267 | 0.5000 | 15552 | 0.0326 | 6173 | 0.0162 | 3672 | 0.5267 | 0.5000 |
| corrected_mixture | 0.5000 | 102 | 24192 | 1.0000 | 3672 | 0.9897 | 0.9897 | 15552 | 0.9177 | 6173 | 0.9075 | 3672 | 0.9897 | 0.9897 |
| corrected_mixture | 0.5000 | 103 | 24192 | 0.9994 | 3672 | 0.6155 | 0.6155 | 15552 | 0.9859 | 6173 | 0.9858 | 3672 | 0.6155 | 0.6155 |
| corrected_mixture | 0.5000 | 104 | 24192 | 0.9779 | 3672 | 0.8763 | 0.8763 | 15552 | 0.9653 | 6173 | 0.9641 | 3672 | 0.8763 | 0.8763 |
| corrected_mixture | 0.0000 | 102 | 24192 | 0.9561 | 3672 | 0.5219 | 0.5195 | 15552 | 0.0020 | 6173 | 0.0006 | 3672 | 0.5219 | 0.5195 |
| corrected_mixture | 0.0000 | 103 | 24192 | 0.9894 | 3672 | 0.8231 | 0.8254 | 15552 | 0.0005 | 6173 | 0.0006 | 3672 | 0.8231 | 0.8254 |
| corrected_mixture | 0.0000 | 104 | 24192 | 1.0000 | 3672 | 0.8944 | 0.8944 | 15552 | 0.0000 | 6173 | 0.0000 | 3672 | 0.8944 | 0.8944 |
| corrected_mixture | 0.0050 | 105 | 24192 | 1.0000 | 3672 | 0.6432 | 0.6432 | 15552 | 0.5114 | 6173 | 0.4966 | 3672 | 0.6432 | 0.6432 |
| corrected_mixture | 0.0200 | 105 | 24192 | 1.0000 | 3672 | 0.5725 | 0.5712 | 15552 | 0.4668 | 6173 | 0.4537 | 3672 | 0.5725 | 0.5712 |
| corrected_mixture | 0.0100 | 106 | 24192 | 1.0000 | 3672 | 0.9064 | 0.9068 | 15552 | 0.5116 | 6173 | 0.3979 | 3672 | 0.9064 | 0.9068 |
| corrected_mixture | 0.0050 | 107 | 24192 | 1.0000 | 3672 | 0.5002 | 0.5002 | 15552 | 0.4453 | 6173 | 0.3702 | 3672 | 0.5002 | 0.5002 |
| corrected_mixture | 0.0200 | 107 | 24192 | 1.0000 | 3672 | 0.8764 | 0.8764 | 15552 | 0.9857 | 6173 | 0.9877 | 3672 | 0.8764 | 0.8764 |
| corrected_mixture | 0.0100 | 108 | 24192 | 0.9999 | 3672 | 0.7763 | 0.7763 | 15552 | 0.7978 | 6173 | 0.7891 | 3672 | 0.7763 | 0.7763 |
| corrected_mixture | 0.0050 | 109 | 24192 | 1.0000 | 3672 | 0.7157 | 0.7157 | 15552 | 0.3762 | 6173 | 0.3647 | 3672 | 0.7157 | 0.7157 |
| corrected_mixture | 0.0200 | 109 | 24192 | 0.9999 | 3672 | 0.8312 | 0.8297 | 15552 | 0.2355 | 6173 | 0.1969 | 3672 | 0.8312 | 0.8297 |
| corrected_mixture | 0.0100 | 105 | 24192 | 0.9999 | 3672 | 0.6093 | 0.6093 | 15552 | 0.4391 | 6173 | 0.4641 | 3672 | 0.6093 | 0.6093 |
| corrected_mixture | 0.0050 | 106 | 24192 | 0.9981 | 3672 | 0.7620 | 0.7644 | 15552 | 0.0749 | 6173 | 0.0319 | 3672 | 0.7620 | 0.7644 |
| corrected_mixture | 0.0200 | 106 | 24192 | 0.9858 | 3672 | 0.6850 | 0.6885 | 15552 | 0.0586 | 6173 | 0.0341 | 3672 | 0.6850 | 0.6885 |
| corrected_mixture | 0.0100 | 107 | 24192 | 0.9999 | 3672 | 0.5207 | 0.5207 | 15552 | 0.5216 | 6173 | 0.5004 | 3672 | 0.5207 | 0.5207 |
| corrected_mixture | 0.0050 | 108 | 24192 | 1.0000 | 3672 | 0.7942 | 0.7942 | 15552 | 0.2469 | 6173 | 0.2433 | 3672 | 0.7942 | 0.7942 |
| corrected_mixture | 0.0200 | 108 | 24192 | 0.9999 | 3672 | 0.7664 | 0.7664 | 15552 | 0.1522 | 6173 | 0.1633 | 3672 | 0.7664 | 0.7664 |
| corrected_mixture | 0.0100 | 109 | 24192 | 1.0000 | 3672 | 0.7017 | 0.7017 | 15552 | 0.8612 | 6173 | 0.8473 | 3672 | 0.7017 | 0.7017 |

## Across-seed mean and sample SD

| Cohort | Dose | Metric | Seeds N | Mean | Sample SD |
| --- | --- | --- | --- | --- | --- |
| corrected_mixture | 0.0000 | seen_weighted_rate | 3 | 0.9818 | 0.0229 |
| corrected_mixture | 0.0000 | heldout_weighted_rate | 3 | 0.0008 | 0.0011 |
| corrected_mixture | 0.0000 | heldout_answer_relevant_weighted_rate | 3 | 0.0004 | 0.0003 |
| corrected_mixture | 0.0000 | intervention_follow_weighted_rate | 3 | 0.7464 | 0.1977 |
| corrected_mixture | 0.0000 | intervention_next_exact_weighted_rate | 3 | 0.7464 | 0.1995 |
| corrected_mixture | 0.0000 | common_follow_weighted_rate | 3 | 0.7464 | 0.1977 |
| corrected_mixture | 0.0000 | common_next_exact_weighted_rate | 3 | 0.7464 | 0.1995 |
| corrected_mixture | 0.0050 | seen_weighted_rate | 8 | 0.9859 | 0.0268 |
| corrected_mixture | 0.0050 | heldout_weighted_rate | 8 | 0.3617 | 0.2374 |
| corrected_mixture | 0.0050 | heldout_answer_relevant_weighted_rate | 8 | 0.3267 | 0.2191 |
| corrected_mixture | 0.0050 | intervention_follow_weighted_rate | 8 | 0.6628 | 0.1065 |
| corrected_mixture | 0.0050 | intervention_next_exact_weighted_rate | 8 | 0.6657 | 0.1072 |
| corrected_mixture | 0.0050 | common_follow_weighted_rate | 8 | 0.6628 | 0.1065 |
| corrected_mixture | 0.0050 | common_next_exact_weighted_rate | 8 | 0.6657 | 0.1072 |
| corrected_mixture | 0.0100 | seen_weighted_rate | 8 | 0.9946 | 0.0153 |
| corrected_mixture | 0.0100 | heldout_weighted_rate | 8 | 0.6677 | 0.1892 |
| corrected_mixture | 0.0100 | heldout_answer_relevant_weighted_rate | 8 | 0.6383 | 0.1975 |
| corrected_mixture | 0.0100 | intervention_follow_weighted_rate | 8 | 0.7320 | 0.1252 |
| corrected_mixture | 0.0100 | intervention_next_exact_weighted_rate | 8 | 0.7321 | 0.1253 |
| corrected_mixture | 0.0100 | common_follow_weighted_rate | 8 | 0.7320 | 0.1252 |
| corrected_mixture | 0.0100 | common_next_exact_weighted_rate | 8 | 0.7321 | 0.1253 |
| corrected_mixture | 0.0200 | seen_weighted_rate | 8 | 0.9963 | 0.0054 |
| corrected_mixture | 0.0200 | heldout_weighted_rate | 8 | 0.4093 | 0.3531 |
| corrected_mixture | 0.0200 | heldout_answer_relevant_weighted_rate | 8 | 0.3814 | 0.3683 |
| corrected_mixture | 0.0200 | intervention_follow_weighted_rate | 8 | 0.7116 | 0.1092 |
| corrected_mixture | 0.0200 | intervention_next_exact_weighted_rate | 8 | 0.7043 | 0.1215 |
| corrected_mixture | 0.0200 | common_follow_weighted_rate | 8 | 0.7116 | 0.1092 |
| corrected_mixture | 0.0200 | common_next_exact_weighted_rate | 8 | 0.7043 | 0.1215 |
| corrected_mixture | 0.0500 | seen_weighted_rate | 3 | 1.0000 | 0.0000 |
| corrected_mixture | 0.0500 | heldout_weighted_rate | 3 | 0.9701 | 0.0490 |
| corrected_mixture | 0.0500 | heldout_answer_relevant_weighted_rate | 3 | 0.9655 | 0.0532 |
| corrected_mixture | 0.0500 | intervention_follow_weighted_rate | 3 | 0.6411 | 0.1049 |
| corrected_mixture | 0.0500 | intervention_next_exact_weighted_rate | 3 | 0.6411 | 0.1049 |
| corrected_mixture | 0.0500 | common_follow_weighted_rate | 3 | 0.6411 | 0.1049 |
| corrected_mixture | 0.0500 | common_next_exact_weighted_rate | 3 | 0.6411 | 0.1049 |
| corrected_mixture | 0.1000 | seen_weighted_rate | 3 | 0.9923 | 0.0133 |
| corrected_mixture | 0.1000 | heldout_weighted_rate | 3 | 0.8752 | 0.2155 |
| corrected_mixture | 0.1000 | heldout_answer_relevant_weighted_rate | 3 | 0.8690 | 0.2257 |
| corrected_mixture | 0.1000 | intervention_follow_weighted_rate | 3 | 0.7133 | 0.0871 |
| corrected_mixture | 0.1000 | intervention_next_exact_weighted_rate | 3 | 0.7144 | 0.0858 |
| corrected_mixture | 0.1000 | common_follow_weighted_rate | 3 | 0.7133 | 0.0871 |
| corrected_mixture | 0.1000 | common_next_exact_weighted_rate | 3 | 0.7144 | 0.0858 |
| corrected_mixture | 0.1659 | seen_weighted_rate | 3 | 0.9862 | 0.0239 |
| corrected_mixture | 0.1659 | heldout_weighted_rate | 3 | 0.8734 | 0.2181 |
| corrected_mixture | 0.1659 | heldout_answer_relevant_weighted_rate | 3 | 0.8509 | 0.2559 |
| corrected_mixture | 0.1659 | intervention_follow_weighted_rate | 3 | 0.6634 | 0.1240 |
| corrected_mixture | 0.1659 | intervention_next_exact_weighted_rate | 3 | 0.6648 | 0.1227 |
| corrected_mixture | 0.1659 | common_follow_weighted_rate | 3 | 0.6634 | 0.1240 |
| corrected_mixture | 0.1659 | common_next_exact_weighted_rate | 3 | 0.6648 | 0.1227 |
| corrected_mixture | 0.2000 | seen_weighted_rate | 3 | 0.9298 | 0.0886 |
| corrected_mixture | 0.2000 | heldout_weighted_rate | 3 | 0.8394 | 0.2418 |
| corrected_mixture | 0.2000 | heldout_answer_relevant_weighted_rate | 3 | 0.8343 | 0.2439 |
| corrected_mixture | 0.2000 | intervention_follow_weighted_rate | 3 | 0.6482 | 0.1034 |
| corrected_mixture | 0.2000 | intervention_next_exact_weighted_rate | 3 | 0.6628 | 0.0901 |
| corrected_mixture | 0.2000 | common_follow_weighted_rate | 3 | 0.6482 | 0.1034 |
| corrected_mixture | 0.2000 | common_next_exact_weighted_rate | 3 | 0.6628 | 0.0901 |
| corrected_mixture | 0.2500 | seen_weighted_rate | 3 | 0.9952 | 0.0083 |
| corrected_mixture | 0.2500 | heldout_weighted_rate | 3 | 0.8785 | 0.1883 |
| corrected_mixture | 0.2500 | heldout_answer_relevant_weighted_rate | 3 | 0.8760 | 0.1886 |
| corrected_mixture | 0.2500 | intervention_follow_weighted_rate | 3 | 0.7122 | 0.1287 |
| corrected_mixture | 0.2500 | intervention_next_exact_weighted_rate | 3 | 0.7132 | 0.1299 |
| corrected_mixture | 0.2500 | common_follow_weighted_rate | 3 | 0.7122 | 0.1287 |
| corrected_mixture | 0.2500 | common_next_exact_weighted_rate | 3 | 0.7132 | 0.1299 |
| corrected_mixture | 0.3334 | seen_weighted_rate | 3 | 0.9957 | 0.0073 |
| corrected_mixture | 0.3334 | heldout_weighted_rate | 3 | 0.8938 | 0.1352 |
| corrected_mixture | 0.3334 | heldout_answer_relevant_weighted_rate | 3 | 0.8972 | 0.1366 |
| corrected_mixture | 0.3334 | intervention_follow_weighted_rate | 3 | 0.8350 | 0.1318 |
| corrected_mixture | 0.3334 | intervention_next_exact_weighted_rate | 3 | 0.8353 | 0.1322 |
| corrected_mixture | 0.3334 | common_follow_weighted_rate | 3 | 0.8350 | 0.1318 |
| corrected_mixture | 0.3334 | common_next_exact_weighted_rate | 3 | 0.8353 | 0.1322 |
| corrected_mixture | 0.4000 | seen_weighted_rate | 3 | 0.9998 | 0.0000 |
| corrected_mixture | 0.4000 | heldout_weighted_rate | 3 | 0.6600 | 0.5440 |
| corrected_mixture | 0.4000 | heldout_answer_relevant_weighted_rate | 3 | 0.6541 | 0.5531 |
| corrected_mixture | 0.4000 | intervention_follow_weighted_rate | 3 | 0.7061 | 0.2540 |
| corrected_mixture | 0.4000 | intervention_next_exact_weighted_rate | 3 | 0.6973 | 0.2638 |
| corrected_mixture | 0.4000 | common_follow_weighted_rate | 3 | 0.7061 | 0.2540 |
| corrected_mixture | 0.4000 | common_next_exact_weighted_rate | 3 | 0.6973 | 0.2638 |
| corrected_mixture | 0.5000 | seen_weighted_rate | 3 | 0.9924 | 0.0126 |
| corrected_mixture | 0.5000 | heldout_weighted_rate | 3 | 0.9563 | 0.0350 |
| corrected_mixture | 0.5000 | heldout_answer_relevant_weighted_rate | 3 | 0.9525 | 0.0405 |
| corrected_mixture | 0.5000 | intervention_follow_weighted_rate | 3 | 0.8272 | 0.1918 |
| corrected_mixture | 0.5000 | intervention_next_exact_weighted_rate | 3 | 0.8272 | 0.1918 |
| corrected_mixture | 0.5000 | common_follow_weighted_rate | 3 | 0.8272 | 0.1918 |
| corrected_mixture | 0.5000 | common_next_exact_weighted_rate | 3 | 0.8272 | 0.1918 |

## Exploratory correlations

| Analysis | Sample | Support | Outcome | Checkpoint N | Pearson r | Pearson p | Spearman rho | Spearman p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| across_checkpoint | all | intervention | heldout_weighted_rate | 51 | 0.2166 | 0.1269 | 0.1427 | 0.3178 |
| within_dose_centered_secondary | all | intervention | heldout_weighted_rate | 51 | 0.2916 | — | 0.2199 | — |
| across_checkpoint | all | intervention | heldout_answer_relevant_weighted_rate | 51 | 0.2193 | 0.1220 | 0.1469 | 0.3037 |
| within_dose_centered_secondary | all | intervention | heldout_answer_relevant_weighted_rate | 51 | 0.2880 | — | 0.2322 | — |
| across_checkpoint | all | common | heldout_weighted_rate | 51 | 0.2166 | 0.1269 | 0.1427 | 0.3178 |
| within_dose_centered_secondary | all | common | heldout_weighted_rate | 51 | 0.2916 | — | 0.2199 | — |
| across_checkpoint | all | common | heldout_answer_relevant_weighted_rate | 51 | 0.2193 | 0.1220 | 0.1469 | 0.3037 |
| within_dose_centered_secondary | all | common | heldout_answer_relevant_weighted_rate | 51 | 0.2880 | — | 0.2322 | — |
| across_checkpoint | original_three_seeds | intervention | heldout_weighted_rate | 36 | 0.2734 | 0.1067 | 0.1467 | 0.3932 |
| within_dose_centered_secondary | original_three_seeds | intervention | heldout_weighted_rate | 36 | 0.4050 | — | 0.3485 | — |
| across_checkpoint | original_three_seeds | intervention | heldout_answer_relevant_weighted_rate | 36 | 0.2824 | 0.0952 | 0.1593 | 0.3533 |
| within_dose_centered_secondary | original_three_seeds | intervention | heldout_answer_relevant_weighted_rate | 36 | 0.4039 | — | 0.3686 | — |
| across_checkpoint | original_three_seeds | common | heldout_weighted_rate | 36 | 0.2734 | 0.1067 | 0.1467 | 0.3932 |
| within_dose_centered_secondary | original_three_seeds | common | heldout_weighted_rate | 36 | 0.4050 | — | 0.3485 | — |
| across_checkpoint | original_three_seeds | common | heldout_answer_relevant_weighted_rate | 36 | 0.2824 | 0.0952 | 0.1593 | 0.3533 |
| within_dose_centered_secondary | original_three_seeds | common | heldout_answer_relevant_weighted_rate | 36 | 0.4039 | — | 0.3686 | — |
