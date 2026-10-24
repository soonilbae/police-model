#!/bin/bash
# 산출물마다 개발 명령 postcheck(단독 재검사). 사용: postcheck_all.sh <root>
R=$(realpath "$1")/output
REPO=/DATA/police-model
for m in $(find "$R" -mindepth 4 -maxdepth 4 -name manifest.json -not -path "*/ingest/*" | sort); do
  d=$(dirname "$m"); tool=$(echo "$d" | awk -F/ '{print $(NF-2)}')
  py=$REPO/.venv/bin/python
  [ "$tool" = ckpt ] && py=$REPO/envs/train-hf/bin/python
  out=$(cd $REPO && PYTHONPATH=$REPO/tools/$tool/src:$REPO/packages/pmodel-testing/src/pmodel_testing/netblock PMODEL_OUTPUT=$R HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES=1 HF_HOME=$(dirname $R)/hf-home timeout 900 $py -m pmodel_$tool postcheck "$d" 2>&1); rc=$?
  echo "rc=$rc ${d#$R/} :: $(echo "$out" | tail -3 | tr '\n' ' ' | cut -c1-300)"
done
