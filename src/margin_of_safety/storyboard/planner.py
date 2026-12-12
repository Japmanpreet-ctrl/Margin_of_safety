"""Storyboard and scene planner for OpenMontage/Remotion blueprint production."""

import json
import sqlite3
from typing import Dict, List


class StoryboardPlanner:
    """Generates structured JSON scene plans from a versioned script."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def generate(self, script_id: int) -> Dict:
        row = self.conn.execute(
            "SELECT format_type, estimated_duration_sec FROM scripts_v2 WHERE script_id = ?",
            (script_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Script ID {script_id} not found")
        fmt, total_dur = row
        aspect_ratio = "9:16" if fmt == "short" else "16:9"

        segments = self.conn.execute(
            "SELECT segment_id, section_name, narration_text FROM script_segments "
            "WHERE script_id = ? ORDER BY segment_order",
            (script_id,),
        ).fetchall()

        sb_cur = self.conn.execute(
            "INSERT INTO storyboards (script_id, aspect_ratio, total_duration_sec) VALUES (?, ?, ?)",
            (script_id, aspect_ratio, total_dur),
        )
        storyboard_id = int(sb_cur.lastrowid)

        per_scene_dur = round(max(3.0, total_dur / max(1, len(segments))), 1)
        scenes: List[Dict] = []
        for idx, (seg_id, sec_name, text) in enumerate(segments, start=1):
            claim_rows = self.conn.execute(
                "SELECT claim_id FROM script_claim_links WHERE segment_id = ?", (seg_id,)
            ).fetchall()
            claim_ids = [int(c[0]) for c in claim_rows]

            scene_type = "failure_point_closeup" if "failure" in sec_name else "blueprint_overview"
            highlight = "red_failure_zone" if "failure" in sec_name else "cyan_normal_envelope"
            scene = {
                "scene_id": idx,
                "scene_type": scene_type,
                "estimated_duration": per_scene_dur,
                "narration_segment_id": seg_id,
                "visual_objective": f"Illustrate {sec_name.replace('_', ' ')}",
                "visual_description": f"Dark drafting-table blueprint schematic ({highlight}): {text[:120]}",
                "diagram_elements": ["grid_background", "structural_outline", highlight],
                "labels": [sec_name.replace("_", " ").upper()],
                "measurements": [],
                "highlighted_failure_point": highlight,
                "evidence_claim_ids": claim_ids,
                "aspect_ratio": aspect_ratio,
            }
            scenes.append(scene)
            self.conn.execute(
                """
                INSERT INTO storyboard_scenes (
                    storyboard_id, scene_order, scene_type, estimated_duration,
                    narration_segment_id, visual_objective, visual_description,
                    diagram_elements_json, labels_json, measurements_json,
                    highlighted_failure_point, evidence_claim_ids_json, aspect_ratio
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    storyboard_id,
                    idx,
                    scene_type,
                    per_scene_dur,
                    seg_id,
                    scene["visual_objective"],
                    scene["visual_description"],
                    json.dumps(scene["diagram_elements"]),
                    json.dumps(scene["labels"]),
                    json.dumps(scene["measurements"]),
                    highlight,
                    json.dumps(claim_ids),
                    aspect_ratio,
                ),
            )

        self.conn.commit()
        return {
            "storyboard_id": storyboard_id,
            "script_id": script_id,
            "aspect_ratio": aspect_ratio,
            "total_duration_sec": total_dur,
            "scenes": scenes,
        }
