# Connect the Telegram bot in one step
# Run:  powershell -ExecutionPolicy Bypass -File .\connect_telegram.ps1
# Asks for the bot token (hidden), finds your chat ID automatically,
# saves both as GitHub Secrets, and sends you a test message.

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$repo = "ohhhsry/jerusalem-weather-bot"
$gh = "C:\Program Files\GitHub CLI\gh.exe"
if (-not (Test-Path $gh)) { $gh = "gh" }

Write-Host ""
Write-Host "=== Jerusalem Weather Bot - Telegram setup ===" -ForegroundColor Cyan

# GitHub sign-in (needed to save the secrets)
$ErrorActionPreference = "Continue"
& $gh auth status *> $null
if ($LASTEXITCODE -ne 0) {
  Write-Host "0) First sign in to GitHub: copy the code shown below, press Enter, paste it in the browser and approve." -ForegroundColor Yellow
  & $gh auth login -h github.com -p https -w -s "repo,workflow"
  & $gh auth status *> $null
  if ($LASTEXITCODE -ne 0) { Write-Host "GitHub sign-in did not finish. Run the script again." -ForegroundColor Red; exit 1 }
}
$ErrorActionPreference = "Stop"
Write-Host "GitHub: signed in" -ForegroundColor Green
Write-Host "1) In Telegram: send /newbot to @BotFather and copy the token"
$sec = Read-Host "2) Paste the token here and press Enter (it will stay hidden)" -AsSecureString
$token = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim()
$api = "https://api.telegram.org/bot$token"

try { $me = (Invoke-RestMethod "$api/getMe").result }
catch { Write-Host "That token is not valid. Copy it again from BotFather and re-run." -ForegroundColor Red; exit 1 }
Write-Host ("Bot found: @" + $me.username) -ForegroundColor Green

# make sure no webhook blocks getUpdates
try { Invoke-RestMethod "$api/deleteWebhook" | Out-Null } catch {}

Write-Host ""
Write-Host ("3) Open https://t.me/" + $me.username + " and press START, or just send it any message (e.g. hi). Waiting...") -ForegroundColor Yellow
Start-Process ("https://t.me/" + $me.username)
$chat = $null
# messages sent earlier (before the token was pasted) count too
for ($i = 0; $i -lt 150 -and -not $chat; $i++) {
  $ups = (Invoke-RestMethod "$api/getUpdates?timeout=2").result
  foreach ($u in $ups) {
    $m = $u.message; if (-not $m) { $m = $u.edited_message }; if (-not $m) { $m = $u.my_chat_member }
    if ($m -and $m.chat -and $m.chat.type -eq "private") { $chat = [string]$m.chat.id; $name = $m.chat.first_name }
  }
  if (-not $chat) { Start-Sleep 1; if ($i % 10 -eq 9) { Write-Host "  still waiting - send the bot any message..." } }
}
if (-not $chat) { Write-Host "No message received within 5 minutes. Send the bot a message, then run the script again." -ForegroundColor Red; exit 1 }
Write-Host ("Got you, $name - chat ID: $chat") -ForegroundColor Green

Write-Host "4) Saving TELEGRAM_TOKEN and CHAT_IDS as GitHub Secrets..."
& $gh secret set TELEGRAM_TOKEN --repo $repo --body $token
if ($LASTEXITCODE -ne 0) { Write-Host "Saving TELEGRAM_TOKEN failed." -ForegroundColor Red; exit 1 }
& $gh secret set CHAT_IDS --repo $repo --body $chat
if ($LASTEXITCODE -ne 0) { Write-Host "Saving CHAT_IDS failed." -ForegroundColor Red; exit 1 }

# bot commands + weather page button
$cmds = @(
  @{command="today";description="طقس اليوم"}, @{command="tomorrow";description="طقس بكرا"},
  @{command="rain";description="متى الشتا؟"}, @{command="outfit";description="شو ألبس؟"},
  @{command="systems";description="المنخفضات الجاية"}, @{command="laundry";description="بنقدر ننشر الغسيل؟"},
  @{command="week";description="الأسبوع"}, @{command="help";description="كيف أسأل"})
$body = @{commands=$cmds} | ConvertTo-Json -Depth 4
Invoke-RestMethod "$api/setMyCommands" -Method Post -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body)) | Out-Null
$menu = @{menu_button=@{type="web_app";text="الطقس";web_app=@{url="https://ohhhsry.github.io/jerusalem-weather-bot/"}}} | ConvertTo-Json -Depth 4
Invoke-RestMethod "$api/setChatMenuButton" -Method Post -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($menu)) | Out-Null

Write-Host "5) Sending you the morning message as a test..."
& $gh workflow run weather.yml --repo $repo -f mode=morning
if ($LASTEXITCODE -ne 0) { Write-Host "Could not start the test run." -ForegroundColor Red; exit 1 }
Write-Host ""
Write-Host "Done! You will get a Telegram message within about a minute." -ForegroundColor Green
Write-Host "From now on: 6 AM outfit + weather, 9 PM tomorrow, rain alerts, and you can ask it anything (replies within minutes)."
