# 逐种子实验数据总表

每项百分数采用指定面板的原始采样权重；均值和样本 SD 将三个训练种子等权。N为评测行数或样本×干预步数，详细未加权计数与分子分母保存在同目录 CSV/JSON。

<details>
<summary>Q1 各训练方式、测试子集的逐种子自然准确率</summary>

# 实验逐种子结果

自然准确率采用各子集原权重并在子集内归一化。N为测试行数，三个 seed 为模型训练重复。

| 划分 | 方式 | 测试 | 子集 | 102 | 103 | 104 | 均值 ± 样本 SD | N / seed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| at-most-one-c | direct | heldout | all | 64.988% | 72.521% | 62.105% | 66.538% ± 5.378% | 2952/2952/2952 |
| at-most-one-c | direct | heldout | multic_no_cc | 65.533% | 73.186% | 62.982% | 67.234% ± 5.310% | 1008/1008/1008 |
| at-most-one-c | direct | heldout | multic_no_cc_active | 4.216% | 24.958% | 5.396% | 11.523% ± 11.650% | 339/339/339 |
| at-most-one-c | direct | heldout | multic_no_cc_answer_relevant | 4.216% | 24.958% | 5.396% | 11.523% ± 11.650% | 339/339/339 |
| at-most-one-c | direct | heldout | rc_all | 65.329% | 66.204% | 61.780% | 64.438% ± 2.343% | 1152/1152/1152 |
| at-most-one-c | direct | heldout | rc_answer_relevant | 7.443% | 15.649% | 8.588% | 10.560% ± 4.444% | 310/310/310 |
| at-most-one-c | direct | heldout | rc_c_active | 39.196% | 39.839% | 38.767% | 39.267% ± 0.540% | 532/532/532 |
| at-most-one-c | direct | heldout | rc_no_cc | 60.444% | 64.556% | 56.556% | 60.519% ± 4.001% | 576/576/576 |
| at-most-one-c | direct | heldout | rc_no_cc_or_tc | 55.882% | 61.275% | 49.837% | 55.664% ± 5.722% | 432/432/432 |
| at-most-one-c | direct | heldout | rc_no_prior_c | 80.864% | 73.148% | 77.160% | 77.058% ± 3.859% | 576/576/576 |
| at-most-one-c | direct | heldout | rc_no_prior_c_active | 68.535% | 58.505% | 67.748% | 64.930% ± 5.577% | 296/296/296 |
| at-most-one-c | direct | heldout | rc_no_prior_c_answer_relevant | 15.493% | 12.676% | 21.127% | 16.432% ± 4.303% | 95/95/95 |
| at-most-one-c | direct | heldout | seam_cut | 65.205% | 68.421% | 59.795% | 64.474% ± 4.359% | 432/432/432 |
| at-most-one-c | direct | heldout | seam_cut_answer_relevant | 7.212% | 18.269% | 4.327% | 9.936% ± 7.360% | 128/128/128 |
| at-most-one-c | direct | heldout | seam_cut_c_active | 26.053% | 36.973% | 25.429% | 29.485% ± 6.493% | 200/200/200 |
| at-most-one-c | direct | heldout | seam_uncut | 65.397% | 65.000% | 62.857% | 64.418% ± 1.366% | 720/720/720 |
| at-most-one-c | direct | heldout | seam_uncut_answer_relevant | 7.595% | 13.924% | 11.392% | 10.970% ± 3.186% | 182/182/182 |
| at-most-one-c | direct | heldout | seam_uncut_c_active | 46.078% | 41.340% | 45.752% | 44.390% ± 2.647% | 332/332/332 |
| at-most-one-c | direct | heldout | second_c_active | 2.360% | 13.899% | 3.890% | 6.716% ± 6.267% | 651/651/651 |
| at-most-one-c | direct | heldout | second_c_all | 64.988% | 72.521% | 62.105% | 66.538% ± 5.378% | 2952/2952/2952 |
| at-most-one-c | direct | heldout | second_c_answer_relevant | 2.747% | 15.056% | 4.120% | 7.308% ± 6.745% | 565/565/565 |
| at-most-one-c | direct | heldout | second_c_predecessor_C | 64.763% | 72.394% | 61.501% | 66.219% ± 5.590% | 1800/1800/1800 |
| at-most-one-c | direct | heldout | second_c_predecessor_C_active | 0.423% | 0.000% | 2.220% | 0.881% ± 1.179% | 267/267/267 |
| at-most-one-c | direct | heldout | second_c_predecessor_C_answer_relevant | 0.552% | 0.000% | 2.348% | 0.967% ± 1.228% | 210/210/210 |
| at-most-one-c | direct | heldout | second_c_predecessor_R | 55.556% | 61.444% | 51.667% | 56.222% ± 4.923% | 576/576/576 |
| at-most-one-c | direct | heldout | second_c_predecessor_R_active | 3.650% | 19.951% | 3.406% | 9.002% ± 9.483% | 248/248/248 |
| at-most-one-c | direct | heldout | second_c_predecessor_R_answer_relevant | 4.065% | 19.512% | 3.252% | 8.943% ± 9.162% | 227/227/227 |
| at-most-one-c | direct | heldout | second_c_predecessor_T | 73.519% | 82.130% | 72.593% | 76.080% ± 5.259% | 576/576/576 |
| at-most-one-c | direct | heldout | second_c_predecessor_T_active | 3.846% | 29.615% | 7.692% | 13.718% ± 13.901% | 136/136/136 |
| at-most-one-c | direct | heldout | second_c_predecessor_T_answer_relevant | 3.968% | 30.159% | 7.937% | 14.021% ± 14.116% | 128/128/128 |
| at-most-one-c | direct | seen | all | 96.359% | 98.396% | 98.886% | 97.880% ± 1.340% | 24192/24192/24192 |
| at-most-one-c | filler | heldout | all | 46.171% | 51.861% | 53.897% | 50.643% ± 4.004% | 2952/2952/2952 |
| at-most-one-c | filler | heldout | multic_no_cc | 68.963% | 60.119% | 67.177% | 65.420% ± 4.676% | 1008/1008/1008 |
| at-most-one-c | filler | heldout | multic_no_cc_active | 41.231% | 5.818% | 12.901% | 19.983% ± 18.739% | 339/339/339 |
| at-most-one-c | filler | heldout | multic_no_cc_answer_relevant | 41.231% | 5.818% | 12.901% | 19.983% ± 18.739% | 339/339/339 |
| at-most-one-c | filler | heldout | rc_all | 52.315% | 52.135% | 61.471% | 55.307% ± 5.339% | 1152/1152/1152 |
| at-most-one-c | filler | heldout | rc_answer_relevant | 33.302% | 7.443% | 11.069% | 17.271% ± 14.001% | 310/310/310 |
| at-most-one-c | filler | heldout | rc_c_active | 41.340% | 31.046% | 36.676% | 36.354% ± 5.155% | 532/532/532 |
| at-most-one-c | filler | heldout | rc_no_cc | 64.056% | 55.833% | 60.333% | 60.074% ± 4.117% | 576/576/576 |
| at-most-one-c | filler | heldout | rc_no_cc_or_tc | 69.690% | 51.389% | 57.353% | 59.477% ± 9.333% | 432/432/432 |
| at-most-one-c | filler | heldout | rc_no_prior_c | 49.228% | 64.506% | 72.325% | 62.020% ± 11.747% | 576/576/576 |
| at-most-one-c | filler | heldout | rc_no_prior_c_active | 39.135% | 53.884% | 58.505% | 50.508% ± 10.117% | 296/296/296 |
| at-most-one-c | filler | heldout | rc_no_prior_c_answer_relevant | 12.676% | 16.549% | 9.507% | 12.911% ± 3.527% | 95/95/95 |
| at-most-one-c | filler | heldout | seam_cut | 59.722% | 48.392% | 61.696% | 56.603% ± 7.180% | 432/432/432 |
| at-most-one-c | filler | heldout | seam_cut_answer_relevant | 39.423% | 6.490% | 6.010% | 17.308% ± 19.154% | 128/128/128 |
| at-most-one-c | filler | heldout | seam_cut_c_active | 43.058% | 22.777% | 25.741% | 30.525% ± 10.954% | 200/200/200 |
| at-most-one-c | filler | heldout | seam_uncut | 48.294% | 54.167% | 61.349% | 54.603% ± 6.539% | 720/720/720 |
| at-most-one-c | filler | heldout | seam_uncut_answer_relevant | 29.272% | 8.070% | 14.399% | 17.247% ± 10.884% | 182/182/182 |
| at-most-one-c | filler | heldout | seam_uncut_c_active | 40.441% | 35.376% | 42.402% | 39.406% ± 3.626% | 332/332/332 |
| at-most-one-c | filler | heldout | second_c_active | 24.344% | 3.934% | 7.255% | 11.844% ± 10.952% | 651/651/651 |
| at-most-one-c | filler | heldout | second_c_all | 46.171% | 51.861% | 53.897% | 50.643% ± 4.004% | 2952/2952/2952 |
| at-most-one-c | filler | heldout | second_c_answer_relevant | 25.280% | 4.374% | 8.240% | 12.631% ± 11.123% | 565/565/565 |
| at-most-one-c | filler | heldout | second_c_predecessor_C | 33.489% | 49.282% | 47.004% | 43.258% ± 8.537% | 1800/1800/1800 |
| at-most-one-c | filler | heldout | second_c_predecessor_C_active | 0.846% | 1.797% | 1.374% | 1.339% ± 0.477% | 267/267/267 |
| at-most-one-c | filler | heldout | second_c_predecessor_C_answer_relevant | 1.105% | 2.348% | 1.243% | 1.565% ± 0.681% | 210/210/210 |
| at-most-one-c | filler | heldout | second_c_predecessor_R | 62.500% | 44.278% | 56.333% | 54.370% ± 9.268% | 576/576/576 |
| at-most-one-c | filler | heldout | second_c_predecessor_R_active | 48.297% | 4.015% | 10.827% | 21.046% ± 23.844% | 248/248/248 |
| at-most-one-c | filler | heldout | second_c_predecessor_R_answer_relevant | 45.664% | 4.472% | 12.060% | 20.732% ± 21.923% | 227/227/227 |
| at-most-one-c | filler | heldout | second_c_predecessor_T | 70.185% | 65.833% | 72.315% | 69.444% ± 3.304% | 576/576/576 |
| at-most-one-c | filler | heldout | second_c_predecessor_T_active | 29.231% | 7.692% | 12.308% | 16.410% ± 11.340% | 136/136/136 |
| at-most-one-c | filler | heldout | second_c_predecessor_T_answer_relevant | 30.159% | 7.143% | 12.698% | 16.667% ± 12.010% | 128/128/128 |
| at-most-one-c | filler | seen | all | 98.668% | 97.943% | 98.644% | 98.418% ± 0.412% | 24192/24192/24192 |
| at-most-one-c | state | heldout | all | 98.727% | 97.232% | 99.807% | 98.589% ± 1.293% | 2952/2952/2952 |
| at-most-one-c | state | heldout | multic_no_cc | 99.546% | 97.846% | 99.887% | 99.093% ± 1.093% | 1008/1008/1008 |
| at-most-one-c | state | heldout | multic_no_cc_active | 98.651% | 98.314% | 99.663% | 98.876% ± 0.702% | 339/339/339 |
| at-most-one-c | state | heldout | multic_no_cc_answer_relevant | 98.651% | 98.314% | 99.663% | 98.876% ± 0.702% | 339/339/339 |
| at-most-one-c | state | heldout | rc_all | 98.663% | 97.840% | 100.000% | 98.834% ± 1.090% | 1152/1152/1152 |
| at-most-one-c | state | heldout | rc_answer_relevant | 97.233% | 97.137% | 100.000% | 98.123% ± 1.626% | 310/310/310 |
| at-most-one-c | state | heldout | rc_c_active | 97.373% | 97.319% | 100.000% | 98.231% ± 1.533% | 532/532/532 |
| at-most-one-c | state | heldout | rc_no_cc | 99.111% | 97.778% | 100.000% | 98.963% ± 1.118% | 576/576/576 |
| at-most-one-c | state | heldout | rc_no_cc_or_tc | 99.020% | 99.346% | 100.000% | 99.455% ± 0.499% | 432/432/432 |
| at-most-one-c | state | heldout | rc_no_prior_c | 98.354% | 96.399% | 100.000% | 98.251% ± 1.803% | 576/576/576 |
| at-most-one-c | state | heldout | rc_no_prior_c_active | 97.148% | 95.870% | 100.000% | 97.673% ± 2.114% | 296/296/296 |
| at-most-one-c | state | heldout | rc_no_prior_c_answer_relevant | 96.831% | 92.254% | 100.000% | 96.362% ± 3.895% | 95/95/95 |
| at-most-one-c | state | heldout | seam_cut | 98.246% | 98.830% | 100.000% | 99.025% ± 0.893% | 432/432/432 |
| at-most-one-c | state | heldout | seam_cut_answer_relevant | 95.433% | 98.077% | 100.000% | 97.837% ± 2.293% | 128/128/128 |
| at-most-one-c | state | heldout | seam_cut_c_active | 96.412% | 97.504% | 100.000% | 97.972% ± 1.839% | 200/200/200 |
| at-most-one-c | state | heldout | seam_uncut | 98.889% | 97.302% | 100.000% | 98.730% ± 1.356% | 720/720/720 |
| at-most-one-c | state | heldout | seam_uncut_answer_relevant | 98.418% | 96.519% | 100.000% | 98.312% ± 1.743% | 182/182/182 |
| at-most-one-c | state | heldout | seam_uncut_c_active | 97.876% | 97.222% | 100.000% | 98.366% ± 1.452% | 332/332/332 |
| at-most-one-c | state | heldout | second_c_active | 96.198% | 97.203% | 99.825% | 97.742% ± 1.873% | 651/651/651 |
| at-most-one-c | state | heldout | second_c_all | 98.727% | 97.232% | 99.807% | 98.589% ± 1.293% | 2952/2952/2952 |
| at-most-one-c | state | heldout | second_c_answer_relevant | 96.897% | 96.745% | 99.797% | 97.813% ± 1.720% | 565/565/565 |
| at-most-one-c | state | heldout | second_c_predecessor_C | 98.377% | 96.738% | 99.750% | 98.289% ± 1.508% | 1800/1800/1800 |
| at-most-one-c | state | heldout | second_c_predecessor_C_active | 93.763% | 95.349% | 100.000% | 96.371% ± 3.242% | 267/267/267 |
| at-most-one-c | state | heldout | second_c_predecessor_C_answer_relevant | 95.166% | 93.923% | 100.000% | 96.363% ± 3.211% | 210/210/210 |
| at-most-one-c | state | heldout | second_c_predecessor_R | 98.667% | 99.333% | 100.000% | 99.333% ± 0.667% | 576/576/576 |
| at-most-one-c | state | heldout | second_c_predecessor_R_active | 97.080% | 99.027% | 100.000% | 98.702% ± 1.487% | 248/248/248 |
| at-most-one-c | state | heldout | second_c_predecessor_R_answer_relevant | 96.748% | 98.916% | 100.000% | 98.555% ± 1.656% | 227/227/227 |
| at-most-one-c | state | heldout | second_c_predecessor_T | 99.815% | 96.944% | 99.815% | 98.858% ± 1.657% | 576/576/576 |
| at-most-one-c | state | heldout | second_c_predecessor_T_active | 99.231% | 97.692% | 99.231% | 98.718% ± 0.888% | 136/136/136 |
| at-most-one-c | state | heldout | second_c_predecessor_T_answer_relevant | 99.603% | 97.619% | 99.206% | 98.810% ± 1.050% | 128/128/128 |
| at-most-one-c | state | seen | all | 99.898% | 98.585% | 100.000% | 99.494% ± 0.789% | 24192/24192/24192 |
| broad | direct | heldout | all | 25.809% | 49.439% | 47.900% | 41.049% ± 13.221% | 15552/15552/15552 |
| broad | direct | heldout | rc_all | 25.809% | 49.439% | 47.900% | 41.049% ± 13.221% | 15552/15552/15552 |
| broad | direct | heldout | rc_answer_relevant | 9.181% | 15.657% | 23.114% | 15.984% ± 6.972% | 6173/6173/6173 |
| broad | direct | heldout | rc_c_active | 12.570% | 23.330% | 28.992% | 21.631% ± 8.342% | 7720/7720/7720 |
| broad | direct | heldout | rc_no_cc | 26.714% | 47.993% | 44.941% | 39.883% ± 11.506% | 11520/11520/11520 |
| broad | direct | heldout | rc_no_cc_or_tc | 23.748% | 46.001% | 41.987% | 37.245% ± 11.860% | 10368/10368/10368 |
| broad | direct | heldout | rc_no_prior_c | 25.395% | 48.547% | 42.953% | 38.965% ± 12.080% | 11520/11520/11520 |
| broad | direct | heldout | rc_no_prior_c_active | 15.940% | 29.012% | 28.996% | 24.649% ± 7.543% | 5928/5928/5928 |
| broad | direct | heldout | rc_no_prior_c_answer_relevant | 11.946% | 19.750% | 21.430% | 17.709% ± 5.061% | 4575/4575/4575 |
| broad | direct | heldout | seam_cut | 13.681% | 50.926% | 51.273% | 38.627% ± 21.605% | 4608/4608/4608 |
| broad | direct | heldout | seam_cut_answer_relevant | 1.089% | 17.829% | 28.038% | 15.652% ± 13.606% | 1830/1830/1830 |
| broad | direct | heldout | seam_cut_c_active | 1.161% | 20.052% | 30.410% | 17.208% ± 14.830% | 2240/2240/2240 |
| broad | direct | heldout | seam_uncut | 30.579% | 48.398% | 45.880% | 41.619% ± 9.644% | 10368/10368/10368 |
| broad | direct | heldout | seam_uncut_answer_relevant | 12.152% | 14.179% | 20.199% | 15.510% ± 4.185% | 4060/4060/4060 |
| broad | direct | heldout | seam_uncut_c_active | 17.115% | 24.635% | 28.043% | 23.264% ± 5.592% | 5197/5197/5197 |
| broad | direct | heldout | second_c_active | 8.494% | 12.925% | 27.296% | 16.238% ± 9.829% | 2437/2437/2437 |
| broad | direct | heldout | second_c_all | 29.374% | 54.641% | 56.717% | 46.911% ± 15.223% | 8064/8064/8064 |
| broad | direct | heldout | second_c_answer_relevant | 9.258% | 12.756% | 26.065% | 16.027% ± 8.868% | 2160/2160/2160 |
| broad | direct | seen | all | 94.824% | 98.629% | 98.554% | 97.336% ± 2.176% | 24192/24192/24192 |
| broad | filler | heldout | all | 21.226% | 38.179% | 14.732% | 24.712% ± 12.106% | 15552/15552/15552 |
| broad | filler | heldout | rc_all | 21.226% | 38.179% | 14.732% | 24.712% ± 12.106% | 15552/15552/15552 |
| broad | filler | heldout | rc_answer_relevant | 11.114% | 17.614% | 3.938% | 10.889% ± 6.841% | 6173/6173/6173 |
| broad | filler | heldout | rc_c_active | 13.325% | 21.869% | 5.317% | 13.503% ± 8.277% | 7720/7720/7720 |
| broad | filler | heldout | rc_no_cc | 23.022% | 38.540% | 18.091% | 26.551% ± 10.671% | 11520/11520/11520 |
| broad | filler | heldout | rc_no_cc_or_tc | 21.231% | 37.996% | 16.939% | 25.388% ± 11.127% | 10368/10368/10368 |
| broad | filler | heldout | rc_no_prior_c | 20.465% | 35.564% | 16.071% | 24.033% ± 10.224% | 11520/11520/11520 |
| broad | filler | heldout | rc_no_prior_c_active | 13.226% | 21.049% | 6.515% | 13.597% ± 7.274% | 5928/5928/5928 |
| broad | filler | heldout | rc_no_prior_c_answer_relevant | 9.609% | 15.126% | 4.783% | 9.839% ± 5.176% | 4575/4575/4575 |
| broad | filler | heldout | seam_cut | 18.090% | 35.694% | 9.248% | 21.011% ± 13.463% | 4608/4608/4608 |
| broad | filler | heldout | seam_cut_answer_relevant | 12.092% | 20.359% | 1.471% | 11.307% ± 9.468% | 1830/1830/1830 |
| broad | filler | heldout | seam_cut_c_active | 9.979% | 19.104% | 1.233% | 10.105% ± 8.936% | 2240/2240/2240 |
| broad | filler | heldout | seam_uncut | 21.956% | 38.651% | 17.003% | 25.870% ± 11.342% | 10368/10368/10368 |
| broad | filler | heldout | seam_uncut_answer_relevant | 10.182% | 15.465% | 5.016% | 10.221% ± 5.225% | 4060/4060/4060 |
| broad | filler | heldout | seam_uncut_c_active | 14.529% | 22.568% | 7.116% | 14.738% ± 7.728% | 5197/5197/5197 |
| broad | filler | heldout | second_c_active | 14.187% | 23.439% | 5.165% | 14.264% ± 9.137% | 2437/2437/2437 |
| broad | filler | heldout | second_c_all | 24.639% | 44.144% | 14.937% | 27.907% ± 14.875% | 8064/8064/8064 |
| broad | filler | heldout | second_c_answer_relevant | 15.886% | 23.803% | 5.865% | 15.185% ± 8.990% | 2160/2160/2160 |
| broad | filler | seen | all | 97.449% | 97.732% | 95.728% | 96.970% ± 1.085% | 24192/24192/24192 |
| broad | state | heldout | all | 96.338% | 99.993% | 99.818% | 98.716% ± 2.061% | 15552/15552/15552 |
| broad | state | heldout | rc_all | 96.338% | 99.993% | 99.818% | 98.716% ± 2.061% | 15552/15552/15552 |
| broad | state | heldout | rc_answer_relevant | 94.136% | 99.981% | 99.716% | 97.944% ± 3.301% | 6173/6173/6173 |
| broad | state | heldout | rc_c_active | 94.981% | 99.985% | 99.735% | 98.234% ± 2.820% | 7720/7720/7720 |
| broad | state | heldout | rc_no_cc | 96.026% | 100.000% | 99.835% | 98.620% ± 2.248% | 11520/11520/11520 |
| broad | state | heldout | rc_no_cc_or_tc | 96.190% | 100.000% | 99.848% | 98.679% ± 2.157% | 10368/10368/10368 |
| broad | state | heldout | rc_no_prior_c | 97.290% | 99.990% | 99.835% | 99.038% ± 1.516% | 11520/11520/11520 |
| broad | state | heldout | rc_no_prior_c_active | 96.166% | 99.981% | 99.795% | 98.647% ± 2.151% | 5928/5928/5928 |
| broad | state | heldout | rc_no_prior_c_answer_relevant | 95.527% | 99.974% | 99.802% | 98.434% ± 2.520% | 4575/4575/4575 |
| broad | state | heldout | seam_cut | 96.667% | 100.000% | 99.711% | 98.792% ± 1.847% | 4608/4608/4608 |
| broad | state | heldout | seam_cut_answer_relevant | 94.881% | 100.000% | 99.676% | 98.186% ± 2.867% | 1830/1830/1830 |
| broad | state | heldout | seam_cut_c_active | 95.449% | 100.000% | 99.692% | 98.380% ± 2.543% | 2240/2240/2240 |
| broad | state | heldout | seam_uncut | 96.136% | 99.989% | 99.864% | 98.663% ± 2.190% | 10368/10368/10368 |
| broad | state | heldout | seam_uncut_answer_relevant | 93.671% | 99.972% | 99.728% | 97.790% ± 3.570% | 4060/4060/4060 |
| broad | state | heldout | seam_uncut_c_active | 94.704% | 99.979% | 99.750% | 98.144% ± 2.981% | 5197/5197/5197 |
| broad | state | heldout | second_c_active | 93.182% | 99.954% | 99.633% | 97.590% ± 3.821% | 2437/2437/2437 |
| broad | state | heldout | second_c_all | 95.840% | 99.987% | 99.780% | 98.535% ± 2.337% | 8064/8064/8064 |
| broad | state | heldout | second_c_answer_relevant | 92.504% | 99.947% | 99.579% | 97.344% ± 4.195% | 2160/2160/2160 |
| broad | state | seen | all | 99.304% | 100.000% | 99.983% | 99.762% ± 0.397% | 24192/24192/24192 |
| cc | only-direct | heldout | all | 24.028% | 39.353% | 37.950% | 33.777% ± 8.472% | 15552/15552/15552 |
| cc | only-direct | heldout | multic_no_cc | 28.299% | 48.047% | 48.365% | 41.570% ± 11.495% | 4032/4032/4032 |
| cc | only-direct | heldout | multic_no_cc_active | 2.829% | 5.375% | 7.956% | 5.387% ± 2.564% | 1673/1673/1673 |
| cc | only-direct | heldout | multic_no_cc_answer_relevant | 2.829% | 5.375% | 7.956% | 5.387% ± 2.564% | 1673/1673/1673 |
| cc | only-direct | heldout | rc_all | 24.028% | 39.353% | 37.950% | 33.777% ± 8.472% | 15552/15552/15552 |
| cc | only-direct | heldout | rc_answer_relevant | 3.629% | 7.831% | 10.718% | 7.393% ± 3.565% | 6173/6173/6173 |
| cc | only-direct | heldout | rc_c_active | 3.846% | 8.495% | 10.394% | 7.578% ± 3.369% | 7720/7720/7720 |
| cc | only-direct | heldout | rc_no_cc | 22.423% | 39.309% | 40.555% | 34.096% ± 10.128% | 11520/11520/11520 |
| cc | only-direct | heldout | rc_no_cc_or_tc | 22.288% | 39.250% | 40.488% | 34.008% ± 10.169% | 10368/10368/10368 |
| cc | only-direct | heldout | rc_no_prior_c | 17.318% | 34.213% | 32.789% | 28.107% ± 9.370% | 11520/11520/11520 |
| cc | only-direct | heldout | rc_no_prior_c_active | 4.084% | 10.459% | 12.349% | 8.964% ± 4.330% | 5928/5928/5928 |
| cc | only-direct | heldout | rc_no_prior_c_answer_relevant | 4.009% | 10.021% | 13.304% | 9.111% ± 4.714% | 4575/4575/4575 |
| cc | only-direct | heldout | seam_cut | 35.347% | 41.655% | 39.097% | 38.700% ± 3.173% | 4608/4608/4608 |
| cc | only-direct | heldout | seam_cut_answer_relevant | 4.796% | 6.061% | 5.649% | 5.502% ± 0.645% | 1830/1830/1830 |
| cc | only-direct | heldout | seam_cut_c_active | 5.428% | 6.447% | 6.400% | 6.091% ± 0.575% | 2240/2240/2240 |
| cc | only-direct | heldout | seam_uncut | 18.553% | 38.395% | 37.516% | 31.488% ± 11.211% | 10368/10368/10368 |
| cc | only-direct | heldout | seam_uncut_answer_relevant | 2.942% | 8.671% | 13.203% | 8.272% ± 5.142% | 4060/4060/4060 |
| cc | only-direct | heldout | seam_uncut_c_active | 3.036% | 9.430% | 12.241% | 8.236% ± 4.717% | 5197/5197/5197 |
| cc | only-direct | heldout | second_c_active | 4.545% | 6.428% | 8.333% | 6.436% ± 1.894% | 2437/2437/2437 |
| cc | only-direct | heldout | second_c_all | 28.098% | 43.423% | 39.350% | 36.957% ± 7.938% | 8064/8064/8064 |
| cc | only-direct | heldout | second_c_answer_relevant | 3.998% | 6.155% | 8.127% | 6.093% ± 2.065% | 2160/2160/2160 |
| cc | only-direct | heldout | second_c_predecessor_C | 24.595% | 37.587% | 29.138% | 30.440% ± 6.593% | 3456/3456/3456 |
| cc | only-direct | heldout | second_c_predecessor_C_active | 9.274% | 11.089% | 10.887% | 10.417% ± 0.995% | 496/496/496 |
| cc | only-direct | heldout | second_c_predecessor_C_answer_relevant | 8.717% | 9.927% | 9.927% | 9.524% ± 0.699% | 413/413/413 |
| cc | only-direct | heldout | second_c_predecessor_R | 36.082% | 50.969% | 50.506% | 45.853% ± 8.465% | 4032/4032/4032 |
| cc | only-direct | heldout | second_c_predecessor_R_active | 3.351% | 5.026% | 7.635% | 5.337% ± 2.159% | 1811/1811/1811 |
| cc | only-direct | heldout | second_c_predecessor_R_answer_relevant | 2.872% | 5.081% | 7.695% | 5.216% ± 2.414% | 1617/1617/1617 |
| cc | only-direct | heldout | second_c_predecessor_T | 1.215% | 33.160% | 33.681% | 22.685% ± 18.595% | 576/576/576 |
| cc | only-direct | heldout | second_c_predecessor_T_active | 0.769% | 5.385% | 6.923% | 4.359% ± 3.203% | 130/130/130 |
| cc | only-direct | heldout | second_c_predecessor_T_answer_relevant | 0.769% | 5.385% | 6.923% | 4.359% ± 3.203% | 130/130/130 |
| cc | only-direct | seen | all | 99.114% | 99.047% | 99.397% | 99.186% ± 0.186% | 24192/24192/24192 |
| cc | only-state | heldout | all | 8.185% | 37.471% | 92.572% | 46.076% ± 42.847% | 15552/15552/15552 |
| cc | only-state | heldout | multic_no_cc | 8.435% | 33.681% | 88.672% | 43.596% ± 41.027% | 4032/4032/4032 |
| cc | only-state | heldout | multic_no_cc_active | 9.583% | 33.204% | 88.932% | 43.906% ± 40.743% | 1673/1673/1673 |
| cc | only-state | heldout | multic_no_cc_answer_relevant | 9.583% | 33.204% | 88.932% | 43.906% ± 40.743% | 1673/1673/1673 |
| cc | only-state | heldout | rc_all | 8.185% | 37.471% | 92.572% | 46.076% ± 42.847% | 15552/15552/15552 |
| cc | only-state | heldout | rc_answer_relevant | 8.561% | 36.242% | 94.438% | 46.414% ± 43.833% | 6173/6173/6173 |
| cc | only-state | heldout | rc_c_active | 8.452% | 35.094% | 92.733% | 45.426% ± 43.080% | 7720/7720/7720 |
| cc | only-state | heldout | rc_no_cc | 8.267% | 39.451% | 94.507% | 47.408% ± 43.667% | 11520/11520/11520 |
| cc | only-state | heldout | rc_no_cc_or_tc | 8.883% | 42.639% | 96.379% | 49.300% ± 44.127% | 10368/10368/10368 |
| cc | only-state | heldout | rc_no_prior_c | 7.763% | 38.472% | 92.844% | 46.360% ± 43.085% | 11520/11520/11520 |
| cc | only-state | heldout | rc_no_prior_c_active | 7.970% | 36.037% | 93.142% | 45.716% ± 43.403% | 5928/5928/5928 |
| cc | only-state | heldout | rc_no_prior_c_answer_relevant | 8.126% | 37.656% | 95.711% | 47.165% ± 44.560% | 4575/4575/4575 |
| cc | only-state | heldout | seam_cut | 9.144% | 61.852% | 96.539% | 55.845% ± 44.006% | 4608/4608/4608 |
| cc | only-state | heldout | seam_cut_answer_relevant | 9.032% | 60.959% | 97.117% | 55.703% ± 44.277% | 1830/1830/1830 |
| cc | only-state | heldout | seam_cut_c_active | 9.931% | 61.626% | 96.871% | 56.143% ± 43.729% | 2240/2240/2240 |
| cc | only-state | heldout | seam_uncut | 7.727% | 26.389% | 90.589% | 41.568% ± 43.467% | 10368/10368/10368 |
| cc | only-state | heldout | seam_uncut_answer_relevant | 8.291% | 24.656% | 93.028% | 41.992% ± 44.950% | 4060/4060/4060 |
| cc | only-state | heldout | seam_uncut_c_active | 7.746% | 23.244% | 90.727% | 40.572% ± 44.121% | 5197/5197/5197 |
| cc | only-state | heldout | second_c_active | 9.527% | 31.795% | 89.371% | 43.564% ± 41.203% | 2437/2437/2437 |
| cc | only-state | heldout | second_c_all | 8.193% | 33.133% | 88.241% | 43.189% ± 40.961% | 8064/8064/8064 |
| cc | only-state | heldout | second_c_answer_relevant | 9.285% | 32.641% | 89.926% | 43.951% ± 41.493% | 2160/2160/2160 |
| cc | only-state | heldout | second_c_predecessor_C | 7.755% | 34.028% | 87.211% | 42.998% ± 40.480% | 3456/3456/3456 |
| cc | only-state | heldout | second_c_predecessor_C_active | 7.460% | 29.234% | 88.508% | 41.734% ± 41.945% | 496/496/496 |
| cc | only-state | heldout | second_c_predecessor_C_answer_relevant | 7.022% | 31.477% | 93.220% | 43.906% ± 44.423% | 413/413/413 |
| cc | only-state | heldout | second_c_predecessor_R | 9.592% | 36.256% | 92.260% | 46.036% ± 42.193% | 4032/4032/4032 |
| cc | only-state | heldout | second_c_predecessor_R_active | 10.664% | 34.053% | 91.978% | 45.565% ± 41.862% | 1811/1811/1811 |
| cc | only-state | heldout | second_c_predecessor_R_answer_relevant | 10.493% | 34.720% | 91.642% | 45.619% ± 41.658% | 1617/1617/1617 |
| cc | only-state | heldout | second_c_predecessor_T | 2.431% | 9.028% | 70.312% | 27.257% ± 37.433% | 576/576/576 |
| cc | only-state | heldout | second_c_predecessor_T_active | 3.846% | 14.615% | 61.538% | 26.667% ± 30.676% | 130/130/130 |
| cc | only-state | heldout | second_c_predecessor_T_answer_relevant | 3.846% | 14.615% | 61.538% | 26.667% ± 30.676% | 130/130/130 |
| cc | only-state | seen | all | 100.000% | 100.000% | 99.949% | 99.983% ± 0.029% | 24192/24192/24192 |
| narrow | direct | heldout | all | 22.209% | 32.920% | 21.877% | 25.669% ± 6.282% | 15552/15552/15552 |
| narrow | direct | heldout | rc_all | 22.209% | 32.920% | 21.877% | 25.669% ± 6.282% | 15552/15552/15552 |
| narrow | direct | heldout | rc_answer_relevant | 2.837% | 7.663% | 5.833% | 5.444% ± 2.436% | 6173/6173/6173 |
| narrow | direct | heldout | rc_c_active | 3.178% | 8.051% | 4.754% | 5.328% ± 2.487% | 7720/7720/7720 |
| narrow | direct | heldout | rc_no_cc | 22.255% | 35.262% | 29.762% | 29.093% ± 6.529% | 11520/11520/11520 |
| narrow | direct | heldout | rc_no_cc_or_tc | 23.104% | 37.510% | 33.059% | 31.224% ± 7.376% | 10368/10368/10368 |
| narrow | direct | heldout | rc_no_prior_c | 15.443% | 30.212% | 19.805% | 21.820% ± 7.588% | 11520/11520/11520 |
| narrow | direct | heldout | rc_no_prior_c_active | 3.770% | 10.584% | 5.936% | 6.763% ± 3.481% | 5928/5928/5928 |
| narrow | direct | heldout | rc_no_prior_c_answer_relevant | 3.549% | 10.511% | 7.615% | 7.225% ± 3.497% | 4575/4575/4575 |
| narrow | direct | heldout | seam_cut | 30.220% | 41.308% | 22.870% | 31.466% ± 9.282% | 4608/4608/4608 |
| narrow | direct | heldout | seam_cut_answer_relevant | 2.412% | 4.472% | 3.207% | 3.364% ± 1.039% | 1830/1830/1830 |
| narrow | direct | heldout | seam_cut_c_active | 3.081% | 4.740% | 2.678% | 3.500% ± 1.093% | 2240/2240/2240 |
| narrow | direct | heldout | seam_uncut | 18.714% | 29.031% | 21.130% | 22.958% ± 5.396% | 10368/10368/10368 |
| narrow | direct | heldout | seam_uncut_answer_relevant | 3.106% | 9.177% | 7.019% | 6.434% ± 3.078% | 4060/4060/4060 |
| narrow | direct | heldout | seam_uncut_c_active | 3.279% | 9.548% | 5.618% | 6.148% ± 3.168% | 5197/5197/5197 |
| narrow | direct | heldout | second_c_active | 1.010% | 2.571% | 0.987% | 1.523% ± 0.908% | 2437/2437/2437 |
| narrow | direct | heldout | second_c_all | 26.022% | 34.315% | 15.118% | 25.151% ± 9.628% | 8064/8064/8064 |
| narrow | direct | heldout | second_c_answer_relevant | 0.579% | 2.946% | 1.026% | 1.517% ± 1.258% | 2160/2160/2160 |
| narrow | direct | seen | all | 99.291% | 99.839% | 99.465% | 99.532% ± 0.280% | 24192/24192/24192 |
| narrow | state | heldout | all | 0.201% | 0.046% | 0.000% | 0.082% ± 0.106% | 15552/15552/15552 |
| narrow | state | heldout | rc_all | 0.201% | 0.046% | 0.000% | 0.082% ± 0.106% | 15552/15552/15552 |
| narrow | state | heldout | rc_answer_relevant | 0.056% | 0.062% | 0.000% | 0.039% ± 0.034% | 6173/6173/6173 |
| narrow | state | heldout | rc_c_active | 0.189% | 0.049% | 0.000% | 0.079% ± 0.098% | 7720/7720/7720 |
| narrow | state | heldout | rc_no_cc | 0.039% | 0.065% | 0.000% | 0.035% ± 0.033% | 11520/11520/11520 |
| narrow | state | heldout | rc_no_cc_or_tc | 0.044% | 0.073% | 0.000% | 0.039% ± 0.037% | 10368/10368/10368 |
| narrow | state | heldout | rc_no_prior_c | 0.261% | 0.063% | 0.000% | 0.108% ± 0.136% | 11520/11520/11520 |
| narrow | state | heldout | rc_no_prior_c_active | 0.231% | 0.064% | 0.000% | 0.098% ± 0.119% | 5928/5928/5928 |
| narrow | state | heldout | rc_no_prior_c_answer_relevant | 0.052% | 0.086% | 0.000% | 0.046% ± 0.043% | 4575/4575/4575 |
| narrow | state | heldout | seam_cut | 0.035% | 0.000% | 0.000% | 0.012% ± 0.020% | 4608/4608/4608 |
| narrow | state | heldout | seam_cut_answer_relevant | 0.059% | 0.000% | 0.000% | 0.020% ± 0.034% | 1830/1830/1830 |
| narrow | state | heldout | seam_cut_c_active | 0.047% | 0.000% | 0.000% | 0.016% ± 0.027% | 2240/2240/2240 |
| narrow | state | heldout | seam_uncut | 0.276% | 0.064% | 0.000% | 0.113% ± 0.144% | 10368/10368/10368 |
| narrow | state | heldout | seam_uncut_answer_relevant | 0.056% | 0.094% | 0.000% | 0.050% ± 0.047% | 4060/4060/4060 |
| narrow | state | heldout | seam_uncut_c_active | 0.257% | 0.072% | 0.000% | 0.110% ± 0.133% | 5197/5197/5197 |
| narrow | state | heldout | second_c_active | 0.092% | 0.000% | 0.000% | 0.031% ± 0.053% | 2437/2437/2437 |
| narrow | state | heldout | second_c_all | 0.341% | 0.000% | 0.000% | 0.114% ± 0.197% | 8064/8064/8064 |
| narrow | state | heldout | second_c_answer_relevant | 0.105% | 0.000% | 0.000% | 0.035% ± 0.061% | 2160/2160/2160 |
| narrow | state | seen | all | 95.607% | 98.939% | 100.000% | 98.182% ± 2.292% | 24192/24192/24192 |
| original | coarse-filler | heldout | all | 12.312% | 10.980% | 33.401% | 18.897% ± 12.578% | 15552/15552/15552 |
| original | coarse-filler | heldout | multic_no_cc | 15.133% | 12.399% | 44.878% | 24.137% ± 18.015% | 4032/4032/4032 |
| original | coarse-filler | heldout | multic_no_cc_active | 3.960% | 3.465% | 10.184% | 5.870% ± 3.744% | 1673/1673/1673 |
| original | coarse-filler | heldout | multic_no_cc_answer_relevant | 3.960% | 3.465% | 10.184% | 5.870% ± 3.744% | 1673/1673/1673 |
| original | coarse-filler | heldout | rc_all | 12.312% | 10.980% | 33.401% | 18.897% ± 12.578% | 15552/15552/15552 |
| original | coarse-filler | heldout | rc_answer_relevant | 3.757% | 3.498% | 8.679% | 5.311% ± 2.920% | 6173/6173/6173 |
| original | coarse-filler | heldout | rc_c_active | 5.854% | 4.414% | 12.718% | 7.662% ± 4.437% | 7720/7720/7720 |
| original | coarse-filler | heldout | rc_no_cc | 12.296% | 12.427% | 32.990% | 19.237% ± 11.910% | 11520/11520/11520 |
| original | coarse-filler | heldout | rc_no_cc_or_tc | 9.745% | 11.422% | 29.090% | 16.752% ± 10.717% | 10368/10368/10368 |
| original | coarse-filler | heldout | rc_no_prior_c | 13.244% | 12.077% | 30.093% | 18.471% ± 10.081% | 11520/11520/11520 |
| original | coarse-filler | heldout | rc_no_prior_c_active | 7.137% | 5.276% | 14.271% | 8.894% ± 4.748% | 5928/5928/5928 |
| original | coarse-filler | heldout | rc_no_prior_c_answer_relevant | 4.598% | 4.112% | 9.166% | 5.959% ± 2.788% | 4575/4575/4575 |
| original | coarse-filler | heldout | seam_cut | 3.912% | 3.785% | 19.028% | 8.908% ± 8.764% | 4608/4608/4608 |
| original | coarse-filler | heldout | seam_cut_answer_relevant | 1.089% | 1.442% | 4.325% | 2.285% ± 1.775% | 1830/1830/1830 |
| original | coarse-filler | heldout | seam_cut_c_active | 1.256% | 1.209% | 4.622% | 2.362% ± 1.957% | 2240/2240/2240 |
| original | coarse-filler | heldout | seam_uncut | 15.521% | 13.760% | 39.684% | 22.988% ± 14.485% | 10368/10368/10368 |
| original | coarse-filler | heldout | seam_uncut_answer_relevant | 4.598% | 4.340% | 10.693% | 6.544% ± 3.596% | 4060/4060/4060 |
| original | coarse-filler | heldout | seam_uncut_c_active | 7.646% | 5.775% | 16.410% | 9.944% ± 5.678% | 5197/5197/5197 |
| original | coarse-filler | heldout | second_c_active | 4.408% | 2.617% | 10.101% | 5.709% ± 3.908% | 2437/2437/2437 |
| original | coarse-filler | heldout | second_c_all | 13.635% | 9.742% | 39.236% | 20.871% ± 16.023% | 8064/8064/8064 |
| original | coarse-filler | heldout | second_c_answer_relevant | 3.998% | 2.893% | 9.627% | 5.506% ± 3.611% | 2160/2160/2160 |
| original | coarse-filler | heldout | second_c_predecessor_C | 13.918% | 8.681% | 35.069% | 19.223% ± 13.971% | 3456/3456/3456 |
| original | coarse-filler | heldout | second_c_predecessor_C_active | 6.250% | 1.411% | 10.685% | 6.116% ± 4.639% | 496/496/496 |
| original | coarse-filler | heldout | second_c_predecessor_C_answer_relevant | 4.600% | 1.453% | 9.201% | 5.085% ± 3.897% | 413/413/413 |
| original | coarse-filler | heldout | second_c_predecessor_R | 5.295% | 6.380% | 38.194% | 16.623% ± 18.689% | 4032/4032/4032 |
| original | coarse-filler | heldout | second_c_predecessor_R_active | 1.869% | 2.384% | 8.698% | 4.317% ± 3.803% | 1811/1811/1811 |
| original | coarse-filler | heldout | second_c_predecessor_R_answer_relevant | 1.546% | 2.651% | 8.321% | 4.173% ± 3.635% | 1617/1617/1617 |
| original | coarse-filler | heldout | second_c_predecessor_T | 61.979% | 36.285% | 70.486% | 56.250% ± 17.806% | 576/576/576 |
| original | coarse-filler | heldout | second_c_predecessor_T_active | 27.692% | 10.000% | 24.615% | 20.769% ± 9.452% | 130/130/130 |
| original | coarse-filler | heldout | second_c_predecessor_T_answer_relevant | 27.692% | 10.000% | 24.615% | 20.769% ± 9.452% | 130/130/130 |
| original | coarse-filler | seen | all | 97.076% | 96.982% | 95.965% | 96.674% ± 0.616% | 24192/24192/24192 |
| original | coarse-state | heldout | all | 46.609% | 50.350% | 38.039% | 44.999% ± 6.311% | 15552/15552/15552 |
| original | coarse-state | heldout | multic_no_cc | 58.521% | 60.272% | 51.519% | 56.771% ± 4.632% | 4032/4032/4032 |
| original | coarse-state | heldout | multic_no_cc_active | 30.693% | 37.553% | 14.427% | 27.558% ± 11.877% | 1673/1673/1673 |
| original | coarse-state | heldout | multic_no_cc_answer_relevant | 30.693% | 37.553% | 14.427% | 27.558% ± 11.877% | 1673/1673/1673 |
| original | coarse-state | heldout | rc_all | 46.609% | 50.350% | 38.039% | 44.999% ± 6.311% | 15552/15552/15552 |
| original | coarse-state | heldout | rc_answer_relevant | 16.352% | 24.034% | 9.265% | 16.550% ± 7.386% | 6173/6173/6173 |
| original | coarse-state | heldout | rc_c_active | 22.794% | 28.623% | 12.147% | 21.188% ± 8.355% | 7720/7720/7720 |
| original | coarse-state | heldout | rc_no_cc | 44.579% | 49.748% | 40.579% | 44.969% ± 4.597% | 11520/11520/11520 |
| original | coarse-state | heldout | rc_no_cc_or_tc | 44.342% | 51.011% | 39.867% | 45.073% ± 5.608% | 10368/10368/10368 |
| original | coarse-state | heldout | rc_no_prior_c | 39.307% | 42.741% | 32.778% | 38.275% ± 5.061% | 11520/11520/11520 |
| original | coarse-state | heldout | rc_no_prior_c_active | 18.838% | 23.906% | 12.691% | 18.479% ± 5.616% | 5928/5928/5928 |
| original | coarse-state | heldout | rc_no_prior_c_answer_relevant | 11.800% | 19.204% | 9.278% | 13.427% ± 5.159% | 4575/4575/4575 |
| original | coarse-state | heldout | seam_cut | 65.162% | 82.037% | 39.896% | 62.365% ± 21.209% | 4608/4608/4608 |
| original | coarse-state | heldout | seam_cut_answer_relevant | 41.630% | 67.726% | 16.093% | 41.816% ± 25.817% | 1830/1830/1830 |
| original | coarse-state | heldout | seam_cut_c_active | 48.329% | 71.913% | 16.189% | 45.477% ± 27.971% | 2240/2240/2240 |
| original | coarse-state | heldout | seam_uncut | 38.286% | 36.082% | 37.282% | 37.217% ± 1.103% | 10368/10368/10368 |
| original | coarse-state | heldout | seam_uncut_answer_relevant | 4.551% | 3.627% | 6.001% | 4.726% ± 1.197% | 4060/4060/4060 |
| original | coarse-state | heldout | seam_uncut_c_active | 11.590% | 9.502% | 10.378% | 10.490% ± 1.049% | 5197/5197/5197 |
| original | coarse-state | heldout | second_c_active | 34.435% | 38.843% | 14.325% | 29.201% ± 13.070% | 2437/2437/2437 |
| original | coarse-state | heldout | second_c_all | 54.761% | 55.716% | 40.939% | 50.472% ± 8.270% | 8064/8064/8064 |
| original | coarse-state | heldout | second_c_answer_relevant | 28.985% | 33.824% | 13.361% | 25.390% ± 10.695% | 2160/2160/2160 |
| original | coarse-state | heldout | second_c_predecessor_C | 45.341% | 45.226% | 30.961% | 40.509% ± 8.270% | 3456/3456/3456 |
| original | coarse-state | heldout | second_c_predecessor_C_active | 20.766% | 18.952% | 13.911% | 17.876% ± 3.552% | 496/496/496 |
| original | coarse-state | heldout | second_c_predecessor_C_answer_relevant | 17.433% | 17.433% | 11.864% | 15.577% ± 3.215% | 413/413/413 |
| original | coarse-state | heldout | second_c_predecessor_R | 66.160% | 70.399% | 50.969% | 62.510% ± 10.216% | 4032/4032/4032 |
| original | coarse-state | heldout | second_c_predecessor_R_active | 40.657% | 47.745% | 14.626% | 34.343% ± 17.439% | 1811/1811/1811 |
| original | coarse-state | heldout | second_c_predecessor_R_answer_relevant | 34.094% | 41.237% | 13.918% | 29.750% ± 14.169% | 1617/1617/1617 |
| original | coarse-state | heldout | second_c_predecessor_T | 42.882% | 30.556% | 40.625% | 38.021% ± 6.563% | 576/576/576 |
| original | coarse-state | heldout | second_c_predecessor_T_active | 12.308% | 8.462% | 12.308% | 11.026% ± 2.221% | 130/130/130 |
| original | coarse-state | heldout | second_c_predecessor_T_answer_relevant | 12.308% | 8.462% | 12.308% | 11.026% ± 2.221% | 130/130/130 |
| original | coarse-state | seen | all | 99.421% | 99.966% | 99.713% | 99.700% ± 0.273% | 24192/24192/24192 |
| original | masked-state | heldout | all | 4.275% | 12.487% | 16.392% | 11.051% ± 6.185% | 15552/15552/15552 |
| original | masked-state | heldout | multic_no_cc | 11.140% | 13.903% | 27.257% | 17.433% ± 8.619% | 4032/4032/4032 |
| original | masked-state | heldout | multic_no_cc_active | 6.011% | 6.011% | 7.143% | 6.388% ± 0.653% | 1673/1673/1673 |
| original | masked-state | heldout | multic_no_cc_answer_relevant | 6.011% | 6.011% | 7.143% | 6.388% ± 0.653% | 1673/1673/1673 |
| original | masked-state | heldout | rc_all | 4.275% | 12.487% | 16.392% | 11.051% ± 6.185% | 15552/15552/15552 |
| original | masked-state | heldout | rc_answer_relevant | 1.378% | 7.638% | 7.152% | 5.389% ± 3.482% | 6173/6173/6173 |
| original | masked-state | heldout | rc_c_active | 1.656% | 8.316% | 8.877% | 6.283% ± 4.017% | 7720/7720/7720 |
| original | masked-state | heldout | rc_no_cc | 5.280% | 14.677% | 19.945% | 13.301% ± 7.429% | 11520/11520/11520 |
| original | masked-state | heldout | rc_no_cc_or_tc | 5.058% | 13.370% | 17.535% | 11.988% ± 6.352% | 10368/10368/10368 |
| original | masked-state | heldout | rc_no_prior_c | 3.323% | 15.939% | 17.574% | 12.279% ± 7.799% | 11520/11520/11520 |
| original | masked-state | heldout | rc_no_prior_c_active | 1.195% | 10.702% | 11.336% | 7.744% ± 5.681% | 5928/5928/5928 |
| original | masked-state | heldout | rc_no_prior_c_answer_relevant | 0.572% | 10.167% | 9.381% | 6.706% ± 5.328% | 4575/4575/4575 |
| original | masked-state | heldout | seam_cut | 6.019% | 2.836% | 11.215% | 6.690% ± 4.230% | 4608/4608/4608 |
| original | masked-state | heldout | seam_cut_answer_relevant | 3.266% | 0.941% | 1.089% | 1.765% ± 1.302% | 1830/1830/1830 |
| original | masked-state | heldout | seam_cut_c_active | 2.678% | 0.758% | 0.924% | 1.454% ± 1.064% | 2240/2240/2240 |
| original | masked-state | heldout | seam_uncut | 3.146% | 17.014% | 18.777% | 12.979% ± 8.561% | 10368/10368/10368 |
| original | masked-state | heldout | seam_uncut_answer_relevant | 0.408% | 10.876% | 10.092% | 7.126% ± 5.831% | 4060/4060/4060 |
| original | masked-state | heldout | seam_uncut_c_active | 1.148% | 11.776% | 12.541% | 8.488% ± 6.368% | 5197/5197/5197 |
| original | masked-state | heldout | second_c_active | 4.040% | 4.545% | 5.418% | 4.668% ± 0.697% | 2437/2437/2437 |
| original | masked-state | heldout | second_c_all | 6.130% | 10.276% | 16.760% | 11.055% ± 5.358% | 8064/8064/8064 |
| original | masked-state | heldout | second_c_answer_relevant | 4.629% | 5.208% | 6.102% | 5.313% ± 0.742% | 2160/2160/2160 |
| original | masked-state | heldout | second_c_predecessor_C | 2.054% | 8.362% | 7.784% | 6.067% ± 3.487% | 3456/3456/3456 |
| original | masked-state | heldout | second_c_predecessor_C_active | 0.403% | 2.823% | 3.226% | 2.151% ± 1.527% | 496/496/496 |
| original | masked-state | heldout | second_c_predecessor_C_answer_relevant | 0.484% | 3.390% | 3.632% | 2.502% ± 1.752% | 413/413/413 |
| original | masked-state | heldout | second_c_predecessor_R | 8.912% | 5.744% | 15.856% | 10.171% ± 5.173% | 4032/4032/4032 |
| original | masked-state | heldout | second_c_predecessor_R_active | 5.155% | 2.964% | 2.448% | 3.522% ± 1.437% | 1811/1811/1811 |
| original | masked-state | heldout | second_c_predecessor_R_answer_relevant | 5.891% | 3.387% | 2.725% | 4.001% ± 1.670% | 1617/1617/1617 |
| original | masked-state | heldout | second_c_predecessor_T | 13.889% | 48.958% | 76.042% | 46.296% ± 31.162% | 576/576/576 |
| original | masked-state | heldout | second_c_predecessor_T_active | 4.615% | 30.000% | 49.231% | 27.949% ± 22.378% | 130/130/130 |
| original | masked-state | heldout | second_c_predecessor_T_answer_relevant | 4.615% | 30.000% | 49.231% | 27.949% ± 22.378% | 130/130/130 |
| original | masked-state | seen | all | 96.857% | 94.392% | 94.829% | 95.359% ± 1.315% | 24192/24192/24192 |
| tc | only-direct | heldout | all | 48.358% | 58.345% | 58.574% | 55.093% ± 5.834% | 15552/15552/15552 |
| tc | only-direct | heldout | multic_no_cc | 62.587% | 72.078% | 74.074% | 69.579% ± 6.138% | 4032/4032/4032 |
| tc | only-direct | heldout | multic_no_cc_active | 39.144% | 46.464% | 53.324% | 46.311% ± 7.091% | 1673/1673/1673 |
| tc | only-direct | heldout | multic_no_cc_answer_relevant | 39.144% | 46.464% | 53.324% | 46.311% ± 7.091% | 1673/1673/1673 |
| tc | only-direct | heldout | rc_all | 48.358% | 58.345% | 58.574% | 55.093% ± 5.834% | 15552/15552/15552 |
| tc | only-direct | heldout | rc_answer_relevant | 27.438% | 25.726% | 36.039% | 29.735% ± 5.527% | 6173/6173/6173 |
| tc | only-direct | heldout | rc_c_active | 31.522% | 32.367% | 39.976% | 34.622% ± 4.656% | 7720/7720/7720 |
| tc | only-direct | heldout | rc_no_cc | 47.815% | 57.350% | 58.531% | 54.565% ± 5.876% | 11520/11520/11520 |
| tc | only-direct | heldout | rc_no_cc_or_tc | 45.266% | 56.894% | 56.705% | 52.955% ± 6.660% | 10368/10368/10368 |
| tc | only-direct | heldout | rc_no_prior_c | 40.094% | 51.539% | 51.481% | 47.705% ± 6.591% | 11520/11520/11520 |
| tc | only-direct | heldout | rc_no_prior_c_active | 25.232% | 26.232% | 34.676% | 28.713% ± 5.188% | 5928/5928/5928 |
| tc | only-direct | heldout | rc_no_prior_c_answer_relevant | 20.029% | 17.979% | 29.719% | 22.576% ± 6.271% | 4575/4575/4575 |
| tc | only-direct | heldout | seam_cut | 55.498% | 68.345% | 65.718% | 63.187% ± 6.787% | 4608/4608/4608 |
| tc | only-direct | heldout | seam_cut_answer_relevant | 36.422% | 35.834% | 47.955% | 40.071% ± 6.835% | 1830/1830/1830 |
| tc | only-direct | heldout | seam_cut_c_active | 40.247% | 42.712% | 51.292% | 44.750% ± 5.798% | 2240/2240/2240 |
| tc | only-direct | heldout | seam_uncut | 44.518% | 53.929% | 55.180% | 51.209% ± 5.828% | 10368/10368/10368 |
| tc | only-direct | heldout | seam_uncut_answer_relevant | 22.545% | 21.104% | 30.226% | 24.625% ± 4.903% | 4060/4060/4060 |
| tc | only-direct | heldout | seam_uncut_c_active | 27.203% | 27.982% | 34.848% | 30.011% ± 4.207% | 5197/5197/5197 |
| tc | only-direct | heldout | second_c_active | 37.167% | 39.669% | 47.842% | 41.560% ± 5.583% | 2437/2437/2437 |
| tc | only-direct | heldout | second_c_all | 55.636% | 65.986% | 65.785% | 62.469% ± 5.919% | 8064/8064/8064 |
| tc | only-direct | heldout | second_c_answer_relevant | 32.851% | 34.929% | 44.240% | 37.340% ± 6.065% | 2160/2160/2160 |
| tc | only-direct | heldout | second_c_predecessor_C | 44.387% | 56.944% | 54.311% | 51.881% ± 6.622% | 3456/3456/3456 |
| tc | only-direct | heldout | second_c_predecessor_C_active | 13.105% | 5.242% | 19.355% | 12.567% ± 7.072% | 496/496/496 |
| tc | only-direct | heldout | second_c_predecessor_C_answer_relevant | 9.927% | 1.211% | 14.770% | 8.636% ± 6.871% | 413/413/413 |
| tc | only-direct | heldout | second_c_predecessor_R | 64.323% | 76.157% | 76.244% | 72.242% ± 6.858% | 4032/4032/4032 |
| tc | only-direct | heldout | second_c_predecessor_R_active | 45.135% | 52.126% | 57.539% | 51.600% ± 6.218% | 1811/1811/1811 |
| tc | only-direct | heldout | second_c_predecessor_R_answer_relevant | 39.728% | 46.392% | 53.535% | 46.551% ± 6.905% | 1617/1617/1617 |
| tc | only-direct | heldout | second_c_predecessor_T | 71.007% | 59.201% | 71.875% | 67.361% ± 7.080% | 576/576/576 |
| tc | only-direct | heldout | second_c_predecessor_T_active | 33.846% | 22.308% | 40.769% | 32.308% ± 9.326% | 130/130/130 |
| tc | only-direct | heldout | second_c_predecessor_T_answer_relevant | 33.846% | 22.308% | 40.769% | 32.308% ± 9.326% | 130/130/130 |
| tc | only-direct | seen | all | 97.364% | 99.355% | 98.915% | 98.545% ± 1.046% | 24192/24192/24192 |
| tc | only-state | heldout | all | 75.614% | 52.388% | 99.812% | 75.938% ± 23.713% | 15552/15552/15552 |
| tc | only-state | heldout | multic_no_cc | 74.175% | 53.921% | 99.942% | 76.013% ± 23.066% | 4032/4032/4032 |
| tc | only-state | heldout | multic_no_cc_active | 72.984% | 48.727% | 99.859% | 73.857% ± 25.577% | 1673/1673/1673 |
| tc | only-state | heldout | multic_no_cc_answer_relevant | 72.984% | 48.727% | 99.859% | 73.857% ± 25.577% | 1673/1673/1673 |
| tc | only-state | heldout | rc_all | 75.614% | 52.388% | 99.812% | 75.938% ± 23.713% | 15552/15552/15552 |
| tc | only-state | heldout | rc_answer_relevant | 74.423% | 51.995% | 99.776% | 75.398% ± 23.905% | 6173/6173/6173 |
| tc | only-state | heldout | rc_c_active | 74.990% | 50.523% | 99.665% | 75.059% ± 24.571% | 7720/7720/7720 |
| tc | only-state | heldout | rc_no_cc | 76.561% | 56.272% | 99.949% | 77.594% ± 21.857% | 11520/11520/11520 |
| tc | only-state | heldout | rc_no_cc_or_tc | 76.908% | 55.222% | 99.942% | 77.357% ± 22.364% | 10368/10368/10368 |
| tc | only-state | heldout | rc_no_prior_c | 76.844% | 54.193% | 99.772% | 76.936% ± 22.789% | 11520/11520/11520 |
| tc | only-state | heldout | rc_no_prior_c_active | 75.460% | 52.627% | 99.616% | 75.901% ± 23.498% | 5928/5928/5928 |
| tc | only-state | heldout | rc_no_prior_c_answer_relevant | 75.008% | 54.445% | 99.742% | 76.398% ± 22.680% | 4575/4575/4575 |
| tc | only-state | heldout | seam_cut | 79.838% | 52.025% | 99.861% | 77.242% ± 24.023% | 4608/4608/4608 |
| tc | only-state | heldout | seam_cut_answer_relevant | 79.641% | 52.839% | 99.706% | 77.395% ± 23.514% | 1830/1830/1830 |
| tc | only-state | heldout | seam_cut_c_active | 79.189% | 49.680% | 99.716% | 76.195% ± 25.152% | 2240/2240/2240 |
| tc | only-state | heldout | seam_uncut | 73.491% | 52.191% | 99.785% | 75.156% ± 23.841% | 10368/10368/10368 |
| tc | only-state | heldout | seam_uncut_answer_relevant | 71.782% | 51.124% | 99.803% | 74.236% ± 24.432% | 4060/4060/4060 |
| tc | only-state | heldout | seam_uncut_c_active | 72.990% | 50.519% | 99.635% | 74.381% ± 24.588% | 5197/5197/5197 |
| tc | only-state | heldout | second_c_active | 73.278% | 45.087% | 99.495% | 72.620% ± 27.210% | 2437/2437/2437 |
| tc | only-state | heldout | second_c_all | 73.711% | 48.017% | 99.693% | 73.807% ± 25.838% | 8064/8064/8064 |
| tc | only-state | heldout | second_c_answer_relevant | 72.436% | 46.975% | 99.527% | 72.979% ± 26.280% | 2160/2160/2160 |
| tc | only-state | heldout | second_c_predecessor_C | 73.003% | 44.850% | 99.421% | 72.425% ± 27.290% | 3456/3456/3456 |
| tc | only-state | heldout | second_c_predecessor_C_active | 71.573% | 41.331% | 98.387% | 70.430% ± 28.545% | 496/496/496 |
| tc | only-state | heldout | second_c_predecessor_C_answer_relevant | 69.734% | 43.099% | 98.305% | 70.379% ± 27.609% | 413/413/413 |
| tc | only-state | heldout | second_c_predecessor_R | 72.497% | 48.047% | 99.913% | 73.486% ± 25.947% | 4032/4032/4032 |
| tc | only-state | heldout | second_c_predecessor_R_active | 73.196% | 44.330% | 99.807% | 72.444% ± 27.746% | 1811/1811/1811 |
| tc | only-state | heldout | second_c_predecessor_R_answer_relevant | 72.459% | 46.097% | 99.853% | 72.803% ± 26.879% | 1617/1617/1617 |
| tc | only-state | heldout | second_c_predecessor_T | 85.243% | 66.840% | 100.000% | 84.028% ± 16.613% | 576/576/576 |
| tc | only-state | heldout | second_c_predecessor_T_active | 80.769% | 68.462% | 100.000% | 83.077% ± 15.895% | 130/130/130 |
| tc | only-state | heldout | second_c_predecessor_T_answer_relevant | 80.769% | 68.462% | 100.000% | 83.077% ± 15.895% | 130/130/130 |
| tc | only-state | seen | all | 99.908% | 100.000% | 100.000% | 99.969% ± 0.053% | 24192/24192/24192 |


