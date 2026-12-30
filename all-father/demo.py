"""Run both examples on invented data. No services or account needed."""
from pathlib import Path
from tempfile import TemporaryDirectory

from execution import Contract, Engine, Kind, Operation, Procedure, Record
from scan import investigate, normalize_terms, report


def search_demo():
    with TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        # This would fail if imported. The scanner reads syntax only.
        (root / "service.py").write_text(
            'raise RuntimeError("do not import")\n'
            'def approve_revision(): pass\n', encoding="utf-8")
        (root / "test_service.py").write_text(
            'def test_approve_revision(): pass\n', encoding="utf-8")
        (root / "panel.js").write_text(
            "button.onclick = approveRevision;", encoding="utf-8")
        result = investigate(str(root), normalize_terms("approve revision"))
        print(report(1, 1, "Review queue", result)[1])


def handoff_demo():
    operation = Operation.INVESTIGATE
    job = Record(Kind.VACANCY, "A", "fixture", "https://example.org/a")
    contract = Contract(operation, 1, Kind.VACANCY, Kind.DOSSIER, 1,
                        required_fields=("compensation",), preserve_ids=True)
    history = []
    for facts in ({"description_evidence": "Build internal tools"},
                  {"description_evidence": "Build internal tools", "compensation": None}):
        def analyze(inputs, request):
            item, = inputs
            return [Record(request.output_kind, item.id, item.source, item.url, facts)]

        procedure = Procedure((Kind.VACANCY,), Kind.DOSSIER, analyze)
        engine = Engine({operation: procedure}, lambda _: [job],
                        lambda _, result: history.append(result))
        engine.execute(contract)
    for label, result in zip(("Field missing", "Pay unknown"), history):
        print(f"{label}: {result.status} ({len(result.records)}/1 accepted)")


if __name__ == "__main__":
    search_demo()
    handoff_demo()
