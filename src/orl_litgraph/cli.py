"""CLI на Typer + Rich. Все тексты — на русском."""

from __future__ import annotations

import json
import logging

import typer
from rich.console import Console
from rich.table import Table

from orl_litgraph.automation.healthcheck import run_doctor
from orl_litgraph.automation.jobs import run_pipeline
from orl_litgraph.automation.scheduler import install_schedule, uninstall_schedule
from orl_litgraph.config import (
    DEFAULT_QUERIES_PATH,
    DEFAULT_SETTINGS_PATH,
    get_settings,
    load_queries,
    load_templates,
)
from orl_litgraph.drafting.article_planner import plan_article
from orl_litgraph.drafting.article_writer import ArticleWriter
from orl_litgraph.logging_config import configure_logging
from orl_litgraph.nlp.trend_detection import detect_gaps
from orl_litgraph.rag.retriever import Retriever
from orl_litgraph.reports.article_report import save_article_draft
from orl_litgraph.reports.daily_report import generate_daily_report
from orl_litgraph.reports.trend_report import generate_trend_report
from orl_litgraph.reports.weekly_report import generate_weekly_report
from orl_litgraph.sources.elibrary_import import import_elibrary_inbox
from orl_litgraph.sources.manual_pdf import import_manual_pdf_inbox
from orl_litgraph.sources.pmc_oa import PMCClient
from orl_litgraph.sources.pubmed import PubMedClient
from orl_litgraph.storage.database import Database
from orl_litgraph.storage.migrations import ensure_schema
from orl_litgraph.storage.quota import cache_status, cleanup_cache
from orl_litgraph.storage.repositories import (
    ChunkRepository,
    ExtractionRepository,
    JobRepository,
    PaperRepository,
    SourceEventRepository,
)
from orl_litgraph.utils.hashing import content_hash

console = Console()
log = logging.getLogger("orl_litgraph.cli")

app = typer.Typer(
    name="orl-litgraph",
    help="ORL-LitGraph Autopilot — автономная локальная research-система для оториноларингологии.",
    no_args_is_help=True,
    add_completion=False,
)

ingest_app = typer.Typer(help="Импорт из источников.", no_args_is_help=True)
report_app = typer.Typer(help="Отчёты.", no_args_is_help=True)
draft_app = typer.Typer(help="Черновики статей.", no_args_is_help=True)
schedule_app = typer.Typer(help="Управление расписанием.", no_args_is_help=True)
cache_app = typer.Typer(help="Управление кэшем.", no_args_is_help=True)

app.add_typer(ingest_app, name="ingest")
app.add_typer(report_app, name="report")
app.add_typer(draft_app, name="draft")
app.add_typer(schedule_app, name="schedule")
app.add_typer(cache_app, name="cache")


def _setup() -> None:
    settings = get_settings()
    configure_logging(settings.logs_dir())


@app.command()
def init() -> None:
    """Создаёт папки, БД, базовые конфиги."""
    _setup()
    settings = get_settings()
    console.print("[bold]Инициализация ORL-LitGraph Autopilot…[/bold]")

    folders = [
        settings.project_root / "data" / "db",
        settings.project_root / "data" / "cache",
        settings.project_root / "data" / "vector_index",
        settings.project_root / "data" / "exports",
        settings.elibrary_inbox(),
        settings.manual_pdf_inbox(),
        settings.reports_dir() / "daily",
        settings.reports_dir() / "weekly",
        settings.reports_dir() / "articles",
        settings.reports_dir() / "trend_maps",
        settings.reports_dir() / "graphs",
        settings.logs_dir(),
    ]
    for f in folders:
        f.mkdir(parents=True, exist_ok=True)
        console.print(f"  · {f}")

    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    db.close()

    if not DEFAULT_SETTINGS_PATH.exists():
        console.print("[yellow]config/settings.yml не найден — создан по умолчанию.[/yellow]")
    if not DEFAULT_QUERIES_PATH.exists():
        console.print("[yellow]config/queries.yml не найден — создан по умолчанию.[/yellow]")

    env_example = settings.project_root / ".env.example"
    if not env_example.exists():
        env_example.write_text(
            "NCBI_EMAIL=\nNCBI_API_KEY=\nORL_LITGRAPH_ENV=local\n",
            encoding="utf-8",
        )

    console.print("\n[green]Готово.[/green] Дальше:")
    console.print("  1. cp .env.example .env  и впишите NCBI_EMAIL")
    console.print("  2. (опционально) положите файлы в data/inbox/elibrary/")
    console.print("  3. python -m orl_litgraph doctor")
    console.print("  4. python -m orl_litgraph run --once")


