![banner](assets/banner.svg)

# ShadowLead-OSINT

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![asyncio](https://img.shields.io/badge/asyncio-native-00e5ff)
![License](https://img.shields.io/badge/License-MIT-00ff9d)
![Docker](https://img.shields.io/badge/Docker-available-2496ED?logo=docker&logoColor=white)

**ShadowLead-OSINT** — асинхронный CLI-«комбайн» для поиска клиентов и аудита
сайтов. Он собирает компании по нише и городу, параллельно аудирует их сайты,
вычисляет «уязвимость бизнеса» (0–100) и выгружает готовый `.xlsx` с горячими
лидами — компаниями, которым срочно нужен новый сайт.

Терминальный интерфейс в стиле **DROOG.DIGITAL OS**: таблицы, прогресс-бары,
цветовые индикаторы.

![Терминал ShadowLead-OSINT](assets/terminal.png)

---

## Что умеет

- 🔎 **Сбор лидов** по нише и городу (офлайн-демо из коробки, опционально — реальный сборщик).
- ⚡ **Асинхронный аудит сайтов** на `asyncio` + `aiohttp` с ограничением параллелизма (семафор) и ретраями (`tenacity`).
- 🧠 **Сигналы устаревшего дизайна**: HTTP-схема, нет `<meta viewport>`, `<table>`-вёрстка, legacy-доктайп, jQuery 1.x, `<marquee>`, `<font>`, Flash, отсутствие `og:`-тегов.
- 🎯 **Скоринг 0–100** «уязвимость бизнеса»: нет SSL, медленная загрузка, неадаптивность, устаревшие технологии, нет сайта вообще.
- 📊 **Экспорт в Excel** со стилизованной шапкой (тёмная заливка + неоново-зелёный шрифт).
- 🖥️ **Rich-интерфейс**: баннер загрузки, живой прогресс, таблица топ-лидов с цветовой кодировкой, сводная панель.

---

## Быстрый старт

```bash
pip install -r requirements.txt
python -m shadowlead --demo
```

Офлайн-демо собирает встроенные примеры компаний и полностью проходит пайплайн
без сети. Полный поиск по нише и городу:

```bash
python -m shadowlead "строительство" "Москва" --limit 20 --out leads.xlsx
```

Запуск через Docker:

```bash
docker build -t shadowlead .
docker run --rm -v "$PWD":/out shadowlead --demo --limit 15 --out /out/leads.xlsx
```

---

## Справочник CLI

| Аргумент | Описание | По умолчанию |
| --- | --- | --- |
| `niche` | Ниша бизнеса (напр. `строительство`) | `""` (все) |
| `city` | Город (напр. `Москва`) | `""` (все) |
| `--limit N` | Максимум лидов | `20` |
| `--out PATH` | Путь к `.xlsx` | `leads.xlsx` |
| `--demo` | Офлайн-демо-источник | включён по умолчанию |
| `--collector {demo,yandex_maps}` | Выбор источника лидов | `demo` |
| `--workers N` | Параллельных запросов | `10` |
| `--version` | Версия | — |
| `--help` | Справка | — |

Примеры:

```bash
python -m shadowlead --demo --limit 15 --out leads.xlsx
python -m shadowlead "медицина" "Москва" --limit 30 --workers 20 --out med.xlsx
```

---

## Архитектура

```text
                 ┌───────────────────────────────────────────────┐
                 │                 shadowlead CLI                │
                 │   (rich console · args · banner · progress)   │
                 └───────────────────────┬───────────────────────┘
                                         │
                                ┌────────▼─────────┐
                                │     engine.py     │
                                │ collect → audit   │
                                │  → score → export │
                                └─┬────────┬────────┘
                   ┌──────────────┘        │        └──────────────┐
          ┌────────▼─────────┐    ┌─────────▼────────┐    ┌────────▼────────┐
          │   collectors/     │    │    auditors/     │    │    export.py     │
          │  demo (offline)   │    │  site_audit.py   │    │  (openpyxl xlsx) │
          │  yandex (opt-in)  │    │  signals.py      │    └──────────────────┘
          └────────┬──────────┘    │  scoring.py      │
                   │               └──────────────────┘
          ┌────────▼──────────┐
          │ sample_data/       │
          │ leads_demo.json    │
          └───────────────────┘
```

Пайплайн `engine.py`: **collect → audit (concurrent, semaphore + tenacity) →
score → export**, с живым `Progress` от `rich`.

---

## Ответственная разведка / Responsible use

Инструмент предназначен для работы **только с публичными данными** и для
легального поиска клиентов/аудита. Используя его, вы соглашаетесь:

- соблюдать **лимиты запросов** (по умолчанию `0.5 req/s`, настраивается через `SHADOWLEAD_RATE_LIMIT_RPS`);
- использовать **только открытые данные** и не собирать персональные данные частных лиц;
- **уважать ToS и robots.txt** каждого источника, прежде чем включать реальный сборщик;
- **не обходить CAPTCHA**, защиту от ботов, логин-формы и другие ограничения;
- не нагружать чужие серверы и кешировать результаты.

Реальный сборщик `collectors/yandex_maps.py` — **OPT-IN** и отключён по умолчанию.
Гарантированный путь — офлайн-демо `collectors/demo.py`.

---

## Разработано в цифровой мастерской DROOG.DIGITAL
Заказать кастомную разработку сайта или автоматизации: https://droogdkpw-commits.github.io/my-portfolio/?v=20261128_1557
Telegram: @BotAgent333pomogy_bot | Email: taknadavlad@gmail.com
