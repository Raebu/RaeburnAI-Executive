from datetime import datetime, timedelta
from uuid import uuid4

from .config import get_settings
from .connectors import (
    CalendarConnector,
    EmailConnector,
    IntelligenceConnector,
    KpiConnector,
    RiskConnector,
    SalesConnector,
)
from .models import (
    BriefingData,
    BriefingRequest,
    ExecutiveBriefing,
    Priority,
    SuggestedAction,
)

URGENT = {Priority.high, Priority.urgent}


class BriefingEngine:
    def __init__(self) -> None:
        self.email = EmailConnector()
        self.calendar = CalendarConnector()
        self.kpi = KpiConnector()
        self.sales = SalesConnector()
        self.intel = IntelligenceConnector()
        self.risk = RiskConnector()

    async def generate(self, request: BriefingRequest) -> ExecutiveBriefing:
        data = request.data
        source = "supplied"
        if data is None and get_settings().use_sample_data:
            source = "sample"
            data = BriefingData(
                important_emails=await self.email.important_emails(),
                calendar=await self.calendar.calendar_signals(),
                kpis=await self.kpi.kpis(),
                risks=await self.risk.risk_signals(),
                sales=await self.sales.sales_signals(),
                competitors=await self.intel.competitor_signals(request.competitors),
                news=await self.intel.news_signals(),
            )
        elif data is None:
            source, data = "none", BriefingData()
        summary = (
            "No data was supplied, so there is nothing to report."
            if source == "none"
            else self._summary(data)
        )
        if source == "sample":
            summary = f"SAMPLE DATA, not your organisation. {summary}"
        return ExecutiveBriefing(
            briefing_id=str(uuid4()),
            generated_at=datetime.utcnow(),
            organisation=request.organisation,
            executive_name=request.executive_name,
            executive_summary=summary,
            data_source=source,
            suggested_actions=self._actions(data),
            **dict(data),
        )

    def _summary(self, data: BriefingData) -> str:
        signals = [*data.risks, *data.sales, *data.important_emails, *data.calendar]
        high = [item for item in signals if item.priority in URGENT]
        kpis = [k.name for k in data.kpis if k.status in URGENT]
        kpi_text = ", ".join(kpis) if kpis else "no KPI exceptions"
        text = f"{len(high)} high-priority signals. KPIs to watch: {kpi_text}."
        if high:
            text += f" Start with: {'; '.join(item.title for item in high[:3])}."
        return text

    def _actions(self, data: BriefingData) -> list[SuggestedAction]:
        """One action per urgent item, traceable to it. Nothing is invented."""
        due = datetime.utcnow() + timedelta(days=1)
        signals = [*data.risks, *data.sales, *data.calendar, *data.important_emails]
        urgent = sorted(
            (item for item in signals if item.priority in URGENT),
            key=lambda item: item.priority != Priority.urgent,
        )
        return [
            SuggestedAction(
                title=f"Assign an owner: {item.title}"[:240],
                rationale=item.summary,
                priority=item.priority,
                owner="Unassigned",
                due_date=due,
                source_refs=item.source_refs,
            )
            for item in urgent[:8]
        ]
