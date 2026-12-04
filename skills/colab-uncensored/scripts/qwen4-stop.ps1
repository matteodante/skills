# Stop the Qwen4 Colab session, close the tunnel and show the billing rate (must be 0.00/hr).
# Usage: pwsh qwen4-stop.ps1 [session]   (default session: qwen4)
param([string]$Session = 'qwen4')
$colab = "$env:USERPROFILE\.local\bin\colab.exe"
Get-Process bash, ssh -ErrorAction SilentlyContinue | Stop-Process -Force
& $colab stop -s $Session
& $colab usage