@app.command()
def doctor() -> None:
    """Диагностика установки. Не падает без интернета."""
    _setup()
    settings = get_settings()
    info = run_doctor(settings)
    console.print("[bold]ORL-LitGraph Autopilot — diagnostics[/bold]\n")
    console.print(f"Python: {info['python']['version']}  ({info['python']['executable']})")
    console.print(f"OS: {info['platform']['system']} {info['platform']['release']} "
                  f"({info['platform']['machine']})")
    console.print(f"Project root: {info['project_root']}")
    console.print(f"Free disk: {info['disk_free']}")
    console.print(f"Search backend: {info['search_backend']}")

    pubmed = info["pubmed"]
    console.print(
        f"PubMed: email_set={pubmed['email_set']}, api_key_set={pubmed['api_key_set']}, "
        f"limit={pubmed['rate_limit_rps']} rps, dns_reachable={pubmed['dns_reachable']}"
    )

    db_info = info.get("database", {})
    if db_info.get("exists"):
        console.print(
            f"DB: {db_info['path']} (schema={db_info.get('schema_version')}, "
            f"papers={db_info.get('papers')}, chunks={db_info.get('chunks')}, "
            f"reports={db_info.get('reports')})"
        )
        last_job = db_info.get("last_job")
        if last_job:
            console.print(
                f"Last job: id={last_job.get('id')} status={last_job.get('status')} "
                f"started={last_job.get('started_at')}"
            )
    else:
        console.print(f"DB: [yellow]ещё не создана: {db_info.get('path')}[/yellow]")

    optional = info["optional_dependencies"]
    console.print("Optional deps:")
    for k, v in optional.items():
        mark = "✓" if v else "·"
        console.print(f"  {mark} {k}")

    if info.get("warnings"):
        console.print("\n[yellow]Предупреждения:[/yellow]")
        for w in info["warnings"]:
            console.print(f"  - {w}")
    if info.get("errors"):
        console.print("\n[red]Ошибки:[/red]")
        for e in info["errors"]:
            console.print(f"  - {e}")
        raise typer.Exit(code=1)


@app.command()
def run(once: bool = typer.Option(False, "--once", help="Однократный полный прогон pipeline.")) -> None:
    """Запуск pipeline. По умолчанию доступен только режим --once."""
    _setup()
    if not once:
        console.print(
            "[yellow]Используйте `python -m orl_litgraph run --once`. "
            "Демона мы не поднимаем — расписание ставится через `schedule install`.[/yellow]"
        )
        raise typer.Exit(code=2)
    settings = get_settings()
    result = run_pipeline(settings)
    console.print(f"[bold]Job {result['job_id']} — {result['status']}[/bold]")
    for k, v in (result.get("stats") or {}).items():
        console.print(f"  {k}: {v}")
    if result.get("error"):
        console.print(f"[red]Ошибка:[/red] {result['error']}")
        raise typer.Exit(code=1)


@ingest_app.command("pubmed")
def ingest_pubmed() -> None:
    """Сбор метаданных PubMed по запросам из config/queries.yml."""
    _setup()
    settings = get_settings()
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    chunk_repo = ChunkRepository(db)
    source_events = SourceEventRepository(db)

    queries = load_queries()
    if not queries:
        console.print("[red]Список запросов пуст. Проверьте config/queries.yml.[/red]")
        raise typer.Exit(code=1)

    total_new = 0
    with PubMedClient(settings) as client:
        for q in queries:
            try:
                papers = client.search_and_fetch(
                    q["query"],
                    retmax=settings.pubmed.retmax_per_query,
                    days_back=settings.pubmed.days_back,
                )
                for paper in papers:
                    paper.source = "pubmed"
                    existing = paper_repo.find_existing_id(paper)
                    pid = paper_repo.upsert(paper)
                    paper.id = pid
                    from orl_litgraph.nlp.chunking import chunk_paper
                    chunks = chunk_paper(paper, full_text=None)
                    if chunks:
                        chunk_repo.replace_for_paper(pid, chunks)
                    if not existing:
                        total_new += 1
                console.print(f"  · {q['name']}: {len(papers)} результатов")
                source_events.log("pubmed", "query_ok", {"query": q["query"], "count": len(papers)})
            except Exception as exc:  # noqa: BLE001
                console.print(f"[red]  ! {q['name']}: {exc}[/red]")
                source_events.log("pubmed", "error", {"query": q["query"], "error": str(exc)})
    console.print(f"[bold]Всего новых публикаций: {total_new}[/bold]")


