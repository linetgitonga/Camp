$ErrorActionPreference = "Stop"
$base = "http://localhost:80"
$login = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" -ContentType "application/json" -Body (Get-Content "$PSScriptRoot/login.json" -Raw)
$token = $login.access
$headers = @{ Authorization = "Bearer $token" }
Write-Output "login ok"
$me = Invoke-RestMethod -Uri "$base/api/auth/me/" -Headers $headers
Write-Output ("me: " + ($me | ConvertTo-Json -Compress))
$tid = $me.tenant_id
$h2 = @{ Authorization = "Bearer $token"; "X-Tenant-ID" = $tid }
$import = Invoke-RestMethod -Method Post -Uri "$base/api/contacts/import_csv/" -ContentType "application/json" -Headers $h2 -Body (Get-Content "$PSScriptRoot/import.json" -Raw)
Write-Output ("import with header: " + ($import | ConvertTo-Json -Compress))
$import2 = Invoke-RestMethod -Method Post -Uri "$base/api/contacts/import_csv/" -ContentType "application/json" -Headers $headers -Body (Get-Content "$PSScriptRoot/import.json" -Raw)
Write-Output ("import without header: " + ($import2 | ConvertTo-Json -Compress))
Write-Output "SMOKE OK"
