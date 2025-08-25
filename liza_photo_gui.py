#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import json
import hashlib
import requests
from serpapi import SerpApiClient
from datetime import datetime
from PIL import Image

# ─── Настройки ─────────────────────────────────────────────
API_KEY = os.getenv("SERPAPI_KEY") or "7cef411007a854b07e2e9c56200d33dc0ea69b13792f22f93cc3bf14bfeb27b6"

# Шаблоны запросов изображений (автоматически подставляется имя актера)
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

# Префиксы для сохраняемых файлов изображений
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

# Количество изображений на каждый запрос
DESIRED = 25

# Допустимые форматы изображений
SUPPORTED = ("jpg", "jpeg", "png", "webp", "jfif")

# ─── Инициализация клиента ───────────────────────────────
client = SerpApiClient({"api_key": API_KEY})


def download_images(actor_name: str, desired_count: int = 25, output_folder: str = None, progress_callback=None):
    """
    Скачивает изображения для указанного актера
    
    Args:
        actor_name: Имя актера
        desired_count: Количество изображений на запрос
        output_folder: Папка для сохранения (если None, создается автоматически)
    
    Returns:
        dict: Результат операции с ключами success, total_downloaded, message
    """
    try:
        # Создаем папку для актера
        if output_folder is None:
            actor_folder_name = actor_name.lower().replace(" ", "_").replace("ё", "е")
            base_output = f"{actor_folder_name}_images"
        else:
            base_output = output_folder
        
        os.makedirs(base_output, exist_ok=True)
        
        # Создаем подпапки
        small_dir = os.path.join(base_output, "small")
        large_dir = os.path.join(base_output, "large")
        duplicates_dir = os.path.join(base_output, "duplicates")
        
        os.makedirs(small_dir, exist_ok=True)
        os.makedirs(large_dir, exist_ok=True)
        os.makedirs(duplicates_dir, exist_ok=True)
        
        # Формируем запросы с подстановкой имени актера
        queries = [template.format(ACTOR=actor_name) for template in QUERY_TEMPLATES]
        
        total_downloaded = 0
        total_queries = len(queries)
        
        for query_idx, (query, prefix) in enumerate(zip(queries, FNAME_PREFIXES), 1):
            # Уведомляем о прогрессе запроса
            if progress_callback:
                progress_callback({
                    "type": "query_progress",
                    "current_query": query,
                    "query_number": query_idx,
                    "total_queries": total_queries,
                    "total_downloaded": total_downloaded
                })
            collected = []
            for fmt in ("jpg", "png"):
                page = 0
                while len(collected) < desired_count:
                    # Создаем новый клиент с параметрами для каждого запроса
                    search_client = SerpApiClient({
                        "api_key": API_KEY,
                        "engine": "yandex_images",
                        "text": query,
                        "file_type": fmt,
                        "p": page
                    })
                    res = search_client.get_dict()
                    imgs = res.get("images_results", [])
                    if not imgs:
                        break
                    for img in imgs:
                        url = img.get("original", "")
                        ext = os.path.splitext(url.split("?")[0])[1][1:].lower()
                        if url and ext in SUPPORTED:
                            collected.append((url, ext))
                            if len(collected) >= desired_count:
                                break
                    page += 1
            
            # Скачивание
            for idx, (url, ext) in enumerate(collected, start=1):
                fname = f"{prefix}_{idx:02d}.{ext}"
                path = os.path.join(base_output, fname)
                try:
                    resp = requests.get(url, timeout=15)
                    resp.raise_for_status()
                    with open(path, "wb") as f:
                        f.write(resp.content)
                    total_downloaded += 1
                    
                    # Уведомляем о прогрессе скачивания
                    if progress_callback:
                        progress_callback({
                            "type": "download_progress",
                            "current_query": query,
                            "query_number": query_idx,
                            "total_queries": total_queries,
                            "total_downloaded": total_downloaded,
                            "current_file": fname
                        })
                        
                except Exception as e:
                    print(f"Ошибка сохранения {fname}: {e}")
        
        return {
            "success": True,
            "total_downloaded": total_downloaded,
            "base_folder": base_output,
            "small_folder": small_dir,
            "large_folder": large_dir,
            "duplicates_folder": duplicates_dir,
            "message": f"Скачано {total_downloaded} изображений"
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Ошибка скачивания: {str(e)}",
            "total_downloaded": 0
        }


def get_file_hash(filepath: str) -> str:
    """Вычисляет MD5 хеш файла"""
    hash_md5 = hashlib.md5()
    try:
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception:
        return None


def remove_duplicates(folder: str, duplicates_folder: str = None):
    """
    Находит и переносит дубликаты в отдельную папку
    
    Args:
        folder: Папка для проверки
        duplicates_folder: Папка для дубликатов (если None, создается автоматически)
    
    Returns:
        dict: Результат операции
    """
    try:
        if duplicates_folder is None:
            duplicates_folder = os.path.join(folder, "duplicates")
        
        os.makedirs(duplicates_folder, exist_ok=True)
        
        file_hashes = {}
        duplicates_moved = 0
        
        # Проходим по всем файлам в основной папке
        for fname in os.listdir(folder):
            filepath = os.path.join(folder, fname)
            if os.path.isfile(filepath) and fname.lower().endswith(SUPPORTED):
                file_hash = get_file_hash(filepath)
                if file_hash:
                    if file_hash in file_hashes:
                        # Нашли дубликат - переносим в папку duplicates
                        duplicate_path = os.path.join(duplicates_folder, fname)
                        # Если файл с таким именем уже существует, добавляем номер
                        counter = 1
                        base_name, ext = os.path.splitext(fname)
                        while os.path.exists(duplicate_path):
                            new_name = f"{base_name}_dup{counter}{ext}"
                            duplicate_path = os.path.join(duplicates_folder, new_name)
                            counter += 1
                        
                        os.rename(filepath, duplicate_path)
                        duplicates_moved += 1
                    else:
                        # Первый раз встречаем такой хеш - запоминаем
                        file_hashes[file_hash] = fname
        
        return {
            "success": True,
            "duplicates_count": duplicates_moved,
            "message": f"Найдено и перенесено {duplicates_moved} дубликатов"
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Ошибка поиска дубликатов: {str(e)}",
            "duplicates_count": 0
        }


