#!/usr/bin/env bash
# List the models your Voyager key can use, marking the pipeline model and the current judges, to pick
# a third judge from another family. One model-list request, no judging.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/list_models.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
require_voyager
step env USER_RUN_VOYAGER=1 uv run python "$PY/list_models.py"
