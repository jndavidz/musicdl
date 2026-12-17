#!/bin/bash
# musicdl（统一门面）NAS 部署前置：以代码库为唯一权威。
#
# 规则（2026-11-21）：仓库 deploy/docker-compose.yml 是形态唯一来源；NAS 出现仓库没有的
# 配置行 = 漂移，先回写仓库再部署；凭据只以 .env 值存在于 NAS（键名见 deploy/.env.example）。
# 用法：bash deploy/preflight.sh        （WSL 侧）
# 退出码：0 = 可部署；1 = 漂移或必填键缺失。
set -u
NAS=${NAS:-zxsadmin@10.10.10.2}
DIR=${DIR:-/volume2/docker/musicdl-api}
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/.." && pwd)
rc=0

tmp=$(mktemp)
if ssh -o BatchMode=yes "$NAS" "cat $DIR/docker-compose.yml" > "$tmp" 2>/dev/null; then
  d=$(mktemp)
  diff -u "$HERE/docker-compose.yml" "$tmp" > "$d" 2>/dev/null || true
  lost=$(grep -E '^\+[^+]' "$d" | sed 's/^+//' | grep -vE '^[[:space:]]*(#|$)' || true)
  if [ -n "$lost" ]; then
    echo "🔴 docker-compose.yml: NAS 有仓库没有的内容（漂移；先回写仓库）："
    echo "$lost" | sed 's/^/    /'
    rc=1
  else
    echo "OK  docker-compose.yml: 无 NAS 独有内容"
  fi
  rm -f "$d"
else
  echo "WARN: 读不到 NAS $DIR/docker-compose.yml（跳过漂移检查）"
fi
rm -f "$tmp"

echo "=== 必填 .env 键 ==="
REQUIRED="API_KEY SERVICE_TOKENS"
envkeys=$(ssh -o BatchMode=yes "$NAS" "sed -n 's/^\\([A-Za-z_0-9]*\\)=.*/\\1/p' $DIR/.env" 2>/dev/null || true)
if [ -z "$envkeys" ]; then
  echo "🔴 读不到 NAS .env（见 deploy/.env.example）"
  rc=1
else
  for k in $REQUIRED; do
    if echo "$envkeys" | grep -qx "$k"; then echo "OK   .env $k"; else echo "🔴 .env 缺键: $k"; rc=1; fi
  done
fi

if [ "${PREFLIGHT_SKIP_IMAGE:-0}" = "1" ]; then
  echo "=== 镜像新鲜度：SKIP（PREFLIGHT_SKIP_IMAGE=1；构建/部署脚本重建后须复检）==="
else
echo "=== 镜像新鲜度（运行镜像 vs 仓库 HEAD）==="
# 判据：运行镜像构建时间不得早于「影响镜像产物的最后一次仓库提交」。
CODE_PATHS=(musicdl server examples requirements.txt requirements-optional.txt setup.py Dockerfile)
last_ct=$(git -C "$REPO" log -1 --format=%ct -- "${CODE_PATHS[@]}" 2>/dev/null || true)
last_desc=$(git -C "$REPO" log -1 --format='%h %ci %s' -- "${CODE_PATHS[@]}" 2>/dev/null || true)
img_id=$(ssh -o BatchMode=yes "$NAS" "/usr/local/bin/docker inspect musicdl-api --format '{{.Image}}'" 2>/dev/null || true)
if [ -z "$img_id" ]; then
  echo "WARN: 读不到 NAS 容器 musicdl-api 镜像 ID（跳过镜像新鲜度检查）"
else
  img_created=$(ssh -o BatchMode=yes "$NAS" "/usr/local/bin/docker image inspect $img_id --format '{{.Created}}'" 2>/dev/null || true)
  img_ts=$(date -u -d "$img_created" +%s 2>/dev/null || true)
  if [ -z "$last_ct" ] || [ -z "$img_ts" ]; then
    echo "WARN: 无法解析镜像时间/仓库提交时间（跳过镜像新鲜度检查）"
  elif [ "$img_ts" -ge "$last_ct" ]; then
    echo "OK  镜像（$img_created）不早于仓库代码最后提交（$last_desc）"
  else
    echo "🔴 运行镜像（$img_created）早于仓库代码最后提交：$last_desc"
    echo "     → 镜像落后于仓库 HEAD，先按 deploy/deploy.sh 重新构建部署"
    rc=1
  fi
fi
fi

if [ "$rc" -ne 0 ]; then echo "❌ 禁止部署：先回写仓库 / 补 NAS .env / 重建镜像"; fi
exit "$rc"
