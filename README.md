<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-blue?logo=python" />
  <img src="https://img.shields.io/badge/License-MIT-green" />
  <img src="https://img.shields.io/badge/Qwen-chat.qwen.ai-orange" />
</p>

<h1 align="center">🥬 Qwen CMD Chat</h1>

<p align="center">
  Полноценный CLI-клиент для chat.qwen.ai с памятью, рассуждениями, веб-поиском, генерацией картинок/видео, интерпретатором кода и умной обработкой капчи.
  <br><br>
  Full-featured CLI client for chat.qwen.ai with memory, reasoning, web-search, image/video generation, code interpreter and smart captcha handling.
</p>

---

# 🇷🇺 Русский

## ✨ Возможности

- 🔑 **Пре-проверка ключей** при старте — если протухли, спросит новые
- 📋 **Загрузка моделей** с `/api/v2/models/`, выбор по фильтру (🧠 thinking / 👁 vision / 🎬 video)
- 🧠 **Рассуждения блоками** (`auto`/`on`/`off`) — с авто-отключением для omni-моделей
- 🔍 **Веб-поиск** с выводом источников и хостов
- 🎨 **Генерация картинок** (`/image`) с параметрами (модель, соотношение)
- 🎬 **Генерация видео** (`/video`) с параметрами (модель, длительность, соотношение) + умное ожидание результата до 5 минут без зависаний на сервисных сообщениях
- 💻 **Интерпретатор кода** (`off`/`ask`/`auto`) — запуск Python/JS/Bash/Batch/PowerShell прямо из CMD, с UTF-8 выводом и таймаутом
- 📝 **Сохранение кода** из ответа в файлы с авто-расширением по языку
- 💾 **Память одной веткой** до `/new` (через `parent_id` + `refresh_last_id`)
- 📂 **Просмотр старых чатов** (`/chats`) и вход в них (`/open`)
- 🧩 **Капча с авто-открытием** — скрипт открывает ссылку в браузере, ждёт свежую cookie и повторяет запрос
- ❌ **Ошибки с ID и текстом** — понятные сообщения вместо трейсбеков
- 📚 **Фолбэк на историю** при пустом потоке
- 🌍 **UTF-8 + ANSI** в CMD Windows (эмодзи и цвета)
- 💿 **Всё сохраняется**: `.env` (ключи) + `config.json` (настройки)

## 📦 Установка

```bash
pip install requests
# Опционально (безопасный SSL через сертификаты Windows):
pip install truststore
```

## 🚀 Быстрый старт

### 1. Получи ключи из chat.qwen.ai

1. Открой https://chat.qwen.ai в Chrome и войди
2. `F12` → **Network** → отправь сообщение в чате → кликни на `completions`
3. Во вкладке **Headers → Request Headers** найди:
   - `authorization: Bearer eyJ...` → скопируй **после** `Bearer` → это **токен**
   - `cookie: cna=...; ...` → скопируй **всю** строку целиком → это **cookie**
### Предупреждение
ВАЖНО! КЛЮЧ ВРЕМЕННЫЙ, 15-30 МИНУТ! ЕСЛИ ПЕРЕСТАЛ РАБОТАТЬ = ЗАНОГО КОПИРУЙТЕ ЕГО
### 2. Запусти

```bash
python qwen_cmd.py
```

При первом запуске скрипт попросит токен и cookie и сохранит их в `.env`. В следующий раз — сразу войдёт.

## ⌨️ Команды

| Команда | Что делает |
|---|---|
| `/thinking` | вкл/выкл рассуждения |
| `/search` | вкл/выкл веб-поиск |
| `/exec [off\|ask\|auto]` | режим интерпретатора кода |
| `/model` | выбрать модель из списка |
| `/model <id>` | установить модель напрямую |
| `/new` | новый чат (сбросить память) |
| `/chats` | показать твои старые чаты |
| `/open <n\|id\|часть>` | войти в чат |
| `/history` | история текущего чата |
| `/video <промт>` | сгенерировать видео |
| `/image <промт>` | сгенерировать картинку |
| `/key` | обновить токен и cookie |
| `/settings` | меню настроек (16 пунктов) |
| `/exit` | выход |

## 🎬 Пример сессии

```
============================================================
🥬 QWEN CMD CHAT (.env + config.json)
============================================================
🔎 Проверяю ключи из .env...
✅ Ключи рабочие (пользователь: vanya@example.com).
📥 Загружаю модели с /api/v2/models/ ...
✅ Загружено моделей: 24
📌 Настройки:
   текст: qwen3.7-plus | картинки: — | видео: — (5с)
   рассуждения: выкл (блоки: auto) | поиск: вкл
💬 Создание чата...
✅ Чат: a1b2c3d4-...  (текст: qwen3.7-plus)

Ты: /thinking
🧠 Рассуждения: вкл
Ты: кто такой Бискас?
Qwen:
┌─ 💭 [1] thinking ─
│ Пользователь спрашивает про Бискаса...
└─
┌─ 💭 [2] thinking_summary ─
│ Итак, Бискас — популярный блогер...
└─
💬 Привет, Капуста! 👋 Бискас — это супер-популярный...
📚 Источники:
  - Бискас (блогер) [wikipedia.org]
  - Официальный сайт  [wicsur.com]

Ты: /video амонгасы танцуют
🎬 Видео:
⏳ Генерация 5с...
✅ Готово! Ссылки:
   https://cdn.qwenlm.ai/...
Сохранить video (1 шт.)? (y/N): y
✅ Сохранено: ./media/video_1732810000_1.mp4
```

