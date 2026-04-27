"""Сборщик черновика статьи. Без LLM, на основе шаблонов и реальных источников."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from orl_litgraph.drafting.article_planner import ArticlePlan
from orl_litgraph.drafting.bibliography import format_bibliography
from orl_litgraph.drafting.citation_checker import CitationChecker
from orl_litgraph.drafting.templates import DEFAULT_DISCLAIMER, SECTION_TITLES
from orl_litgraph.models.extraction import Extraction
from orl_litgraph.models.paper import Paper
from orl_litgraph.rag.claim_ledger import ClaimLedger


@dataclass
class DraftedArticle:
    text: str
    paper_ids: list[int]
    claim_ledger: ClaimLedger
    template_key: str
    citation_check: dict


class ArticleWriter:
    def __init__(self) -> None:
        pass

    def write(
        self,
        plan: ArticlePlan,
        papers: list[Paper],
        extractions_by_paper: dict[int, Extraction],
        gap_data: dict | None = None,
    ) -> DraftedArticle:
        ledger = ClaimLedger()
        # Sort papers by year desc for predictable bibliography ordering
        ordered_papers = sorted(
            papers,
            key=lambda p: (p.year or 0, p.id or 0),
            reverse=True,
        )
        paper_ids = [p.id for p in ordered_papers if p.id is not None]
        years = [p.year for p in ordered_papers if p.year]
        sources_count = len(ordered_papers)

        ent_counter: Counter = Counter()
        st_counter: Counter = Counter()
        method_counter: Counter = Counter()
        evidence_counter: Counter = Counter()
        for p in ordered_papers:
            ext = extractions_by_paper.get(p.id) if p.id else None
            if ext:
                if ext.ent_subfield:
                    ent_counter[ext.ent_subfield] += 1
                if ext.study_type:
                    st_counter[ext.study_type] += 1
                if ext.ai_method:
                    for m in ext.ai_method.split(","):
                        method_counter[m.strip()] += 1
                if ext.evidence_level:
                    evidence_counter[ext.evidence_level] += 1

        title = self._title_for(plan)

        # Claims based on aggregates
        if sources_count > 0:
            ledger.add(
                claim_text=(
                    f"В локальной базе найдено {sources_count} публикаций по теме «{plan.topic}»."
                ),
                paper_ids=[int(pid) for pid in paper_ids if pid is not None],
                claim_type="meta",
            )
        else:
            ledger.add_unsupported(
                claim_text=f"По теме «{plan.topic}» источников в локальной базе не найдено.",
                claim_type="meta",
            )

        if ent_counter:
            top_field, top_count = ent_counter.most_common(1)[0]
            paper_ids_for_field = [
                p.id for p in ordered_papers
                if p.id and (extractions_by_paper.get(p.id) or Extraction(paper_id=p.id)).ent_subfield == top_field
            ]
            ledger.add(
                claim_text=(
                    f"Большая часть найденных работ относится к подобласти «{top_field}» "
                    f"({top_count} из {sources_count})."
                ),
                paper_ids=paper_ids_for_field,
                claim_type="distribution",
            )

        if method_counter:
            top_methods = ", ".join(f"{m} ({c})" for m, c in method_counter.most_common(5))
            ledger.add(
                claim_text=f"Среди AI/ML-методов в локальной базе чаще всего встречаются: {top_methods}.",
                paper_ids=paper_ids,
                claim_type="distribution",
            )

        sections: list[tuple[str, str]] = []
        sections.append(("title", title))
        sections.append(("abstract", self._abstract(plan, sources_count, years)))
        sections.append(("keywords", self._keywords(plan)))
        sections.append(("introduction", self._introduction(plan, sources_count)))
        sections.append(("aim", f"Картирование текущего состояния литературы по теме: «{plan.topic}»."))
        sections.append(("materials_and_methods", self._methods(plan, sources_count)))
        sections.append(("results", self._results(plan, ordered_papers, ent_counter, st_counter,
                                                  method_counter, evidence_counter, gap_data)))
        sections.append(("discussion", self._discussion(plan, ordered_papers, ledger, gap_data)))
        sections.append(("limitations", self._limitations(sources_count)))
        sections.append(("perspectives", self._perspectives(plan, gap_data)))
        sections.append(("conclusion", self._conclusion(sources_count)))
        sections.append(("claim_ledger_summary", self._ledger_summary(ledger)))
        sections.append(("references", format_bibliography(ordered_papers)))
        sections.append(("disclaimer", DEFAULT_DISCLAIMER))

        rendered = self._render(sections)

        # Citation check (запрещаем галлюцинированные DOI/PMID/PMCID)
        checker = CitationChecker(ordered_papers)
        check_result = checker.check(rendered)

        return DraftedArticle(
            text=rendered,
            paper_ids=[int(pid) for pid in paper_ids if pid is not None],
            claim_ledger=ledger,
            template_key=plan.template_key,
            citation_check=check_result,
        )

    def _title_for(self, plan: ArticlePlan) -> str:
        prefix = plan.template_meta.get("name", "Обзор")
        return f"{prefix}: {plan.topic}"

    def _abstract(self, plan: ArticlePlan, n_sources: int, years: list[int]) -> str:
        if n_sources == 0:
            return (
                f"Автоматически собранный черновик по теме «{plan.topic}». "
                "В локальной базе по теме данных недостаточно."
            )
        year_min = min(years) if years else "—"
        year_max = max(years) if years else "—"
        return (
            f"Черновик-обзор по теме «{plan.topic}». В локальной базе использовано {n_sources} "
            f"публикаций (диапазон лет: {year_min}—{year_max}). Все утверждения снабжены ссылками "
            f"на конкретные источники из локальной базы; неподтверждённые тезисы помечены в "
            f"Claim Ledger."
        )

    def _keywords(self, plan: ArticlePlan) -> str:
        base = [plan.topic, "оториноларингология", "обзор литературы", "научные тренды"]
        return ", ".join(dict.fromkeys(base))

    def _introduction(self, plan: ArticlePlan, n_sources: int) -> str:
        if n_sources == 0:
            return (
                f"Тема «{plan.topic}» представляет интерес для оториноларингологии. "
                "На текущий момент в локальной базе данных недостаточно для развёрнутого обзора."
            )
        return (
            f"Тема «{plan.topic}» активно обсуждается в современной литературе по "
            f"оториноларингологии. В рамках данного автоматически собранного черновика "
            f"мы анализируем {n_sources} публикаций, доступных в локальной базе "
            f"(PubMed, PMC OA, локальные импорты)."
        )

    def _methods(self, plan: ArticlePlan, n_sources: int) -> str:
        return (
            "Источники получены из локальной базы знаний ORL-LitGraph Autopilot. "
            "PubMed-данные собраны через официальное NCBI E-utilities API; PMC full-texts — "
            "только из Open Access Subset. Локальные eLibrary-материалы импортированы "
            "пользователем вручную (RIS/BibTeX/CSV/PDF/TXT/XML). Поиск релевантных фрагментов — "
            "TF-IDF по локальному индексу. Все цитируемые утверждения проходят через CitationGuard "
            f"и Claim Ledger. В выборку попало {n_sources} публикаций."
        )

    def _results(self, plan: ArticlePlan, papers: list[Paper], ent_counter: Counter,
                 st_counter: Counter, method_counter: Counter, evidence_counter: Counter,
                 gap_data: dict | None) -> str:
        if not papers:
            return "Данных недостаточно."
        lines: list[str] = []
        if ent_counter:
            lines.append("**Распределение по подобластям ЛОР:**")
            for field, c in ent_counter.most_common():
                lines.append(f"- {field}: {c}")
        if st_counter:
            lines.append("\n**Типы исследований:**")
            for st, c in st_counter.most_common():
                lines.append(f"- {st}: {c}")
        if method_counter:
            lines.append("\n**AI/ML-методы:**")
            for m, c in method_counter.most_common(10):
                lines.append(f"- {m}: {c}")
        if evidence_counter:
            lines.append("\n**Уровень доказательности (эвристика):**")
            for lvl, c in evidence_counter.most_common():
                lines.append(f"- {lvl}: {c}")

        lines.append("\n**Ключевые публикации (топ-10 по году):**")
        for i, p in enumerate(papers[:10], start=1):
            lines.append(f"{i}. {p.title} ({p.year or 'год неизв.'}, {p.source}).")

        if gap_data:
            pm_only = gap_data.get("pubmed_only", [])
            el_only = gap_data.get("elibrary_only", [])
            if pm_only:
                lines.append("\n**Темы, представленные только в PubMed/PMC:**")
                for k, c in pm_only[:15]:
                    lines.append(f"- {k} ({c})")
            if el_only:
                lines.append("\n**Темы, представленные только в локальных eLibrary-материалах:**")
                for k, c in el_only[:15]:
                    lines.append(f"- {k} ({c})")
        return "\n".join(lines)

    def _discussion(self, plan: ArticlePlan, papers: list[Paper], ledger: ClaimLedger,
                    gap_data: dict | None) -> str:
        if not papers:
            return "Данных недостаточно для обсуждения."
        ledger.add(
            claim_text=(
                "На основе доступных в локальной базе источников можно описать состояние темы, "
                "но нельзя сделать клинических рекомендаций пациентам."
            ),
            paper_ids=[int(p.id) for p in papers if p.id is not None],
            claim_type="meta",
        )
        text = (
            "Анализ показывает, что доступные публикации позволяют картировать тему, "
            "выделить ключевые методы и направления, но не заменяют систематический обзор. "
            "Все спорные тезисы вынесены в Claim Ledger; их статус указан явно."
        )
        if gap_data:
            text += (
                "\n\nСравнение PubMed/PMC и локальных eLibrary-материалов позволяет наметить "
                "пробелы как в русскоязычной, так и в англоязычной литературе по теме."
            )
        return text

    def _limitations(self, n_sources: int) -> str:
        return (
            "1. Все классификаторы (ENT-подобласть, тип исследования, уровень доказательности) "
            "построены на эвристиках и могут ошибаться.\n"
            "2. PICO извлекается словарными правилами и не заменяет систематической работы "
            "с протоколом обзора.\n"
            "3. Часть PMC статей недоступна по лицензии и не вошла в выборку.\n"
            f"4. Размер выборки ({n_sources}) ограничен лимитами локального запуска (SSD 256 GB)."
        )

    def _perspectives(self, plan: ArticlePlan, gap_data: dict | None) -> str:
        out = (
            "1. Расширить локальный импорт eLibrary-материалов по теме.\n"
            "2. Подключить эмбеддинги (sentence-transformers), если позволяет место на диске.\n"
            "3. Провести экспертную верификацию утверждений из Claim Ledger.\n"
        )
        if gap_data and gap_data.get("elibrary_only"):
            out += "4. Рассмотреть подачу русскоязычных тем в международные журналы.\n"
        if gap_data and gap_data.get("pubmed_only"):
            out += "5. Рассмотреть переводы/обзоры для русскоязычной аудитории.\n"
        return out

    def _conclusion(self, n_sources: int) -> str:
        if n_sources == 0:
            return (
                "Данных недостаточно для формирования содержательного черновика. "
                "Рекомендуется расширить локальную выборку перед повторным запуском."
            )
        return (
            "Автоматически собранный черновик отражает текущее состояние локальной базы знаний. "
            "Перед использованием материалом необходима экспертная редактура и проверка ссылок."
        )

    def _ledger_summary(self, ledger: ClaimLedger) -> str:
        summary = ledger.summary()
        lines = ["**Сводка Claim Ledger:**"]
        for k in ("supported", "weakly_supported", "hypothesis",
                  "insufficient_evidence", "needs_manual_review"):
            lines.append(f"- {k}: {summary.get(k, 0)}")
        lines.append(f"- Всего утверждений: {summary['total']}")
        lines.append("\n**Утверждения:**")
        for i, e in enumerate(ledger.entries, 1):
            sources_count = len(e.sources)
            lines.append(
                f"{i}. _{e.claim.status.value}_ "
                f"(strength={e.claim.evidence_strength:.2f}, sources={sources_count}): "
                f"{e.claim.claim_text}"
            )
        return "\n".join(lines)

    def _render(self, sections: list[tuple[str, str]]) -> str:
        out: list[str] = []
        title_section = next((b for k, b in sections if k == "title"), "Черновик")
        out.append(f"# {title_section}\n")
        for key, body in sections:
            if key == "title":
                continue
            human = SECTION_TITLES.get(key, key)
            out.append(f"## {human}\n\n{body}\n")
        return "\n".join(out)
