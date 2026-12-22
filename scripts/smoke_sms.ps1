$ErrorActionPreference = "Stop"
$base = "http://localhost:80"
$login = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" -ContentType "application/json" -Body (Get-Content "$PSScriptRoot/login.json" -Raw)
$token = $login.access
$headers = @{ Authorization = "Bearer $token" }
# Create campaign as admin (created_by = current user)
$camp = Invoke-RestMethod -Method Post -Uri "$base/api/sms/campaigns/" -ContentType "application/json" -Headers $headers -Body (Get-Content "$PSScriptRoot/campaign.json" -Raw)
Write-Output ("campaign: " + ($camp | ConvertTo-Json -Compress))
$id = $camp.id
try {
  $pre = Invoke-RestMethod -Method Post -Uri "$base/api/sms/campaigns/$id/pre_check/" -Headers $headers
  Write-Output ("precheck: " + ($pre | ConvertTo-Json -Compress))
} catch {
  Write-Output ("precheck blocked: " + $_.ErrorDetails.Message)
}
Write-Output "SMS SMOKE DONE"
