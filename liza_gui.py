import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import threading
import os
import sys
import json
from datetime import datetime, timedelta
import queue
import requests

# Импортируем функции из основного скрипта
try:
    from liza_photo_gui import (
        download_images, sort_images_by_size, remove_duplicates,
        save_last_actor_info, process_actor_images, QUERY_TEMPLATES, FNAME_PREFIXES
    )
except ImportError:
    # Если основной скрипт недоступен, создаем заглушки
    def download_images(*args, **kwargs):
        return {"success": False, "message": "Основной скрипт недоступен"}
    
    def sort_images_by_size(*args, **kwargs):
        return {"success": False, "message": "Основной скрипт недоступен"}
    
    def remove_duplicates(*args, **kwargs):
        return {"success": False, "message": "Основной скрипт недоступен"}
    
    def save_last_actor_info(*args, **kwargs):
        return {"success": False, "message": "Основной скрипт недоступен"}
    
    def process_actor_images(*args, **kwargs):
        return {"success": False, "message": "Основной скрипт недоступен"}
    
    ACTOR = "Андрей Миронов"
    QUERY_TEMPLATES = [
        "{ACTOR} в полный рост",
        "фотографии {ACTOR} фотосессия",
        "кадры {ACTOR} из фильмов",
        "{ACTOR} портрет",
        "{ACTOR} крупный план",
        "{ACTOR} семейный фотоархив",
        "{ACTOR} домашнее фото",
        "{ACTOR} интервью"
    ]
    FNAME_PREFIXES = [
        "actor_full_height",
        "actor_photoshoot", 
        "actor_movie_frames",
        "actor_profile",
        "actor_closeup",
        "actor_family_archive",
        "actor_home_photos",
        "actor_interview"
    ]


class LizaGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Liza - Скачивание изображений актеров")
        self.root.geometry("800x700")
        self.root.resizable(True, True)
        
        # Очередь для обмена сообщениями между потоками
        self.message_queue = queue.Queue()
        
        # Переменные
        self.actor_name = tk.StringVar(value="Андрей Миронов")
        self.desired_count = tk.IntVar(value=25)
        self.output_folder = tk.StringVar(value="")
        self.is_downloading = False
        
        # Переменные для прогресса
        self.start_time = None
        self.total_downloaded = 0
        self.current_query = ""
        self.query_progress = ""
        
        self.setup_ui()
        self.check_message_queue()
    
    def setup_ui(self):
        # Главный фрейм
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Настройка весов для растягивания
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(4, weight=1)
        
        # Заголовок
        title_label = ttk.Label(main_frame, text="🎭 Скачивание изображений актеров", 
                               font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # Имя актера
        ttk.Label(main_frame, text="Имя актера:").grid(row=1, column=0, sticky=tk.W, pady=5)
        actor_entry = ttk.Entry(main_frame, textvariable=self.actor_name, width=40)
        actor_entry.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=5)
        
        # Количество изображений
        ttk.Label(main_frame, text="Количество изображений:").grid(row=2, column=0, sticky=tk.W, pady=5)
        count_spinbox = ttk.Spinbox(main_frame, from_=1, to=100, textvariable=self.desired_count, width=10)
        count_spinbox.grid(row=2, column=1, sticky=tk.W, padx=(10, 0), pady=5)
        
        # Папка для сохранения
        ttk.Label(main_frame, text="Папка для сохранения:").grid(row=3, column=0, sticky=tk.W, pady=5)
        folder_frame = ttk.Frame(main_frame)
        folder_frame.grid(row=3, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=5)
        folder_frame.columnconfigure(0, weight=1)
        
        folder_entry = ttk.Entry(folder_frame, textvariable=self.output_folder, state="readonly")
        folder_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        browse_btn = ttk.Button(folder_frame, text="Обзор", command=self.browse_folder)
        browse_btn.grid(row=0, column=1)
        
        # Кнопки управления
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, columnspan=3, pady=20)
        
        self.download_btn = ttk.Button(button_frame, text="🚀 Начать скачивание", 
                                      command=self.start_download, style="Accent.TButton")
        self.download_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        self.stop_btn = ttk.Button(button_frame, text="⏹ Остановить", 
                                  command=self.stop_download, state="disabled")
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        clear_btn = ttk.Button(button_frame, text="🗑 Очистить лог", command=self.clear_log)
        clear_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        balance_btn = ttk.Button(button_frame, text="💰 Проверить баланс", command=self.check_balance)
        balance_btn.pack(side=tk.LEFT)
        
        # Лог событий
        log_frame = ttk.LabelFrame(main_frame, text="📋 Лог событий", padding="5")
        log_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(10, 0))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, width=80)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Прогресс бар
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, 
                                           maximum=100, mode='indeterminate')
        self.progress_bar.grid(row=6, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(10, 0))
        
        # Детальная информация о прогрессе
        progress_info_frame = ttk.Frame(main_frame)
        progress_info_frame.grid(row=7, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(5, 0))
        progress_info_frame.columnconfigure(0, weight=1)
        
        # Текущий запрос
        self.query_var = tk.StringVar(value="")
        query_label = ttk.Label(progress_info_frame, textvariable=self.query_var, 
                               font=("Arial", 9), foreground="blue")
        query_label.grid(row=0, column=0, sticky=tk.W, pady=(0, 2))
        
        # Прогресс запросов
        self.query_progress_var = tk.StringVar(value="")
        query_progress_label = ttk.Label(progress_info_frame, textvariable=self.query_progress_var, 
                                        font=("Arial", 9), foreground="green")
        query_progress_label.grid(row=1, column=0, sticky=tk.W, pady=(0, 2))
        
        # Время и статистика
        self.time_var = tk.StringVar(value="")
        time_label = ttk.Label(progress_info_frame, textvariable=self.time_var, 
                              font=("Arial", 9), foreground="purple")
        time_label.grid(row=2, column=0, sticky=tk.W, pady=(0, 2))
        
        # Статус
        self.status_var = tk.StringVar(value="Готов к работе")
        status_label = ttk.Label(main_frame, textvariable=self.status_var, 
                                font=("Arial", 10, "italic"))
        status_label.grid(row=8, column=0, columnspan=3, pady=(5, 0))
        
        # Привязываем Enter к кнопке скачивания
        actor_entry.bind('<Return>', lambda e: self.start_download())
        count_spinbox.bind('<Return>', lambda e: self.start_download())
        
        # Инициализация
        self.log("🎭 Liza GUI запущен")
        self.log("📝 Введите имя актера и нажмите 'Начать скачивание'")
        
        # Проверяем баланс при запуске
        self.check_balance()
    
    def check_balance(self):
        """Проверка баланса SerpAPI"""
        try:
            # Лаконичная проверка баланса
            data = requests.get("https://serpapi.com/account", 
                              params={"api_key": "7cef411007a854b07e2e9c56200d33dc0ea69b13792f22f93cc3bf14bfeb27b6"}, 
                              timeout=10).json()
            
            used = data.get('this_month_usage', 0)
            limit = data.get('searches_per_month', 0)
            left = data.get('total_searches_left', 0)
            
            self.log(f"💰 Баланс SerpAPI: {used}/{limit} ({left} осталось)")
            
            # Предупреждение если мало осталось
            if left < 20:
                self.log("⚠️  ВНИМАНИЕ: Мало поисков осталось!")
            elif left < 50:
                self.log("⚠️  Умеренное количество поисков")
            else:
                self.log("✅ Достаточно поисков для работы")
                
        except Exception as e:
            self.log(f"❌ Ошибка проверки баланса: {e}")
    
    def browse_folder(self):
        """Выбор папки для сохранения"""
        folder = filedialog.askdirectory(title="Выберите папку для сохранения изображений")
        if folder:
            self.output_folder.set(folder)
            self.log(f"📁 Выбрана папка: {folder}")
    
    def log(self, message):
        """Добавление сообщения в лог"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_message = f"[{timestamp}] {message}\n"
        self.log_text.insert(tk.END, log_message)
        self.log_text.see(tk.END)
        self.root.update_idletasks()
    
    def clear_log(self):
        """Очистка лога"""
        self.log_text.delete(1.0, tk.END)
        self.log("🗑 Лог очищен")
    
    def start_download(self):
        """Запуск скачивания в отдельном потоке"""
        if self.is_downloading:
            return
        
        actor = self.actor_name.get().strip()
        if not actor:
            messagebox.showerror("Ошибка", "Введите имя актера!")
            return
        
        if not self.output_folder.get():
            messagebox.showerror("Ошибка", "Выберите папку для сохранения!")
            return
        
        # Инициализация прогресса
        self.start_time = datetime.now()
        self.total_downloaded = 0
        self.current_query = ""
        self.query_progress = ""
        
        # Обновляем интерфейс
        self.is_downloading = True
        self.download_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.progress_bar.start()
        self.status_var.set("Скачивание...")
        self.query_var.set("")
        self.query_progress_var.set("")
        self.time_var.set("")
        
        # Запуск в отдельном потоке
        download_thread = threading.Thread(target=self.download_worker, 
                                         args=(actor, self.desired_count.get(), self.output_folder.get()))
        download_thread.daemon = True
        download_thread.start()
        
        self.log(f"🚀 Начинаем скачивание изображений для: {actor}")
    
    def stop_download(self):
        """Остановка скачивания"""
        self.is_downloading = False
        self.download_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.progress_bar.stop()
        self.status_var.set("Остановлено пользователем")
        self.query_var.set("")
        self.query_progress_var.set("")
        self.time_var.set("")
        self.log("⏹ Скачивание остановлено пользователем")
    
    def update_progress_display(self):
        """Обновление отображения прогресса"""
        if self.start_time and self.is_downloading:
            elapsed = datetime.now() - self.start_time
            elapsed_str = str(elapsed).split('.')[0]  # Убираем микросекунды
            
            # Обновляем статус с количеством скачанных файлов
            self.status_var.set(f"Скачивание... ({self.total_downloaded} файлов)")
            
            # Рассчитываем оценку времени до завершения
            time_info = f"⏱ Прошло времени: {elapsed_str}"
            
            # Если есть данные о прогрессе, добавляем оценку
            if self.total_downloaded > 0:
                elapsed_seconds = elapsed.total_seconds()
                files_per_second = self.total_downloaded / elapsed_seconds if elapsed_seconds > 0 else 0
                
                # Оценка общего количества файлов (8 запросов * desired_count)
                estimated_total = 8 * self.desired_count.get()
                remaining_files = max(0, estimated_total - self.total_downloaded)
                
                if files_per_second > 0:
                    estimated_seconds = remaining_files / files_per_second
                    estimated_time = str(timedelta(seconds=int(estimated_seconds)))
                    time_info += f" | ⏳ Осталось: ~{estimated_time}"
            
            # Обновляем время
            self.time_var.set(time_info)
            
            # Планируем следующее обновление
            self.root.after(1000, self.update_progress_display)
    
    def download_worker(self, actor, desired_count, output_folder):
        """Рабочая функция скачивания (в отдельном потоке)"""
        try:
            # Создаем папку для актера
            actor_folder = os.path.join(output_folder, f"{actor.lower().replace(' ', '_')}_images")
            
            self.message_queue.put(("log", f"🎭 Начинаем обработку актера: {actor}"))
            self.message_queue.put(("log", f"📂 Папка: {actor_folder}"))
            self.message_queue.put(("log", f"📥 Количество изображений: {desired_count} на запрос"))
            
            # Функция обратного вызова для прогресса
            def progress_callback(progress_data):
                if progress_data["type"] == "query_progress":
                    self.message_queue.put(("query_progress", progress_data))
                elif progress_data["type"] == "download_progress":
                    self.message_queue.put(("download_progress", progress_data))
            
            # Используем полную функцию обработки с callback
            result = process_actor_images(actor, desired_count, actor_folder, progress_callback)
            
            if result.get("success", False):
                self.message_queue.put(("log", f"✅ Скачано изображений: {result.get('total_downloaded', 0)}"))
                self.message_queue.put(("log", f"🗑 Удалено дубликатов: {result.get('duplicates_removed', 0)}"))
                self.message_queue.put(("log", f"📁 Перемещено в small/: {result.get('small_moved', 0)}"))
                self.message_queue.put(("log", f"📁 Перемещено в large/: {result.get('large_moved', 0)}"))
                self.message_queue.put(("log", "💾 Информация сохранена в last_actor.json"))
                self.message_queue.put(("log", "🎉 Обработка завершена успешно!"))
                
                # Показываем итоговую статистику
                final_message = f"Обработано {result.get('total_downloaded', 0)} изображений для {actor}"
                self.message_queue.put(("success", final_message))
                
            else:
                error_msg = result.get("message", "Неизвестная ошибка")
                self.message_queue.put(("log", f"❌ Ошибка: {error_msg}"))
                self.message_queue.put(("error", f"Ошибка обработки: {error_msg}"))
                
        except Exception as e:
            error_msg = f"Критическая ошибка: {str(e)}"
            self.message_queue.put(("log", f"💥 {error_msg}"))
            self.message_queue.put(("error", error_msg))
        
        finally:
            self.message_queue.put(("finished", None))
    
    def check_message_queue(self):
        """Проверка очереди сообщений от рабочего потока"""
        try:
            while True:
                msg_type, message = self.message_queue.get_nowait()
                
                if msg_type == "log":
                    self.log(message)
                elif msg_type == "query_progress":
                    # Обновляем информацию о текущем запросе
                    self.current_query = message["current_query"]
                    self.query_var.set(f"🔍 Запрос {message['query_number']}/{message['total_queries']}: {self.current_query}")
                    self.query_progress_var.set(f"📊 Прогресс: {message['total_downloaded']} файлов скачано")
                    self.total_downloaded = message["total_downloaded"]
                    
                    # Запускаем обновление времени, если еще не запущено
                    if not hasattr(self, '_time_update_started'):
                        self._time_update_started = True
                        self.update_progress_display()
                        
                elif msg_type == "download_progress":
                    # Обновляем счетчик скачанных файлов
                    self.total_downloaded = message["total_downloaded"]
                    self.query_progress_var.set(f"📊 Прогресс: {self.total_downloaded} файлов скачано | Текущий: {message['current_file']}")
                    
                elif msg_type == "success":
                    messagebox.showinfo("Успех", message)
                elif msg_type == "error":
                    messagebox.showerror("Ошибка", message)
                elif msg_type == "finished":
                    self.is_downloading = False
                    self.download_btn.config(state="normal")
                    self.stop_btn.config(state="disabled")
                    self.progress_bar.stop()
                    self.status_var.set("Готов к работе")
                    self.query_var.set("")
                    self.query_progress_var.set("")
                    self.time_var.set("")
                    self._time_update_started = False
                    
                    # Повторная проверка баланса после завершения
                    self.log("🔄 Проверяем баланс после завершения...")
                    self.check_balance()
                    
        except queue.Empty:
            pass
        
        # Проверяем каждые 100мс
        self.root.after(100, self.check_message_queue)


def main():
    """Главная функция"""
    root = tk.Tk()
    
    # Настройка стилей
    style = ttk.Style()
    style.theme_use('clam')  # или 'vista', 'xpnative' на Windows
    
    # Создание приложения
    app = LizaGUI(root)
    
    # Запуск главного цикла
    root.mainloop()


if __name__ == "__main__":
    main() 