def sort_images_by_size(folder: str, small_folder: str = None, large_folder: str = None, 
                       min_side: int = 512, large_side: int = 1024):
    """
    Сортирует изображения по размеру
    
    Args:
        folder: Папка с изображениями
        small_folder: Папка для маленьких изображений
        large_folder: Папка для больших изображений
        min_side: Минимальный размер стороны для маленьких изображений
        large_side: Минимальный размер стороны для больших изображений
    
    Returns:
        dict: Результат операции
    """
    try:
        if small_folder is None:
            small_folder = os.path.join(folder, "small")
        if large_folder is None:
            large_folder = os.path.join(folder, "large")
        
        os.makedirs(small_folder, exist_ok=True)
        os.makedirs(large_folder, exist_ok=True)
        
        moved_small = 0
        moved_large = 0
        
        for fname in os.listdir(folder):
            path = os.path.join(folder, fname)
            if os.path.isfile(path) and fname.lower().endswith(SUPPORTED):
                try:
                    with Image.open(path) as img:
                        w, h = img.size
                    
                    # Проверяем размер и переносим в соответствующую папку
                    if min(w, h) < min_side:
                        # Маленькие изображения в папку small
                        small_path = os.path.join(small_folder, fname)
                        os.rename(path, small_path)
                        moved_small += 1
                    elif w > large_side and h > large_side:
                        # Большие изображения в папку large
                        large_path = os.path.join(large_folder, fname)
                        os.rename(path, large_path)
                        moved_large += 1
                    # Остальные остаются в основной папке
                        
                except Exception as e:
                    print(f"Не обработан {fname}: {e}")
        
        return {
            "success": True,
            "small_count": moved_small,
            "large_count": moved_large,
            "message": f"Перенесено {moved_small} маленьких и {moved_large} больших изображений"
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Ошибка сортировки: {str(e)}",
            "small_count": 0,
            "large_count": 0
        }


def save_last_actor_info(actor_name: str, base_folder: str, large_folder: str):
    """
    Сохраняет информацию о последнем скачанном актере в JSON файл
    
    Args:
        actor_name: Имя актера
        base_folder: Основная папка
        large_folder: Папка с большими изображениями
    
    Returns:
        dict: Результат операции
    """
    try:
        actor_info = {
            "last_actor": actor_name,
            "base_folder": base_folder,
            "large_folder": large_folder,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "description": "Автоматически созданная информация о последнем скачанном актере"
        }
        
        json_file = "last_actor.json"
        
        # Если файл существует, читаем его и добавляем новую запись
        existing_data = []
        if os.path.exists(json_file):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
                    # Если это не список, делаем список
                    if not isinstance(existing_data, list):
                        existing_data = [existing_data]
            except:
                existing_data = []
        
        # Добавляем новую запись
        existing_data.append(actor_info)
        
        # Сохраняем обновленные данные
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(existing_data, f, ensure_ascii=False, indent=2)
        
        return {
            "success": True,
            "message": f"Информация о актере {actor_name} сохранена в {json_file}",
            "json_file": json_file
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Ошибка сохранения в JSON: {str(e)}"
        }


def process_actor_images(actor_name: str, desired_count: int = 25, output_folder: str = None, progress_callback=None):
    """
    Полный процесс обработки изображений актера
    
    Args:
        actor_name: Имя актера
        desired_count: Количество изображений на запрос
        output_folder: Папка для сохранения
    
    Returns:
        dict: Общий результат операции
    """
    try:
        # 1. Скачиваем изображения
        download_result = download_images(actor_name, desired_count, output_folder, progress_callback)
        if not download_result["success"]:
            return download_result
        
        base_folder = download_result["base_folder"]
        large_folder = download_result["large_folder"]
        
        # 2. Удаляем дубликаты
        dup_result = remove_duplicates(base_folder)
        
        # 3. Сортируем по размерам
        sort_result = sort_images_by_size(base_folder)
        
        # 4. Сохраняем информацию о последнем актере
        save_result = save_last_actor_info(actor_name, base_folder, large_folder)
        
        return {
            "success": True,
            "actor_name": actor_name,
            "total_downloaded": download_result["total_downloaded"],
            "duplicates_removed": dup_result.get("duplicates_count", 0),
            "small_moved": sort_result.get("small_count", 0),
            "large_moved": sort_result.get("large_count", 0),
            "base_folder": base_folder,
            "large_folder": large_folder,
            "message": f"Обработано {download_result['total_downloaded']} изображений для {actor_name}"
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Ошибка обработки: {str(e)}"
        }


# Для совместимости с GUI
if __name__ == "__main__":
    # Пример использования
    result = process_actor_images("Андрей Миронов", 25)
    print(json.dumps(result, ensure_ascii=False, indent=2)) 