#!/usr/bin/env python
"""Check TUI dependencies on modular package."""

import os
import sys

script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)
sys.path.insert(0, script_dir)

from analyzer import analyze_codebase

data = analyze_codebase(['../contracts', '../modular', '../tui'])

# Check where shared contract classes ended up
contract_class_names = ['InteractionType', 'SelectOption', 'InteractionRequest',
                       'InteractionResponse', 'EventType', 'MessageLevel',
                       'WorkflowEvent', 'InteractionHandler']

print("Where contract classes are categorized:")
for c in data['classes']:
    if c['name'] in contract_class_names:
        print(f"  {c['name']}: module={c['module']}, file={c['file']}")

print("\n" + "="*60 + "\n")

tui_classes = [c['name'] for c in data['classes'] if c['module'] == 'tui']
modular_classes = [c['name'] for c in data['classes'] if c['module'] == 'modular']
contracts_classes = [c['name'] for c in data['classes'] if c['module'] == 'contracts']

print(f"Contracts classes ({len(contracts_classes)}): {contracts_classes}")
print(f"\nTUI classes: {tui_classes}")
print(f"\nModular classes ({len(modular_classes)}): {modular_classes[:15]}...")

rels = [r for r in data['relationships']
        if (r['from'] in tui_classes and r['to'] in modular_classes) or
           (r['to'] in tui_classes and r['from'] in modular_classes)]

print(f"\nTUI <-> Modular relationships ({len(rels)}):")
for r in rels:
    print(f"  {r['from']} --{r['type']}--> {r['to']}")
