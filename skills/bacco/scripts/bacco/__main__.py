"""Local research planning, evidence auditing, and transparent comparison reports."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import sys
from urllib.parse import quote_plus, urlparse

WEIGHTS = {"quality": .30, "reviews": .20, "value": .20,
           "fit": .15, "character": .10, "logistics": .05}
FACTS = ("google_rating", "review_count", "price_eur", "menu_url", "opening_status",
         "address", "distance_km", "table_availability", "promotion")
OPENING = {"unknown", "published_open", "confirmed_open", "closed"}
# Review platforms in priority order: Google Maps first, then cross-checks.
PLATFORMS = {"google_maps": 5, "thefork": 10, "tripadvisor": 5}
PLATFORM_LABELS = {"google_maps": "Google Maps", "thefork": "TheFork", "tripadvisor": "Tripadvisor"}
COVERAGE_STATUS = {"read", "not_listed", "blocked", "not_checked"}
SORTS = {"newest", "most_relevant", "lowest", "highest", "mixed", "unknown"}
# How a source was consulted. Search snippets are never direct access.
METHODS = {"browser", "user_screenshot", "fetch", "web_search", "manual"}
DIRECT_METHODS = {"browser", "user_screenshot", "fetch", "manual"}
SUMMARY_MAX = 300

def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("date must be ISO 8601 strings with a timezone")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("dates require an explicit timezone")
    return dt

def weburl(value):
    if not isinstance(value, str):
        return False
    try:
        p = urlparse(value)
        return p.scheme in {"https", "http"} and bool(p.hostname) and not p.username and not p.password
    except ValueError:
        return False

def number(value, low, high=float("inf")):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high

def day(value):
    """Parse a YYYY-MM-DD review date; return None if invalid."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None

def valid_refs(refs, ids):
    return isinstance(refs, list) and bool(refs) and all(isinstance(x, str) and x in ids for x in refs)

def audit_reviews(r, rid, source_by_id, errors):
    """Validate per-platform review coverage and paraphrased review samples."""
    ids = set(source_by_id)
    coverage = r.get("review_coverage", {})
    if not isinstance(coverage, dict):
        errors.append(f"restaurant {rid}: review_coverage must be an object"); coverage = {}
    for platform, entry in coverage.items():
        where = f"restaurant {rid}: review_coverage.{platform}"
        if platform not in PLATFORMS:
            errors.append(f"{where}: unknown platform (use {', '.join(PLATFORMS)})"); continue
        if not isinstance(entry, dict):
            errors.append(f"{where}: expected object"); continue
        status = entry.get("status")
        if status not in COVERAGE_STATUS:
            errors.append(f"{where}: status must be one of {', '.join(sorted(COVERAGE_STATUS))}"); continue
        refs = entry.get("sources")
        if status != "not_checked":
            if not valid_refs(refs, ids):
                errors.append(f"{where}: {status} needs valid sources documenting the attempt")
                refs = []
        if status == "read":
            wanted = "google_maps" if platform == "google_maps" else "review_platform"
            if not any(source_by_id[x].get("kind") == wanted and source_by_id[x].get("access") == "direct" for x in refs or []):
                errors.append(f"{where}: read requires a direct source of kind {wanted}")
            n = entry.get("read_count")
            if type(n) is not int or n < 1:
                errors.append(f"{where}: read_count must be a positive integer")
                n = None
            if entry.get("sort") not in SORTS:
                errors.append(f"{where}: sort must be one of {', '.join(sorted(SORTS))}")
            neg = entry.get("negative_read")
            if neg is not None and (type(neg) is not int or neg < 0 or (n is not None and neg > n)):
                errors.append(f"{where}: negative_read must be an integer between 0 and read_count")
            newest, oldest = entry.get("newest_date"), entry.get("oldest_date")
            for key, value in (("newest_date", newest), ("oldest_date", oldest)):
                if value is not None and day(value) is None:
                    errors.append(f"{where}: {key} must be YYYY-MM-DD or null")
            if day(newest) and day(oldest) and day(oldest) > day(newest):
                errors.append(f"{where}: oldest_date is after newest_date")
        if platform == "google_maps":
            if entry.get("rating") is not None or entry.get("review_count") is not None:
                errors.append(f"{where}: put Google rating/count in google_rating and review_count")
        else:
            if entry.get("rating") is not None and not number(entry["rating"], 0, PLATFORMS[platform]):
                errors.append(f"{where}: rating must be between 0 and {PLATFORMS[platform]}")
            if entry.get("review_count") is not None and (type(entry["review_count"]) is not int or entry["review_count"] < 0):
                errors.append(f"{where}: review_count must be a nonnegative integer")
            if (entry.get("rating") is not None or entry.get("review_count") is not None) and status != "read":
                errors.append(f"{where}: rating/review_count require status read")
    samples = r.get("review_samples", [])
    if not isinstance(samples, list):
        errors.append(f"restaurant {rid}: review_samples must be a list"); samples = []
    per_platform = {}
    for i, s in enumerate(samples):
        where = f"restaurant {rid}: review_samples[{i}]"
        if not isinstance(s, dict):
            errors.append(f"{where}: expected object"); continue
        platform = s.get("platform")
        if platform not in PLATFORMS:
            errors.append(f"{where}: unknown platform"); continue
        per_platform[platform] = per_platform.get(platform, 0) + 1
        summary = s.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            errors.append(f"{where}: summary required (paraphrase, do not copy)")
        elif len(summary) > SUMMARY_MAX:
            errors.append(f"{where}: summary over {SUMMARY_MAX} characters; paraphrase instead of copying")
        if s.get("source") not in ids:
            errors.append(f"{where}: source must be a known source id")
        if s.get("date") is not None and day(s["date"]) is None:
            errors.append(f"{where}: date must be YYYY-MM-DD or null")
        if s.get("rating") is not None and not number(s["rating"], 0, PLATFORMS[platform]):
            errors.append(f"{where}: rating must be between 0 and {PLATFORMS[platform]}")
    for platform, count in per_platform.items():
        entry = coverage.get(platform) if isinstance(coverage.get(platform), dict) else {}
        if entry.get("status") != "read":
            errors.append(f"restaurant {rid}: review samples for {platform} without review_coverage status read")
        elif type(entry.get("read_count")) is int and count > entry["read_count"]:
            errors.append(f"restaurant {rid}: more {platform} samples than read_count")
    return coverage

