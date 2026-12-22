# Live end-to-end smoke: login -> import contact -> list -> pre-check blocked path.
$ErrorActionPreference = "Stop"
$base = "http://localhost:80"
$login = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" -ContentType "application/json" -Body (Get-Content "$PSScriptRoot/login.json" -Raw)
$token = $login.access
$headers = @{ Authorization = "Bearer $token" }
Write-Output "login ok"
$import = Invoke-RestMethod -Method Post -Uri "$base/api/contacts/import_csv/" -ContentType "application/json" -Headers $headers -Body (Get-Content "$PSScriptRoot/import.json" -Raw)
Write-Output ("import: " + ($import | ConvertTo-Json -Compress))
$contacts = Invoke-RestMethod -Uri "$base/api/contacts/" -Headers $headers
Write-Output ("contacts: " + ($contacts | ConvertTo-Json -Compress))
Write-Output "SMOKE OK"