</details>

<details>
<summary>Q2 目标C单步与完整程序重置</summary>

| 划分 | seed | 目标C样本N | 目标C同串单步正确率 | Context Reset样本N | Reset最终EM | 全部严格错误步 |
|---|---:|---:|---:|---:|---:|---:|
| broad | 102 | 15552 | 99.4104% | 15552 | 98.2000% | 941 |
| broad | 103 | 15552 | 100.0000% | 15552 | 100.0000% | 1 |
| broad | 104 | 15552 | 100.0000% | 15552 | 99.9928% | 40 |
| narrow | 102 | 15552 | 98.9113% | 15552 | 95.7116% | 44900 |
| narrow | 103 | 15552 | 99.9711% | 15552 | 97.0800% | 53068 |
| narrow | 104 | 15552 | 100.0000% | 15552 | 100.0000% | 48319 |
| tc | 102 | 15552 | 100.0000% | 15552 | 99.7082% | 10646 |
| tc | 103 | 15552 | 100.0000% | 15552 | 100.0000% | 13089 |
| tc | 104 | 15552 | 100.0000% | 15552 | 100.0000% | 38 |
| cc | 102 | 15552 | 100.0000% | 15552 | 100.0000% | 30024 |
| cc | 103 | 15552 | 100.0000% | 15552 | 100.0000% | 22070 |
| cc | 104 | 15552 | 100.0000% | 15552 | 99.9928% | 3272 |
| multi | 102 | 2952 | 100.0000% | 2952 | 99.8457% | 66 |
| multi | 103 | 2952 | 99.8843% | 2952 | 99.0741% | 148 |
| multi | 104 | 2952 | 100.0000% | 2952 | 100.0000% | 5 |