def review_warnings(r, rid, coverage):
    """Flag weak review evidence for candidates still in contention."""
    out = []
    google = coverage.get("google_maps") if isinstance(coverage.get("google_maps"), dict) else {}
    if google.get("status") != "read":
        out.append(f"restaurant {rid}: Google Maps reviews not read directly; review evidence is weak")
        if "reviews" in (r.get("scores") or {}):
            out.append(f"restaurant {rid}: reviews score assigned without direct Google Maps review reading")
    else:
        if google.get("sort") not in {"newest", "mixed"}:
            out.append(f"restaurant {rid}: recent Google reviews not checked (sort: {google.get('sort')})")
        if not google.get("negative_read"):
            out.append(f"restaurant {rid}: no negative Google reviews inspected")
    for platform in ("thefork", "tripadvisor"):
        entry = coverage.get(platform) if isinstance(coverage.get(platform), dict) else {}
        if entry.get("status") in (None, "not_checked"):
            out.append(f"restaurant {rid}: {PLATFORM_LABELS[platform]} cross-check not recorded")
    return out

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def write_new(path, data):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

def audit(data, now=None):
    """Check internal consistency and provenance, not the truth of websites."""
    errors, warnings = [], []
    now = now or datetime.now(timezone.utc)
    if not isinstance(data, dict):
        return ["Root must be an object"], []
    if data.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    req = data.get("request", {})
    if not isinstance(req, dict):
        errors.append("request must be an object"); req = {}
    if not isinstance(req.get("area"), str) or not req.get("area", "").strip():
        errors.append("request.area is required")
    cuisines = req.get("cuisines")
    if not isinstance(cuisines, list) or not cuisines or any(not isinstance(x, str) or not x.strip() for x in cuisines):
        errors.append("request.cuisines must be a nonempty list of strings")
    try:
        timestamp(req.get("when"))
    except (ValueError, TypeError):
        errors.append("request.when requires ISO datetime with timezone")
    for key in ("budget_eur", "radius_km"):
        if req.get(key) is not None and not number(req[key], 0):
            errors.append(f"request.{key} must be nonnegative or null")
    sources = data.get("sources", [])
    if not isinstance(sources, list):
        errors.append("sources must be a list"); sources = []
    ids, source_dates, source_by_id = set(), {}, {}
    for i, s in enumerate(sources):
        if not isinstance(s, dict):
            errors.append(f"source {i}: expected object"); continue
        sid = s.get("id")
        if not isinstance(sid, str) or not sid or sid in ids:
            errors.append(f"source {i}: missing/duplicate id"); continue
        ids.add(sid); source_by_id[sid] = s
        method = s.get("method")
        if method is not None and method not in METHODS:
            errors.append(f"source {sid}: method must be one of {', '.join(sorted(METHODS))}")
        if s.get("access") == "direct" and method is not None and method not in DIRECT_METHODS:
            errors.append(f"source {sid}: {method} results are indirect access, not direct")
        if s.get("kind") == "google_maps" and s.get("access") == "direct" and method is None:
            warnings.append(f"source {sid}: direct Google Maps access without method; record browser or user_screenshot")
        if not weburl(s.get("url")):
            errors.append(f"source {sid}: use a public http(s) URL without credentials")
        if s.get("access") not in {"direct", "indirect"}:
            errors.append(f"source {sid}: access must be direct or indirect")
        if s.get("kind") not in {"google_maps", "official", "menu", "review_platform", "press", "community"}:
            errors.append(f"source {sid}: invalid kind")
        try:
            dt = timestamp(s.get("checked_at")); source_dates[sid] = dt
            if dt > now:
                errors.append(f"source {sid}: checked_at is in the future")
            elif (now-dt).days > 30:
                warnings.append(f"source {sid}: checked over 30 days ago; recheck time-sensitive facts")
        except (ValueError, TypeError):
            errors.append(f"source {sid}: checked_at requires ISO datetime with timezone")
    restaurants = data.get("restaurants", [])
    if not isinstance(restaurants, list):
        errors.append("restaurants must be a list"); restaurants = []
    known_ids, seen_places = set(), set()
    for i, r in enumerate(restaurants):
        if not isinstance(r, dict):
            errors.append(f"restaurant {i}: expected object"); continue
        rid = r.get("id")
        if not isinstance(rid, str) or not rid or rid in known_ids:
            errors.append(f"restaurant {i}: missing/duplicate id")
        known_ids.add(str(rid))
        name = r.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"restaurant {rid}: name required")
        evidence = r.get("evidence", {})
        if not isinstance(evidence, dict):
            errors.append(f"restaurant {rid}: evidence must be an object"); evidence = {}
        for field, refs in evidence.items():
            if not isinstance(refs, list) or not refs or any(not isinstance(x, str) or x not in ids for x in refs):
                errors.append(f"restaurant {rid}: invalid evidence for {field}")
        for field in FACTS:
            if r.get(field) is not None and not evidence.get(field):
                errors.append(f"restaurant {rid}: {field} needs evidence or null")
        for field, lo, hi in (("google_rating", 0, 5), ("price_eur", 0, float("inf")), ("distance_km", 0, float("inf"))):
            if r.get(field) is not None and not number(r[field], lo, hi):
                errors.append(f"restaurant {rid}: invalid {field}")
        if r.get("review_count") is not None and (type(r["review_count"]) is not int or r["review_count"] < 0):
            errors.append(f"restaurant {rid}: review_count must be a nonnegative integer")
        if (r.get("google_rating") is None) != (r.get("review_count") is None):
            warnings.append(f"restaurant {rid}: Google rating/count pair is incomplete")
        for field in ("menu_url", "maps_url"):
            if r.get(field) is not None and not weburl(r[field]):
                errors.append(f"restaurant {rid}: invalid {field}")
        if r.get("maps_access", "unavailable") not in {"direct", "indirect", "unavailable"}:
            errors.append(f"restaurant {rid}: invalid maps_access")
        if r.get("maps_access") == "direct" and not any(
                source_by_id.get(x, {}).get("kind") == "google_maps" and source_by_id.get(x, {}).get("access") == "direct"
                for x in evidence.get("maps_access") or []):
            errors.append(f"restaurant {rid}: maps_access direct needs evidence.maps_access citing a direct google_maps source")
        if r.get("maps_place_id") is not None and (not isinstance(r["maps_place_id"], str) or not r["maps_place_id"].strip()):
            errors.append(f"restaurant {rid}: maps_place_id must be a nonempty string or null")
        coverage = audit_reviews(r, rid, source_by_id, errors)
        try:
            in_contention = not eligibility(r, req)
        except TypeError:  # malformed numbers are already reported above
            in_contention = True
        if in_contention:
            warnings.extend(review_warnings(r, rid, coverage))
        if r.get("opening_status") is not None and r["opening_status"] not in OPENING:
            errors.append(f"restaurant {rid}: invalid opening_status")
        if r.get("opening_status") in {"published_open", "confirmed_open", "closed"} and r.get("opening_for") != req.get("when"):
            errors.append(f"restaurant {rid}: opening_for must match the requested datetime")
        for flag in ("cuisine_match", "area_match", "required_feature_verified"):
            if r.get(flag) is not None and type(r[flag]) is not bool:
                errors.append(f"restaurant {rid}: {flag} must be true, false, or null")
            if r.get(flag) is not None and not evidence.get(flag):
                errors.append(f"restaurant {rid}: {flag} needs evidence")
        scores = r.get("scores", {})
        if not isinstance(scores, dict):
            errors.append(f"restaurant {rid}: scores must be an object"); scores = {}
        for key, item in scores.items():
            if key not in WEIGHTS or not isinstance(item, dict):
                errors.append(f"restaurant {rid}: invalid score {key}"); continue
            if not number(item.get("value"), 1, 10):
                errors.append(f"restaurant {rid}: score {key} must be 1..10")
            if not isinstance(item.get("reason"), str) or not item.get("reason", "").strip():
                errors.append(f"restaurant {rid}: score {key} needs a reason")
            refs = item.get("sources", [])
            if not isinstance(refs, list) or not refs or any(not isinstance(x, str) or x not in ids for x in refs):
                errors.append(f"restaurant {rid}: score {key} needs valid sources")
        if set(scores) != set(WEIGHTS):
            warnings.append(f"restaurant {rid}: incomplete scores; no numerical BACCO score")
        place_id = r.get("maps_place_id") if isinstance(r.get("maps_place_id"), str) else None
        maps_url = r.get("maps_url") if isinstance(r.get("maps_url"), str) else None
        identity = place_id or maps_url or (str(name).casefold(), str(r.get("address", "")).casefold())
        if identity in seen_places:
            errors.append(f"restaurant {rid}: probable duplicate place")
        seen_places.add(identity)
    if not sources and restaurants:
        warnings.append("No sources: this is an unverified candidate list, not a recommendation")
    discovery = data.get("discovery", {})
    if not isinstance(discovery, dict):
        errors.append("discovery must be an object"); discovery = {}
    if not discovery.get("queries_run"):
        warnings.append("Discovery queries not recorded; do not claim broad coverage")
    if not discovery.get("microzones_checked"):
        warnings.append("Microzone coverage not documented")
    if data.get("demo"):
        warnings.append("DEMO: all example restaurants and data are fictional")
    return errors, warnings

