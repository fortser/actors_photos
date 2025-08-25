@echo off
chcp 65001 >nul
echo 🎭 Быстрая настройка Liza...

python --version >nul 2>&1 || (echo ❌ Python не найден! && pause && exit /b 1)

if exist "venv" rmdir /s /q venv
python -m venv venv || (echo ❌ Ошибка создания venv && pause && exit /b 1)

call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements_minimal.txt || (echo ❌ Ошибка установки && pause && exit /b 1)

python -c "import requests, PIL, serpapi; print('✅ Готово!')" || (echo ❌ Ошибка проверки && pause && exit /b 1)

echo 🎉 Окружение готово! Запустите liza_gui.bat
pause 