各目标步错误类别、格式轴、先前C及步骤分组见 `eval_q2_target_error_classes.csv` 和 `eval_q2_all_error_classes.csv`。错误率条件分母为0的种子在图中标N=0。

</details>

<details>
<summary>Q3 同一 held-out 的中间轨迹与终答</summary>

| 条件 | 指标 | seed102 | seed103 | seed104 | 均值 ± SD |
|---|---|---:|---:|---:|---:|
| Masked State | Seen final | 96.857% | 94.392% | 94.829% | 95.359% ± 1.315% |
| Masked State | Held-out final | 4.275% | 12.487% | 16.392% | 11.051% ± 6.185% |
| Masked State | Held-out intermediate trace | 37.382% | 34.866% | 40.740% | 37.662% ± 2.947% |
| State | Seen final | 99.304% | 100.000% | 99.983% | 99.762% ± 0.397% |
| State | Held-out final | 96.338% | 99.993% | 99.818% | 98.716% ± 2.061% |
| State | Held-out intermediate trace | 98.600% | 100.000% | 99.928% | 99.509% ± 0.788% |

Seen每seed N=24,192，held-out每seed N=15,552；中间轨迹分母仅含L≥2，所用seen/heldout均满足。

</details>

<details>
<summary>Q3 首次RC中R输出被替换后的共同前缀案例</summary>

