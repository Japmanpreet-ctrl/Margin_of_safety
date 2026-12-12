"""Command-line interface (`mos`) for Margin of Safety Agent."""

import argparse
import json
import sys
from typing import List, Optional

from margin_of_safety.config.settings import Settings
from margin_of_safety.editorial.concept import EditorialEngine, InsufficientResearchError
from margin_of_safety.editorial.packager import MetadataPackager
from margin_of_safety.production.openmontage_adapter import OpenMontageAdapter, ProductionBlockedError
from margin_of_safety.production.piper_adapter import PiperAdapter, PiperError
from margin_of_safety.publishing.youtube import PublishBlockedError, YouTubePublisher
from margin_of_safety.quality.video_qc import ProductionApprovalBlockedError, VideoQC
from margin_of_safety.research.engine import ResearchEngine
from margin_of_safety.scheduler.daily import DailyScheduler
from margin_of_safety.scripting.evaluator import ApprovalBlockedError, ScriptEvaluator
from margin_of_safety.scripting.generator import ScriptGenerator
from margin_of_safety.sources.http_client import HttpClient
from margin_of_safety.sources.registry import REGISTRY_ENTRIES, get_automated_adapters
from margin_of_safety.storage.migrations import run_migrations
from margin_of_safety.storyboard.planner import StoryboardPlanner
from margin_of_safety.topics.backlog import seed_backlog


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mos", description="Margin of Safety Agent CLI")
    sub = parser.add_subparsers(dest="group", required=True)

    # mos research ...
    res_p = sub.add_parser("research", help="Primary-source research commands")
    res_sub = res_p.add_subparsers(dest="action", required=True)

    res_sub.add_parser("sources", help="List registered primary sources")

    search_p = res_sub.add_parser("search", help="Search automated primary sources")
    search_p.add_argument("query", help="Search query")
    search_p.add_argument("--limit", type=int, default=5)

    disc_p = res_sub.add_parser("discover", help="Discover topics from primary sources")
    disc_p.add_argument("--query", default="structural engineering failure")
    disc_p.add_argument("--limit", type=int, default=5)
    disc_p.add_argument("--dry-run", action="store_true")

    run_p = res_sub.add_parser("run", help="Run research pipeline for a topic ID")
    run_p.add_argument("--topic-id", type=int, required=True)
    run_p.add_argument("--dry-run", action="store_true")

    res_sub.add_parser("list", help="List topics with research status")

    brief_p = res_sub.add_parser("brief", help="Show research brief for a topic ID")
    brief_p.add_argument("topic_id", type=int)

    # mos topics ...
    top_p = sub.add_parser("topics", help="Topic backlog & deduplication commands")
    top_sub = top_p.add_subparsers(dest="action", required=True)

    top_sub.add_parser("seed", help="Seed initial 30 unverified topics from data/seed_topics.yaml")
    top_sub.add_parser("queue", help="Show prioritized topic queue")
    top_sub.add_parser("duplicates", help="Show topics sharing failure mechanisms")

    app_p = top_sub.add_parser("approve", help="Approve a topic for scripting")
    app_p.add_argument("topic_id", type=int)

    # mos editorial ...
    ed_p = sub.add_parser("editorial", help="Editorial concept & packaging commands")
    ed_sub = ed_p.add_subparsers(dest="action", required=True)
    con_p = ed_sub.add_parser("concept", help="Create editorial concept from research brief")
    con_p.add_argument("--topic-id", type=int, required=True)
    con_p.add_argument("--format", default="short", choices=["short", "long"])
    pkg_p = ed_sub.add_parser("package", help="Generate publishing metadata JSON")
    pkg_p.add_argument("--script-id", type=int, required=True)

    # mos script ...
    sc_p = sub.add_parser("script", help="Script generation, review, and approval")
    sc_sub = sc_p.add_subparsers(dest="action", required=True)
    gen_p = sc_sub.add_parser("generate", help="Generate a versioned script")
    gen_p.add_argument("--topic-id", type=int, required=True)
    gen_p.add_argument("--format", default="short", choices=["short", "long"])
    rev_p = sc_sub.add_parser("review", help="Evaluate script factual readiness")
    rev_p.add_argument("--script-id", type=int, required=True)
    show_p = sc_sub.add_parser("show", help="Show script details")
    show_p.add_argument("--script-id", type=int, required=True)
    sapp_p = sc_sub.add_parser("approve", help="Approve script version")
    sapp_p.add_argument("--script-id", type=int, required=True)

    # mos storyboard ...
    sb_p = sub.add_parser("storyboard", help="Storyboard generation")
    sb_sub = sb_p.add_subparsers(dest="action", required=True)
    sb_gen = sb_sub.add_parser("generate", help="Generate JSON storyboard")
    sb_gen.add_argument("--script-id", type=int, required=True)

    # mos production ...
    pr_p = sub.add_parser("production", help="OpenMontage, Piper, and Video QC commands")
    pr_sub = pr_p.add_subparsers(dest="action", required=True)
    pr_sub.add_parser("preflight", help="Check production dependencies")
    pr_sub.add_parser("openmontage-check", help="Check OpenMontage installation")
    pr_sub.add_parser("voice-test", help="Test Piper TTS availability")
    pr_prep = pr_sub.add_parser("prepare", help="Prepare production job from approved script")
    pr_prep.add_argument("--script-id", type=int, required=True)
    pr_prep.add_argument("--test-only", action="store_true")
    pr_ho = pr_sub.add_parser("handoff", help="Export OpenMontage handoff package")
    pr_ho.add_argument("--job-id", type=int, required=True)
    pr_qc = pr_sub.add_parser("qc", help="Run Video QC on rendered MP4")
    pr_qc.add_argument("--job-id", type=int, required=True)
    pr_qc.add_argument("--mp4", required=True)
    pr_app = pr_sub.add_parser("approve", help="Approve production job after QC")
    pr_app.add_argument("--job-id", type=int, required=True)

    # mos publish ...
    pub_p = sub.add_parser("publish", help="Safe YouTube publishing commands")
    pub_sub = pub_p.add_subparsers(dest="action", required=True)
    pub_sub.add_parser("status", help="Show publishing configuration & safety flags")
    pub_sub.add_parser("oauth-check", help="Validate OAuth client_secrets and token cache")
    pub_sub.add_parser("queue", help="List pending publishing records")
    pub_app = pub_sub.add_parser("approve", help="Approve a publishing record for private upload")
    pub_app.add_argument("--publish-id", type=int, required=True)
    pub_up = pub_sub.add_parser("upload-private", help="Upload private video (dry-run by default)")
    pub_up.add_argument("--publish-id", type=int, required=True)
    pub_up.add_argument("--live", action="store_true", help="Execute live private upload (requires YOUTUBE_ENABLED=true)")

    # mos scheduler ...
    sch_p = sub.add_parser("scheduler", help="Daily automation commands")
    sch_sub = sch_p.add_subparsers(dest="action", required=True)
    sch_sub.add_parser("status", help="Show scheduler status")
    sch_sub.add_parser("run-once", help="Run daily preparation workflow once")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = Settings.load()
    conn = run_migrations(settings.sqlite_db_path)

    try:
        if args.group == "research":
            if args.action == "sources":
                for e in REGISTRY_ENTRIES:
                    print(f"[{e.integration_status:16}] {e.agency:6} | {e.name} ({e.docs_url})")
                return 0

            client = HttpClient(cache_dir=settings.data_dir / "http_cache")
            adapters = get_automated_adapters(client)
            engine = ResearchEngine(conn, adapters)

            if args.action == "search":
                results = engine.search_all(args.query, limit=args.limit)
                for r in results:
                    print(f"[{r.agency}] {r.title} | {r.url}")
                print(f"Total results: {len(results)}")
                return 0

            if args.action == "discover":
                if args.dry_run:
                    print(f"[DRY-RUN] Would search automated adapters for '{args.query}' (limit={args.limit})")
                    return 0
                results = engine.search_all(args.query, limit=args.limit)
                print(f"Discovered {len(results)} candidate source records.")
                return 0

            if args.action == "run":
                brief = engine.run_topic_research(args.topic_id, dry_run=args.dry_run)
                print(f"Topic {brief.topic_id}: readiness={brief.readiness_status}, sources={len(brief.sources)}")
                return 0

            if args.action == "list":
                rows = conn.execute(
                    "SELECT topic_id, title, status, overall_score FROM topic_candidates ORDER BY topic_id"
                ).fetchall()
                for tid, title, status, score in rows:
                    print(f"{tid:3d} | {status:12} | {score:5.1f} | {title}")
                return 0

            if args.action == "brief":
                row = conn.execute(
                    "SELECT central_question, failure_mechanism, readiness_status, sources_json "
                    "FROM research_briefs WHERE topic_id = ?",
                    (args.topic_id,),
                ).fetchone()
                if not row:
                    print(f"No brief found for topic_id={args.topic_id}", file=sys.stderr)
                    return 1
                print(json.dumps({
                    "topic_id": args.topic_id,
                    "central_question": row[0],
                    "failure_mechanism": row[1],
                    "readiness_status": row[2],
                    "sources": json.loads(row[3]),
                }, indent=2))
                return 0

        if args.group == "topics":
            if args.action == "seed":
                count = seed_backlog(conn, settings.project_root / "data" / "seed_topics.yaml")
                print(f"Seeded {count} new unverified topics.")
                return 0

            if args.action == "queue":
                rows = conn.execute(
                    "SELECT topic_id, title, category, overall_score, status "
                    "FROM topic_candidates ORDER BY overall_score DESC, topic_id ASC"
                ).fetchall()
                for tid, title, cat, score, status in rows:
                    print(f"{tid:3d} | {score:5.1f} | {status:12} | {cat:22} | {title}")
                return 0

            if args.action == "duplicates":
                rows = conn.execute(
                    "SELECT failure_mechanism, COUNT(*), GROUP_CONCAT(title, ', ') "
                    "FROM topic_candidates GROUP BY failure_mechanism HAVING COUNT(*) > 1"
                ).fetchall()
                if not rows:
                    print("No duplicate or shared failure mechanisms found.")
                for mech, cnt, titles in rows:
                    print(f"{mech} ({cnt}): {titles}")
                return 0

            if args.action == "approve":
                cur = conn.execute(
                    "UPDATE topic_candidates SET status = 'approved', updated_at = datetime('now') "
                    "WHERE topic_id = ?",
                    (args.topic_id,),
                )
                conn.commit()
                if cur.rowcount == 0:
                    print(f"Topic ID {args.topic_id} not found", file=sys.stderr)
                    return 1
                print(f"Topic {args.topic_id} approved.")
                return 0

        if args.group == "editorial":
            if args.action == "concept":
                try:
                    c = EditorialEngine(conn).create_concept(args.topic_id, fmt=args.format)
                    print(f"Created concept {c.concept_id} ({c.format}): {c.working_title}")
                    return 0
                except InsufficientResearchError as exc:
                    print(f"Blocked: {exc}", file=sys.stderr)
                    return 1
            if args.action == "package":
                meta = MetadataPackager(conn).generate(args.script_id)
                print(json.dumps(meta, indent=2))
                return 0

        if args.group == "script":
            if args.action == "generate":
                try:
                    s = ScriptGenerator(conn).generate(args.topic_id, format_type=args.format)
                    print(f"Generated script {s.script_id} v{s.version} ({s.format_type}, {s.word_count} words, ~{s.estimated_duration_sec}s)")
                    return 0
                except InsufficientResearchError as exc:
                    print(f"Blocked: {exc}", file=sys.stderr)
                    return 1
            if args.action == "review":
                ev = ScriptEvaluator(conn).evaluate(args.script_id)
                print(f"Script {ev.script_id}: score={ev.overall_score}, factual_pass={ev.factual_pass}, {ev.explanation}")
                return 0 if ev.factual_pass else 1
            if args.action == "show":
                row = conn.execute(
                    "SELECT script_id, version, format_type, status, primary_title, full_narration "
                    "FROM scripts_v2 WHERE script_id = ?",
                    (args.script_id,),
                ).fetchone()
                if not row:
                    print(f"Script {args.script_id} not found", file=sys.stderr)
                    return 1
                print(f"Script {row[0]} v{row[1]} [{row[2]}] ({row[3]}): {row[4]}\n\n{row[5]}")
                return 0
            if args.action == "approve":
                try:
                    aid = ScriptEvaluator(conn).approve_script(args.script_id)
                    print(f"Script {args.script_id} approved (approval_id={aid}).")
                    return 0
                except ApprovalBlockedError as exc:
                    print(f"Approval blocked: {exc}", file=sys.stderr)
                    return 1

        if args.group == "storyboard":
            if args.action == "generate":
                sb = StoryboardPlanner(conn).generate(args.script_id)
                print(json.dumps(sb, indent=2))
                return 0

        if args.group == "production":
            om = OpenMontageAdapter(conn, settings.output_dir, settings.openmontage_dir)
            piper = PiperAdapter(settings.piper_bin, settings.piper_model_path)
            qc = VideoQC(conn)

            if args.action == "preflight":
                print(f"OpenMontage installed: {om.is_openmontage_installed()}")
                print(f"Piper installed: {piper.is_available()}")
                return 0 if (om.is_openmontage_installed() and piper.is_available()) else 1
            if args.action == "openmontage-check":
                print(f"OPENMONTAGE_DIR={settings.openmontage_dir} installed={om.is_openmontage_installed()}")
                return 0 if om.is_openmontage_installed() else 1
            if args.action == "voice-test":
                try:
                    piper.validate_model()
                    print("Piper model valid.")
                    return 0
                except PiperError as exc:
                    print(f"Piper not ready: {exc}", file=sys.stderr)
                    return 1
            if args.action == "prepare":
                try:
                    job = om.prepare_job(args.script_id, is_test_only=args.test_only)
                    print(f"Prepared job {job.job_id} at {job.handoff_dir}")
                    return 0
                except ProductionBlockedError as exc:
                    print(f"Blocked: {exc}", file=sys.stderr)
                    return 1
            if args.action == "handoff":
                path = om.export_handoff(args.job_id)
                print(f"Exported OpenMontage handoff: {path}")
                return 0
            if args.action == "qc":
                from pathlib import Path
                res = qc.run_qc(args.job_id, Path(args.mp4))
                print(f"QC {res.overall_status}: {len(res.checks)} checks")
                return 0 if res.overall_status == "PASS" else 1
            if args.action == "approve":
                try:
                    aid = qc.approve_production(args.job_id)
                    print(f"Production job {args.job_id} approved (approval_id={aid}).")
                    return 0
                except ProductionApprovalBlockedError as exc:
                    print(f"Approval blocked: {exc}", file=sys.stderr)
                    return 1

        if args.group == "publish":
            pub = YouTubePublisher(conn, settings)
            if args.action == "status":
                print(json.dumps({
                    "youtube_enabled": settings.youtube_enabled,
                    "privacy": settings.youtube_upload_privacy,
                    "auto_publish": settings.youtube_auto_publish,
                    "auto_schedule": settings.youtube_auto_schedule,
                    "notify_subscribers": settings.youtube_notify_subscribers,
                }, indent=2))
                return 0
            if args.action == "oauth-check":
                try:
                    pub.validate_oauth()
                    print("OAuth credentials and token cache valid.")
                    return 0
                except PublishBlockedError as exc:
                    print(f"OAuth not ready: {exc}", file=sys.stderr)
                    return 1
            if args.action == "queue":
                rows = conn.execute(
                    "SELECT publish_id, job_id, lifecycle_state, privacy_status, youtube_video_id "
                    "FROM publishing_records ORDER BY publish_id"
                ).fetchall()
                for pid, jid, st, priv, yid in rows:
                    print(f"{pid:3d} | job={jid:3d} | {st:25} | {priv:8} | {yid}")
                return 0
            if args.action == "approve":
                pub.approve_for_private_upload(args.publish_id)
                print(f"Publish ID {args.publish_id} approved for private upload.")
                return 0
            if args.action == "upload-private":
                try:
                    res = pub.upload_private(args.publish_id, dry_run=not args.live)
                    print(f"Upload result: state={res.lifecycle_state}, privacy={res.privacy_status}, id={res.youtube_video_id}, dry_run={res.dry_run}")
                    return 0
                except PublishBlockedError as exc:
                    print(f"Upload blocked: {exc}", file=sys.stderr)
                    return 1

        if args.group == "scheduler":
            sch = DailyScheduler(conn, settings)
            if args.action == "status":
                print(f"daily_automation_enabled={settings.daily_automation_enabled} timezone={settings.timezone}")
                return 0
            if args.action == "run-once":
                res = sch.run_once(force_manual=True)
                print(json.dumps(res, indent=2))
                return 0
    finally:
        conn.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