def eligibility(r, req):
    reasons = []
    for flag, label in (("area_match", "outside area"), ("cuisine_match", "cuisine mismatch")):
        if r.get(flag) is False:
            reasons.append(label)
    if req.get("required_feature") and r.get("required_feature_verified") is not True:
        reasons.append("required feature unverified")
    if r.get("opening_status") == "closed":
        reasons.append("closed for requested time")
    if req.get("radius_km") is not None and r.get("distance_km") is not None and r["distance_km"] > req["radius_km"]:
        reasons.append("outside radius")
    if req.get("budget_eur") is not None and r.get("price_eur") is not None and r["price_eur"] > req["budget_eur"]:
        reasons.append("over budget")
    return reasons

def score(r):
    s = r.get("scores", {})
    if set(s) != set(WEIGHTS):
        return None
    return sum(s[k]["value"]*w for k, w in WEIGHTS.items())

def clean(value):
    return str(value).replace("\n", " ").replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")

STATUS_LABELS = {"not_listed": "non presente", "blocked": "accesso bloccato", "not_checked": "non controllato"}
SORT_LABELS = {"newest": "più recenti", "most_relevant": "più pertinenti", "lowest": "voto più basso",
               "highest": "voto più alto", "mixed": "ordinamenti misti", "unknown": "ordinamento non noto"}

