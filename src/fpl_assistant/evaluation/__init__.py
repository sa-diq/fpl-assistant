"""Evaluation: which players we judge predictions on, the baselines, and the scoring.

Reading order:

1. population.py      Who counts: regular starters plus anyone flagged (decision D16).
2. chatbot_sample.py  The 20 players a general chatbot is asked about each gameweek (D17).
3. cli.py             The `fpl-chatbot-sample` command run before each deadline.
4. inputs.py          Loads snapshots, results and ChatGPT's answers for scoring.
5. scoring.py         Probabilities per source, Brier, accuracy, misses, intervals (D18-D20).
6. report.py          The results page and the go-ahead rule applied in code (D22).
7. score_cli.py       The `fpl-score` command run once results are final.
"""
