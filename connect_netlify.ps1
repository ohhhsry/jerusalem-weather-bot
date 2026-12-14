# Move the Telegram bot to Netlify (instant replies)
# Run:  powershell -ExecutionPolicy Bypass -File .\connect_netlify.ps1
# Asks for the bot token (hidden), saves it on Netlify, redeploys,
# and points Telegram at https://jerusalem-weather-bh.netlify.app/tg

$ErrorActionPreference = "Continue"
$site = "0f4ede46-6513-46a9-9bc2-89f6d7f5d1bd"
$hook = "https://jerusalem-weather-bh.netlify.app/tg"
$env:PATH = "C:\Program Files\nodejs;$env:PATH"
$nl = Join-Path $env:APPDATA "npm\netlify.cmd"
if (-not (Test-Path $nl)) { $nl = "C:\Program Files\nodejs\npx.cmd"; $pre = @("-y", "netlify-cli@27") } else { $pre = @() }
function Invoke-NL { & $nl @pre @args }

Write-Host ""
Write-Host "=== Jerusalem Weather Bot - move to Netlify ===" -ForegroundColor Cyan
Write-Host "(first run downloads the Netlify tool - may take a minute)"

function Test-NL { $o = (Invoke-NL api getSite --data "{\`"site_id\`":\`"$site\`"}" 2>&1 | Out-String); return ($o -match '"name"\s*:\s*"jerusalem-weather-bh"') }
if (-not (Test-NL)) {
  Write-Host "0) Sign in to Netlify: a browser page opens - click Authorize, then come back here." -ForegroundColor Yellow
  $req = (Invoke-NL login --request "jerusalem-weather-bot" 2>&1 | Out-String)
  $tk = [regex]::Match($req, 'Ticket ID:\s*([0-9a-f]+)').Groups[1].Value
  $url = [regex]::Match($req, 'https://app\.netlify\.com/authorize\S+').Value
  if (-not $tk) { Invoke-NL login --new }
  else {
    Write-Host "If the browser does not open, open this link:" ; Write-Host $url -ForegroundColor Cyan
    Start-Process $url
    for ($i = 0; $i -lt 60; $i++) { Start-Sleep 3; $c = (Invoke-NL login --check $tk 2>&1 | Out-String); if ($c -match 'Status:\s*authorized') { break } }
  }
  if (-not (Test-NL)) { Write-Host "Netlify sign-in did not finish. Run the script again." -ForegroundColor Red; exit 1 }
}
Write-Host "Netlify: signed in" -ForegroundColor Green

$sec = Read-Host "1) Paste the bot token from @BotFather and press Enter (it will stay hidden)" -AsSecureString
$token = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim()
$api = "https://api.telegram.org/bot$token"
try { $me = (Invoke-RestMethod "$api/getMe").result } catch { Write-Host "That token is not valid. Copy it again from BotFather." -ForegroundColor Red; exit 1 }
Write-Host ("Bot found: @" + $me.username) -ForegroundColor Green

Write-Host "2) Saving the token on Netlify..."
Invoke-NL env:set TELEGRAM_TOKEN $token --site $site | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Host "Saving the token failed." -ForegroundColor Red; exit 1 }

Write-Host "3) Redeploying (about a minute)..."
Invoke-NL deploy --prod --dir docs --functions netlify/functions --no-build --site $site | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Host "Deploy failed." -ForegroundColor Red; exit 1 }

Write-Host "4) Connecting Telegram to Netlify..."
$r = Invoke-RestMethod "$api/setWebhook" -Method Post -ContentType "application/json" -Body (@{url=$hook; drop_pending_updates=$false; allowed_updates=@("message","edited_message")} | ConvertTo-Json)
if (-not $r.ok) { Write-Host ("setWebhook failed: " + $r.description) -ForegroundColor Red; exit 1 }
$menu = @{menu_button=@{type="web_app";text="الطقس";web_app=@{url="https://jerusalem-weather-bh.netlify.app/"}}} | ConvertTo-Json -Depth 4
Invoke-RestMethod "$api/setChatMenuButton" -Method Post -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($menu)) | Out-Null

Write-Host ""
Write-Host "Done! Send the bot any message now (e.g. hi) - it replies within seconds." -ForegroundColor Green
Write-Host "6 AM outfit + weather, 9 PM tomorrow, and rain alerts now run on Netlify."
