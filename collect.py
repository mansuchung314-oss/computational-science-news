"""Collect public science headlines. Run from the repository root with Python 3.11+."""

import argparse
import html
import json
import os
import re
import signal
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode, urlsplit
from urllib.request import Request, urlopen


# Each journal has an RSS feed and an ISSN for its Crossref fallback.
NATURE_SPECIALTIES = {
    "Nature Computational Science": ("natcomputsci", "2662-8457"),
    "Nature Astronomy": ("natastron", "2397-3366"),
    "Nature Climate Change": ("nclimate", "1758-6798"),
    "Nature Physics": ("nphys", "1745-2481"),
    "Nature Chemistry": ("nchem", "1755-4349"),
    "Nature Machine Intelligence": ("natmachintell", "2522-5839"),
    "Nature Communications": ("ncomms", "2041-1723"),
    "Communications Earth & Environment": ("commsenv", "2662-4435"),
}
ETOC = "/action/showFeed?type=etoc&feed=rss&jc="
JOURNALS = {
    "Nature": ("https://www.nature.com/nature.rss", "1476-4687"),
    "Science": ("https://www.science.org" + ETOC + "science", "1095-9203"),
    "PNAS": ("https://www.pnas.org" + ETOC + "PNAS", "1091-6490"),
    **{name: (f"https://www.nature.com/{slug}.rss", issn)
       for name, (slug, issn) in NATURE_SPECIALTIES.items()},
    "Science Advances": ("https://www.science.org" + ETOC + "sciadv", "2375-2548"),
    "Science Robotics": ("https://www.science.org" + ETOC + "scirobotics", "2470-9476"),
}
NEWS = {
    "Science · News": "https://www.science.org/rss/news_current.xml",
    "APS Physics": "https://feeds.aps.org/rss/recent/physics.xml",
    "MIT News": "https://news.mit.edu/rss/research",
    "Phys.org": "https://phys.org/rss-feed/",
}
FEEDS = {**NEWS, **{name: v[0] for name, v in JOURNALS.items()},
         "Physical Review Letters": "https://feeds.aps.org/rss/recent/prlsuggestions.xml"}

