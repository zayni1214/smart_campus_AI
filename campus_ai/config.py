"""
config.py   (shared by all three students)

The single source of truth for vocabularies, encodings, field rules and paths.
Every module imports its names from here, so a spelling can never differ
between preprocessing, the AI modules, the CLI and the web UI.

Input: none; this file only defines values.
Output: constants and form descriptions that other modules import.
"""
from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------- paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
MODELS_DIR = DATA_DIR / "models"
GRAPH_FILE = DATA_DIR / "campus_graph.json"
KNOWLEDGE_BASE_FILE = DATA_DIR / "knowledge_base.json"
CSP_CONFIG_FILE = DATA_DIR / "csp_config.json"
PERCEPTRON_FILE = MODELS_DIR / "perceptron.json"
MLP_FILE = MODELS_DIR / "mlp.json"
TRAINING_REPORT_FILE = MODELS_DIR / "training_report.json"

# ---------------------------------------------------------------- vocabularies
ROLES = ["student", "instructor", "staff"]
NAVIGATION = "Navigation_Only"
ELIGIBILITY = "Eligibility_Check"
BOOKING = "Booking_or_Scheduling"
URGENT = "Urgent_Service_Request"
FULL_SERVICE = "Full_Service_Request"
REQUEST_TYPES = [NAVIGATION, ELIGIBILITY, BOOKING, URGENT, FULL_SERVICE]
CATEGORIES = ["AI_Lab_Support", "Viva", "Access", "Maintenance"]
CAMPUS_NODES = [
    "Main_Gate", "Bus_Stop", "Parking", "Admin_Block", "Student_Services",
    "Exam_Hall", "Seminar_Room", "Medical_Center", "Hostel", "Cafeteria",
    "Science_Block", "Library", "AI_Lab",
]
SLOTS = [1, 2, 3, 4]
GROUPS = ["G1", "G2", "G3", "G4", "G5", "G6"]
SCORE_MIN, SCORE_MAX = 1, 10

# Alternative spellings. Keys are already cleaned (lower case, no separators).
LOCATION_ALIASES = {
    "lab": "AI_Lab", "cslab": "AI_Lab", "artificialintelligencelab": "AI_Lab",
    "gate": "Main_Gate", "maingateway": "Main_Gate", "bus": "Bus_Stop",
    "busstation": "Bus_Stop", "carpark": "Parking", "admin": "Admin_Block",
    "administration": "Admin_Block", "services": "Student_Services",
    "examinationhall": "Exam_Hall", "seminar": "Seminar_Room",
    "seminarhall": "Seminar_Room", "medical": "Medical_Center",
    "medicalcentre": "Medical_Center", "clinic": "Medical_Center",
    "hostels": "Hostel", "dorm": "Hostel", "cafe": "Cafeteria",
    "canteen": "Cafeteria", "science": "Science_Block",
}
CATEGORY_ALIASES = {
    "ailab": "AI_Lab_Support", "labsupport": "AI_Lab_Support",
    "vivascheduling": "Viva", "accessrequest": "Access",
}

# ---------------------------------------------------------------- pipelines
ANN, LOGIC, CSP, SEARCH = "ANN", "Logic_KB", "CSP", "Search"
PIPELINES = {
    NAVIGATION: [SEARCH],
    ELIGIBILITY: [LOGIC],
    BOOKING: [LOGIC, CSP, SEARCH],
    URGENT: [ANN, LOGIC, CSP, SEARCH],
    FULL_SERVICE: [ANN, LOGIC, CSP, SEARCH],
}
# For these types the last module (Search) runs only when guidance is wanted.
OPTIONAL_SEARCH_TYPES = {BOOKING, URGENT}

# ---------------------------------------------------------------- search
GRAPH_TYPES = ["weighted", "unweighted"]
DEFAULT_GRAPH_TYPE = "weighted"
DEFAULT_DEPTH_LIMIT = 4  # the map is 4 hops wide, so this limit reaches every pair

# ---------------------------------------------------------------- ANN
FEATURE_ORDER = ["Role", "RequestType", "Severity", "TimeSensitivity",
                 "CrowdLevel", "Distance", "Eligibility"]
