"""CLI:  python -m sql_layer build data/dirty_sales.csv | kpi | alerts | export | ask "..." | seed-demo"""
import argparse
import json

from . import agent, bi_export, demo_seed, ops, warehouse
from .kpi import generate_sql_summary


def main():
    ap = argparse.ArgumentParser(prog="sql_layer")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("file")
    sub.add_parser("kpi"); sub.add_parser("alerts"); sub.add_parser("export")
    sub.add_parser("seed-demo")
    a = sub.add_parser("ask"); a.add_argument("question")
    args = ap.parse_args()

    if args.cmd == "build":
        r = warehouse.build_warehouse(args.file)
        for s in r["steps"]:
            print(f"  [{s['step']:<9}] {s['detail']}: {s['rows']}")
        print(f"\nLoaded {r['loaded_rows']} rows | rejected {r['rejected_rows']} | "
              f"reconciled: {r['reconciled']}")
    elif args.cmd == "kpi":
        print(json.dumps(generate_sql_summary(), indent=2, default=str))
    elif args.cmd == "alerts":
        print("New tickets:", ops.scan_for_alerts())
    elif args.cmd == "export":
        print("\n".join(bi_export.export_for_bi()))
    elif args.cmd == "seed-demo":
        print("Inserted", demo_seed.seed_demo(), "synthetic chat logs")
    elif args.cmd == "ask":
        r = agent.ask(args.question)
        print("SQL:", r["sql"]); print(r["answer"])


main()