@ingest_app.command("pmc")
def ingest_pmc() -> None:
    """Загрузка PMC OA full-text для статей с PMCID."""
    _setup()
    settings = get_settings()
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    chunk_repo = ChunkRepository(db)
    source_events = SourceEventRepository(db)

    candidates = [p for p in paper_repo.all() if p.pmcid and not p.full_text_extracted]
    if not candidates:
        console.print("[yellow]Нет статей с PMCID для загрузки.[/yellow]")
        return
    candidates = candidates[: settings.pmc.max_full_texts_per_run]
    fetched = 0
    with PMCClient(settings) as client:
        for paper in candidates:
            try:
                full_text, license_text = client.fetch_full_text(paper.pmcid)
                if not full_text:
                    continue
                if settings.pmc.only_open_access and not client.is_license_safe(license_text):
                    source_events.log("pmc", "skipped_non_oa",
                                      {"pmcid": paper.pmcid, "license": license_text})
                    continue
                paper.license = license_text
                paper.full_text_available = True
                paper.full_text_extracted = True
                paper.content_hash = content_hash(full_text)
                pid = paper_repo.upsert(paper)
                paper.id = pid
                from orl_litgraph.nlp.chunking import chunk_paper
                chunks = chunk_paper(paper, full_text=full_text)
                if chunks:
                    chunk_repo.replace_for_paper(pid, chunks)
                fetched += 1
            except Exception as exc:  # noqa: BLE001
                console.print(f"[red]  ! PMC {paper.pmcid}: {exc}[/red]")
                source_events.log("pmc", "error", {"pmcid": paper.pmcid, "error": str(exc)})
    console.print(f"[bold]Получено full-text: {fetched}[/bold]")


@ingest_app.command("elibrary")
def ingest_elibrary() -> None:
    """Импорт локальных файлов eLibrary из data/inbox/elibrary/."""
    _setup()
    settings = get_settings()
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    chunk_repo = ChunkRepository(db)

    inbox = settings.elibrary_inbox()
    if not inbox.exists():
        inbox.mkdir(parents=True, exist_ok=True)
    items = import_elibrary_inbox(inbox)
    if not items:
        console.print(f"[yellow]Нет файлов в {inbox}. Положите RIS/BibTeX/CSV/PDF/TXT/XML.[/yellow]")
        return
    new = 0
    for paper, full_text in items:
        existing = paper_repo.find_existing_id(paper)
        pid = paper_repo.upsert(paper)
        paper.id = pid
        from orl_litgraph.nlp.chunking import chunk_paper
        chunks = chunk_paper(paper, full_text=full_text)
        if chunks:
            chunk_repo.replace_for_paper(pid, chunks)
        if not existing:
            new += 1
    console.print(f"[bold]Импортировано (новых): {new}, всего файлов обработано: {len(items)}[/bold]")


@ingest_app.command("pdf")
def ingest_pdf() -> None:
    """Импорт PDF из data/inbox/manual_pdf/."""
    _setup()
    settings = get_settings()
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    chunk_repo = ChunkRepository(db)

    inbox = settings.manual_pdf_inbox()
    if not inbox.exists():
        inbox.mkdir(parents=True, exist_ok=True)
    items = import_manual_pdf_inbox(inbox)
    if not items:
        console.print(f"[yellow]Нет PDF в {inbox}.[/yellow]")
        return
    new = 0
    for paper, full_text in items:
        existing = paper_repo.find_existing_id(paper)
        pid = paper_repo.upsert(paper)
        paper.id = pid
        from orl_litgraph.nlp.chunking import chunk_paper
        chunks = chunk_paper(paper, full_text=full_text)
        if chunks:
            chunk_repo.replace_for_paper(pid, chunks)
        if not existing:
            new += 1
    console.print(f"[bold]Импортировано (новых): {new}[/bold]")