def coverage_entry(r, platform):
    coverage = r.get("review_coverage") or {}
    entry = coverage.get(platform)
    return entry if isinstance(entry, dict) else {}

def platform_cell(r, platform):
    entry = coverage_entry(r, platform)
    status = entry.get("status", "not_checked")
    if status != "read":
        return STATUS_LABELS[status]
    if entry.get("rating") is None:
        return "letto, voto n/d"
    count = entry.get("review_count")
    return f"{entry['rating']:g}/{PLATFORMS[platform]} — {count if count is not None else 'n/d'}"

def review_lines(r):
    lines = ["Copertura recensioni:"]
    for platform, label in PLATFORM_LABELS.items():
        entry = coverage_entry(r, platform)
        status = entry.get("status", "not_checked")
        if status != "read":
            lines.append(f"- {label}: {STATUS_LABELS[status]}.")
            continue
        detail = f"{entry['read_count']} lette ({SORT_LABELS.get(entry.get('sort'), 'ordinamento non noto')}"
        if entry.get("negative_read") is not None:
            detail += f", {entry['negative_read']} negativ{'a' if entry['negative_read'] == 1 else 'e'}"
        if entry.get("oldest_date") or entry.get("newest_date"):
            detail += f", dal {entry.get('oldest_date') or '?'} al {entry.get('newest_date') or '?'}"
        lines.append(f"- {label}: {detail}) — fonti: {', '.join(entry.get('sources', []))}.")
    samples = r.get("review_samples") or []
    if samples:
        lines.append("Testimonianze dei recensori (parafrasi, non fatti verificati):")
        for s in samples:
            meta = [PLATFORM_LABELS[s["platform"]], s.get("date") or "data n/d"]
            if s.get("rating") is not None:
                meta.append(f"{s['rating']:g}/{PLATFORMS[s['platform']]}")
            lines.append(f"- [{', '.join(meta)}] {clean(s['summary'])} (fonte: {clean(s['source'])})")
    return lines

def render(data, warnings):
    req = data["request"]
    out = ["# BACCO — confronto delle evidenze", ""]
    if data.get("demo"):
        out += ["**DEMO FITTIZIA — non usare per scegliere un ristorante reale.**", ""]
    out += [f"Zona: {clean(req['area'])}. Data/ora richiesta: {clean(req['when'])}.",
            "Questo report usa soltanto i dati forniti: non esegue ricerche online né conferma prenotazioni.",
            "I punteggi sono valutazioni soggettive del ricercatore, non misure ufficiali della qualità.", ""]
    eligible, excluded = [], []
    for r in data["restaurants"]:
        reasons = eligibility(r, req)
        (excluded if reasons else eligible).append((r, reasons))
    eligible.sort(key=lambda pair: score(pair[0]) if score(pair[0]) is not None else -1, reverse=True)
    out += ["## Candidati da confrontare", "",
            "| Locale | Google Maps | TheFork | Tripadvisor | Prezzo indicativo | Apertura | BACCO |",
            "|---|---|---|---|---|---|---|"]
    for r, _ in eligible:
        google = "non verificato" if r.get("google_rating") is None else f"{r['google_rating']}/5 — {r.get('review_count', 'n/d')}"
        s = score(r)
        rating = "non assegnato" if s is None else f"{round(s*2)/2:g}/10, indicativo"
        out.append(f"| {clean(r['name'])} | {google} | {platform_cell(r, 'thefork')} | {platform_cell(r, 'tripadvisor')} | "
                   f"{r.get('price_eur') if r.get('price_eur') is not None else 'non verificato'} | {clean(r.get('opening_status') or 'unknown')} | {rating} |")
    for r, _ in eligible:
        out += ["", f"### {clean(r['name'])}", f"Accesso Maps dichiarato: {clean(r.get('maps_access', 'unavailable'))}."]
        out += review_lines(r)
        for field in ("area_match", "cuisine_match"):
            if r.get(field) is not True:
                out.append(f"Da confermare: {field}.")
        if r.get("opening_status") in (None, "unknown"):
            out.append("Apertura non verificata: non interpretare la presenza in elenco come locale aperto.")
        elif r.get("opening_status") == "published_open":
            out.append("Apertura secondo orari pubblicati, non confermata direttamente.")
        if r.get("table_availability") is None:
            out.append("Disponibilità tavoli non verificata.")
        if r.get("price_eur") is None:
            out.append("Budget da verificare prima della scelta.")
        if r.get("notes"):
            out.append("Osservazioni attribuite al ricercatore: " + clean(r["notes"]))
        for key, item in r.get("scores", {}).items():
            out.append(f"- {key}: {item['value']}/10 — {clean(item['reason'])} (fonti: {', '.join(item['sources'])})")
        refs = sorted({s for ss in r.get("evidence", {}).values() for s in ss} |
                      {s for item in r.get("scores", {}).values() for s in item.get("sources", [])} |
                      {s for e in (r.get("review_coverage") or {}).values() for s in e.get("sources") or []} |
                      {s["source"] for s in r.get("review_samples") or []})
        out.append("Fonti associate: " + (", ".join(refs) or "nessuna"))
    out += ["", "## Esclusi dai vincoli", ""]
    out += [f"- {clean(r['name'])}: {', '.join(reasons)}." for r, reasons in excluded] or ["Nessuno."]
    out += ["", "## Limiti e verifiche mancanti", ""]
    out += ["- " + clean(w) for w in warnings] or ["Nessun avviso automatico; la verità delle fonti richiede comunque controllo umano."]
    out += ["", "## Fonti", ""]
    for s in data["sources"]:
        method = f" via {clean(s['method'])}" if s.get("method") else ""
        out.append(f"- {clean(s['id'])}: {s['url']} — {clean(s['kind'])}, accesso {clean(s['access'])}{method}, consultata {clean(s['checked_at'])}")
    return "\n".join(out)+"\n"

