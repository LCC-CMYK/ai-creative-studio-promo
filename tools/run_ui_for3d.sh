#!/bin/bash
# 反复运行 for3d 直到没有待渲染帧；浏览器卡住时退出码为 2，重启后接着渲。
cd "$(dirname "$0")/.." || exit 1
for i in $(seq 1 60); do
  node ui/render.js for3d
  code=$?
  [ $code -eq 0 ] && exit 0
  echo "第 $i 次中断（退出码 $code），重启"
  sleep 2
done
exit 1