@app.command()
def search(query: str, top: int = typer.Option(10, "--top", help="Сколько результатов показать.")) -> None:
    """Локальный поиск по индексу."""
    _setup()
    settings = get_settings()
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    chunk_repo = ChunkRepository(db)
    paper_repo = PaperRepository(db)

    retriever = Retriever(settings, chunk_repo)
    if not retriever.load():
        console.print("[yellow]Индекс не найден. Запустите `run --once`, чтобы построить.[/yellow]")
        retriever.rebuild()
    hits = retriever.search(query, top_k=top)
    if not hits:
        console.print("[yellow]Ничего не найдено.[/yellow]")
        return
    table = Table(show_lines=False)
    table.add_column("score", justify="right")
    table.add_column("year")
    table.add_column("source")
    table.add_column("ref")
    table.add_column("title", overflow="fold")
    table.add_column("snippet", overflow="fold")
    for h in hits:
        paper = paper_repo.get(h.paper_id)
        if not paper:
            continue
        ref = (
            f"PMID:{paper.pmid}" if paper.pmid
            else f"PMCID:{paper.pmcid}" if paper.pmcid
            else f"DOI:{paper.doi}" if paper.doi
            else f"local:{paper.id}"
        )
        snippet = (h.text or "")[:160].replace("\n", " ")
        table.add_row(
            f"{h.score:.3f}",
            str(paper.year or "—"),
            paper.source,
            ref,
            paper.title,
            snippet,
        )
    console.print(table)


@report_app.command("trends")
def report_trends() -> None:
    """Trend report по всей локальной базе."""
    _setup()
    settings = get_settings()
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    papers = paper_repo.all()
    out_dir = settings.reports_dir() / "trend_maps"
    path = generate_trend_report(out_dir, papers, min_sources=settings.analysis.min_sources_for_trend)
    if path is None:
        console.print(
            f"[yellow]Данных недостаточно (нужно >= {settings.analysis.min_sources_for_trend} источников).[/yellow]"
        )
        return
    console.print(f"[green]Trend report:[/green] {path}")


@report_app.command("weekly")
def report_weekly() -> None:
    """Weekly report."""
    _setup()
    settings = get_settings()
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    out_dir = settings.reports_dir() / "weekly"
    path = generate_weekly_report(out_dir, paper_repo.all())
    console.print(f"[green]Weekly report:[/green] {path}")


@report_app.command("daily")
def report_daily() -> None:
    """Daily report."""
    _setup()
    settings = get_settings()
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    out_dir = settings.reports_dir() / "daily"
    path = generate_daily_report(out_dir, paper_repo.list_recent(50), {"total_papers": paper_repo.count()})
    console.print(f"[green]Daily report:[/green] {path}")


@draft_app.command("article")
def draft_article(
    topic: str = typer.Option(..., "--topic", help="Тема статьи."),
    template: str = typer.Option("narrative_review", "--template",
                                 help="Шаблон (см. config/article_templates.yml)."),
    top: int = typer.Option(40, "--top", help="Сколько чанков использовать."),
) -> None:
    """Черновик статьи."""
    _setup()
    settings = get_settings()
    templates = load_templates()
    if template not in templates:
        console.print(f"[red]Неизвестный шаблон: {template}. Доступные: {list(templates.keys())}[/red]")
        raise typer.Exit(code=1)

    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    chunk_repo = ChunkRepository(db)
    extraction_repo = ExtractionRepository(db)

    retriever = Retriever(settings, chunk_repo)
    if not retriever.load():
        retriever.rebuild()

    hits = retriever.search(topic, top_k=top)
    paper_ids = list(dict.fromkeys(h.paper_id for h in hits))
    papers = paper_repo.get_many(paper_ids)
    papers_by_id = {p.id: p for p in papers if p.id is not None}

    if len(papers) < settings.analysis.min_sources_for_article:
        console.print(
            f"[yellow]По теме найдено {len(papers)} источников, "
            f"требуется минимум {settings.analysis.min_sources_for_article}. "
            "Будет собран черновик с пометкой 'Данных недостаточно'.[/yellow]"
        )

    extractions_by_paper = {p.id: extraction_repo.get_for_paper(p.id) for p in papers if p.id}
    extractions_by_paper = {pid: e for pid, e in extractions_by_paper.items() if e}

    plan = plan_article(topic=topic, template_key=template,
                        template_meta=templates[template], hits=hits,
                        papers_by_id=papers_by_id)

    writer = ArticleWriter()
    drafted = writer.write(plan, papers, extractions_by_paper)

    if not drafted.citation_check["ok"]:
        console.print(
            f"[red]CitationGuard выявил {drafted.citation_check['violations_count']} нарушений: "
            f"{drafted.citation_check['violations'][:5]}[/red]"
        )

    out_path = save_article_draft(settings.reports_dir() / "articles", template, topic, drafted.text)
    console.print(f"[green]Черновик статьи:[/green] {out_path}")


