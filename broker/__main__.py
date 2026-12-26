"""Command line. Run `python -m broker --help`."""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from databases.usauctionbrokers import USAuctionBrokers

from . import buylist, config, connectors, report, simulate
from .agents import informer
from .free_apis import metal_spot
from .llm import AgentError
from .models import Lot
from .money import most_metal
from .pipeline import add_live_bids, appraise
from .screen import shortlist

LOTS = config.DATA / "lots.json"


def scan(cfg: dict) -> None:
    lots = USAuctionBrokers(cfg).fetch()
    config.DATA.mkdir(exist_ok=True)
    LOTS.write_text(json.dumps([lot.model_dump() for lot in lots], indent=1))
    print(f"Saved {len(lots)} open lots to {LOTS}")


def load_lots() -> list[Lot]:
    if not LOTS.exists():
        raise SystemExit("No lots yet. Run: python -m broker scan")
    return [Lot.model_validate(row) for row in json.loads(LOTS.read_text())]


def add_bids(lots: list[Lot], path: Path) -> None:
    """bids.csv: lot_id,current_bid,shipping (shipping may be blank)."""
    with path.open() as handle:
        rows = {row["lot_id"]: row for row in csv.DictReader(handle)}
    for lot in lots:
        if row := rows.get(lot.lot_id):
            lot.current_bid = float(row["current_bid"])
            lot.shipping = float(row["shipping"]) if row.get("shipping") else None


def find(cfg: dict, limit: int, only: list[str], bids: Path | None) -> None:
    lots, metals = load_lots(), metal_spot()
    spot = metals["usd_per_troy_ounce"]
    print(report.metals_line(metals))
    budget = cfg.get("simulation", {}).get("budget")
    if bids:
        add_bids(lots, bids)
    chosen = [lot for lot in lots if lot.lot_id in only] if only else shortlist(
        lots, spot, limit, cfg["focus"]["metal_and_coins_only"], most_metal(budget, cfg) if budget else float("inf"))
    mcp = connectors.for_researcher(connectors.load())

    def one(lot: Lot):
        try:
            case = appraise(lot, spot, cfg, mcp=mcp)
            print(f"{lot.lot_id}  {report.headline(case)}  {lot.title[:60]}", flush=True)
            return case
        except AgentError as error:
            print(f"{lot.lot_id}  failed: {error}", flush=True)

    with ThreadPoolExecutor(4) as pool:
        cases = [case for case in pool.map(one, chosen) if case]
    if not bids:      # after the agents are done, so a bid cannot sway them
        print(add_live_bids(cases, cfg))
    out = config.DATA / "runs" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    (out / "cases.json").write_text(json.dumps([c.model_dump() for c in cases], indent=1))
    (out / "report.md").write_text(report.summary(cases, metals))
    print(f"\n{len(cases)} of {len(chosen)} lots reviewed. Read {out / 'report.md'}")


def check_connectors() -> None:
    servers = connectors.load()
    if not servers:
        print("No connector is enabled in connectors/connectors.toml")
    for name, server in servers.items():
        try:
            problems = asyncio.run(connectors.check(name, server))
        except Exception as error:  # a broken server must not hide the others
            problems = [f"could not start: {error}"]
        print(f"{name}: {'ready' if not problems else 'needs work'}")
        for problem in problems:
            print(f"  - {problem}")
        for tool in server.get("read_tools", []):
            if keys := connectors.missing_keys(server, tool):
                print(f"  - {tool} is off until you add {', '.join(keys)} to .env")


def main() -> None:
    parser = argparse.ArgumentParser(prog="broker", description="Find undervalued auction lots and explain why.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("scan", help="download the open lots")
    f = commands.add_parser("find", help="run the agents and write an explained report")
    f.add_argument("--limit", type=int, default=10, help="how many of the top-ranked lots to review")
    f.add_argument("--lot", action="append", default=[], help="review this lot id (repeatable)")
    f.add_argument("--bids", type=Path, help="CSV of current bids you copied after signing in")
    commands.add_parser("simulate", help="what it would have bought with your budget, and why; spends nothing")
    commands.add_parser("buylist", help="the lots a real buyer would take at a profit today, as a page; spends nothing")
    a = commands.add_parser("ask", help="an agent runs the programs in databases/ and answers a question about current prices")
    a.add_argument("question", nargs="+")
    commands.add_parser("connectors", help="check your MCP servers")
    args = parser.parse_args()
    config.load_env()
    cfg = config.load()
    if args.command == "scan":
        scan(cfg)
    elif args.command == "find":
        find(cfg, args.limit, args.lot, args.bids)
    elif args.command == "simulate":
        simulate.run(cfg)
    elif args.command == "buylist":
        buylist.run(load_lots(), cfg)
    elif args.command == "ask":
        try:
            print(informer.show(informer.run(" ".join(args.question), cfg)[0]))
        except AgentError as error:
            raise SystemExit(f"No answer: {error}")
    else:
        check_connectors()


if __name__ == "__main__":
    main()