## 🛠 Troubleshooting

| Проблема | Решение |
|---|---|
| `CERTIFICATE_VERIFY_FAILED` (антивирус/прокси) | `pip install truststore` — скрипт использует сертификаты Windows |
| `HTTP 401` | токен протух — `/key` и вставь свежий |
| `🧩 КАПЧА` | браузер откроется сам, реши капчу, скопируй **свежую** cookie из Network, вставь |
| `NO_URL` при видео | сервисное сообщение (например «недостаточно credits») — скрипт сразу его покажет без зависания |
| Эмодзи как `???` или `←[90m` | CMD в режиме `chcp 65001` включается автоматически; если не сработало — используй Windows Terminal |

## ⚠️ Дисклеймер

Проект **не является** официальным продуктом Alibaba/Qwen и использует веб-API chat.qwen.ai без публичной документации. Интерфейс может измениться без предупреждения. Автор не несёт ответственности за блокировку аккаунта.

> 💡 Если нужен официальный API без капч и лимитов — смотри [QwenCloud / Model Studio](https://bailian.console.aliyun.com/).

## 📜 Лицензия

MIT. Свободно использовать, модифицировать, распространять.

## Помощь
Если остался вопрос или проблема, пишите на почту vanyapepei920@gmail.com
---

# 🇬🇧 English

## ✨ Features

- 🔑 **Pre-flight key validation** — asks for fresh credentials if expired
- 📋 **Model discovery** from `/api/v2/models/` with capability filters (🧠 thinking / 👁 vision / 🎬 video)
- 🧠 **Reasoning in blocks** (`auto`/`on`/`off`) — auto-disabled for omni models
- 🔍 **Web search** with cited sources and hostnames
- 🎨 **Image generation** (`/image`) with model/ratio parameters
- 🎬 **Video generation** (`/video`) with model/duration/ratio + smart 5-minute polling (no hangs on service messages like "not enough credits")
- 💻 **Code interpreter** (`off`/`ask`/`auto`) — runs Python/JS/Bash/Batch/PowerShell locally with UTF-8 output and timeout
- 📝 **Code saving** from answers to files with auto-extension by language
- 💾 **Single-branch memory** until `/new` (via `parent_id` + `refresh_last_id`)
- 📂 **Browse past chats** (`/chats`) and enter them (`/open`)
- 🧩 **Captcha with auto-open** — opens URL in browser, waits for fresh cookie, retries the request
- ❌ **Errors with ID + text** — friendly messages instead of tracebacks
- 📚 **History fallback** when stream is empty
- 🌍 **UTF-8 + ANSI** in Windows CMD (emojis and colors)
- 💿 **Everything persists**: `.env` (credentials) + `config.json` (settings)

## 📦 Installation

```bash
pip install requests
# Optional (safe SSL via Windows cert store):
pip install truststore
```

## 🚀 Quick start

### 1. Get credentials from chat.qwen.ai

1. Open https://chat.qwen.ai in Chrome and log in
2. `F12` → **Network** → send a message → click the `completions` request
3. Under **Headers → Request Headers**:
   - `authorization: Bearer eyJ...` → copy the part **after** `Bearer` → **token**
   - `cookie: cna=...; ...` → copy the **entire** string → **cookie**
### Warning
important! THE KEY IS TEMPORARY, 15-30 MINUTES! IF IT STOPS WORKING = COPY IT AGAIN
### 2. Run

```bash
python qwen_cmd.py
```

On the first run the script asks for token and cookie, saves them to `.env`. Next runs — auto-login.

## ⌨️ Commands

| Command | What it does |
|---|---|
| `/thinking` | toggle reasoning |
| `/search` | toggle web search |
| `/exec [off\|ask\|auto]` | code interpreter mode |
| `/model` | pick from list |
| `/model <id>` | set directly |
| `/new` | new chat (reset memory) |
| `/chats` | list past chats |
| `/open <n\|id\|part>` | enter chat |
| `/history` | current chat history |
| `/video <prompt>` | generate video |
| `/image <prompt>` | generate image |
| `/key` | update token & cookie |
| `/settings` | settings menu (16 items) |
| `/exit` | quit |

## 🛠 Troubleshooting

| Problem | Fix |
|---|---|
| `CERTIFICATE_VERIFY_FAILED` (AV/proxy) | `pip install truststore` — uses Windows cert store |
| `HTTP 401` | token expired — `/key` and paste fresh one |
| `🧩 CAPTCHA` | browser opens automatically, solve captcha, copy **fresh** cookie from Network, paste |
| `NO_URL` for video | service message (e.g. "not enough credits") — printed immediately, no hang |
| Emojis as `???` or `←[90m` | `chcp 65001` is auto-enabled; use Windows Terminal if not working |

## ⚠️ Disclaimer

This is **unofficial** software, not affiliated with Alibaba or the Qwen team. Uses chat.qwen.ai web API without public documentation. Interface may change without notice. Use at your own risk.

> 💡 For an official key with no captcha/limits, see [QwenCloud / Model Studio](https://bailian.console.aliyun.com/).

## 📜 License

MIT. Free to use, modify, and redistribute.

## Help
If you have any questions or problems, please write to vanyapepei920@gmail.com.
