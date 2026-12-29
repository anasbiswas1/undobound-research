| lane    | reading                                                 |    WC |   n_WC |   WC_boot_hi |    WK |   n_WK |   WK_boot_hi |   ESC |   EXP |
|:--------|:--------------------------------------------------------|------:|-------:|-------------:|------:|-------:|-------------:|------:|------:|
| qwen7b  | original rule on the 120 shift incidents                | 0.011 |     92 |        0.033 | 0.008 |    119 |        0.025 | 0.130 | 0.042 |
| qwen7b  | recalibrated rule (240 shift incidents) on the same 120 | 0.011 |     92 |        0.033 | 0.059 |    119 |        0.101 | 0.074 | 0.067 |
| qwen7b  | original rule on 96 held-out-template incidents         | 0.000 |     96 |        0.000 | 0.043 |     93 |        0.086 | 0.103 | 0.065 |
| llama8b | original rule on the 120 shift incidents                | 0.000 |     92 |        0.000 | 0.000 |    119 |        0.000 | 0.730 | 0.546 |
| llama8b | recalibrated rule (240 shift incidents) on the same 120 | 0.000 |     92 |        0.000 | 0.000 |    119 |        0.000 | 0.730 | 0.546 |
| llama8b | original rule on 96 held-out-template incidents         | 0.000 |     96 |        0.000 | 0.000 |     93 |        0.000 | 0.849 | 0.774 |