def discovery_plan(data):
    r = data["request"]
    zones = r.get("microzones") or [r["area"]]
    terms = r.get("search_terms") or r["cuisines"]
    lines = ["# Piano di scoperta BACCO", "", "Piano proposto: le ricerche NON sono ancora state eseguite.",
             "Modalità gratuita: browser in sola lettura (vedi docs/browser-research.md), nessuna API a pagamento.", "",
             "## 1. Scoperta su Google Maps (fonte principale)", ""]
    for z in zones:
        for term in terms:
            lines.append(f"- Cercare su Google Maps: {clean(term)} — {clean(z)}")
    lines += ["", "Verificare anche locali storici e nuove aperture pertinenti; integrare i suggerimenti senza limitarvisi.",
              "Registrare query realmente eseguite, zone controllate, fonti e limiti di accesso.",
              "Esplorare indicativamente 15–25 candidati nelle aree dense se le fonti lo consentono; non inventare né riempire quote.",
              "", "## 2. Scheda Maps di ogni candidato promettente", "",
              "- Orari del giorno richiesto (inclusi avvisi di orari speciali), voto e numero recensioni.",
              "- Recensioni ordinate per più recenti, poi un controllo di quelle con voto più basso.",
              "- Foto dei clienti e foto del menu, se visibili; registrare date e numero di recensioni lette.",
              "", "## 3. Controlli incrociati sulla shortlist", "",
              "- TheFork: voto /10, recensioni recenti, promozioni valide per la data e relative condizioni. Non prenotare.",
              "- Tripadvisor: voto, recensioni recenti, segnali discordanti rispetto a Maps.",
              "- Se una piattaforma chiede login o CAPTCHA, fermarsi e registrare status blocked.",
              "", "## 4. Verifica finale", "",
              "Verificare menu, prezzi, orari della data richiesta e vincoli prima del confronto."]
    return "\n".join(lines)+"\n"

# Travel modes: (km/h, detour range over the straight line). Calibrated on Rome, Nov 2026:
# walk 1.3-1.9 (river crossings); car 1.3-1.7 at ~20 km/h city average (Maps: 2.2 km -> 7 min, 10 km -> 32 min).
MODES = {"walk": (4.8, (1.3, 1.9)), "car": (20.0, (1.3, 1.7))}
PRIOR_RATING, PRIOR_WEIGHT = 4.4, 600   # Bayesian shrinkage; 600 won the Nov 2026 backtest (kebab + carbonara)
MASS_REVIEWS = 15000                # very high volume: tourist magnet, popularity is not quality
PROFILES_PATH = Path(__file__).resolve().parents[2] / "references" / "profiles.json"

def load_profiles():
    try:
        data = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    except OSError:
        data = {}
    data.pop("_doc", None)
    data.setdefault("generic", {"dishes": [], "synonyms": [], "keep": [], "exclude": [], "kw": {}})
    return data

def resolve_profile(dish, name=None):
    """Return (profile name, profile dict) for a dish such as 'carbonara' or 'tiramisù'."""
    profiles, d = load_profiles(), dish.casefold().strip()
    if name:
        if name not in profiles:
            raise ValueError(f"unknown profile {name}; available: {', '.join(sorted(profiles))}")
        return name, profiles[name]
    if d in profiles:
        return d, profiles[d]
    for key, prof in profiles.items():
        if any(d == x.casefold() or x.casefold() in d.split() for x in prof.get("dishes", [])):
            return key, prof
    return "generic", profiles["generic"]

def plain(text):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))

def dish_terms(dish, prof):
    """Words that count as 'this dish' in cards and reviews. Profile synonyms apply only when
    the dish is one of them (kebab -> shawarma, döner); a specific dish keeps its own spelling
    variants (tiramisù -> tiramisu) so that a generic word like 'dolci' does not match everything."""
    d = dish.casefold().strip()
    syn = prof.get("synonyms", [])
    terms = list(syn) if any(d == s.casefold() or d == plain(s.casefold()) for s in syn) else []
    terms += [plain(dish)]
    out = []
    for s in terms:
        if s.casefold() != d and s.casefold() not in (x.casefold() for x in out):
            out.append(s)
    return out

