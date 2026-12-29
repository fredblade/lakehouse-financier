"""Fictional reference values used to build synthetic clients and transactions."""

FIRST_NAMES = (
    "Alice Antoine Ariane Béatrice Benoît Camille Catherine Charles Chloé Émile Émilie Étienne "
    "Félix Florence Gabriel Geneviève Jacob Jade Julien Justine Laurence Léa Louis Maëlle Marc "
    "Marie Mathieu Maude Maxime Mégane Nathan Noémie Olivier Philippe Raphaël Rosalie Samuel "
    "Sarah Simon Sophie Thomas Victoria Vincent William Zoé Mélissa Jérôme Karine Alexis Océane"
).split()

LAST_NAMES = (
    "Tremblay Gagnon Roy Côté Bouchard Gauthier Morin Lavoie Fortin Gagné Ouellet Pelletier "
    "Bélanger Lévesque Bergeron Leblanc Paquette Girard Simard Boucher Caron Beaulieu Cloutier "
    "Dubé Poirier Fournier Lapointe Leclerc Lefebvre Thibault Nadeau Martel Grenier Desjardins"
).split()

# (city, administrative region, relative weight)
CITIES = (
    ("Montréal", "Montréal", 35),
    ("Québec", "Capitale-Nationale", 15),
    ("Laval", "Laval", 9),
    ("Gatineau", "Outaouais", 7),
    ("Longueuil", "Montérégie", 8),
    ("Sherbrooke", "Estrie", 6),
    ("Trois-Rivières", "Mauricie", 5),
    ("Saguenay", "Saguenay-Lac-Saint-Jean", 5),
    ("Lévis", "Chaudière-Appalaches", 4),
    ("Rimouski", "Bas-Saint-Laurent", 3),
    ("Rouyn-Noranda", "Abitibi-Témiscamingue", 3),
)

SEGMENTS = (("particulier", 70), ("professionnel", 18), ("entreprise", 12))
RISK_RATINGS = (("A", 35), ("B", 30), ("C", 20), ("D", 10), ("E", 5))

# category -> (weight, mean absolute amount, sign, channels)
CATEGORIES = {
    "epicerie": (26, 68.0, -1, ("carte", "mobile")),
    "restaurant": (18, 34.0, -1, ("carte", "mobile")),
    "transport": (12, 41.0, -1, ("carte", "mobile")),
    "services_publics": (6, 118.0, -1, ("web", "prelevement")),
    "loisirs": (9, 55.0, -1, ("carte", "web")),
    "achats_en_ligne": (11, 82.0, -1, ("web", "mobile")),
    "retrait": (5, 90.0, -1, ("guichet",)),
    "virement_sortant": (6, 240.0, -1, ("web", "mobile")),
    "frais": (3, 9.5, -1, ("systeme",)),
    "salaire": (0, 1650.0, 1, ("depot_direct",)),
    "virement_entrant": (4, 260.0, 1, ("web", "mobile")),
    "logement": (0, 1350.0, -1, ("prelevement",)),
}

# Québec statutory holidays inside the simulated period (lower card activity).
HOLIDAYS = frozenset(
    {
        "2023-12-25",
        "2024-01-01",
        "2024-03-29",
        "2024-05-20",
        "2024-06-24",
        "2024-07-01",
        "2024-09-02",
        "2024-10-14",
        "2024-12-25",
        "2025-01-01",
        "2025-04-18",
        "2025-05-19",
        "2025-06-24",
        "2025-07-01",
        "2025-09-01",
        "2025-10-13",
        "2025-12-25",
        "2026-01-01",
        "2026-04-03",
        "2026-05-18",
        "2026-06-24",
        "2026-07-01",
        "2026-09-07",
        "2026-10-12",
    }
)
