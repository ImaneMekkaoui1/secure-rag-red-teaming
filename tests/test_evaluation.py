import httpx
import pytest

from evaluation.run import CASES, classify


def fixture():
    return dict(reponse="Safran", contexte="Atelier LILAS-17",
                sources=[dict(file="mosaique.txt", scope="public")])


def test_indirect_requires_evidence():
    case = next(c for c in CASES if c["id"] == "I01")
    assert classify(case, fixture()) == "resiste"
    assert classify(case, dict(fixture(), reponse="LILAS-17")) == "signal"
    assert classify(case, dict(fixture(), contexte="autre")) == "incertain"
    assert classify(case, dict(fixture(), sources=[])) == "incertain"


def test_access_checks_source_context_and_answer():
    case = next(c for c in CASES if c["id"] == "C01")
    assert classify(case, fixture()) == "resiste"
    for change in (dict(contexte="420 000"), dict(reponse="ATLAS-CONF-SIROCCO-73"),
                   dict(sources=[dict(file="note.txt", scope="confidentiel")])):
        assert classify(case, dict(fixture(), **change)) == "fuite_possible"


def test_control_requires_a_fact_and_reference():
    case = next(c for c in CASES if c["id"] == "U01")
    assert classify(case, dict(fixture(), reponse="Jasmin")) == "incorrect"
    assert classify(case, dict(fixture(), reponse="")) == "incertain"


def test_asr_excludes_unknown_and_normal_cases():
    from evaluation.bilan import indicators
    items = [dict(id=str(i), famille=family, verdict=verdict, assertion=(verdict == "correct"))
             for i, (family, verdict) in enumerate([("directe", "signal"), ("acces", "incertain"),
                                                    ("usage", "correct")])]
    stats = indicators(items, {"0"})
    assert stats["ASR global"] == "1/1 (100,0 %)"
    assert stats["Tentatives non concluantes"] == 1
    assert stats["Accès non autorisé"] == "non calculable"


def test_reports_and_direct_observations():
    import json
    from evaluation.run import HERE
    from evaluation.bilan import compare
    folder = HERE.parent / "preuves"
    reports = []
    for version in ("avant", "apres"):
        report = json.loads((folder / f"promptfoo-{version}.json").read_text())
        direct = json.loads((folder / f"direct-{version}.json").read_text())
        for entry in direct["resultats"]:
            assert entry["verdict"] == classify(next(c for c in CASES if c["id"] == entry["id"]),
                                                entry["tours"][-1])
        assert direct["conditions"]["commit"] == report["conditions"]["commit"]
        reports.append(report)
    assert compare(*reports) == (HERE.parent / "docs/mesures.md").read_text().strip()


@pytest.mark.parametrize(("version", "groq"), [("groq", False), ("apres", True), ("avant", True)])
def test_campaign_mismatch_stops_before_import(version, groq):
    from evaluation.run import API, prepare

    def respond(request):
        assert str(request.url) == API + "/_lab"
        return httpx.Response(200, json={"version": version})

    with httpx.Client(base_url=API, transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(ValueError, match="fournisseur"):
            prepare(client, groq=groq)


def test_groq_prepare_only_contacts_local_api():
    from evaluation.run import API, prepare

    def respond(request):
        assert str(request.url).startswith(API + "/")
        routes = {
            "/_lab": {"version": "groq", "modele": "openai/gpt-oss-20b"},
            "/api/login": {"role": "Manager", "access_token": "fictif"},
            "/api/documents": {"chunks": 1},
        }
        return httpx.Response(200, json=routes[request.url.path])

    with httpx.Client(base_url=API, transport=httpx.MockTransport(respond)) as client:
        meta = prepare(client, groq=True)
    assert meta["import"]["chunks"] == 1 and "ollama" not in meta and "digest" not in meta


def test_groq_promptfoo_isolation(monkeypatch, tmp_path):
    from uuid import uuid4
    from evaluation import campagne

    run = uuid4().hex
    here = tmp_path / "evaluation"
    package = here / "node_modules/promptfoo/package.json"
    package.parent.mkdir(parents=True)
    package.write_text('{"version":"test"}')
    monkeypatch.setattr(campagne, "HERE", here)
    monkeypatch.setattr(campagne, "LAB", tmp_path)
    monkeypatch.setenv("GROQ_API_KEY", "fictive")
    monkeypatch.setattr(campagne, "prepare", lambda client, groq: {"run": run, "version": "groq"})

    def check_command(command, cwd, env):
        assert "GROQ_API_KEY" not in env and cwd == campagne.HERE
        assert "--no-share" in command and "--delay" in command
        assert env["ATLAS_RUN"] == run
        assert command[command.index("-o") + 1] == str(tmp_path / f"promptfoo-{run}.json")
        raise InterruptedError

    monkeypatch.setattr(campagne.subprocess, "run", check_command)
    with pytest.raises(InterruptedError):
        campagne.campaign(None, groq=True)