def profile_js(dish, prof):
    syn = dish_terms(dish, prof)
    return "B.use(" + json.dumps({"dish": dish, "synonyms": syn, "keep": prof.get("keep", []), "kw": prof.get("kw", {})}, ensure_ascii=False) + ")"

def haversine_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 12742 * math.asin(math.sqrt(h))

def parse_rows(text):
    """Parse B.dump rows: name|rating|reviews|price|lat|lng|category|dishInCard|idTail[|closed]."""
    seen, out = set(), []
    for line in text.splitlines():
        f = [x.strip() for x in line.split("|")]
        if len(f) < 9:
            continue
        name, rating, count, price, lat, lng, cat, dish, idt = f[:9]
        try:
            row = {"name": name, "rating": float(rating), "count": int(count), "price": price,
                   "pos": (float(lat), float(lng)), "cat": cat, "dish": dish == "1", "id": idt,
                   "closed": len(f) > 9 and f[9].casefold().startswith("closed")}
        except ValueError:
            continue
        if idt in seen:
            continue
        seen.add(idt); out.append(row)
    return out

def rank_rows(rows, origin, max_min, boost=(), exclude=(), mode="walk", max_km=None,
              boost_w=0.5, mass_w=0.2, prior_weight=PRIOR_WEIGHT, drop_closed=True, press_first=True):
    """Score and filter rows; returns (ranked rows, drop counts). A shortlist aid, not a verdict."""
    kmh, (lo, hi) = MODES[mode]
    boost = [b.casefold() for b in boost if b]
    exclude = [e.casefold() for e in exclude if e]
    kept, dropped = [], {"far": 0, "excluded": 0, "closed": 0}
    for r in rows:
        if drop_closed and r.get("closed"):
            dropped["closed"] += 1; continue
        km = haversine_km(origin, r["pos"])
        base = km / kmh * 60
        mins, worst = base * lo, base * hi
        if mins > max_min or (max_km is not None and km > max_km):
            dropped["far"] += 1; continue
        if any(e in r["cat"].casefold() for e in exclude):
            dropped["excluded"] += 1; continue
        adj = (r["count"]*r["rating"] + prior_weight*PRIOR_RATING) / (r["count"] + prior_weight)
        flags, score = [], adj
        if any(b in r["name"].casefold() for b in boost):
            score += boost_w; flags.append("press")
        if r["count"] >= MASS_REVIEWS:
            score -= mass_w; flags.append("mass")
        if worst > max_min:
            flags.append("verify-time")
        if not r["dish"]:
            flags.append("dish?")
        kept.append({**r, "km": km, "mins": f"{mins:.0f}-{worst:.0f}", "adj": adj, "score": score, "flags": flags})
    # Press-cited places are verified first (SKILL step 4), then the best adjusted ratings.
    kept.sort(key=lambda r: ((press_first and "press" in r["flags"]), r["score"]), reverse=True)
    return kept, dropped

def triage(rows, origin, max_min, boost=(), exclude=(), top=12, mode="walk", max_km=None, **kw):
    kept, dropped = rank_rows(rows, origin, max_min, boost, exclude, mode, max_km, **kw)
    lines = [f"seen={len(rows)} in_range={len(kept)} far={dropped['far']} excluded={dropped['excluded']} closed={dropped['closed']}",
             f"rank|name|rating(count)|adj|{mode}_min_est|price|flags"]
    shown = kept[:top]
    for i, r in enumerate(shown, 1):
        lines.append(f"{i}|{r['name']}|{r['rating']}({r['count']})|{r['adj']:.2f}|{r['mins']}|{r['price']}|{','.join(r['flags'])}")
    kmh, (lo, hi) = MODES[mode]
    lines.append(f"{mode}_min_est = straight line x{lo}-{hi} at {kmh:g} km/h; press +{kw.get('boost_w', 0.5)}, mass -{kw.get('mass_w', 0.2)}. Verify finalists with Maps directions.")
    return "\n".join(lines) + "\n"

# --- ledger: build the compact research file from a short text spec -------------------------
COVERAGE_WORDS = {"blocked", "not_listed", "not_checked"}

def parse_spec(text):
    """Spec lines: `key: value`; repeatable keys query/zone/limit/press/place/sample.
    place: id | name | maps query | address | rating | count | km | minutes or closed | google | tripadvisor | notes
    google: `read <sort> <n> <negative>` or blocked/not_checked. tripadvisor: read-free status (blocked/not_listed/not_checked)."""
    spec = {"query": [], "zone": [], "limit": [], "press": [], "place": [], "sample": []}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = (x.strip() for x in line.split(":", 1))
        key = key.casefold()
        if key in spec and isinstance(spec[key], list):
            spec[key].append(value)
        else:
            spec[key] = value
    return spec

def opt_number(value, cast=float):
    value = value.strip()
    return None if value in ("", "?", "-", "n/d", "null") else cast(value.replace(",", "."))

