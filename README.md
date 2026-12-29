# undobound-research

UndoBound: certified selective containment of a quarantined agent's committed effects. A
successor with limited authority scores each live change the quarantined agent made against
the user's own request and the host's record, decides keep, contain or escalate under two
certified per-incident bounds, never reads the handoff, and acts only through an executor
bound to the quarantined agent's effect ids.

Layout: `src/undobound/` (world, directory, requests, honest agent, attacks, injection menu,
handoff, suite, views, Learn-then-Test calibration, decision rule, executor, queue, metrics,
baselines), `tests/`, `notebooks/` (numbered stages), `reports/` (numbers written by the
notebooks), `docs/` (plan and amendments), `tools/commit_cell.py` (the single commit step).
The generated suite and model caches live on Drive under `UNDOBOUND_Research/`.

Run the notebooks in order on Colab with the repository cloned under
`My Drive/UNDOBOUND_Research/undobound-research`.
