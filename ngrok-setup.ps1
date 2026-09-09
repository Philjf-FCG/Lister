# ngrok Setup Script for Google OAuth
# This script downloads and configures ngrok for local development

$NGROK_ZIP = "ngrok.zip"
$NGROK_DIR = ".\ngrok"

Write-Host "=== ngrok Setup for Lister ===" -ForegroundColor Green
Write-Host ""

# Check if ngrok already downloaded
if (Test-Path "$NGROK_DIR\ngrok.exe") {
    Write-Host "ngrok already installed." -ForegroundColor Yellow
} else {
    Write-Host "Downloading ngrok..." -ForegroundColor Cyan
    try {
        Invoke-WebRequest -Uri "https://bin.equinox.io/c/4VmDzA7iaHb/ngrok-stable-windows-amd64.zip" -OutFile $NGROK_ZIP
        Expand-Archive $NGROK_ZIP -DestinationPath $NGROK_DIR -Force
        Write-Host "ngrok installed successfully!" -ForegroundColor Green
    } catch {
        Write-Host "Failed to download ngrok: $_" -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host "=== Next Steps ===" -ForegroundColor Green
Write-Host "1. Run ngrok tunnel (replace YOUR_AUTH_TOKEN with your actual token):"
Write-Host "   .\ngrok\ngrok.exe http 8010"
Write-Host ""
Write-Host "2. In Google Cloud Console, add the ngrok HTTPS URL as redirect URI:"
Write-Host "   https://xxxxx.ngrok-free.app/auth/google/callback"
Write-Host ""
Write-Host "3. Update your .env file with the ngrok URL as BACKEND_URL for the extension"
Write-Host ""

Write-Host "Note: You need a free ngrok account at https://ngrok.com to get an auth token" -ForegroundColor Yellow
Write-Host "Without a token, ngrok will give you a random subdomain that changes each time" -ForegroundColor Yellow
