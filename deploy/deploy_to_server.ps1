# AstraTrader Remote Deployer Script
param (
    [Parameter(Mandatory=$true)]
    [string]$ServerHost,
    
    [Parameter(Mandatory=$true)]
    [string]$Username,
    
    [int]$Port = 22
)

$BundlePath = ".\astratrader_bundle.zip"

Write-Host "=== Deploying AstraTrader to $Username@$ServerHost (Port $Port) ===" -ForegroundColor Cyan

# 1. Test SSH reachability
Write-Host "[1/3] Testing SSH connection..." -ForegroundColor Yellow
$test = ssh -p $Port -o BatchMode=yes -o ConnectTimeout=5 "$Username@$ServerHost" "echo Connected" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "SSH connection failed or requires password/key acceptance: $test" -ForegroundColor Red
    Write-Host "Please ensure you have network access (or active VPN) and valid SSH credentials." -ForegroundColor Red
} else {
    Write-Host "SSH Connection Successful!" -ForegroundColor Green
    
    # 2. Upload Bundle
    Write-Host "[2/3] Uploading bundle..." -ForegroundColor Yellow
    scp -P $Port $BundlePath "$Username@${ServerHost}:~/astratrader_bundle.zip"
    
    # 3. Unpack and Run Setup
    Write-Host "[3/3] Unpacking and configuring on remote server..." -ForegroundColor Yellow
    ssh -p $Port "$Username@$ServerHost" "mkdir -p ~/AstraTrader && unzip -o ~/astratrader_bundle.zip -d ~/AstraTrader && cd ~/AstraTrader && chmod +x deploy/setup_server.sh && ./deploy/setup_server.sh"
    Write-Host "=== Deployment finished successfully! ===" -ForegroundColor Green
}
