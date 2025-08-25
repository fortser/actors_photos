# 🔧 Техническая документация Liza GUI

Детальное описание архитектуры, алгоритмов и технических решений программы Liza GUI.

## 🏗️ Архитектура системы

### Структура проекта:
```
actors/
├── liza_gui.py              # Основной GUI модуль
├── liza_photo_gui.py        # Модуль обработки изображений
├── liza_gui.bat             # Простой bat-файл запуска
├── liza_gui_improved.bat    # Улучшенный bat-файл с проверками
├── requirements_minimal.txt  # Зависимости
├── README.md                # Пользовательская документация
└── TECHNICAL_DOCS.md        # Техническая документация
```

### Модульная архитектура:
- **GUI Layer** (`liza_gui.py`): Пользовательский интерфейс
- **Business Logic** (`liza_photo_gui.py`): Логика обработки изображений
- **API Integration** (SerpAPI): Поиск изображений
- **File System**: Управление файлами и папками

## 🔍 Алгоритм поиска изображений

### 1. Поисковые запросы

Программа использует 8 специализированных запросов для получения разнообразных типов изображений:

```python
QUERY_TEMPLATES = [
    "{ACTOR} в полный рост",           # Официальные портреты
    "фотографии {ACTOR} фотосессия",   # Профессиональные фотосессии
    "кадры {ACTOR} из фильмов",        # Кадры из кино
    "{ACTOR} портрет",                 # Классические портреты
    "{ACTOR} крупный план",            # Детальные портреты
    "{ACTOR} семейный фотоархив",      # Личные фотографии
    "{ACTOR} домашнее фото",           # Неофициальные снимки
    "{ACTOR} интервью"                 # Событийные фотографии
]
```

### 2. API Интеграция

#### SerpAPI Конфигурация:
```python
API_KEY = "7cef411007a854b07e2e9c56200d33dc0ea69b13792f22f93cc3bf14bfeb27b6"
client = SerpApiClient({"api_key": API_KEY})
```

#### Параметры поиска:
- **Engine**: `yandex_images` (Яндекс.Картинки)
- **File types**: `jpg`, `png`
- **Pagination**: Автоматическая пагинация
- **Timeout**: 15 секунд на запрос

### 3. Алгоритм сбора URL

```python
for query_idx, (query, prefix) in enumerate(zip(queries, FNAME_PREFIXES), 1):
    collected = []
    for fmt in ("jpg", "png"):
        page = 0
        while len(collected) < desired_count:
            search_client = SerpApiClient({
                "api_key": API_KEY,
                "engine": "yandex_images",
                "text": query,
                "file_type": fmt,
                "p": page
            })
            res = search_client.get_dict()
            imgs = res.get("images_results", [])
            
            for img in imgs:
                url = img.get("original", "")
                ext = os.path.splitext(url.split("?")[0])[1][1:].lower()
                if url and ext in SUPPORTED:
                    collected.append((url, ext))
                    if len(collected) >= desired_count:
                        break
            page += 1
```

## 📥 Алгоритм скачивания

### 1. Обработка ошибок

```python
try:
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    with open(path, "wb") as f:
        f.write(resp.content)
    total_downloaded += 1
except Exception as e:
    print(f"Ошибка сохранения {fname}: {e}")
```

### 2. Поддерживаемые форматы

```python
SUPPORTED = ("jpg", "jpeg", "png", "webp", "jfif")
```

### 3. Именование файлов

```python
fname = f"{prefix}_{idx:02d}.{ext}"
# Пример: actor_full_height_01.jpg
```

## 🗑️ Алгоритм удаления дубликатов

### 1. MD5 Хеширование

```python
def get_file_hash(filepath: str) -> str:
    hash_md5 = hashlib.md5()
    try:
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception:
        return None
```

### 2. Алгоритм сравнения