# Independent gates. A generic mention of a model, data, or a prediction is insufficient.
TOPICS = {
    "space": r"astrophys\w*|astronom\w*|cosmolog\w*|galax\w+|stellar|supernova\w*|pulsars?|neutron stars?|black holes?|gravitational waves?|dark matter|exoplanets?|planetary|solar wind|milky way|star formation|cosmic|universe",
    "aero": r"aero(?:space|nautic\w*|dynamic\w*|elastic\w*)|aircraft|airfoils?|rotorcraft|hypersonic|jet engines?|wind turbines?|turbomachinery|spacecraft|propulsion|rockets?|quadrotors?|drones?|flight control|structural mechanics|mechanical engineering|mechanical metamaterials?|fracture mechanics|solid mechanics",
    "climate": r"climat\w*|el ni[nñ]o|enso|la ni[nñ]a|global warming|marine heatwaves?|ocean currents?|ocean circulation|sea (?:ice|level|surface temperature)|ice sheets?|glaciers?|amoc|overturning circulation|carbon cycle|permafrost|cmip\d",
    "weather": r"weather|meteorolog\w*|precipitation|nowcast\w*|rainfall|hurricanes?|cyclones?|typhoons?|tornado\w*|storms?|thunderstorms?|atmospheric (?:rivers?|convection|dynamics|flow\w*)|monsoons?|heat ?waves?|wind forecasts?",
    "fluids": r"turbulen\w*|navier.stokes|vortic\w+|vortex|fluid\w*|hydrodynamic\w*|magnetohydrodynamic\w*|multiphase flow\w*|shear flow\w*|boundary layers?|rayleigh.b[eé]nard|reynolds number|viscous flows?|cavitation|microfluidic\w*",
    "chemistry": r"chemis\w*|chemical\w*|cataly\w*|molecul\w*|electrochem\w*|reaction (?:pathways?|kinetics|mechanisms?|networks?)|polymers?|solvation|electrolytes?|electronic structure|crystal structures?|ligands?|interatomic",
    "physics": r"complex (?:systems?|networks?)|complexity science|many.body|ising|spin glass\w*|active matter|chaotic|chaos|phase transitions?|criticality|collective (?:behaviou?r|motion|dynamics)|statistical (?:mechanics|physics)|nonlinear dynamics|synchroni[sz]ation|non.?equilibrium|self.organi\w+|percolation|dynamical systems?|coupled oscillators?",
}
METHODS = {
    "Data assimilation": r"data assimilation|kalman filter\w*|ensemble filter\w*",
    "CFD": r"computational fluid dynamics|cfd|direct numerical simulation\w*|large.eddy simulation\w*|lattice boltzmann",
    "Molecular dynamics": r"molecular dynamics|atomistic simulation\w*",
    "Electronic structure": r"density.functional\w*|dft|ab initio|first.principles|coupled.cluster|quantum chemistry",
    "Monte Carlo": r"monte carlo",
    "Numerical methods": r"finite (?:element|volume|difference)\w*|spectral methods?|numerical (?:methods?|solvers?|analysis|schemes?|calculations?|mixing)|pde solvers?",
    "Climate modeling": r"(?:climate|ocean|earth system|general circulation|coupled ocean.atmosphere) model\w*|cmip\d",
    "Weather modeling": r"numerical weather prediction|ensemble forecast\w*|weather (?:prediction )?model\w*",
    "Machine learning": r"machine.learning|deep.learning|reinforcement learning|neural (?:networks?|operators?)|foundation models?|diffusion models?|generative ai|artificial intelligence|ai[- ](?:powered|based|driven|model\w*|predict\w*|forecast\w*)|physics.informed|graphcast|alphafold",
    "High-performance computing": r"supercomput\w*|high.performance computing|gpu.accelerated|exascale",
    "Numerical simulation": r"simulat(?:ion\w*|es?|ing|ed)|computational (?:methods?|models?|modelling|physics|mechanics|chemistry|astrophysics)|(?:computer|numerical|digital|mathematical) model\w*|n.body",
}
EXCLUDE = re.compile(
    r"\b(?:correction|corrigendum|retraction|retracted|erratum|obituary|clinical|patients?|"
    r"tumou?rs?|cancer|genom\w*|therapeutic\w*|drug discovery|pathogen\w*|vaccines?|"
    r"cardiomyopath\w*|myosin|flagellar motor|mutation\w*|metabolite annotation|"
    r"protein\w*|antibod\w*|dna|rna|disease\w*|covid|viral|viruses?)\b", re.I)
ALLOWED = ("nature.com", "science.org", "pnas.org", "aps.org", "news.mit.edu",
           "phys.org", "doi.org", "mpg.de", "space.com")
# Use the headline or standfirst rather than the department in an author's bio.
AFFILIATION = re.compile(
    r"\b(?:department|school|institute|laboratory|professor|division|student|center) "
    r"(?:at|of|for|in) (?:the )?(?:mechanical engineering|aeronautics(?: and astronautics)?|"
    r"chemistry|physics|astronomy|aerospace engineering|chemical engineering)\b", re.I)
AI_IMPACT = re.compile(
    r"\b(?:data cent(?:er|re)s?|critical minerals?|emission futures|language of machine learning|"
    r"LLMs?|large language models?|renewable energy)\b", re.I)
HEADLINE_CONTEXT = {
    "chemistry": r"hydrogen production|free.energy surface|electrolys\w*|electrocatal\w*",
    "space": r"binary stars?|weak lensing|magnetars?|star pairs?|gravitational.wave\w*",
    "weather": r"rain forecasts?|cloud microphysics|atmospheric prediction|rainstorms?",
    "fluids": r"flow simulation|flow control|ocean eddies|aerodynamic drag",
    "climate": r"carbon emissions?|droughts?|deglaciation|global temperatures?",
}


def match(patterns, title, body):
    """A field named in the headline takes precedence over context in the abstract."""
    for text in (title, body):
        for name, pattern in patterns.items():
            if re.search(r"\b(?:" + pattern + r")\b", text, re.I):
                return name


def plain(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value or "")).split())