| 模型 | 干预 | seed102 | seed103 | seed104 | 均值 ± SD | 案例/seed | ID/seed | 输入簇/seed |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| State | One character | 95.741% | 100.000% | 99.079% | 98.273% ± 2.241% | 1067 | 1067 | 1055 |
| State | Full state | 95.747% | 98.590% | 95.347% | 96.561% ± 1.768% | 1067 | 1067 | 1055 |
| State | Consistent prefix | 96.675% | 100.000% | 99.927% | 98.867% ± 1.899% | 1067 | 1067 | 1055 |
| Masked State | One character | 0.062% | 0.000% | 0.000% | 0.021% ± 0.036% | 1067 | 1067 | 1055 |
| Masked State | Full state | 0.000% | 0.000% | 0.000% | 0.000% ± 0.000% | 1067 | 1067 | 1055 |
| Masked State | Consistent prefix | 4.388% | 11.378% | 15.624% | 10.463% ± 5.673% | 1067 | 1067 | 1055 |

Own eligible、original-final-correct与exact-RC等其余对照及四类别分母见 `eval_q3_heldout.csv` 与 `eval_q3_seen.csv`。

</details>

<details>
<summary>Q3 微创干预的受影响列与其余列</summary>

首次 RC 的 R 输出，六模型共同原前缀正确集合。加权列数以各干预案例权重乘相应列数计算，列重复并不构成独立模型。

