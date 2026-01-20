# PowerShell script to import MySQL database
# Usage: .\import_database.ps1

Write-Host "Importing database schema..." -ForegroundColor Cyan
Get-Content uniquery_schema.sql | mysql -u root -p

if ($LASTEXITCODE -eq 0) {
    Write-Host "Database imported successfully!" -ForegroundColor Green
} else {
    Write-Host "Error importing database." -ForegroundColor Red
}
