# ORL-LitGraph Autopilot

Автономная локальная research-система для оториноларингологии. Запускается на MacBook Air M4
без внешних серверов: сама собирает свежие публикации из PubMed и PMC Open Access,
импортирует локальные eLibrary-материалы, строит SQLite-базу знаний и граф научных тем,
выявляет тренды и пробелы и готовит черновики обзоров с проверяемыми ссылками.

## Что делает система

1. Ежедневно опрашивает PubMed по списку тем оториноларингологии (E-utilities, без скрейпа).
2. Получает доступные full-text из PMC Open Access Subset (только license-safe).
3. Импортирует локальные файлы eLibrary, которые вы сами кладёте в `data/inbox/elibrary/`
   (RIS, BibTeX, CSV, PDF, TXT, XML).
4. Импортирует PDF из `data/inbox/manual_pdf/`.
5. Дедуплицирует записи по DOI/PMID/PMCID/title-hash.
6. Парсит и чистит тексты, нарезает на чанки.
7. Строит локальный поисковый индекс (TF-IDF по умолчанию, опционально embeddings).
8. Извлекает: ENT-подобласть, тип исследования, PICO, AI/ML-методы, ограничения,
   уровень доказательности (консервативные эвристики).
9. Обновляет тематическое моделирование, граф знаний, Claim Ledger.
10. Формирует daily/weekly/trend-отчёты, предлагает темы для статей.
11. Готовит черновики статей со строгими ссылками — без выдуманных DOI/PMID/авторов.
12. Контролирует размер кэша, ведёт логи и историю задач.
13. Запускается по расписанию через `launchd` (macOS).

## Чего система НЕ делает

- Не обучает большую LLM с нуля.
- Не ставит диагнозы и не даёт клинических рекомендаций пациентам.
- Не публикует статьи автоматически.
- Не скрейпит eLibrary, не обходит paywall, Cloudflare или капчу.
- Не использует Sci-Hub или иные нелегальные источники.
- Не отправляет медицинские данные во внешние LLM-API по умолчанию.

## Почему это не диагностическая система

Это инструмент для исследователей и врачей-исследователей, который помогает быстро
ориентироваться в литературе. Он не предназначен для постановки диагноза, выбора
лечения или общения с пациентом. Любые черновики помечаются:
**«Черновик. Требует экспертной проверки врачом/исследователем.»**

## Быстрый старт

### Установка через uv (рекомендуется)

```bash
# Установка uv (по инструкции с https://docs.astral.sh/uv/)
curl -LsSf https://astral.sh/uv/install.sh | sh   # выполните вручную, по своему усмотрению

# В корне проекта:
uv sync
uv run python -m orl_litgraph init
uv run python -m orl_litgraph doctor
uv run python -m orl_litgraph run --once
```

### Fallback: обычный venv + pip

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m orl_litgraph init
python -m orl_litgraph doctor
python -m orl_litgraph run --once
```

### Опциональные зависимости

```bash
# Эмбеддинги через sentence-transformers (требует ~500 MB места):
pip install -e ".[dev,embeddings]"

# Векторное хранилище chromadb:
pip install -e ".[dev,vector]"

