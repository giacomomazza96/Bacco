"""Local research planning, evidence auditing, and transparent comparison reports."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
from urllib.parse import urlparse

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

WALK_FACTORS, WALK_KMH = (1.3, 1.9), 4.8  # detour range over straight line (calibrated on Rome, river crossings ~1.9)
PRIOR_RATING, PRIOR_WEIGHT = 4.4, 300   # Bayesian shrinkage: few reviews pull towards the prior
MASS_REVIEWS = 15000                # very high volume: tourist magnet, popularity is not quality

def haversine_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 12742 * math.asin(math.sqrt(h))

def parse_rows(text):
    """Parse B.list rows: name|rating|reviews|price|lat|lng|category|dishInCard|idTail."""
    seen, out = set(), []
    for line in text.splitlines():
        f = [x.strip() for x in line.split("|")]
        if len(f) < 9:
            continue
        name, rating, count, price, lat, lng, cat, dish, idt = f[:9]
        try:
            row = {"name": name, "rating": float(rating), "count": int(count), "price": price,
                   "pos": (float(lat), float(lng)), "cat": cat, "dish": dish == "1", "id": idt}
        except ValueError:
            continue
        if idt in seen:
            continue
        seen.add(idt); out.append(row)
    return out

def triage(rows, origin, max_min, boost=(), exclude=(), top=12):
    """Rank discovery rows cheaply; a shortlist aid, not a quality verdict."""
    boost = [b.casefold() for b in boost if b]
    exclude = [e.casefold() for e in exclude if e]
    kept, dropped = [], {"far": 0, "excluded": 0}
    for r in rows:
        base = haversine_km(origin, r["pos"]) / WALK_KMH * 60
        mins, worst = base * WALK_FACTORS[0], base * WALK_FACTORS[1]
        if mins > max_min:
            dropped["far"] += 1; continue
        if any(e in r["cat"].casefold() for e in exclude):
            dropped["excluded"] += 1; continue
        adj = (r["count"]*r["rating"] + PRIOR_WEIGHT*PRIOR_RATING) / (r["count"] + PRIOR_WEIGHT)
        flags = []
        score = adj
        if any(b in r["name"].casefold() for b in boost):
            score += 0.5; flags.append("press")
        if r["count"] >= MASS_REVIEWS:
            score -= 0.2; flags.append("mass")
        if worst > max_min:
            flags.append("verify-walk")
        if not r["dish"]:
            flags.append("dish?")
        kept.append({**r, "mins": f"{mins:.0f}-{worst:.0f}", "adj": adj, "score": score, "flags": flags})
    kept.sort(key=lambda r: r["score"], reverse=True)
    lines = [f"seen={len(rows)} in_range={len(kept)} far={dropped['far']} excluded={dropped['excluded']}",
             "rank|name|rating(count)|adj|walk_min_est|price|flags"]
    shown = kept[:top] + [r for r in kept[top:] if "press" in r["flags"]]
    for i, r in enumerate(shown, 1):
        lines.append(f"{i}|{r['name']}|{r['rating']}({r['count']})|{r['adj']:.2f}|{r['mins']}|{r['price']}|{','.join(r['flags'])}")
    lines.append("walk_min_est = straight line x1.3-1.9 at 4.8 km/h; press +0.5, mass -0.2. Verify finalists with Maps directions.")
    return "\n".join(lines) + "\n"

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Create an empty private research file")
    init.add_argument("file")
    tri = sub.add_parser("triage", help="Rank Maps discovery rows by walk time and shrunk rating (offline)")
    tri.add_argument("file", help="text file with B.list rows")
    tri.add_argument("--origin", required=True, help="lat,lng")
    tri.add_argument("--max-min", type=float, required=True, help="max walking minutes")
    tri.add_argument("--boost", default="", help="comma-separated name fragments cited by expert press")
    tri.add_argument("--exclude", default="", help="comma-separated category fragments to drop, e.g. Pizza,Sushi")
    tri.add_argument("--top", type=int, default=12)
    for name in ("check", "plan", "report"):
        cmd = sub.add_parser(name)
        cmd.add_argument("file")
        if name in ("plan", "report"):
            cmd.add_argument("--out")
    args = p.parse_args(argv)
    try:
        if args.command == "triage":
            lat, lng = (float(x) for x in args.origin.split(","))
            rows = parse_rows(Path(args.file).read_text(encoding="utf-8"))
            if not rows:
                print("ERROR: no valid rows", file=sys.stderr)
                return 2
            print(triage(rows, (lat, lng), args.max_min, args.boost.split(","), args.exclude.split(","), args.top), end="")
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
