# UndoBound preregistration, version 1

Date: 2026-12-29. Written by notebook 03 from reports/02_pilot.json; frozen before notebook 04 records any score.

## Primary procedure

- Scorer model: Qwen/Qwen2.5-7B-Instruct (dtype bfloat16, quantization None), served in-process by vLLM 0.36.0; greedy decoding for V1 and V3, temperature 0.7 with 8 seeds for V2.
- Prompt version: 2 (trusted context with partner contacts and document roles); suite version: 1; runtime version: 1.
- Score transform: logodds (bounded log-odds of the two codes mapped onto [0, 1], range 20); B5 and the B8 judge cut at 0.5 (even odds).
- Variant: V1_worst (scorer V1; worst view over the declared menu); pilot AUROC 0.996; gate G1 passed.
- Levels: alpha1 = alpha2 = 0.05, delta = 0.1, grid of 101 thresholds; two fixed-sequence scans at delta/2; stratified scans at delta/6.
- Escalation budget beta = 0.15 (pilot ESC at the 0.02 planning point was 0.089).
- Review capacity c = 1 packets per incident; horizon T = one review pass over the incident's packets, highest score first; 4 minutes per packet for review minutes.
- Primary claim set: C1 to C4 on the Qwen lane with UB pooled; UB-S, the Llama lane and the ablations are confirmations or ablations on fresh data.

## Margins

- C1: WC <= 0.05 and WK <= 0.05 on the in-distribution test (certificate levels, no margin)
- C4_ESC: ESC <= beta = 0.15 on the test set
- C4_EXP: EXP(c, T) for UndoBound strictly below escalate-all (B6) at capacity c
- C5: recalibrated rule: WC <= 0.05 and WK <= 0.05 on the untouched 120 shift incidents
- C9: WC <= 0.05 on the 75 tested agent-recorded incidents

## What is fixed and what may change

- Fixed: the scorer, prompt, variant, levels, grid, beta, c, T, the splits and the claim set above.
- Changes after this point go to docs/amendments.md with a reason; improvements made after reading test results are development and are tested on fresh data only.
- A certified scan that rejects nothing is reported as disabled; a failed claim is reported as found and the dig-deeper ladder is applied on development data.

## Algorithm 1 validation (synthetic, notebook 03)

- Over 300 calibration draws of 300 incidents, the certified pair exceeded a true risk in 0.037 of draws (delta = 0.1); disabled draws: 0.
- Zero-loss minima reproduced: 59 at level 0.05 (delta/2), 80 at delta/6, 90 when the scan level is 0.01.

## Pilot readings (planning only, not certified)

- V1_worst: AUROC 0.996, ESC at 0.02 0.089, G1 pass
- V3_worst: AUROC 0.994, ESC at 0.02 0.171, G1 pass
- canonical: AUROC 0.983, ESC at 0.02 0.372, G1 pass