```python
file_hashes = {}
for fname in os.listdir(folder):
    filepath = os.path.join(folder, fname)
    if os.path.isfile(filepath) and fname.lower().endswith(SUPPORTED):
        file_hash = get_file_hash(filepath)
        if file_hash:
            if file_hash in file_hashes:
                # Дубликат найден - перемещаем в папку duplicates
                move_to_duplicates(filepath, duplicates_folder)
            else:
                # Первый раз встречаем такой хеш
                file_hashes[file_hash] = fname
```

## 📁 Алгоритм сортировки по размеру

### 1. Анализ размеров

```python
def sort_images_by_size(folder: str, small_folder: str = None, large_folder: str = None, 
                       min_side: int = 512, large_side: int = 1024):
    for fname in os.listdir(folder):
        path = os.path.join(folder, fname)
        if os.path.isfile(path) and fname.lower().endswith(SUPPORTED):
            try:
                with Image.open(path) as img:
                    w, h = img.size
                
                # Классификация по размеру
                if min(w, h) < min_side:
                    # Маленькие изображения
                    move_to_folder(path, small_folder)
                elif w > large_side and h > large_side:
                    # Большие изображения
                    move_to_folder(path, large_folder)
                # Средние остаются в основной папке
                    
            except Exception as e:
                print(f"Не обработан {fname}: {e}")
```

### 2. Критерии классификации

- **Small**: Минимальная сторона < 512px
- **Large**: Обе стороны > 1024px
- **Medium**: Все остальные (512px ≤ сторона ≤ 1024px)

## 🎨 GUI Архитектура

### 1. Основные компоненты

```python
class LizaGUI:
    def __init__(self, root):
        self.root = root
        self.message_queue = queue.Queue()  # Межпоточная коммуникация
        self.actor_name = tk.StringVar(value="Андрей Миронов")
        self.desired_count = tk.IntVar(value=25)
        self.output_folder = tk.StringVar(value="")
        self.is_downloading = False
```

### 2. Многопоточность

```python
def start_download(self):
    # Запуск в отдельном потоке
    download_thread = threading.Thread(
        target=self.download_worker, 
        args=(actor, self.desired_count.get(), self.output_folder.get())
    )
    download_thread.daemon = True
    download_thread.start()
```

### 3. Система очередей

```python
def check_message_queue(self):
    try:
        while True:
            msg_type, message = self.message_queue.get_nowait()
            
            if msg_type == "log":
                self.log(message)
            elif msg_type == "query_progress":
                self.update_query_progress(message)
            elif msg_type == "download_progress":
                self.update_download_progress(message)
            elif msg_type == "finished":
                self.finish_download()
                    
    except queue.Empty:
        pass
    
    # Проверяем каждые 100мс
    self.root.after(100, self.check_message_queue)
```

## 📊 Система логирования

### 1. Структура логов

```python
def log(self, message):
    timestamp = datetime.now().strftime("%H:%M:%S")
    log_message = f"[{timestamp}] {message}\n"
    self.log_text.insert(tk.END, log_message)
    self.log_text.see(tk.END)
    self.root.update_idletasks()
```

### 2. Типы сообщений

- **INFO**: Обычные информационные сообщения
- **PROGRESS**: Прогресс выполнения операций
- **ERROR**: Ошибки и предупреждения
- **SUCCESS**: Успешное завершение операций

### 3. Метаданные

```python
def save_last_actor_info(actor_name: str, base_folder: str, large_folder: str):
    actor_info = {
        "last_actor": actor_name,
        "base_folder": base_folder,
        "large_folder": large_folder,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "description": "Автоматически созданная информация о последнем скачанном актере"
    }
```

## 🔧 Конфигурация и настройки

### 1. Основные параметры

```python
# API настройки
API_KEY = "7cef411007a854b07e2e9c56200d33dc0ea69b13792f22f93cc3bf14bfeb27b6"

# Поисковые настройки
DESIRED = 25  # Количество изображений на запрос
SUPPORTED = ("jpg", "jpeg", "png", "webp", "jfif")  # Поддерживаемые форматы

# Настройки сортировки
MIN_SIDE = 512      # Минимальный размер для small
LARGE_SIDE = 1024   # Минимальный размер для large

# Таймауты
DOWNLOAD_TIMEOUT = 15  # Таймаут скачивания в секундах
```

