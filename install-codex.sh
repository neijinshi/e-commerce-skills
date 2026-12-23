#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$REPO_ROOT/amazon-ops-skills-first-batch"
DEST_DIRS=("$HOME/.codex/skills" "$HOME/.agents/skills")

shopt -s nullglob
skills=("$SRC"/amazon-*)
if [ "${#skills[@]}" -eq 0 ]; then
  echo "错误：未找到技能目录：$SRC/amazon-*" >&2
  exit 1
fi

for dest in "${DEST_DIRS[@]}"; do
  mkdir -p "$dest"
  cp -R "$SRC"/amazon-* "$dest/"
done

if [ "${SKIP_PIP:-0}" = "1" ]; then
  echo "已跳过 Python 依赖安装。"
else
  if command -v python3 >/dev/null 2>&1 && python3 -m pip --version >/dev/null 2>&1; then
    python3 -m pip install "openpyxl>=3.1"
  else
    echo "警告：未找到可用的 python3/pip，请手动安装 openpyxl>=3.1。" >&2
  fi
fi

echo "已安装 ${#skills[@]} 个 Codex 技能到："
printf '  %s\n' "${DEST_DIRS[@]}"
echo "验证数量："
echo "  ls ~/.codex/skills | grep -c '^amazon-'"
echo "  ls ~/.agents/skills | grep -c '^amazon-'"
