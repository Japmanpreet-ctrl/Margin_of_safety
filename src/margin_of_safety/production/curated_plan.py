"""Compile topic-specific drawings and timed narration into a universal specification."""
from dataclasses import asdict
import math
from pathlib import Path
import sqlite3

from margin_of_safety.pipeline_spec import DocumentarySpec, EvidenceItemSpec, SceneSpec, SubtitleCue
from margin_of_safety.production.curated_scenes import RECIPES, smoke_drawings
from margin_of_safety.production.universal import Asset, UniversalScene, compile_plan, choose_asset, validate_render_plan

SECTION_NAMES = ("anomaly_hook", "normal_system", "hidden_failure_mechanism", "failure_sequence", "engineering_lesson")

def reviewed_topic(conn: sqlite3.Connection, topic_id: int) -> dict:
    import json
    row=conn.execute("SELECT review_json,status,visual_recipe FROM curated_topic_reviews WHERE topic_id=?",(topic_id,)).fetchone()
    if not row or row[1] != "production_ready" or row[2] not in RECIPES:
        raise ValueError(f"Topic {topic_id} has no production-ready visual recipe")
    return json.loads(row[0])

def ensure_curated_brief(conn: sqlite3.Connection, topic_id: int, topic: dict) -> None:
    """Use reviewed source notes only. Never include older search results."""
    import json
    source=topic["source"]
    claims=conn.execute("""SELECT claim_text FROM evidence_claims ec
        JOIN research_sources_v2 rs ON rs.source_id=ec.evidence_source_id
        WHERE ec.topic_id=? AND ec.verification_status='source_checked' AND rs.source_url=?
        ORDER BY ec.claim_id""",(topic_id,source["url"])).fetchall()
    if not set(topic["evidence_notes"]).issubset({r[0] for r in claims}):
        raise ValueError("Reviewed claims are missing or have changed")
    conn.execute("""INSERT OR REPLACE INTO research_briefs
      (topic_id,central_question,system_description,normal_operating_conditions,failure_mechanism,
       sequence_of_failure_json,investigator_findings,corrective_actions,engineering_lessons,
       unresolved_questions_json,sources_json,evidence_coverage,readiness_status)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
      (topic_id,topic["hook"],topic["visual"],"",topic["mechanism"],__import__("json").dumps(topic["evidence_notes"]),
       " ".join(topic["evidence_notes"]), "",topic["lesson"],"[]",__import__("json").dumps([source["url"]]),
       1.0,"ready_for_review"))
    conn.commit()

def build_spec(topic_id: int, topic: dict, texts: list[str], boundaries: list[int], external_evidence=()) -> tuple[DocumentarySpec, dict]:
    if len(texts)!=5 or len(boundaries)!=6 or boundaries[0]!=0:
        raise ValueError("Five ordered narration segments and six frame boundaries are required")
    if any(b<=a for a,b in zip(boundaries,boundaries[1:])) or any(not t.strip() for t in texts):
        raise ValueError("Empty narration or invalid frame boundaries")
    drawings=RECIPES[topic["slug"]]()
    source=topic["source"]
    attribution=f'{source["agency"]} · {source["publication_date"][:4]}'
    spec_scenes=[]
    scenes=[]
    assets=[]
    cues=[]
    for i,(drawing,narration) in enumerate(zip(drawings,texts),1):
        start,end=boundaries[i-1:i+1]
        motion=next(s["motion"]["kind"] for s in drawing.shapes if "motion" in s)
        aid=f'{topic["slug"]}-{i}'
        asset=Asset(aid,topic["category"],topic["title"],drawing.mechanism,"scientific_diagram",
                    "illustrative",attribution,source["url"],drawing.shapes)
        choose_asset(topic["category"],topic["title"],drawing.mechanism,drawing.objective,[asset])
        assets.append(asset)
        spec_scenes.append(SceneSpec(i,SECTION_NAMES[i-1],narration,drawing.objective,topic["title"],
            "remotion_svg",aid,drawing.heading,[0,0,0],"scientific_diagram",start,end,"cut","cut",
            "illustrative",[],True,"Review the schematic and claims against the source."))
        scenes.append(UniversalScene(i,drawing.heading,topic["title"],topic["category"],narration,
            drawing.objective,[],drawing.mechanism,aid,{"zoom_start":1,"zoom_end":1},
            {"kind":motion},{"style":"flat technical illustration"},start,end,"illustrative",
            "cut",attribution,{"placement":"bottom"}))
        words=narration.split()
        groups=[words[j:j+8] for j in range(0,len(words),8)]
        if len(groups)>1 and len(groups[-1])<3:
            groups[-2].extend(groups.pop())
        total=sum(len(g) for g in groups)
        previous=start
        used=0
        for g in groups:
            used+=len(g)
            stop=start+round((end-start)*used/total)
            cues.append({"start_frame":previous,"end_frame":stop,"text":" ".join(g)})
            previous=stop
    # The universal validator checks declared motion, unique geometry, timing and source references.
    for s in scenes:
        s.components=["topic-specific schematic"]
    plan=compile_plan({"title":topic["title"],"subject":topic["title"],"category":topic["category"]},scenes,assets)
    plan["subtitles"]=cues
    validate_render_plan(plan)
    evidence=[EvidenceItemSpec("primary",source["title"],source["url"],"consult publisher terms",
        attribution,"direct_historical")]
    spec=DocumentarySpec(topic_id,topic["title"],topic["category"],topic["mechanism"],
        "mechanism and lesson","restrained_local_ambience",texts[0],texts[-1],
        total_frames=boundaries[-1],scenes=spec_scenes,evidence=evidence,
        subtitles=[SubtitleCue(i,c["start_frame"]/30,c["end_frame"]/30,c["text"],"phrase")
                   for i,c in enumerate(cues,1)],
        quality_gates={"source_reviewed":True,"visual_recipe":topic["slug"],"human_review_required":True,"universal_plan":plan})
    if external_evidence:
        from margin_of_safety.production.media_acquisition import verified_provenance
        manifest = [verified_provenance(media, terms) for media, terms in external_evidence]
        plan["external_evidence"] = manifest
        spec.quality_gates["external_evidence"] = manifest
    if spec.validate():
        raise ValueError(f"Invalid documentary specification {spec.validate()}")
    return spec,plan