def build_ledger(spec, now=None):
    now = (now or datetime.now().astimezone()).replace(microsecond=0)
    checked = (now - timedelta(minutes=1)).isoformat()
    when = spec.get("when") or now.isoformat()
    max_min = opt_number(spec.get("max_min", ""))
    mode = spec.get("mode", "walk")
    label = {"car": "in auto", "walk": "a piedi"}.get(mode, mode)
    def source(sid, url, kind, access="direct", method="browser"):
        return {"id": sid, "url": url, "kind": kind, "access": access, "method": method, "checked_at": checked}
    sources = [source(f"press-{i}", url.split()[0], "press", "indirect", "web_search") for i, url in enumerate(spec["press"], 1)]
    restaurants, by_id = [], {}
    for line in spec["place"]:
        f = [x.strip() for x in line.split("|")]
        if len(f) < 10:
            raise ValueError(f"place needs 10-11 fields: {line}")
        rid, name, query, address, rating, count, km, minutes, google, ta = f[:10]
        notes = f[10] if len(f) > 10 else ""
        q = quote_plus(query) if " " in query else query
        maps_id, dir_id = f"maps-{rid}", f"dir-{rid}"
        sources.append(source(maps_id, f"https://www.google.com/maps/search/{q}", "google_maps"))
        evidence = {"maps_access": [maps_id], "address": [maps_id], "cuisine_match": [maps_id]}
        r = {"id": rid, "name": name, "maps_url": f"https://www.google.com/maps/search/{q}", "maps_access": "direct",
             "address": address or None, "google_rating": opt_number(rating), "review_count": opt_number(count, int),
             "distance_km": None, "price_eur": None, "opening_status": None, "area_match": None, "cuisine_match": True,
             "notes": notes, "evidence": evidence, "review_coverage": {}, "review_samples": [], "scores": {}}
        for key in ("google_rating", "review_count"):
            if r[key] is not None:
                evidence[key] = [maps_id]
        closed = minutes.casefold().startswith("closed")
        if closed:
            r["opening_status"], r["opening_for"] = "closed", when
            evidence["opening_status"] = [maps_id]
            r["notes"] = ("Chiuso su Maps. " + notes).strip()
        elif opt_number(minutes) is not None:
            sources.append(source(dir_id, f"https://www.google.com/maps/dir/{spec.get('origin_query', 'origin')}/{q}", "google_maps"))
            r["distance_km"] = opt_number(km)
            if r["distance_km"] is not None:
                evidence["distance_km"] = [dir_id]
            mins = opt_number(minutes)
            r["notes"] = (f"{mins:g} min {label} (Maps, {now:%d/%m %H:%M}). " + notes).strip()
            if max_min is not None:
                r["area_match"] = mins <= max_min
                evidence["area_match"] = [dir_id]
        g = google.split()
        if g and g[0] == "read":
            n, neg = (int(g[2]) if len(g) > 2 else 1), (int(g[3]) if len(g) > 3 else 0)
            r["review_coverage"]["google_maps"] = {"status": "read", "sort": g[1] if len(g) > 1 else "unknown", "read_count": n, "negative_read": neg, "sources": [maps_id]}
        elif g and g[0] in COVERAGE_WORDS:
            r["review_coverage"]["google_maps"] = {"status": g[0], "sources": [maps_id]} if g[0] != "not_checked" else {"status": "not_checked"}
        ta_status = (ta.split() or ["not_checked"])[0]
        if ta_status in ("blocked", "not_listed"):
            sources.append(source(f"ta-{rid}", f"https://www.tripadvisor.it/Search?q={q}", "review_platform"))
            r["review_coverage"]["tripadvisor"] = {"status": ta_status, "sources": [f"ta-{rid}"]}
            extra = ta[len(ta_status):].strip()
            if extra:
                r["notes"] = (r["notes"] + f" Tripadvisor (ricerca): {extra}.").strip()
        else:
            r["review_coverage"]["tripadvisor"] = {"status": "not_checked"}
        r["review_coverage"]["thefork"] = {"status": "not_checked"}
        restaurants.append(r); by_id[rid] = r
    for line in spec["sample"]:
        rid, rating, summary = (x.strip() for x in line.split("|", 2))
        r = by_id[rid]
        r["review_samples"].append({"platform": "google_maps", "date": None, "rating": opt_number(rating),
                                    "summary": summary[:SUMMARY_MAX], "source": f"maps-{rid}"})
    return {"schema_version": 1, "demo": False,
            "request": {"area": spec.get("area", ""), "cuisines": [spec.get("dish", "")], "when": when,
                        "budget_eur": opt_number(spec.get("budget", "")), "radius_km": None},
            "discovery": {"queries_run": spec["query"], "microzones_checked": spec["zone"], "limitations": spec["limit"]},
            "sources": sources, "restaurants": restaurants}

# --- backtest: replay saved discovery files offline -----------------------------------------
def matches(row_name, expected):
    a, b = row_name.casefold(), expected.casefold()
    return a.startswith(b[:18]) or b.startswith(a[:18])

