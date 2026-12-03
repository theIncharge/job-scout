"""Country, city and region names used to decide where a job is located."""

COUNTRIES = {
    "india": ["india", "bengaluru", "bangalore", "gurgaon", "gurugram", "delhi", "ncr", "noida", "hyderabad",
              "pune", "mumbai", "chennai", "kolkata", "ahmedabad", "jaipur", "kochi", "chandigarh", "indore",
              "coimbatore", "thiruvananthapuram"],
    "united states": ["united states", "us", "usa", "u.s.", "usca", "new york", "san francisco", "seattle",
                      "chicago", "boston", "austin", "denver", "atlanta", "dallas", "alabama", "alaska",
                      "arizona", "arkansas", "california", "colorado", "connecticut", "delaware", "florida",
                      "georgia", "hawaii", "idaho", "illinois", "indiana", "iowa", "kansas", "kentucky",
                      "louisiana", "maine", "maryland", "massachusetts", "michigan", "minnesota", "mississippi",
                      "missouri", "montana", "nebraska", "nevada", "new hampshire", "new jersey", "new mexico",
                      "north carolina", "north dakota", "ohio", "oklahoma", "oregon", "pennsylvania",
                      "rhode island", "south carolina", "south dakota", "tennessee", "texas", "utah", "vermont",
                      "virginia", "washington", "wisconsin", "wyoming",
                      "raleigh", "detroit",
                      r"\bny\b", r"\bsf\b", r"\bor\b", r"\btx\b", r"\bwa\b", r"\bca\b",
                      # state codes, only when written like "Raleigh, NC" or "Remote - GA"
                      r"\b ?(?:,|-) ?(?:al|ak|az|co|ct|fl|ga|il|ks|ky|la|md|ma|mi|mn|ms|mo|mt|nv|nh|nj|nm|nc|nd|"
                      r"oh|ok|pa|ri|sc|sd|tn|ut|vt|va|wv|wi|wy)\b"],
    "canada": ["canada", "toronto", "vancouver", "montreal", "ontario", "quebec", "british columbia"],
    "united kingdom": ["united kingdom", "uk", "london", "manchester", "edinburgh", "england", "scotland"],
    "ireland": ["ireland", "dublin", "cork"],
    "germany": ["germany", "berlin", "munich", "münchen", "hamburg", "cologne", "frankfurt", "düsseldorf"],
    "france": ["france", "paris", "lyon"],
    "spain": ["spain", "madrid", "barcelona", "valencia"],
    "netherlands": ["netherlands", "amsterdam", "rotterdam", "utrecht"],
    "poland": ["poland", "warsaw", "krakow", "wroclaw"],
    "portugal": ["portugal", "lisbon", "porto"],
    "italy": ["italy", "milan", "rome"],
    "switzerland": ["switzerland", "zurich", "geneva"],
    "austria": ["austria", "vienna"],
    "belgium": ["belgium", "brussels"],
    "sweden": ["sweden", "stockholm"],
    "denmark": ["denmark", "copenhagen"],
    "norway": ["norway", "oslo"],
    "finland": ["finland", "helsinki"],
    "romania": ["romania", "bucharest"],
    "czech republic": ["czech", "prague"],
    "hungary": ["hungary", "budapest"],
    "greece": ["greece", "athens"],
    "turkey": ["turkey", "istanbul"],
    "israel": ["israel", "tel aviv"],
    "united arab emirates": ["united arab emirates", "uae", "dubai", "abu dhabi"],
    "saudi arabia": ["saudi", "ksa", "riyadh"],
    "egypt": ["egypt", "cairo"],
    "nigeria": ["nigeria", "lagos"],
    "kenya": ["kenya", "nairobi"],
    "south africa": ["south africa", "cape town", "johannesburg"],
    "pakistan": ["pakistan", "karachi", "lahore"],
    "bangladesh": ["bangladesh", "dhaka"],
    "sri lanka": ["sri lanka", "colombo"],
    "singapore": ["singapore"],
    "malaysia": ["malaysia", "kuala lumpur"],
    "thailand": ["thailand", "bangkok"],
    "vietnam": ["vietnam", "ho chi minh", "hanoi"],
    "indonesia": ["indonesia", "jakarta"],
    "philippines": ["philippines", "manila"],
    "china": ["china", "beijing", "shanghai", "shenzhen"],
    "hong kong": ["hong kong"],
    "taiwan": ["taiwan", "taipei"],
    "japan": ["japan", "tokyo"],
    "south korea": ["korea", "seoul"],
    "australia": ["australia", "sydney", "melbourne", "brisbane"],
    "new zealand": ["new zealand", "auckland"],
    "brazil": ["brazil", "são paulo", "sao paulo"],
    "mexico": ["mexico", "guadalajara"],
    "argentina": ["argentina", "buenos aires"],
    "colombia": ["colombia", "bogota", "medellin"],
    "chile": ["chile", "santiago"],
    "peru": ["peru", "lima"],
    "bulgaria": ["bulgaria", "sofia"], "estonia": ["estonia", "tallinn"], "latvia": ["latvia", "riga"],
    "lithuania": ["lithuania", "vilnius"], "croatia": ["croatia", "zagreb"], "serbia": ["serbia", "belgrade"],
    "slovakia": ["slovakia", "bratislava"], "slovenia": ["slovenia", "ljubljana"],
    "luxembourg": ["luxembourg"], "iceland": ["iceland"], "cyprus": ["cyprus"], "malta": ["malta"],
    "ukraine": ["ukraine", "kyiv"], "qatar": ["qatar", "doha"], "jordan": ["jordan", "amman"],
    "morocco": ["morocco"], "costa rica": ["costa rica"], "uruguay": ["uruguay", "montevideo"],
}

