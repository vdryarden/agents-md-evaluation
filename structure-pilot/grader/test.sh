#!/bin/bash
# Hidden grader. Drives the CLI only, so it fits every code layout.
# Writes /logs/verifier/reward.json with reward, correct and regression.
cd /app
python -m pytest /tests -rA -p no:cacheprovider --junitxml=/logs/verifier/junit.xml
python /tests/score.py /logs/verifier/junit.xml > /logs/verifier/reward.json
cat /logs/verifier/reward.json