@draft_app.command("gap-analysis")
def draft_gap_analysis(
    topic: str = typer.Option(..., "--topic", help="Тема для gap analysis."),
    top: int = typer.Option(60, "--top", help="Сколько чанков использовать."),
) -> None:
    """Сравнительный gap analysis: PubMed/PMC vs локальный eLibrary."""
    _setup()
    settings = get_settings()
    templates = load_templates()
    template_key = "pubmed_elibrary_comparative_gap_analysis"
    template_meta = templates.get(template_key, {"name": "Gap analysis"})

    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    chunk_repo = ChunkRepository(db)
    extraction_repo = ExtractionRepository(db)

    retriever = Retriever(settings, chunk_repo)
    if not retriever.load():
        retriever.rebuild()

    hits = retriever.search(topic, top_k=top)
    paper_ids = list(dict.fromkeys(h.paper_id for h in hits))
    papers = paper_repo.get_many(paper_ids)
    papers_by_id = {p.id: p for p in papers if p.id is not None}

    pubmed_papers = [p for p in papers if p.source == "pubmed"]
    elibrary_papers = [p for p in papers if p.source == "elibrary"]
    gap_data = detect_gaps(pubmed_papers, elibrary_papers)

    extractions_by_paper = {p.id: extraction_repo.get_for_paper(p.id) for p in papers if p.id}
    extractions_by_paper = {pid: e for pid, e in extractions_by_paper.items() if e}

    plan = plan_article(topic=topic, template_key=template_key,
                        template_meta=template_meta, hits=hits,
                        papers_by_id=papers_by_id)
    writer = ArticleWriter()
    drafted = writer.write(plan, papers, extractions_by_paper, gap_data=gap_data)
    out_path = save_article_draft(settings.reports_dir() / "articles", template_key, topic, drafted.text)
    console.print(f"[green]Gap analysis:[/green] {out_path}")


@cache_app.command("cleanup")
def cache_cleanup_cmd() -> None:
    """Очистка кэша до лимитов из settings.yml."""
    _setup()
    settings = get_settings()
    cache_dir = settings.cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    status = cache_status(cache_dir, settings.storage.max_cache_gb)
    console.print(f"Текущий размер кэша: {status['size_human']} (лимит {status['limit_human']})")
    result = cleanup_cache(cache_dir, settings.storage.max_cache_gb, settings.storage.max_pdf_cache_gb)
    console.print(f"Удалено файлов: {result['deleted_count']}")
    console.print(f"Размер после: {result['size_after_human']}")


@cache_app.command("status")
def cache_status_cmd() -> None:
    """Статус кэша без удаления."""
    _setup()
    settings = get_settings()
    status = cache_status(settings.cache_dir(), settings.storage.max_cache_gb)
    for k, v in status.items():
        console.print(f"{k}: {v}")


@schedule_app.command("install")
def schedule_install() -> None:
    """Установить ежедневный запуск через launchd."""
    _setup()
    settings = get_settings()
    result = install_schedule(settings)
    if result.get("ok"):
        console.print(f"[green]Расписание установлено:[/green] {result.get('plist')} (час {result.get('hour')})")
    else:
        console.print(f"[red]Не удалось установить расписание: {result.get('error')}[/red]")
        raise typer.Exit(code=1)


@schedule_app.command("uninstall")
def schedule_uninstall() -> None:
    """Удалить расписание."""
    _setup()
    result = uninstall_schedule()
    if result.get("ok"):
        console.print(f"[green]Готово.[/green] plist: {result.get('plist_path')}")
    else:
        console.print(f"[yellow]Расписание не найдено: {result.get('plist_path')}[/yellow]")


@app.command()
def status() -> None:
    """Статус последнего запуска."""
    _setup()
    settings = get_settings()
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)
    job_repo = JobRepository(db)
    paper_repo = PaperRepository(db)
    chunk_repo = ChunkRepository(db)

    last = job_repo.latest()
    console.print(f"Папок: {settings.project_root}")
    console.print(f"Папок в БД: papers={paper_repo.count()}, chunks={chunk_repo.count()}")
    if not last:
        console.print("[yellow]Запусков пока не было.[/yellow]")
        return
    console.print("[bold]Последний запуск[/bold]")
    console.print(f"  id        : {last.get('id')}")
    console.print(f"  job_name  : {last.get('job_name')}")
    console.print(f"  status    : {last.get('status')}")
    console.print(f"  started   : {last.get('started_at')}")
    console.print(f"  finished  : {last.get('finished_at')}")
    if last.get("error"):
        console.print(f"  error     : [red]{last.get('error')}[/red]")
    stats_json = last.get("stats_json")
    if stats_json:
        try:
            stats = json.loads(stats_json)
            for k, v in stats.items():
                console.print(f"    {k}: {v}")
        except Exception:  # noqa: BLE001
            pass


def main() -> None:
    app()


if __name__ == "__main__":
    main()