ALIASES = {"us": "united states", "usa": "united states", "america": "united states", "uk": "united kingdom",
           "britain": "united kingdom", "uae": "united arab emirates", "korea": "south korea",
           "czechia": "czech republic"}

_EUROPE = {"united kingdom", "ireland", "germany", "france", "spain", "netherlands", "poland", "portugal",
           "italy", "switzerland", "austria", "belgium", "sweden", "denmark", "norway", "finland", "romania",
           "czech republic", "hungary", "greece", "bulgaria", "estonia", "latvia", "lithuania", "croatia",
           "serbia", "slovakia", "slovenia", "luxembourg", "iceland", "cyprus", "malta", "ukraine"}
_ASIA = {"india", "pakistan", "bangladesh", "sri lanka", "singapore", "malaysia", "thailand", "vietnam",
         "indonesia", "philippines", "china", "hong kong", "taiwan", "japan", "south korea"}
_LATAM = {"costa rica", "uruguay", "brazil", "mexico", "argentina", "colombia", "chile", "peru"}
_MIDEAST_AFRICA = {"qatar", "jordan", "morocco", "turkey", "israel", "united arab emirates", "saudi arabia", "egypt", "nigeria", "kenya",
                   "south africa"}

# Region words as they appear in postings, and the countries each one covers.
REGIONS = {
    "europe": _EUROPE, "eu": _EUROPE, "emea": _EUROPE | _MIDEAST_AFRICA,
    "asia": _ASIA, "apac": _ASIA | {"australia", "new zealand"},
    "latam": _LATAM, "americas": _LATAM | {"united states", "canada"},
    "amer": _LATAM | {"united states", "canada"}, "north america": {"united states", "canada", "mexico"},
}

# Words meaning a remote role is open from any country.
OPEN_REMOTE = ["anywhere", "worldwide", "global", "international"]


# Two-letter country codes used by some job boards.
ISO_CODES = {"IN": "india", "US": "united states", "CA": "canada", "GB": "united kingdom", "IE": "ireland",
             "DE": "germany", "FR": "france", "ES": "spain", "NL": "netherlands", "PL": "poland",
             "PT": "portugal", "IT": "italy", "CH": "switzerland", "AT": "austria", "BE": "belgium",
             "SE": "sweden", "DK": "denmark", "NO": "norway", "FI": "finland", "RO": "romania",
             "CZ": "czech republic", "HU": "hungary", "GR": "greece", "TR": "turkey", "IL": "israel",
             "AE": "united arab emirates", "SA": "saudi arabia", "EG": "egypt", "NG": "nigeria", "KE": "kenya",
             "ZA": "south africa", "PK": "pakistan", "BD": "bangladesh", "LK": "sri lanka", "SG": "singapore",
             "MY": "malaysia", "TH": "thailand", "VN": "vietnam", "ID": "indonesia", "PH": "philippines",
             "CN": "china", "HK": "hong kong", "TW": "taiwan", "JP": "japan", "KR": "south korea",
             "AU": "australia", "NZ": "new zealand", "BR": "brazil", "MX": "mexico", "AR": "argentina",
             "CO": "colombia", "CL": "chile", "PE": "peru"}


def country_name(value: str) -> str:
    """Turn a country code such as "DE" into a name; leave anything else unchanged."""
    return ISO_CODES.get((value or "").upper(), value or "")


def normalise(country: str) -> str:
    c = (country or "").strip().lower()
    return ALIASES.get(c, c)
