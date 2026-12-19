#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "[ERROR] 未检测到 docker，请先安装 Docker（例如：curl -fsSL https://get.docker.com | sh）"
  exit 1
fi

if [ ! -f ".env" ]; then
  if [ -n "${1:-}" ]; then
    echo "SUNLITE_SERVER_HOST=$1" > .env
  else
    read -r -p "请输入你的云服务器公网 IP 或域名（例如 123.45.67.89）: " HOST_INPUT
    if [ -z "$HOST_INPUT" ]; then
      echo "[ERROR] 服务器地址不能为空"
      exit 1
    fi
    echo "SUNLITE_SERVER_HOST=$HOST_INPUT" > .env
  fi
fi

# shellcheck disable=SC1091
source .env
if [ -z "${SUNLITE_SERVER_HOST:-}" ] || [ "$SUNLITE_SERVER_HOST" = "your.server.ip.or.domain" ]; then
  echo "[ERROR] 请先编辑 server/.env，填入真实的公网 IP 或域名"
  exit 1
fi

mkdir -p ./data ./backups
docker compose up -d

echo "正在等待服务端生成 Ed25519 加密密钥..."
for _ in $(seq 1 20); do
  if [ -f "./data/id_ed25519.pub" ]; then
    break
  fi
  sleep 1
done

if [ ! -f "./data/id_ed25519.pub" ]; then
  echo "[WARN] 暂未看到 ./data/id_ed25519.pub，请运行 'docker compose logs' 检查日志。"
  exit 1
fi

BACKUP_FILE="./backups/sunlite-keys-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$BACKUP_FILE" -C ./data id_ed25519 id_ed25519.pub
PUB_KEY="$(cat ./data/id_ed25519.pub)"

cat <<EOF

============================================================
SunLite (轻葵) 自建服务端启动成功！
============================================================
请确认云服务器安全组/防火墙已放行以下端口：
  - TCP: 21115, 21116, 21117
  - UDP: 21116

你的客户端连接配置（可直接填入 SunLite 或 GitHub Actions）：
  ID 服务器 (SUNLITE_ID_SERVER)    : ${SUNLITE_SERVER_HOST}
  中继服务器 (SUNLITE_RELAY_SERVER): ${SUNLITE_SERVER_HOST}
  公钥 (SUNLITE_PUB_KEY)           : ${PUB_KEY}

密钥已自动备份至：${BACKUP_FILE}
（请务必下载保存，丢失私钥会导致已安装客户端无法连接！）
============================================================
EOF
