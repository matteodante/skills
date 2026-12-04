#!/usr/bin/env bash
# Provision a Colab GPU, serve the abliterated Qwen4-35B-A3B GGUF with llama.cpp on :8090,
# and tunnel it to 127.0.0.1:<port>.
# Flags follow the Qwen4 model card and the Unsloth Qwen4 guide (mainline llama.cpp, engram on CPU).
# Usage: start_llama_qwen4.sh [--gpu A100,H100,G4] [--file Mix-31G|Mix-33G] [--ctx 409600]
#                             [--port 18100] [--session qwen4] [--mtp]
# Env: HF_TOKEN (default: ~/.cache/huggingface/token), COLAB_BIN, COLAB_SSH_KEY, COLAB_TOOLS_DIR.
set -euo pipefail

MTP=""; GPUS="A100,H100,G4"; FILE="Mix-31G"; CTX="409600"; PORT="18100"; SESSION="qwen4"
while [ $# -gt 0 ]; do
  case "$1" in
    --gpu) GPUS="$2"; shift 2 ;;
    --file) FILE="$2"; shift 2 ;;
    --ctx) CTX="$2"; shift 2 ;;
    --port) PORT="$2"; shift 2 ;;
    --session) SESSION="$2"; shift 2 ;;
    --mtp) MTP="--spec-type draft-mtp --spec-draft-n-max 2"; shift ;;
    *) echo "Unknown arg: $1" >&2; exit 1 ;;
  esac
done
# GPUs to try in rotation (the 28.8 GB GGUF needs >= 40 GB VRAM, so no T4/L4).

REPO="orcarouter/Qwen4-35B-A3B-abliterated-GGUF"
GGUF="Qwen4-35B-A3B-abliterated-${FILE}.gguf"
HF_TOKEN="${HF_TOKEN:-$(cat "$HOME/.cache/huggingface/token" 2>/dev/null || true)}"
[ -n "$HF_TOKEN" ] || { echo "HF_TOKEN missing (repo is gated)" >&2; exit 1; }

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLS="${COLAB_TOOLS_DIR:-$HERE/../../../vendor/alesha-tools/colab-g4-glm53}"
COLAB_BIN="${COLAB_BIN:-$HOME/.local/bin/colab}"
KEY="${COLAB_SSH_KEY:-$HOME/.ssh/id_ed25519_colab}"
[ -f "$KEY" ] || ssh-keygen -t ed25519 -N "" -C colab-cli -f "$KEY"

# GPUs are often 503 busy: rotate through the list until one is assigned.
GPU=""
while [ -z "$GPU" ]; do
  for g in ${GPUS//,/ }; do
    if COLAB_CLI_ASSIGN_RETRIES=0 "$COLAB_BIN" new -s "$SESSION" --gpu "$g"; then GPU="$g"; break; fi
    echo "[qwen4] $g not available" >&2; sleep 10
  done
  [ -n "$GPU" ] || { echo "[qwen4] all busy, retrying in 40s..." >&2; sleep 40; }
done
case "$GPU" in
  A100) ARCH=80 ;; H100) ARCH=90 ;; G4) ARCH=120 ;;
  *) echo "Unsupported GPU: $GPU" >&2; exit 1 ;;
esac
echo "[qwen4] assigned $GPU"
# Never leave a billable VM behind if provisioning fails after assignment.
trap 'rc=$?; [ "$rc" -ne 0 ] && { echo "[qwen4] failed (rc=$rc), stopping session"; "$COLAB_BIN" stop -s "$SESSION" || true; }' EXIT

remote() {
  ssh -i "$KEY" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    -o "ProxyCommand=${COLAB_BIN} ssh --proxy-mode -s ${SESSION} -i ${KEY}" \
    -o ServerAliveInterval=30 "root@colab" "$@"
}

# Build llama.cpp with CUDA for this GPU, download the GGUF, start the server.
remote "bash -s" <<REMOTE
set -e
export HF_TOKEN='${HF_TOKEN}'
if [ ! -x /content/llama.cpp/build/bin/llama-server ]; then
  git clone --depth 1 https://github.com/ggml-org/llama.cpp /content/llama.cpp
  cmake -S /content/llama.cpp -B /content/llama.cpp/build -DGGML_CUDA=ON \
    -DBUILD_SHARED_LIBS=OFF -DCMAKE_CUDA_ARCHITECTURES=${ARCH} -DLLAMA_CURL=OFF >/tmp/cmake.log 2>&1
  cmake --build /content/llama.cpp/build --target llama-server -j"\$(nproc)" >/tmp/build.log 2>&1
fi
pip -q install -U huggingface_hub
mkdir -p /content/models
HF_XET_HIGH_PERFORMANCE=1 hf download ${REPO} ${GGUF} --local-dir /content/models
nohup /content/llama.cpp/build/bin/llama-server -m /content/models/${GGUF} \
  --host 127.0.0.1 --port 8090 -ngl 99 -c ${CTX} --flash-attn on \
  -ctk q8_0 -ctv q8_0 --jinja --alias qwen4-35b-a3b-abliterated \
  --load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU ${MTP} \
  --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 \
  >/tmp/llama.log 2>&1 </dev/null &
REMOTE

echo "[qwen4] waiting for llama-server..."
until remote "curl -sf http://127.0.0.1:8090/v1/models >/dev/null"; do
  remote "tail -n 2 /tmp/llama.log" || true; sleep 20
done
trap - EXIT
exec "$TOOLS/tunnel.sh" "$SESSION" "$PORT" --bg
