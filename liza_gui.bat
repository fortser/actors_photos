@echo off
chcp 65001 >nul
echo 🎭 Запуск Liza GUI...
echo.

echo 📋 Проверка виртуального окружения...
if not exist "venv\Scripts\activate.bat" (
    echo ❌ Виртуальное окружение не найдено!
    echo 💡 Создайте виртуальное окружение: python -m venv venv
    pause
    exit /b 1
)

echo ✅ Виртуальное окружение найдено

echo 📋 Активация виртуального окружения...
call venv\Scripts\activate.bat
if errorlevel 1 (
    echo ❌ Ошибка активации виртуального окружения!
    pause
    exit /b 1
)

echo ✅ Виртуальное окружение активировано

echo 📋 Проверка зависимостей...
venv\Scripts\python.exe -c "import tkinter, serpapi, requests, PIL" 2>nul
if errorlevel 1 (
    echo ❌ Не все зависимости установлены!
    echo 💡 Установите зависимости: venv\Scripts\pip install -r requirements_minimal.txt
    pause
    exit /b 1
)

echo ✅ Все зависимости установлены

echo 📋 Запуск программы...
echo.
venv\Scripts\python.exe liza_gui.py
if errorlevel 1 (
    echo ❌ Ошибка запуска программы!
    echo 💡 Проверьте файл liza_gui.py на наличие ошибок
    pause
    exit /b 1
)

echo.
echo ✅ Программа завершена успешно
pause 