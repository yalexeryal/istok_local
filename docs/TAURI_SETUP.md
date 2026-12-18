# 🖥️ Настройка Tauri Desktop-приложения

## 📋 Что такое Tauri?
Tauri — фреймворк для создания лёгких desktop-приложений на веб-технологиях и Rust. Использует системный WebView, что делает приложения значительно меньше и быстрее Electron.

## 🎯 Преимущества
- ✅ Нативное окно без адресной строки
- ✅ Маленький размер (~3 МБ вместо ~150 МБ у Electron)
- ✅ Высокая производительность (системный WebView2)
- ✅ Кроссплатформенность (Windows, macOS, Linux)

## 🔧 Системные требования (Windows)
- Windows 10/11 (64-bit)
- [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) с компонентом **"Разработка классических приложений на C++"**
- [Rust](https://www.rust-lang.org/tools/install) (версия 1.70+)
- WebView2 Runtime (обычно уже установлен)

## 🚀 Установка

### Шаг 1: Установка Rust
```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
```

### Шаг 2: Установка Tauri CLI

```bash
cargo install tauri-cli --version "^2"
```
### Шаг 3: Сборка приложения
```bash
cargo tauri build
```
### Шаг 4: Поиск установщика
- Windows: src-tauri/target/release/bundle/nsis/Istok_0.1.0_x64-setup.exe

### 🛠 Режим разработки
```bash
cargo tauri dev
```

### ⚙️ Конфигурация
Основной файл: src-tauri/tauri.conf.json


## 🔍 Решение проблем
- "link.exe not found": используйте x64 Native Tools Command Prompt
- Приложение не запускается: убедитесь, что Django-сервер запущен (uv run python manage.py runserver 0.0.0.0:8001)

### Готово! 🌳