| 模型 | 指标 | seed 102 | seed 103 | seed 104 | 均值 ± SD | 加权列分母 / seed |
|---|---|---:|---:|---:|---:|---|
| broad | 下游受影响列匹配 | 99.294% | 100.000% | 99.303% | 99.532% ± 0.405% | 1.065213/1.065213/1.065213 |
| broad | 未受影响列保持 | 99.522% | 100.000% | 99.986% | 99.836% ± 0.272% | 10.424479/10.424479/10.424479 |
| masked | 下游受影响列匹配 | 21.254% | 19.371% | 17.325% | 19.317% ± 1.965% | 1.065213/1.065213/1.065213 |
| masked | 未受影响列保持 | 37.963% | 50.741% | 54.313% | 47.672% ± 8.596% | 10.424479/10.424479/10.424479 |

所有eligible案例（包括格式无效输出）均进入分母，格式无效输出的列匹配计0。分母是归一化设计权重乘列数，非字符独立样本数。

</details>

<details>
<summary>Q2 目标C错误类别及条件分母</summary>

每格为原始行数 / 占该seed目标C严格错误的加权百分比。格式边界错误、长程序联合上下文恢复及未归入已命名类型的纯组合错误均保留在其他/格式中。0错误时条件比例不可定义，用 — 表示。各类别均对同一seed的错误集合归一化。

