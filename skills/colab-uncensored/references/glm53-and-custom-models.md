# Turnkey GLM-5.3, Custom Models, and Maintenance

## 1. Turnkey GLM-5.3-Flash Uncensored (`vendor/alesha-tools/colab-g4-glm53/`)

| Tier | Size | Default Context | Decode Speed | Cold Start |
|---|---:|---:|---:|---:|
| `2.51` | 98.1 GiB | 131K (`k8v4`) | ~102.3 tok/s | ~10–12 min |
| `3.05` | 117.5 GiB | 131K (`int8`+stream) | ~89–95 tok/s | ~12–13 min |
| `4.05` | 153.8 GiB | 131K (`k8v4`) | ~71.8 tok/s | ~18–20 min |

- **Burn rate**: ~10.05 CU/hr (Google AI Pro: ~19.9 hr/mo at 200 CU; Google AI Ultra: ~99.5 hr/mo at 1,000 CU or ~199 hr/mo at 2,000 CU).
- **Ephemeral disk**: `/content` (236 GB) is wiped when `colab stop` runs.

## 2. Running Any Custom Uncensored Model on Colab

To run another abliterated/uncensored model (for example `llama-server` with GGUF, `vLLM` with FP8/AWQ, or `Project Maya` with another EXL3 model):

1. **Provision GPU VM**:
   ```bash
   colab new --gpu G4 -s custom-llm
   ```
   Do not pass `--high-mem` with `--gpu G4` (G4 already allocates 176 GiB RAM / 48 vCPU, and the backend rejects `shape=hm` for G4).
2. **SSH key requirement**: Colab accepts `ed25519` / `ecdsa` keys and rejects RSA keys. Reuse `~/.ssh/id_ed25519_colab` or generate one with `ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519_colab`.
3. **CUDA PATH in non-interactive SSH**: `colab ssh` does not include `/usr/local/cuda/bin` in `PATH` by default; export `PATH="/usr/local/cuda/bin:$PATH"` before building CUDA kernels.
4. **Bind away from port `8080`**: Port `8080` is occupied by an internal Colab service. Bind your OpenAI-compatible server to `127.0.0.1:8090` (or another free port).
5. **Port-forward to localhost**:
   ```bash
   ssh -N -L 127.0.0.1:18100:127.0.0.1:8090 \
     -i ~/.ssh/id_ed25519_colab \
     -o "ProxyCommand=colab ssh --proxy-mode -s custom-llm -i ~/.ssh/id_ed25519_colab" \
     -o ServerAliveInterval=20 -o ServerAliveCountMax=3 \
     root@colab
   ```
6. **Stop when finished**:
   ```bash
   colab stop -s custom-llm && colab sessions && colab usage
   ```

## 3. Client Configuration

Once `http://127.0.0.1:18100/v1/models` returns `200 OK`:

- **OpenAI Base URL**: `http://127.0.0.1:18100/v1`
- **Anthropic Base URL** (when using Project Maya): `http://127.0.0.1:18100`
- **API Key / Token**: any non-empty string (for example `sk-local`)

```bash
export OPENAI_BASE_URL="http://127.0.0.1:18100/v1"
export OPENAI_API_KEY="sk-local"
```

## 4. Windows Notes

`start.sh`, `tunnel.sh`, and `stop.sh` are Bash scripts. From PowerShell 7 on Windows, run them via Git Bash:

```powershell
& 'C:\Program Files\Git\bin\bash.exe' 'vendor/alesha-tools/colab-g4-glm53/start.sh' 2.51 --bg
& 'C:\Program Files\Git\bin\bash.exe' 'vendor/alesha-tools/colab-g4-glm53/stop.sh'
```

## 5. Autostop After 2 Hours of Inactivity

Start the SSH tunnel on port `18101` and let `scripts/autostop_watchdog.py` listen on `18100`:

```bash
# macOS / Linux
./vendor/alesha-tools/colab-g4-glm53/start.sh 2.51 --port 18101 --bg
python3 skills/colab-uncensored/scripts/autostop_watchdog.py --listen-port 18100 --target-port 18101 --idle-seconds 7200 --session glm53
```

```powershell
# Windows (PowerShell)
$env:COLAB_BIN = "$env:USERPROFILE\.local\bin\colab.exe"
& 'C:\Program Files\Git\bin\bash.exe' 'vendor/alesha-tools/colab-g4-glm53/start.sh' 2.51 --port 18101 --bg
python skills/colab-uncensored/scripts/autostop_watchdog.py --listen-port 18100 --target-port 18101 --idle-seconds 7200 --session glm53
```

OpenCode and other clients continue pointing to `http://127.0.0.1:18100/v1`. After 2 hours (`7200` seconds) with no active connections or traffic, the watchdog automatically runs `stop.sh` (or `colab stop -s <session>`) and exits.

## 6. Updating the Upstream Subtree

```bash
git subtree pull --prefix=vendor/alesha-tools https://github.com/alesha-pro/tools.git main --squash
```

## 7. Qwen4-35B-A3B abliterated (llama.cpp)

`scripts/start_llama_qwen4.sh` runs `orcarouter/Qwen4-35B-A3B-abliterated-GGUF` (gated, `Mix-31G` is 28.8 GB, `Mix-33G` is 30.8 GB) with plain llama.cpp, not Project Maya. Settings come from the Qwen4 model card and the Unsloth Qwen4 guide:

- Build the latest mainline `master` (Qwen4 support landed in llama.cpp PR #33626) with `-DGGML_CUDA=ON -DBUILD_SHARED_LIBS=OFF`.
- Engram on CPU/SSD: `--load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU` (about 30% of a 4-bit quant), which frees VRAM for context.
- Thinking-mode sampling: `--temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0`. Without thinking use `--reasoning off --temp 0.7 --top-p 0.8 --top-k 20 --presence-penalty 1.5`.
- Context 409600 with `-ctk q8_0 -ctv q8_0 --flash-attn on`.
- `--mtp` adds `--spec-type draft-mtp --spec-draft-n-max 2` (Unsloth measured about 1.3x faster decoding). It is off by default because the orcarouter GGUF may not contain the MTP head.
- GPUs: A100, H100, G4 are tried in rotation (the file needs at least 40 GB). Colab often answers `503 Service Unavailable`; the script retries.

Not verified on a live VM yet: that this GGUF loads in current llama.cpp, that 400k context fits on an A100 40 GB, and the generation speed.

Windows: pass `COLAB_BIN` with forward slashes (`C:/Users/<you>/.local/bin/colab.exe`). With backslashes the SSH `ProxyCommand` loses the separators and fails with `exec: ...colab.exe: not found`. The same applies to `start.sh` and `tunnel.sh`. `scripts/qwen4-start.ps1` and `scripts/qwen4-stop.ps1` handle this.
### Status of the Qwen4 launcher (last run, not yet working end to end)

- A100, H100 and G4 almost always answered `503 Service Unavailable` over several hours. `colab new` only accepts `--gpu` and `--tpu` (plus `--high-mem`); there is no region or data-center option, so availability cannot be steered from the CLI. Retrying at other times of day is the only lever found.
- One run got a G4 (`Session READY`), then SSH failed with `[colab] Forbidden (HTTP 403): the server refused this request; the runtime-proxy token may lack permission for this action`. The cause was not diagnosed. Things to try next: re-run `colab usage` to refresh the login, run `colab ssh -s <session>` by hand, and check the SSH key with `ssh-keygen -t ed25519`. The script now stops the session when it fails after assignment, so a failed run does not keep billing (that run cost about 3.5 CU).
- Never verified: llama.cpp loading this GGUF, 400k context fit, speed, `--mtp`.