# FAISS:
pip install -e ".[dev,faiss]"
```

## Настройка `.env`

Скопируйте `.env.example` в `.env` и укажите ваш email для NCBI:

```bash
cp .env.example .env
```

```
NCBI_EMAIL=your@email.example
NCBI_API_KEY=               # необязательно, повышает rate limit
ORL_LITGRAPH_ENV=local
```

NCBI требует email в каждом запросе E-utilities. Без API key лимит ~3 req/sec,
по умолчанию мы держим консервативные 2 req/sec.

## Настройка PubMed

Все запросы лежат в `config/queries.yml` — это список тем, которые система проверяет
ежедневно. Добавляйте свои темы как обычный YAML-список. Параметры PubMed
(`retmax_per_query`, `days_back`, лимиты) — в `config/settings.yml`.

## Импорт eLibrary

eLibrary не скрейпится. Скачайте записи вручную (через ваш институциональный доступ)
в одном из форматов: RIS, BibTeX, CSV, PDF, TXT, XML — и положите в:

```
data/inbox/elibrary/
```

Затем:

```bash
python -m orl_litgraph ingest elibrary
```

## Импорт PDF

Положите PDF-файлы в:

```
data/inbox/manual_pdf/
```

И запустите:

```bash
python -m orl_litgraph ingest pdf
```

## Запуск pipeline

Полный однократный прогон:

```bash
python -m orl_litgraph run --once
```

Поиск по локальной базе:

```bash
python -m orl_litgraph search "chronic rhinosinusitis AI radiomics"
```

Отчёт по трендам:

```bash
python -m orl_litgraph report trends
```

Weekly report:

```bash
python -m orl_litgraph report weekly
```

Черновик статьи:

```bash
python -m orl_litgraph draft article --topic "хронический риносинусит и искусственный интеллект"
```

Gap analysis (сравнение PubMed/PMC и eLibrary):

```bash
python -m orl_litgraph draft gap-analysis --topic "chronic rhinosinusitis"
```

Статус последнего запуска:

```bash
python -m orl_litgraph status
```

## Автозапуск (macOS launchd)

Установить:

```bash
python -m orl_litgraph schedule install
```

Удалить:

```bash
python -m orl_litgraph schedule uninstall
```

По умолчанию pipeline стартует ежедневно в 03:00 локального времени
(см. `config/settings.yml: automation.daily_run_hour`).

## Где лежат отчёты

- `reports/daily/` — дневные сводки;
- `reports/weekly/` — недельные сводки;
- `reports/trend_maps/` — трендовые отчёты;
- `reports/articles/` — черновики статей и gap-analysis;
- `reports/graphs/` — экспортированные графы знаний.

## Очистка кэша

```bash
python -m orl_litgraph cache cleanup
```

## Как не переполнить SSD (256 GB)

- В `config/settings.yml` уже стоят жёсткие лимиты:
  - `max_cache_gb: 20`,
  - `max_pdf_cache_gb: 8`,
  - `max_full_texts_per_run: 10`,
  - `retmax_per_query: 30`.
- Сырые PDF удаляются после извлечения текста (`delete_raw_pdfs_after_extraction: true`).
- Регулярно запускайте `python -m orl_litgraph cache cleanup`.
- Не включайте `embeddings`/`torch`, если на диске меньше 5 GB свободно.

## Troubleshooting

- **`uv` не установлен** — используйте fallback с `python3 -m venv .venv` и `pip install -e ".[dev]"`.
- **Нет интернета** — `doctor` всё равно работает. PubMed-запросы будут пропущены, остальное продолжит работать.
- **Падает один источник** — pipeline продолжит остальные этапы, ошибка попадёт в `logs/jobs.log` и в таблицу `jobs`.
- **Поиск пустой** — после `init` индекс пустой; запустите `run --once` хотя бы раз.
- **Не работают эмбеддинги** — система автоматически откатится на TF-IDF. Это ожидаемо.
- **Mac жалуется на launchd** — проверьте, что путь до venv в `~/Library/LaunchAgents/com.orl-litgraph.daily.plist` правильный.

## Ограничения текущего MVP

- ENT-классификатор и study-type классификатор работают на эвристиках (без обученной модели).
- Извлечение PICO — словарное и приближённое.
- Topic modeling — TF-IDF + KMeans/NMF (BERTopic не подключён).
- LLM backend по умолчанию выключен (`template_only`); черновики собираются по шаблонам.
- PMC OA скачивание идёт через официальный E-utilities efetch и проверяет лицензии,
  но отдельные PMC статьи могут быть недоступны.
- Тесты не требуют интернета и используют локальные fixtures.

## Этические и юридические замечания

- Используйте только источники, к которым у вас есть законный доступ.
- Не нарушайте лицензии PMC и журналов: full-text загружается только из Open Access Subset.
- eLibrary не скрейпится — поддерживается только локальный импорт ваших файлов.
- Любой текст, который генерирует система, — это черновик. Финальную проверку делает человек.
- Не используйте систему для постановки диагноза или выбора лечения.

## Roadmap

- [ ] Подключаемый BERTopic для тематического моделирования.
- [ ] Опциональный backend Ollama (локальные LLM).
- [ ] Полноценная загрузка PMC tar.gz с OA FTP.
- [ ] UI/Streamlit-просмотрщик графа знаний.
- [ ] Расширенное извлечение PICO моделью на трансформерах.
- [ ] Многоязычные эмбеддинги (русский + английский) — опционально.
- [ ] Автоматический поиск дублей через MinHash.
