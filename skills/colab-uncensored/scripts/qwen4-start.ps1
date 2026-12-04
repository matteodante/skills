# Start Qwen4-35B-A3B abliterated on Colab (tries A100, H100, G4) and tunnel it to 127.0.0.1:18100.
# Usage: pwsh qwen4-start.ps1 [extra start_llama_qwen4.sh flags, e.g. --gpu H100 --ctx 262144 --mtp]
$env:COLAB_BIN = "$env:USERPROFILE\.local\bin\colab.exe" -replace '\\', '/'
$script = (Join-Path $PSScriptRoot 'start_llama_qwen4.sh') -replace '\\', '/'
& 'C:\Program Files\Git\bin\bash.exe' $script @args
