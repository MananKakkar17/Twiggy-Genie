DIETS = ("veg", "jain", "eggetarian", "nonveg")

KNOWN_ALLERGENS = ("gluten", "tree_nut", "peanut", "soy", "dairy", "egg", "shellfish")

CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")

CITY_CENTRES: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}

MAX_DISTANCE_FROM_CITY_CENTRE_KM = 60.0

MAX_ALLERGENS = 30
MAX_ALLERGEN_NAME_LENGTH = 50

CUISINES = (
    "South Indian",
    "North Indian",
    "Chinese",
    "Biryani",
    "Street Food",
    "Healthy",
    "Seafood",
    "Desserts",
)

AVERAGE_SPEED_KMH = 30.0
ROAD_DISTANCE_FACTOR = 1.3
MIN_TRAVEL_MINUTES = 5
DELIVERY_FEE = 0
HIGH_VALUE_THRESHOLD = 2000
MAX_LINE_QUANTITY = 50
ACCEPTED_AFTER_MINUTES = 1
PREPARING_AFTER_MINUTES = 2

LOCALITIES: dict[str, dict[str, tuple[float, float]]] = {
    "Bengaluru": {
        "Koramangala": (12.9352, 77.6245),
        "Indiranagar": (12.9719, 77.6412),
        "Jayanagar": (12.9308, 77.5838),
        "Malleshwaram": (13.0035, 77.5647),
    },
    "Mumbai": {
        "Bandra": (19.0596, 72.8295),
        "Andheri": (19.1136, 72.8697),
        "Powai": (19.1176, 72.9060),
        "Dadar": (19.0178, 72.8478),
    },
    "Delhi": {
        "Connaught Place": (28.6315, 77.2167),
        "Hauz Khas": (28.5494, 77.2001),
        "Karol Bagh": (28.6519, 77.1909),
        "Lajpat Nagar": (28.5677, 77.2437),
    },
    "Hyderabad": {
        "Banjara Hills": (17.4126, 78.4482),
        "Madhapur": (17.4486, 78.3908),
        "Jubilee Hills": (17.4325, 78.4070),
        "Secunderabad": (17.4399, 78.4983),
    },
    "Chennai": {
        "T Nagar": (13.0418, 80.2341),
        "Adyar": (13.0012, 80.2565),
        "Anna Nagar": (13.0850, 80.2101),
        "Velachery": (12.9815, 80.2180),
    },
    "Pune": {
        "Koregaon Park": (18.5362, 73.8940),
        "Kothrud": (18.5074, 73.8077),
        "Viman Nagar": (18.5679, 73.9143),
        "Shivajinagar": (18.5308, 73.8475),
    },
}

DIET_ALIASES = {
    "veg": "veg",
    "vegetarian": "veg",
    "pureveg": "veg",
    "jain": "jain",
    "eggetarian": "eggetarian",
    "ovovegetarian": "eggetarian",
    "nonveg": "nonveg",
    "nonvegetarian": "nonveg",
}

ALLERGEN_ALIASES: dict[str, tuple[str, ...]] = {
    "gluten": ("gluten",),
    "wheat": ("gluten",),
    "treenut": ("tree_nut",),
    "treenuts": ("tree_nut",),
    "almond": ("tree_nut",),
    "cashew": ("tree_nut",),
    "walnut": ("tree_nut",),
    "pistachio": ("tree_nut",),
    "peanut": ("peanut",),
    "peanuts": ("peanut",),
    "groundnut": ("peanut",),
    "nuts": ("peanut", "tree_nut"),
    "soy": ("soy",),
    "soya": ("soy",),
    "soybean": ("soy",),
    "dairy": ("dairy",),
    "milk": ("dairy",),
    "lactose": ("dairy",),
    "egg": ("egg",),
    "eggs": ("egg",),
    "shellfish": ("shellfish",),
    "shrimp": ("shellfish",),
    "prawn": ("shellfish",),
    "prawns": ("shellfish",),
    "crab": ("shellfish",),
    "seafood": ("shellfish",),
}

CITY_ALIASES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "delhi": "Delhi",
    "newdelhi": "Delhi",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "madras": "Chennai",
    "pune": "Pune",
    "poona": "Pune",
}