def canonical(link):
    """Normalize publisher links to DOI when possible, and omit tracking parameters."""
    link = link.strip()
    if re.fullmatch(r"10\.\d{4,9}/\S+", link, re.I):
        link = "https://doi.org/" + link
    parsed = urlsplit(link)
    host = parsed.hostname or ""
    if parsed.scheme not in ("http", "https") or not any(host == h or host.endswith("." + h) for h in ALLOWED):
        return ""
    path = parsed.path.rstrip("/")
    if not path or re.search(r"[\s\\<>]", unquote(path)):
        return ""
    if host.endswith("nature.com") and re.fullmatch(r"/articles/[\w.-]+", path):
        path = "/10.1038/" + path.rsplit("/", 1)[-1].removesuffix(".pdf")
    doi = re.search(r"/(10\.\d{4,9}/[^\s?#]+)$", unquote(path), re.I)
    if doi:
        return "https://doi.org/" + doi[1].lower()
    return "https://" + host + path


def pubdate(raw):
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return parsedate_to_datetime(raw).date()


def rss(data):
    if b"<!ENTITY" in data.upper():
        raise ValueError("Unsupported XML entity declaration")
    root = ET.fromstring(data)
    for entry in root.iter():
        if entry.tag.split("}")[-1] not in ("item", "entry"):
            continue
        fields = {}
        for child in entry:
            key = child.tag.split("}")[-1].lower()
            if key == "link" and child.get("rel", "alternate") != "alternate":
                continue
            fields[key] = child.get("href") or "".join(child.itertext()).strip()
        stamp = fields.get("date") or fields.get("pubdate") or fields.get("published") or fields.get("updated")
        link = fields.get("link") or fields.get("doi") or fields.get("guid")
        body = " ".join(fields.get(k, "") for k in ("description", "summary", "content", "encoded", "subject"))
        if fields.get("title") and link and stamp:
            yield fields["title"], body, link, stamp, fields.get("type", "")


def crossref(data):
    for work in json.loads(data)["message"]["items"]:
        try:
            stamp = date(*work["published-online"]["date-parts"][0])
            yield work["title"][0], work.get("abstract", ""), work["DOI"], stamp.isoformat(), ""
        except (KeyError, IndexError, ValueError, TypeError):
            continue


def select(name, rows, today):
    items = []
    valid = False
    for title, body, link, stamp, category in rows:
        try:
            day, url, title = pubdate(stamp), canonical(link), plain(title)
        except (ValueError, TypeError, AttributeError, OverflowError):
            continue
        if not url or not title:
            continue
        valid = True
        if not 0 <= (today - day).days <= 45 or EXCLUDE.search(title):
            continue
        body = AFFILIATION.sub("", plain(body)[:1800])
        topic = match(TOPICS, title, "") or match(HEADLINE_CONTEXT, title, "")
        if not topic:
            # Institute press releases often include unrelated disciplines in the
            # author list, funding statement or a description of the lab.
            intro = body[:420] if name in NEWS else body[:850]
            topic = match(TOPICS, "", intro)
            if name == "MIT News" and not match(METHODS, title, intro):
                continue
        if AI_IMPACT.search(title) and not match(TOPICS, title, ""):
            continue
        method = match(METHODS, title, body)
        if not (topic and method):
            continue
        kind = "research"
        if name in NEWS or "/d41586-" in url or re.search("news|feature|highlight", category, re.I):
            kind = "news"
        if re.search("comment|opinion|editorial|perspective", category, re.I):
            kind = "opinion"
        featured = (name in ("Nature", "Science", "Physical Review Letters", "Science · News", "APS Physics")
                    or (kind != "research" and bool(match(METHODS, title, ""))
                        and bool(match(TOPICS, title, "") or match(HEADLINE_CONTEXT, title, ""))))
        items.append(dict(title=title, original=title, summary="", source=name, date=day.isoformat(), rules=2,
                          url=url, topic=topic, method=method, kind=kind, featured=featured, curated=False))
    if not valid:
        raise ValueError("No usable records")
    return items


def fetch(url):
    request = Request(url, headers={"User-Agent": "ComputationalScienceNews/1.0 (public RSS reader)"})
    with urlopen(request, timeout=5) as response:
        return response.read(6_000_000)