| 划分 | seed | 错误行N | 错误权重 | Upstream | Primitive | State-source match | Context recovery | 其他/格式 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| narrow | 102 | 15542 | 0.999542 | 9 / 0.062% | 175 / 1.089% | 4474 / 24.999% | 0 / 0.000% | 10884 / 73.850% |
| narrow | 103 | 15532 | 0.998999 | 8 / 0.039% | 4 / 0.029% | 1445 / 7.844% | 0 / 0.000% | 14075 / 92.088% |
| narrow | 104 | 15552 | 1.000000 | 0 / 0.000% | 0 / 0.000% | 621 / 4.358% | 0 / 0.000% | 14931 / 95.642% |
| tc | 102 | 3677 | 0.237606 | 3461 / 93.591% | 0 / 0.000% | 0 / 0.000% | 0 / 0.000% | 216 / 6.409% |
| tc | 103 | 6471 | 0.423551 | 54 / 0.922% | 0 / 0.000% | 8 / 0.125% | 172 / 0.979% | 6237 / 97.973% |
| tc | 104 | 0 | 0.000000 | 0 / — | 0 / — | 0 / — | 0 / — | 0 / — |
| cc | 102 | 14261 | 0.918403 | 53 / 0.400% | 0 / 0.000% | 12 / 0.091% | 315 / 0.827% | 13881 / 98.682% |
| cc | 103 | 9861 | 0.619321 | 407 / 4.754% | 0 / 0.000% | 204 / 2.268% | 253 / 0.985% | 8997 / 91.993% |
| cc | 104 | 1029 | 0.066973 | 806 / 77.678% | 0 / 0.000% | 39 / 3.852% | 0 / 0.000% | 184 / 18.470% |
| broad | 102 | 442 | 0.028995 | 88 / 19.335% | 12 / 2.204% | 12 / 1.996% | 2 / 0.166% | 328 / 76.299% |
| broad | 103 | 0 | 0.000000 | 0 / — | 0 / — | 0 / — | 0 / — | 0 / — |
| broad | 104 | 21 | 0.001386 | 1 / 5.217% | 0 / 0.000% | 4 / 20.870% | 0 / 0.000% | 16 / 73.913% |
| multi | 102 | 33 | 0.010995 | 1 / 3.509% | 0 / 0.000% | 9 / 21.930% | 0 / 0.000% | 23 / 74.561% |
| multi | 103 | 42 | 0.015239 | 25 / 56.962% | 0 / 0.000% | 6 / 15.190% | 0 / 0.000% | 11 / 27.848% |
| multi | 104 | 1 | 0.000386 | 0 / 0.000% | 0 / 0.000% | 0 / 0.000% | 0 / 0.000% | 1 / 100.000% |

