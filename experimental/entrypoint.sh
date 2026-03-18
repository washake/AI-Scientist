#!/bin/bash
# 构建时不再为所有模板跑 baseline；首次使用某模板时再为该模板跑 run_0 + plot.py
set -e
cd /app/AI-Scientist

# 从参数中解析 --experiment 的值
EXPERIMENT=""
args=("$@")
for i in "${!args[@]}"; do
    if [ "${args[$i]}" = "--experiment" ] && [ -n "${args[$i+1]:-}" ]; then
        EXPERIMENT="${args[$i+1]}"
        break
    fi
done

# 若指定了实验且该模板还没有 run_0，则先跑 baseline（仅此模板）
if [ -n "$EXPERIMENT" ] && [ ! -f "templates/${EXPERIMENT}/run_0/final_info.json" ]; then
    echo "First time using template ${EXPERIMENT}: running baseline (experiment.py + plot.py)..."
    (cd "templates/${EXPERIMENT}" && python experiment.py --out_dir run_0 && python plot.py)
    echo "Baseline done for ${EXPERIMENT}."
fi

exec python launch_scientist.py "$@"