def collect(today):
    # Fetch different publishers concurrently, but limit requests to any one host.
    start = time.monotonic()
    groups = defaultdict(list)
    for name, url in FEEDS.items():
        groups[urlsplit(url).hostname].append(name)

    def publisher(names):
        found = {}
        for name in names:
            if time.monotonic() - start > 32:
                break
            try:
                found[name] = select(name, rss(fetch(FEEDS[name])), today)
            except Exception as error:
                print(name, "feed unavailable:", error)
            if len(names) > 1:
                time.sleep(0.5)
        return found

    found = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for result in pool.map(publisher, groups.values()):
            found.update(result)

    # Crossref's public list endpoints accept one request per second, serially.
    params = urlencode({"filter": f"from-online-pub-date:{today - timedelta(days=14)},until-online-pub-date:{today}",
                        "sort": "published-online", "order": "desc", "rows": 60,
                        "select": "DOI,title,abstract,published-online"})
    for name, (_, issn) in JOURNALS.items():
        if name in found or time.monotonic() - start > 78:
            continue
        try:
            raw = fetch(f"https://api.crossref.org/journals/{issn}/works?{params}")
            found[name] = select(name, crossref(raw), today)
            print(name, "via Crossref")
        except Exception as error:
            print(name, "Crossref unavailable:", error)
            if isinstance(error, HTTPError) and error.code in (403, 429):
                break
        time.sleep(1.1)
    return found


def build(curated, previous, found, now):
    seen_urls, seen_titles, items = set(), set(), []
    recent = [entry for name in FEEDS for entry in found.get(name, [])]
    # Reclassify records from superseded rules when their source is reachable.
    for entry in previous.get("items", []):
        if not isinstance(entry, dict) or entry.get("curated"):
            continue
        if entry.get("rules") != 2 and entry.get("source") in found:
            continue
        recent.append(entry)
    recent.sort(key=lambda entry: str(entry.get("date", "")), reverse=True)
    for entry in [dict(row, curated=True) for row in curated] + recent:
        try:
            url = canonical(entry["url"])
            key = re.sub(r"\W+", "", entry["original"].casefold())
            day = date.fromisoformat(entry["date"])
            if not entry.get("curated") and (now.date() - day).days > 90 and found:
                continue
        except (ValueError, TypeError, AttributeError, KeyError):
            continue
        if not url or not key or url in seen_urls or key in seen_titles:
            continue
        seen_urls.add(url)
        seen_titles.add(key)
        items.append(dict(entry, url=url))
        if len(items) >= 300:
            break
    return {"checked": now.isoformat(timespec="seconds") if found else previous.get("checked"),
            "sources": [dict(name=name, ok=name in found, count=len(found.get(name, []))) for name in FEEDS],
            "items": items}


def timeout_fallback(*_):
    print("Time limit reached. Keeping previous stories.", flush=True)
    # The fallback file is already closed. Do not wait for hung network threads.
    os._exit(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use local records only.")
    args = parser.parse_args()
    curated = json.loads(Path("curated.json").read_text(encoding="utf-8-sig"))
    try:
        previous = json.loads(Path("previous.json").read_text(encoding="utf-8-sig"))
        if not isinstance(previous, dict) or not isinstance(previous.get("items"), list):
            previous = {}
    except (OSError, ValueError):
        previous = {}
    found = {}
    if not args.offline:
        # Linux runners: cap even slow-drip servers or DNS hangs. The subprocess is
        # disposable, so preserve history by writing a fallback before going online.
        if hasattr(signal, "alarm"):
            fallback = build(curated, previous, {}, datetime.now(timezone.utc))
            Path("board.json").write_text(json.dumps(fallback, ensure_ascii=False), encoding="utf-8")
            signal.signal(signal.SIGALRM, timeout_fallback)
            signal.alarm(90)
        found = collect(datetime.now(timezone.utc).date())
        if hasattr(signal, "alarm"):
            signal.alarm(0)
    board = build(curated, previous, found, datetime.now(timezone.utc))
    Path("board.json").write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(found)}/{len(FEEDS)} sources, {len(board['items'])} stories")


if __name__ == "__main__":
    main()