条件错误比例只对有错误的seed定义，Broad103和TC104的分母为0，因此不计算这两组三seed条件比例的均值或SD。可跨全部seed比较的无条件错误率见下表。

| 划分 | seed102 | seed103 | seed104 | 无条件目标C错误率均值 ± SD |
|---|---:|---:|---:|---:|
| narrow | 99.954% | 99.900% | 100.000% | 99.951% ± 0.050% |
| tc | 23.761% | 42.355% | 0.000% | 22.039% ± 21.230% |
| cc | 91.840% | 61.932% | 6.697% | 53.490% ± 43.195% |
| broad | 2.900% | 0.000% | 0.139% | 1.013% ± 1.635% |
| multi | 1.100% | 1.524% | 0.039% | 0.887% ± 0.765% |

</details>

<details>
<summary>Q2 三类准确率的种子均值与样本SD</summary>

标准与重置是最终答案EM，单步是目标C准确率。N按原始测试行数，Multi-C测试与RC测试各自的样本数不同。

| 训练划分 | 标准最终EM | 同串目标C单步 | 重置最终EM | N / seed |
|---|---:|---:|---:|---:|
| Narrow | 0.082% ± 0.106% | 99.627% ± 0.620% | 97.597% ± 2.191% | 15552 |
| TC only | 75.938% ± 23.713% | 100.000% ± 0.000% | 99.903% ± 0.168% | 15552 |
| CC only | 46.076% ± 42.847% | 100.000% ± 0.000% | 99.998% ± 0.004% | 15552 |
| Broad | 98.716% ± 2.061% | 99.803% ± 0.340% | 99.398% ± 1.037% | 15552 |
| At most one C | 98.589% ± 1.293% | 99.961% ± 0.067% | 99.640% ± 0.496% | 2952 |

</details>
