# ربط بوت تيليجرام بخطوة وحدة
# شغّله:  powershell -ExecutionPolicy Bypass -File .\connect_telegram.ps1
# بيطلب منك التوكن (ما بيبين وإنت بتكتبه)، بيلقط رقم محادثتك لحاله،
# بيحطهم كـ Secrets على GitHub، وبيبعتلك رسالة تجربة.

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$repo = "ohhhsry/jerusalem-weather-bot"
$gh = "C:\Program Files\GitHub CLI\gh.exe"
if (-not (Test-Path $gh)) { $gh = "gh" }

Write-Host ""
Write-Host "=== ربط بوت طقس القدس ===" -ForegroundColor Cyan
Write-Host "1) بتيليجرام: ابعت /newbot لـ @BotFather وانسخ التوكن"
$sec = Read-Host "2) الصق التوكن هون واضغط Enter" -AsSecureString
$token = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim()
$api = "https://api.telegram.org/bot$token"

try { $me = (Invoke-RestMethod "$api/getMe").result }
catch { Write-Host "التوكن مش صحيح. انسخه مرة تانية من BotFather." -ForegroundColor Red; exit 1 }
Write-Host ("البوت: @" + $me.username) -ForegroundColor Green

# تنظيف أي رسائل قديمة
$old = (Invoke-RestMethod "$api/getUpdates?timeout=0").result
$offset = 0
if ($old.Count -gt 0) { $offset = $old[-1].update_id + 1 }

Write-Host ""
Write-Host ("3) افتح https://t.me/" + $me.username + " واضغط Start (أو ابعتله أي رسالة)...") -ForegroundColor Yellow
Start-Process ("https://t.me/" + $me.username)
$chat = $null
for ($i = 0; $i -lt 90 -and -not $chat; $i++) {
  $ups = (Invoke-RestMethod "$api/getUpdates?timeout=2&offset=$offset").result
  foreach ($u in $ups) { if ($u.message -and $u.message.chat) { $chat = [string]$u.message.chat.id; $name = $u.message.chat.first_name } }
  if (-not $chat) { Start-Sleep 1 }
}
if (-not $chat) { Write-Host "ما وصلتني رسالة خلال 3 دقايق. شغّل السكربت مرة تانية." -ForegroundColor Red; exit 1 }
Write-Host ("لقيتك يا $name — رقم المحادثة: $chat") -ForegroundColor Green

Write-Host "4) بحط الإعدادات على GitHub..."
& $gh secret set TELEGRAM_TOKEN --repo $repo --body $token
& $gh secret set CHAT_IDS --repo $repo --body $chat

# أوامر البوت وزر الصفحة
$cmds = @(
  @{command="today";description="طقس اليوم"}, @{command="tomorrow";description="طقس بكرا"},
  @{command="rain";description="متى الشتا؟"}, @{command="outfit";description="شو ألبس؟"},
  @{command="systems";description="المنخفضات الجاية"}, @{command="laundry";description="بنقدر ننشر الغسيل؟"},
  @{command="week";description="الأسبوع"}, @{command="help";description="كيف أسأل"})
$body = @{commands=$cmds} | ConvertTo-Json -Depth 4
Invoke-RestMethod "$api/setMyCommands" -Method Post -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body)) | Out-Null
$menu = @{menu_button=@{type="web_app";text="الطقس";web_app=@{url="https://ohhhsry.github.io/jerusalem-weather-bot/"}}} | ConvertTo-Json -Depth 4
Invoke-RestMethod "$api/setChatMenuButton" -Method Post -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($menu)) | Out-Null

Write-Host "5) ببعتلك رسالة الصبح كتجربة..."
& $gh workflow run weather.yml --repo $repo -f mode=morning
Write-Host ""
Write-Host "خلصنا! خلال دقيقة بتوصلك رسالة على تيليجرام." -ForegroundColor Green
Write-Host "من هلأ: 6 الصبح · 9 المسا · تنبيه قبل الشتا · واسأله أي سؤال (بيرد خلال دقايق)."
