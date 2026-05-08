Write-Host ""
Write-Host " ==================================="  -ForegroundColor Cyan
Write-Host "  Project Healer | GitHub Setup"     -ForegroundColor Cyan
Write-Host " ==================================="  -ForegroundColor Cyan
Write-Host ""

# Install deps
pip install PyGitHub python-dotenv --quiet

# Run setup
python setup_github.py

Write-Host ""
Write-Host "Done! Press any key to exit..." -ForegroundColor Green
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
