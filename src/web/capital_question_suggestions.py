"""Frågetyper och tillgängliga underlag för kapitalagentens olika vyer."""

from dataclasses import dataclass
from hashlib import sha256

from web.handler import settings


@dataclass(frozen=True)
class Question:
    topic: str
    text: str
    terms: str


STATUS = Question("status", "Vad säger driftstatusen om kapitalförvaltningen?", "driftstatus|radantal|registrera")
CASH = Question("cash", "Hur mycket fri kassa finns i portföljen?", "likviditet|likvida|kassa|köpkraft|pengar")
NAV = Question("nav", "Vad är portföljen värd och vad ingår i värdet?", "nav|portföljvärd|värd|värde")
RETURN = Question("return", "Vad drev periodens avkastning?", "avkast|twr|resultat|utveckling")
ALLOCATION = Question("allocation", "Hur är portföljen fördelad mellan aktier, räntor och kassa?",
                      "fördel|vikt|exponer|andel|ränte")
TRADES = Question("trades", "Vilka affärer bokades och när avvecklades de?",
                  "affär|order|avveckl|avslut|likviddag|likvider|sälj|sål|köp")
SOURCES = Question("sources", "Vilka källor kan du använda för rapportanalysen?", "källa|källor|källtäck|källversion")
WATCH = Question("watch", "Vad behöver följas upp i morgonbevakningen?", "följ|uppfölj|händels|bevak|nyhet")
VALUATION = Question("valuation", "Vad visar värderingen vid olika antaganden?", "värder|antagand|scenario|p/e|prognos")


DEMO_QUESTIONS = {
    "samtal": (SOURCES, WATCH, NAV, CASH, TRADES, VALUATION),
    "rapportanalys": (SOURCES, VALUATION),
    "bevakning": (
        WATCH,
        Question("sources", "Vilka källor täcks av bevakningen?", SOURCES.terms),
        Question("status", "När kördes bevakningen senast?", "kör|senast|paus|aktiv"),
    ),
    "order": (
        Question("trades", "Vilket läge är ordern i och när sker avvecklingen?", TRADES.terms),
        CASH,
        NAV,
    ),
}


def _scoped(request, actor_id, view, questions):
    config = settings(request)
    scope = sha256(f"{config.database}:{config.dataset_ref}:{actor_id}:{view}".encode()).hexdigest()[:24]
    return {"scope": f"kapital:{scope}", "questions": questions}


def demo(request, actor_id, view):
    view_type = view.split(":", 1)[0]
    return _scoped(request, actor_id, view_type, DEMO_QUESTIONS[view_type])


def lakebase_detail(request, actor_id, page):
    if page.kind == "holdings":
        questions = (Question("holdings", "Vilka innehav har portföljen vid periodslut?", "innehav|position|fond"),
                     ALLOCATION, CASH) if page.data["positions_available"] else ()
        if page.data["fund"]:
            questions = (Question("fund", "Hur stor är vikten för det valda innehavet?", "fond|vikt|andela"), *questions)
    else:
        questions = (Question("valuation", "Hur ändras P/E i nedscenariot?", VALUATION.terms),
                     Question("assumptions", "Vilken kurs och vilka vinstantaganden används?", "kurs|vinst|antag"),
                     Question("coverage", "Vilket bolagsunderlag har du tillgång till?", "underlag|rapport|käll")) if page.readings else ()
    return _scoped(request, actor_id, page.view.key, questions)


def lakebase(request, actor_id, counts, period):
    questions = [STATUS] if counts is not None else []
    if period is not None:
        questions.extend((NAV, CASH))
        if not period.opening:
            questions.append(TRADES)
        if period.analysis.return_pct is not None:
            questions.insert(0, RETURN)
        if period.analysis.allocation is not None:
            questions.append(ALLOCATION)
    return _scoped(request, actor_id, "kapitalöversikt", questions)