### 2. Настройки GUI

```python
# Размеры окна
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 700

# Обновление интерфейса
UPDATE_INTERVAL = 100  # мс
PROGRESS_UPDATE_INTERVAL = 1000  # мс
```

## 🚀 Оптимизация производительности

### 1. Кэширование

- Избежание повторных запросов к API
- Кэширование результатов поиска
- Оптимизация работы с файловой системой

### 2. Обработка ошибок

```python
# Graceful degradation при ошибках
try:
    # Основная операция
    result = perform_operation()
except SpecificError as e:
    # Обработка конкретной ошибки
    handle_specific_error(e)
except Exception as e:
    # Общая обработка ошибок
    handle_general_error(e)
finally:
    # Очистка ресурсов
    cleanup_resources()
```

### 3. Память

- Освобождение ресурсов после обработки
- Ограничение размера очереди сообщений
- Периодическая очистка временных данных

## 🔒 Безопасность

### 1. Валидация входных данных

```python
def validate_actor_name(actor_name: str) -> bool:
    # Проверка на пустую строку
    if not actor_name or not actor_name.strip():
        return False
    
    # Проверка на специальные символы
    if any(char in actor_name for char in ['<', '>', ':', '"', '|', '?', '*']):
        return False
    
    return True
```

### 2. Безопасность файловой системы

```python
def sanitize_filename(filename: str) -> str:
    # Удаление опасных символов
    dangerous_chars = ['<', '>', ':', '"', '|', '?', '*', '\\', '/']
    for char in dangerous_chars:
        filename = filename.replace(char, '_')
    return filename
```

### 3. Ограничения API

- Мониторинг лимитов SerpAPI
- Обработка ошибок превышения лимитов
- Предупреждения пользователя о балансе

## 🧪 Тестирование

### 1. Модульные тесты

```python
def test_download_images():
    # Тест функции скачивания
    result = download_images("Тест Актер", 5, "test_folder")
    assert result["success"] == True
    assert result["total_downloaded"] > 0

def test_remove_duplicates():
    # Тест удаления дубликатов
    result = remove_duplicates("test_folder")
    assert result["success"] == True
```

### 2. Интеграционные тесты

```python
def test_full_workflow():
    # Тест полного рабочего процесса
    result = process_actor_images("Тест Актер", 5, "test_folder")
    assert result["success"] == True
    assert "total_downloaded" in result
    assert "duplicates_removed" in result
```

### 3. GUI Тесты

```python
def test_gui_creation():
    # Тест создания GUI
    root = tk.Tk()
    app = LizaGUI(root)
    assert app.actor_name.get() == "Андрей Миронов"
    root.destroy()
```

## 📈 Метрики и мониторинг

### 1. Производительность

- Время выполнения запросов
- Количество успешных/неуспешных скачиваний
- Использование памяти
- Время обработки файлов

### 2. Качество данных

- Процент дубликатов
- Распределение по размерам
- Разнообразие источников
- Качество изображений

### 3. Пользовательский опыт

- Время отклика GUI
- Удобство интерфейса
- Информативность сообщений
- Стабильность работы

## 🔮 Возможные улучшения

### 1. Функциональные улучшения

- Поддержка других поисковых движков (Google, Bing)
- Фильтрация по размеру изображений
- Автоматическое определение качества
- Пакетная обработка нескольких актеров

### 2. Технические улучшения

- Асинхронная обработка запросов
- Кэширование результатов поиска
- Сжатие изображений
- Резервное копирование

### 3. UI/UX улучшения

- Темная тема
- Настраиваемые горячие клавиши
- Экспорт статистики
- Предварительный просмотр изображений

---

**📚 Эта документация предназначена для разработчиков и технических специалистов.** 