ROLE_ENCODING = {"student": 0, "instructor": 1, "staff": 2}
REQUEST_TYPE_ENCODING = {
    "AI_Lab_Support": 0, "Viva_Scheduling": 1, "Access_Request": 2,
    "Maintenance": 3, "Emergency_Help": 4,
}
# The form category -> the key used by REQUEST_TYPE_ENCODING (DECISIONS.md).
CATEGORY_TO_ANN_TYPE = {
    "AI_Lab_Support": "AI_Lab_Support", "Viva": "Viva_Scheduling",
    "Access": "Access_Request", "Maintenance": "Maintenance",
    "Emergency_Help": "Emergency_Help",
}
MAX_GRAPH_DISTANCE = 9  # largest shortest-path cost on the weighted map (tested)
FEATURE_SCALES = [2, 4, 10, 10, 10, MAX_GRAPH_DISTANCE, 1]
PRIORITY_CLASSES = ["urgent", "high", "normal", "low"]  # diagram order, top to bottom
PRIORITY_RANK = {"low": 0, "normal": 1, "high": 2, "urgent": 3}
DEFAULT_PRIORITY = "normal"  # used for ordering when the ANN did not run
MLP_LAYERS = [7, 4, 3, 4]
RANDOM_SEED = 42
DATASET_SIZE = 3000

# ---------------------------------------------------------------- form
# One declarative form description drives BOTH the CLI prompts and the web form.
# "when" = show the field only if another field has this value ("*" = any value).
_CATEGORY = {"name": "category", "kind": "category", "label": "Category",
             "prompt": "Enter Category (AI_Lab_Support / Viva / Access / Maintenance): "}
_LOCATION = {"name": "current_location", "kind": "location", "label": "Current Location",
             "prompt": "Enter Current Location: "}
_SLOT = {"name": "preferred_slot", "kind": "slot", "label": "Preferred Slot",
         "prompt": "Enter Preferred Slot (1-4): "}
_SCORES = [
    {"name": "severity", "kind": "score", "label": "Severity",
     "prompt": "Enter Severity (1-10): ", "required": True},
    {"name": "time_sensitivity", "kind": "score", "label": "Time Sensitivity",
     "prompt": "Enter Time Sensitivity (1-10): ", "required": True},
    {"name": "crowd_level", "kind": "score", "label": "Crowd Level",
     "prompt": "Enter Crowd Level (1-10): ", "required": True},
]
_CLAIM = {"name": "eligibility_claim", "kind": "bool", "label": "Eligibility Claim",
          "prompt": "Do you claim to be eligible? (y/n, default y): ",
          "required": False, "default": True,
          "help": "Only an ANN input. Logic/KB still decides the real permission."}
_GUIDANCE = {"name": "route_guidance", "kind": "bool", "label": "Route Guidance",
             "prompt": "Do you need route guidance? (y/n): ", "required": False,
             "default": False, "when": {"current_location": "*"},
             "help": "Search runs only when you ask for a route."}


def _field(base: dict, required: bool, **changes: object) -> dict:
    """
    Copy a shared form-field description and adapt it to one request type.
    Input: the base description, whether it is required, and any overrides.
    Output: a new dictionary; the shared base is never modified.
    """
    return {**base, "required": required, **changes}


FORM_FIELDS = {
    NAVIGATION: [
        _field(_LOCATION, True),
        {"name": "destination", "kind": "location", "label": "Destination",
         "prompt": "Enter Destination: ", "required": True},
    ],
    ELIGIBILITY: [
        {"name": "query", "kind": "query", "label": "Logic Query", "required": True,
         "prompt": "Enter Query, e.g. UsesLab(DrKhan, Lab1): ",
         "help": "Write one predicate, for example UsesLab(DrKhan, Lab1)."},
        {"name": "related_person", "kind": "related", "label": "Related Person",
         "prompt": "Enter Related Person (optional): ", "required": False},
        {"name": "related_course", "kind": "related", "label": "Related Course",
         "prompt": "Enter Related Course (optional): ", "required": False},
        {"name": "related_lab", "kind": "related", "label": "Related Lab",
         "prompt": "Enter Related Lab (optional): ", "required": False},
    ],
    BOOKING: [
        _field(_CATEGORY, True),
        _field(_SLOT, True),
        {"name": "group_id", "kind": "group", "label": "Group ID", "required": False,
         "prompt": "Enter Group ID (G1-G6, optional): ", "when": {"category": "Viva"},
         "help": "Only for a group viva. Students can book only for their own group."},
        _field(_LOCATION, False, prompt="Enter Current Location (optional): "),
        _GUIDANCE,
    ],
    URGENT: [
        _field(_CATEGORY, True),
        _field(_LOCATION, True),
        _field(_SLOT, False, prompt="Enter Preferred Slot (1-4, optional): "),
        *_SCORES, _CLAIM, _GUIDANCE,
    ],
    FULL_SERVICE: [
        _field(_CATEGORY, True),
        _field(_LOCATION, True),
        _field(_SLOT, True),
        *_SCORES,
        {"name": "description_note", "kind": "note", "label": "Description Note",
         "prompt": "Enter Description Note (optional): ", "required": False},
        _CLAIM,  # our extra question comes last, so the handout's sample answers still fit
    ],
}
