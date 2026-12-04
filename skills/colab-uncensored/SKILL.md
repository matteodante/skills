---
name: colab-uncensored
description: Provision, tunnel, query, and stop uncensored LLMs on Google Colab GPUs (such as Colab G4 RTX PRO 6000 96 GB) via google-colab-cli and SSH port-forwarding. Includes turnkey scripts for GLM-5.3-Flash EXL3 (Project Maya) and a general workflow for any OpenAI/Anthropic-compatible uncensored model (llama.cpp, vLLM, EXL3) on Colab. Use when the user asks to run or use an uncensored model on Colab, start or stop a Colab GPU session, reconnect an LLM tunnel, or query a local tunneled endpoint.
---

# Colab Uncensored Models

Run uncensored / abliterated open-weight models on Google Colab GPUs (Colab Pro, Google AI Pro, Google AI Ultra) via `google-colab-cli` (`colab`), tunnel the inference server to `127.0.0.1`, query it over an OpenAI- or Anthropic-compatible API, and tear down the session when done.

## Prerequisites and Cost Gate

- **Colab CLI & subscription**: `google-colab-cli` (`colab`) installed and authenticated (`~/.local/bin/colab` by default, or `COLAB_BIN=/path/to/colab`), with Compute Units.
- **Local tools**: `bash`, `ssh`, `ssh-keygen`, `curl`, `python3`. On Windows, run `.sh` scripts via Git Bash (`& 'C:\Program Files\Git\bin\bash.exe' <script.sh>`) or WSL.
- **Billing rate**: Colab G4 (`RTX PRO 6000 Blackwell 96 GB`) burns **~10.05 CU/hr**; H100 burns ~18.05 CU/hr. Always check whether a local endpoint or `colab` session is already active before provisioning, and confirm with the user before starting a new billable VM unless they explicitly asked to start one.
- **Upstream scripts**: Turnkey launchers from `alesha-pro/tools` live in `vendor/alesha-tools/` at the repository root (including `vendor/alesha-tools/colab-g4-glm53/`). If running from an installed skill copy outside this checkout, locate the checkout via `COLAB_TOOLS_DIR` or ask the user.

## Workflow

### 1. Preflight Check

Check whether a tunneled OpenAI-compatible server is already reachable before starting a VM:

```bash
python3 scripts/colab_llm_client.py --health
```

Pass `--base-url http://127.0.0.1:<PORT>/v1` if using a non-default port. If `colab` is available, check active sessions and remaining Compute Units with `colab sessions` and `colab usage`.

### 2. Start or Reconnect

Choose between the turnkey GLM-5.3-Flash launcher or a custom uncensored model:

- **Turnkey: GLM-5.3-Flash Uncensored (EXL3 + DFlash2 on Colab G4)**:
  - `2.51` bpw (default, ~102.3 tok/s, 98.1 GiB, ~10–12 min cold start)
  - `3.05` bpw (~89–95 tok/s, 117.5 GiB, ~12–13 min cold start)
  - `4.05` bpw (~71.8 tok/s, 153.8 GiB, ~18–20 min cold start)
  - Start: `./vendor/alesha-tools/colab-g4-glm53/start.sh 2.51 --bg` (add `--ctx 262144` for 262K context).
  - Reconnect dropped tunnel without reprovisioning: `./vendor/alesha-tools/colab-g4-glm53/tunnel.sh glm53 18100 --bg`.
- **Turnkey: Qwen4-35B-A3B abliterated (GGUF, llama.cpp, 400k context)**:
  - Needs a Hugging Face token with access to the gated repo `orcarouter/Qwen4-35B-A3B-abliterated-GGUF` (`HF_TOKEN` or `~/.cache/huggingface/token`).
  - Start: `scripts/start_llama_qwen4.sh` (Windows: `pwsh scripts/qwen4-start.ps1`). It rotates A100, H100, G4 until one is assigned, builds mainline llama.cpp, downloads the 28.8 GB GGUF, serves it on `:8090` and tunnels it to `127.0.0.1:18100`. Flags: `--gpu A100,H100,G4`, `--file Mix-31G|Mix-33G`, `--ctx 409600`, `--mtp`.
  - Stop: `pwsh scripts/qwen4-stop.ps1` (or kill the tunnel and `colab stop -s qwen4`).
  - Details and open points: [glm53-and-custom-models.md](references/glm53-and-custom-models.md#7-qwen4-35b-a3b-abliterated-llamacpp).
- **Custom uncensored model (llama.cpp, vLLM, Project Maya, etc.)**:
  - Provision a G4 VM (`colab new --gpu G4 -s <session>`, do **not** pass `--high-mem` on G4), connect via `colab ssh -s <session>`, start the inference server on a non-`8080` port (port `8080` is reserved by Colab; use e.g. `8090`), and forward it to `127.0.0.1:18100` with `ssh -N -L 127.0.0.1:18100:127.0.0.1:8090`. See [glm53-and-custom-models.md](references/glm53-and-custom-models.md) for details and gotchas.

### 3. Query the Uncensored Endpoint

Once `scripts/colab_llm_client.py --health` returns `200 OK`, query the active model (auto-detected from `/v1/models` if `--model` is omitted):

```bash
python3 scripts/colab_llm_client.py --prompt "Your prompt here"
```

Supports `--system`, `--model`, `--base-url`, `--max-tokens`, `--temperature`, and `--prompt -` (stdin). For external harnesses (OpenAI SDK, Codex, Claude Code), see [glm53-and-custom-models.md](references/glm53-and-custom-models.md).

### 4. Stop and Verify Billing (or Enable 2-Hour Autostop)

Always tear down the tunnel and stop the Colab session when finished unless the user explicitly asks to keep it running:

- For the turnkey GLM-5.3 session: `./vendor/alesha-tools/colab-g4-glm53/stop.sh`
- For a custom session (including Qwen4): kill the local `ssh` port-forward and run `colab stop -s <session>`
- **Optional 2-hour inactivity autostop**: start the SSH tunnel on port `18101` (`--port 18101 --bg`) and run `python3 scripts/autostop_watchdog.py --listen-port 18100 --target-port 18101 --idle-seconds 7200 --session glm53` so clients keep using `127.0.0.1:18100` and 2 hours of idle time automatically triggers `stop.sh`.

Verify with `colab sessions` and `colab usage` that the session is gone and burn rate is `0.00/hr`.

## Verification and Handoff

- **When starting/querying**: report the `/v1/models` health status, active model ID, and the model output or local endpoint URL.
- **When stopping**: confirm `colab sessions` shows no active session and `colab usage` reports `0.00/hr`.
- **If prerequisites fail**: report whether `colab` CLI, authentication, SSH key, or `vendor/alesha-tools/` is missing without fabricating endpoint responses.
