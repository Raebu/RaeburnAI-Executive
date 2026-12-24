import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from raeburnai_executive import model_summary
from raeburnai_executive.briefing import BriefingEngine
from raeburnai_executive.config import get_settings
from raeburnai_executive.models import BriefingData, BriefingRequest, ExecutiveSignal, Priority

DATA = BriefingData(
    risks=[ExecutiveSignal(title="Server renewal", summary="Due in 7 days.", priority=Priority.urgent, confidence=1)]
)


@pytest.fixture
def router():
    state = {"status": 200, "reply": "The server renewal is due in 7 days."}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(state["status"])
            self.end_headers()
            reply = {"choices": [{"message": {"content": state["reply"]}}]}
            self.wfile.write(json.dumps(reply).encode())

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{server.server_port}"
    yield state
    server.shutdown()


@pytest.mark.asyncio
async def test_supplied_data_only_and_actions_trace_to_it():
    briefing = await BriefingEngine().generate(BriefingRequest(data=DATA))
    assert briefing.data_source == "supplied" and not briefing.important_emails and not briefing.kpis
    assert [a.title for a in briefing.suggested_actions] == ["Assign an owner: Server renewal"]


@pytest.mark.asyncio
async def test_production_without_data_invents_nothing(monkeypatch):
    monkeypatch.setattr(get_settings(), "sample_data", False)
    briefing = await BriefingEngine().generate(BriefingRequest())
    assert briefing.data_source == "none"
    assert not briefing.risks and not briefing.kpis and not briefing.suggested_actions


@pytest.mark.asyncio
async def test_model_summary_is_used(router):
    briefing = await BriefingEngine().generate(BriefingRequest(data=DATA))
    await model_summary.apply(briefing, router["url"], "k", 5)
    assert briefing.summary_source == "model" and briefing.executive_summary == router["reply"]
    assert router["body"]["router"]["sensitive"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("status,reply", [(503, "x"), (200, "Revenue rose 45%."), (200, "")])
async def test_bad_or_missing_model_output_keeps_rules(router, status, reply):
    router["status"], router["reply"] = status, reply
    briefing = await BriefingEngine().generate(BriefingRequest(data=DATA))
    before = briefing.executive_summary
    await model_summary.apply(briefing, router["url"], "k", 5)
    assert briefing.executive_summary == before and briefing.summary_source == "rules"
