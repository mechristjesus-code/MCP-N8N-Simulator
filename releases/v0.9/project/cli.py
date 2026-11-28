#!/usr/bin/env python3
import argparse, json
from pathlib import Path
from engine.runtime import run, validate, history

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser(description='MCP-N8N-Simulator v0.9 DAG runtime')
    sub = parser.add_subparsers(dest='command', required=True)
    check = sub.add_parser('validate'); check.add_argument('workflow')
    execute = sub.add_parser('run'); execute.add_argument('workflow'); execute.add_argument('--input', default='{}')
    sub.add_parser('history')
    args = parser.parse_args()
    if args.command == 'history':
        print(json.dumps(history(), indent=2)); return
    wf = json.loads((ROOT / args.workflow).read_text(encoding='utf-8'))
    if args.command == 'validate':
        result = validate(wf); print(json.dumps(result, indent=2)); raise SystemExit(0 if result['valid'] else 1)
    payload = json.loads(args.input)
    print(json.dumps(run(wf, input_data=payload), indent=2))

if __name__ == '__main__': main()
