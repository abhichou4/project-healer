@echo off
title Project Healer — GitHub Setup
echo.
echo  ===================================
echo   Project Healer ^| GitHub Setup
echo  ===================================
echo.

REM Install PyGitHub if needed
python -m pip install PyGitHub python-dotenv --quiet
if %errorlevel% neq 0 (
    echo ERROR: pip failed. Make sure Python is installed and on PATH.
    pause & exit /b 1
)

REM Run the setup script
python setup_github.py

echo.
echo If successful, you should see:
echo   ^+ Created: src/main/java/com/example/OrderService.java
echo   ^+ Created: src/main/java/com/example/OrderController.java
echo   ^+ Created: src/main/java/com/example/Customer.java
echo   ^+ Created: src/main/java/com/example/Order.java
echo.
pause
