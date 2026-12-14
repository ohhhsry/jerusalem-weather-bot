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
Write-Host "1) In Telegram: send /newbot to @BotFather and copy the token"
$sec = Read-Host "2) Paste the token here and press Enter (it will stay hidden)" -AsSecureString
$token = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim()
$api = "https://api.telegram.org/bot$token"

try { $me = (Invoke-RestMethod "$api/getMe").result }
catch { Write-Host "That token is not valid. Copy it again from BotFather and re-run." -ForegroundColor Red; exit 1 }
Write-Host ("Bot found: @" + $me.username) -ForegroundColor Green

# skip any old messages
$old = (Invoke-RestMethod "$api/getUpdates?timeout=0").result
$offset = 0
if ($old.Count -gt 0) { $offset = $old[-1].update_id + 1 }

Write-Host ""
Write-Host ("3) Open https://t.me/" + $me.username + " and press START (or send it any message). Waiting...") -ForegroundColor Yellow
Start-Process ("https://t.me/" + $me.username)
$chat = $null
for ($i = 0; $i -lt 90 -and -not $chat; $i++) {
  $ups = (Invoke-RestMethod "$api/getUpdates?timeout=2&offset=$offset").result
  foreach ($u in $ups) { if ($u.message -and $u.message.chat) { $chat = [string]$u.message.chat.id; $name = $u.message.chat.first_name } }
  if (-not $chat) { Start-Sleep 1 }
}
if (-not $chat) { Write-Host "No message received within 3 minutes. Run the script again." -ForegroundColor Red; exit 1 }
Write-Host ("Got you, $name - chat ID: $chat") -ForegroundColor Green

Write-Host "4) Saving TELEGRAM_TOKEN and CHAT_IDS as GitHub Secrets..."
& $gh secret set TELEGRAM_TOKEN --repo $repo --body $token
& $gh secret set CHAT_IDS --repo $repo --body $chat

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
Write-Host ""
Write-Host "Done! You will get a Telegram message within about a minute." -ForegroundColor Green
Write-Host "From now on: 6 AM outfit + weather, 9 PM tomorrow, rain alerts, and you can ask it anything (replies within minutes)."
