import json
import uuid
from pathlib import Path

# Rounds shared by drivers (D25). Under data/, so never committed to Git.
FIELD_ROUNDS_DIR = Path("data/field_rounds")


#Save one shared round as its own JSON file, named by a random id (no driver or customer names)
def save_field_round(record):
    FIELD_ROUNDS_DIR.mkdir(parents=True, exist_ok=True)
    round_id = uuid.uuid4().hex
    final_path = FIELD_ROUNDS_DIR / f"{round_id}.json"
    temporary_path = final_path.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    temporary_path.replace(final_path)  # a half-written file never looks like a finished one
    return round_id


def load_field_rounds():
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(FIELD_ROUNDS_DIR.glob("*.json"))]