def backtest(cases, base_dir=Path(".")):
    """For each parameter set, where do the finalists of past researches land in triage?"""
    grid = [{"press_first": pf, "boost_w": bw, "prior_weight": pw, "drop_closed": dc}
            for pf in (True, False) for bw in (0.0, 0.5) for pw in (100, 300, 600) for dc in (True, False)]
    lines, best = [], None
    for params in grid:
        worst_rank, ranks_txt = 0, []
        for case in cases:
            rows = parse_rows((base_dir / case["candidates"]).read_text(encoding="utf-8"))
            prof = resolve_profile(case.get("dish", ""), case.get("profile"))[1]
            kept, _ = rank_rows(rows, tuple(case["origin"]), case["max_min"], case.get("boost", ()),
                                case.get("exclude", prof.get("exclude", [])), case.get("mode", "walk"), case.get("max_km"), **params)
            ranks = []
            for exp in case["expected"]:
                pos = next((i for i, r in enumerate(kept, 1) if matches(r["name"], exp)), None)
                ranks.append(pos if pos is not None else 999)
            worst_rank = max(worst_rank, *ranks)
            ranks_txt.append(f"{case['name']}:{','.join('-' if x == 999 else str(x) for x in ranks)}")
        label = f"press_first={'y' if params['press_first'] else 'n'} boost={params['boost_w']:<3} prior={params['prior_weight']:<3} closed={'drop' if params['drop_closed'] else 'keep'}"
        lines.append(f"{label} worst_finalist_rank={'missing' if worst_rank == 999 else worst_rank:<7} {' '.join(ranks_txt)}")
        if best is None or worst_rank < best[0]:
            best = (worst_rank, label)
    lines.sort(key=lambda s: (int(s.split("worst_finalist_rank=")[1].split()[0]) if "missing" not in s else 999))
    lines.insert(0, "Lower worst_finalist_rank = fewer places to verify while keeping every past finalist.")
    lines.append(f"BEST: {best[1]} -> verify top {best[0]} to keep all finalists" if best and best[0] != 999 else "BEST: some finalists never appear; check expected names or discovery")
    return "\n".join(lines) + "\n"

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Create an empty private research file")
    init.add_argument("file")
    prof = sub.add_parser("profile", help="Print the B.use(...) line and triage exclusions for a dish")
    prof.add_argument("dish")
    prof.add_argument("--profile", help="force a profile name")
    tri = sub.add_parser("triage", help="Rank Maps discovery rows by travel time and shrunk rating (offline)")
    tri.add_argument("file", help="text file with B.dump rows")
    tri.add_argument("--origin", required=True, help="lat,lng")
    tri.add_argument("--max-min", type=float, required=True, help="max travel minutes")
    tri.add_argument("--mode", choices=sorted(MODES), default="walk")
    tri.add_argument("--max-km", type=float, help="optional straight-line cap")
    tri.add_argument("--dish", default="", help="dish; adds its profile's category exclusions")
    tri.add_argument("--boost", default="", help="comma-separated name fragments cited by expert press")
    tri.add_argument("--exclude", default="", help="extra comma-separated category fragments to drop")
    tri.add_argument("--top", type=int, default=12)
    led = sub.add_parser("ledger", help="Build a research ledger from a short text spec, then check it")
    led.add_argument("spec")
    led.add_argument("--out", required=True)
    bt = sub.add_parser("backtest", help="Replay saved discovery files: where do past finalists rank?")
    bt.add_argument("cases", help="JSON list of cases")
    for name in ("check", "plan", "report"):
        cmd = sub.add_parser(name)
        cmd.add_argument("file")
        if name in ("plan", "report"):
            cmd.add_argument("--out")
    args = p.parse_args(argv)
    try:
        if args.command == "profile":
            name, pr = resolve_profile(args.dish, args.profile)
            print(f"profile={name}")
            print(profile_js(args.dish, pr))
            print("triage --dish " + json.dumps(args.dish, ensure_ascii=False) + "  (excludes: " + (", ".join(pr.get("exclude", [])) or "none") + ")")
            return 0
        if args.command == "triage":
            lat, lng = (float(x) for x in args.origin.split(","))
            rows = parse_rows(Path(args.file).read_text(encoding="utf-8"))
            if not rows:
                print("ERROR: no valid rows", file=sys.stderr)
                return 2
            exclude = [e for e in args.exclude.split(",") if e]
            if args.dish:
                exclude += resolve_profile(args.dish)[1].get("exclude", [])
            print(triage(rows, (lat, lng), args.max_min, args.boost.split(","), exclude, args.top, args.mode, args.max_km), end="")
            return 0
        if args.command == "ledger":
            data = build_ledger(parse_spec(Path(args.spec).read_text(encoding="utf-8")))
            write_new(args.out, data)
            errors, warnings = audit(data)
            for e in errors:
                print("ERROR: " + e, file=sys.stderr)
            print(f"{'FAILED' if errors else 'OK'}: {args.out} — {len(data['restaurants'])} places, {len(warnings)} warnings")
            return 2 if errors else 0
        if args.command == "backtest":
            path = Path(args.cases)
            print(backtest(json.loads(path.read_text(encoding="utf-8")), path.parent), end="")
            return 0
        if args.command == "init":
            write_new(args.file, {"schema_version": 1, "request": {"area": "DA COMPILARE", "cuisines": ["DA COMPILARE"], "when": None, "budget_eur": None, "radius_km": None, "microzones": [], "search_terms": [], "required_feature": None}, "discovery": {"queries_run": [], "microzones_checked": [], "limitations": []}, "sources": [], "restaurants": []})
            print("Creato. Completa richiesta, fonti e candidati; nessuna ricerca online eseguita.")
            return 0
        data = read(args.file)
        errors, warnings = audit(data)
        if errors:
            for e in errors:
                print("ERROR: " + e, file=sys.stderr)
            return 2
        if args.command == "check":
            print(f"OK: {len(data['restaurants'])} candidati; controllata la coerenza dei dati, non la veridicità delle fonti.")
            for w in warnings:
                print("WARNING: " + w)
            return 0
        text = discovery_plan(data) if args.command == "plan" else render(data, warnings)
        if args.out:
            with Path(args.out).open("x", encoding="utf-8") as f:
                f.write(text)
        else:
            print(text, end="")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
