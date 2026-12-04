"""States and tourist regions the city geocoder cannot find. Each maps to its main hub."""

from app.schemas_plan import Location

# (name, state label, latitude, longitude, extra search words)
_REGIONS: list[tuple[str, str, float, float, str]] = [
    ("Goa", "Goa", 15.4989, 73.8278, "north south beaches"),
    ("Kerala", "Kerala", 9.9312, 76.2673, "kochi cochin backwaters god's own country"),
    ("Himachal Pradesh", "Himachal Pradesh", 32.2432, 77.1892, "himachal manali kullu"),
    ("Kashmir", "Jammu and Kashmir", 34.0837, 74.7973, "srinagar jammu"),
    ("Ladakh", "Ladakh", 34.1526, 77.5771, "leh"),
    ("Rajasthan", "Rajasthan", 26.9124, 75.7873, "jaipur thar desert"),
    ("Uttarakhand", "Uttarakhand", 30.0668, 79.0193, "garhwal kumaon char dham"),
    ("Sikkim", "Sikkim", 27.3389, 88.6065, "gangtok"),
    ("Darjeeling", "West Bengal", 27.0360, 88.2627, "north bengal"),
    ("Andaman and Nicobar", "Andaman and Nicobar", 11.6234, 92.7265, "andaman port blair havelock"),
    ("Lakshadweep", "Lakshadweep", 10.5667, 72.6417, "islands"),
    ("Meghalaya", "Meghalaya", 25.5788, 91.8933, "shillong cherrapunji"),
    ("Assam", "Assam", 26.1445, 91.7362, "guwahati kaziranga"),
    ("Arunachal Pradesh", "Arunachal Pradesh", 27.0844, 93.6053, "tawang"),
    ("Tamil Nadu", "Tamil Nadu", 9.9252, 78.1198, "madurai temples"),
    ("Karnataka", "Karnataka", 12.2958, 76.6394, "mysore coorg hampi"),
    ("Maharashtra", "Maharashtra", 19.0760, 72.8777, "mumbai"),
    ("Gujarat", "Gujarat", 23.0225, 72.5714, "ahmedabad kutch rann"),
    ("Madhya Pradesh", "Madhya Pradesh", 23.2599, 77.4126, "bhopal khajuraho"),
    ("Uttar Pradesh", "Uttar Pradesh", 27.1767, 78.0081, "agra varanasi taj mahal"),
    ("Odisha", "Odisha", 19.8135, 85.8312, "puri konark"),
    ("West Bengal", "West Bengal", 22.5726, 88.3639, "kolkata calcutta"),
    ("Punjab", "Punjab", 31.6340, 74.8723, "amritsar golden temple"),
    ("Andhra Pradesh", "Andhra Pradesh", 13.6288, 79.4192, "tirupati vizag"),
    ("Telangana", "Telangana", 17.3850, 78.4867, "hyderabad"),
    ("Chhattisgarh", "Chhattisgarh", 21.2514, 81.6296, "raipur bastar"),
    ("Jharkhand", "Jharkhand", 23.3441, 85.3096, "ranchi"),
    ("Bihar", "Bihar", 25.0961, 85.3131, "bodh gaya nalanda patna"),
    ("Nagaland", "Nagaland", 25.6751, 94.1086, "kohima hornbill"),
    ("Manipur", "Manipur", 24.8170, 93.9368, "imphal loktak"),
    ("Mizoram", "Mizoram", 23.7271, 92.7176, "aizawl"),
    ("Tripura", "Tripura", 23.8315, 91.2868, "agartala"),
    ("Puducherry", "Puducherry", 11.9416, 79.8083, "pondicherry pondy"),
]


def match_regions(q: str) -> list[Location]:
    """Regions whose name starts with the query, or whose extra words do (min 3 letters)."""
    needle = q.strip().lower()
    if len(needle) < 3:
        return []
    exact_or_prefix: list[Location] = []
    for name, state, lat, lon, words in _REGIONS:
        starts = name.lower().startswith(needle) or any(w.startswith(needle) for w in words.split())
        if starts:
            exact_or_prefix.append(Location(name=name, state=state, latitude=lat, longitude=lon))
    return exact_or_prefix[:4]
