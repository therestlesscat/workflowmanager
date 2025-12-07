"""
Analyze class relationships in the modular codebase.
Outputs JSON with all classes and their relationships.
"""

import os
import re
import ast
import json
from collections import defaultdict

modular_path = r'D:\openai\mod_vnext\modular'

class RelationshipAnalyzer(ast.NodeVisitor):
    def __init__(self, file_path, all_class_names):
        self.file_path = file_path
        self.all_class_names = all_class_names
        self.current_class = None
        self.relationships = []  # (from_class, to_class, rel_type)
        self.classes_in_file = []

    def visit_ClassDef(self, node):
        self.current_class = node.name
        self.classes_in_file.append(node.name)

        # Inheritance
        for base in node.bases:
            base_name = self._get_name(base)
            if base_name and base_name in self.all_class_names:
                self.relationships.append((node.name, base_name, 'inherits'))

        self.generic_visit(node)
        self.current_class = None

    def visit_FunctionDef(self, node):
        if not self.current_class:
            self.generic_visit(node)
            return

        # Check return type annotation
        if node.returns:
            self._check_annotation(node.returns, 'returns')

        # Check parameter type annotations
        for arg in node.args.args:
            if arg.annotation:
                self._check_annotation(arg.annotation, 'uses')

        self.generic_visit(node)

    def visit_Call(self, node):
        if self.current_class:
            name = self._get_name(node.func)
            if name and name in self.all_class_names and name != self.current_class:
                self.relationships.append((self.current_class, name, 'instantiates'))
        self.generic_visit(node)

    def visit_Attribute(self, node):
        if self.current_class:
            if isinstance(node.value, ast.Name):
                # Check for Class.method() patterns
                if node.value.id in self.all_class_names and node.value.id != self.current_class:
                    self.relationships.append((self.current_class, node.value.id, 'uses'))
        self.generic_visit(node)

    def _check_annotation(self, annotation, rel_type):
        names = self._extract_type_names(annotation)
        for name in names:
            if name in self.all_class_names and name != self.current_class:
                self.relationships.append((self.current_class, name, rel_type))

    def _extract_type_names(self, node):
        names = []
        if isinstance(node, ast.Name):
            names.append(node.id)
        elif isinstance(node, ast.Subscript):
            names.extend(self._extract_type_names(node.value))
            names.extend(self._extract_type_names(node.slice))
        elif isinstance(node, ast.Tuple):
            for elt in node.elts:
                names.extend(self._extract_type_names(elt))
        elif isinstance(node, ast.Attribute):
            names.append(node.attr)
        return names

    def _get_name(self, node):
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return node.attr
        return None

def get_python_files(path):
    files = []
    for root, dirs, filenames in os.walk(path):
        dirs[:] = [d for d in dirs if d != '__pycache__' and not d.startswith('test')]
        for f in filenames:
            if f.endswith('.py') and not f.startswith('test_'):
                files.append(os.path.join(root, f))
    return files

# First pass: collect all class names and basic info
all_classes = {}
for filepath in get_python_files(modular_path):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        tree = ast.parse(content)
        rel_path = os.path.relpath(filepath, modular_path).replace('\\', '/')

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                bases = []
                for base in node.bases:
                    if isinstance(base, ast.Name):
                        bases.append(base.id)
                    elif isinstance(base, ast.Attribute):
                        bases.append(base.attr)
                all_classes[node.name] = {
                    'file': rel_path,
                    'bases': bases
                }
    except:
        pass

class_names = set(all_classes.keys())

# Second pass: find all relationships
all_relationships = []
for filepath in get_python_files(modular_path):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        tree = ast.parse(content)

        analyzer = RelationshipAnalyzer(filepath, class_names)
        analyzer.visit(tree)
        all_relationships.extend(analyzer.relationships)
    except Exception as e:
        pass

# Deduplicate and prioritize relationship types
rel_priority = {'inherits': 0, 'instantiates': 1, 'returns': 2, 'uses': 3, 'references': 4}
unique_rels = {}
for from_cls, to_cls, rel_type in all_relationships:
    key = (from_cls, to_cls)
    if key not in unique_rels or rel_priority.get(rel_type, 5) < rel_priority.get(unique_rels[key], 5):
        unique_rels[key] = rel_type

final_rels = [{'from': k[0], 'to': k[1], 'type': v} for k, v in unique_rels.items()]

result = {
    'classes': [{'name': k, 'file': v['file'], 'bases': v['bases']} for k, v in all_classes.items()],
    'relationships': final_rels
}

print(json.dumps(result, indent=2))
