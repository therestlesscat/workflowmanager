"""
Enhanced Class Relationship Analyzer

Analyzes Python codebases for class relationships including:
- Static relationships (inheritance, type hints, instantiation)
- Dynamic relationships (factory functions, singleton patterns, registry lookups)
- Reflected relationships (getattr, importlib, dynamic imports)
"""

import os
import re
import ast
import json
from collections import defaultdict
from typing import Dict, List, Set, Tuple, Any, Optional
from dataclasses import dataclass, field


@dataclass
class ClassInfo:
    """Information about a discovered class"""
    name: str
    file: str
    bases: List[str] = field(default_factory=list)
    module_path: str = ""  # e.g., "modular" or "tui"


@dataclass
class Relationship:
    """A relationship between two classes"""
    from_class: str
    to_class: str
    rel_type: str  # inherits, instantiates, uses, returns, factory, singleton, registry


class EnhancedRelationshipAnalyzer(ast.NodeVisitor):
    """
    AST visitor that extracts class relationships including dynamic patterns.
    """

    def __init__(self, file_path: str, all_class_names: Set[str], source_code: str):
        self.file_path = file_path
        self.all_class_names = all_class_names
        self.source_code = source_code
        self.current_class: Optional[str] = None
        self.current_function: Optional[str] = None
        self.relationships: List[Tuple[str, str, str]] = []
        self.classes_in_file: List[str] = []
        self.factory_functions: Dict[str, str] = {}  # func_name -> returns_class
        self.singleton_instances: Dict[str, str] = {}  # var_name -> class_name
        # Track module-level function class usage (for FastAPI routes, etc.)
        self.module_level_usage: List[Tuple[str, str]] = []  # (class_name, usage_type)

    def visit_ClassDef(self, node: ast.ClassDef):
        self.current_class = node.name
        self.classes_in_file.append(node.name)

        # Inheritance
        for base in node.bases:
            base_name = self._get_name(base)
            if base_name and base_name in self.all_class_names:
                self.relationships.append((node.name, base_name, 'inherits'))

        self.generic_visit(node)
        self.current_class = None

    def visit_FunctionDef(self, node: ast.FunctionDef):
        prev_function = self.current_function
        self.current_function = node.name

        # Check for factory function patterns (functions that return class instances)
        if not self.current_class:
            self._check_factory_function(node)
            # Track module-level function usage for FastAPI routes, etc.
            self._check_module_level_function(node)

        # Check return type annotation
        if node.returns:
            self._check_annotation(node.returns, 'returns')

        # Check parameter type annotations
        for arg in node.args.args:
            if arg.annotation:
                self._check_annotation(arg.annotation, 'uses')

        self.generic_visit(node)
        self.current_function = prev_function

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Call(self, node: ast.Call):
        """Detect class instantiation and factory function calls"""
        name = self._get_name(node.func)

        if self.current_class:
            # Direct class instantiation
            if name and name in self.all_class_names and name != self.current_class:
                self.relationships.append((self.current_class, name, 'instantiates'))

            # Factory function calls (e.g., get_console_router())
            if name and name in self.factory_functions:
                target_class = self.factory_functions[name]
                if target_class in self.all_class_names:
                    self.relationships.append((self.current_class, target_class, 'factory'))

        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute):
        """Detect class attribute access"""
        if self.current_class:
            if isinstance(node.value, ast.Name):
                if node.value.id in self.all_class_names and node.value.id != self.current_class:
                    self.relationships.append((self.current_class, node.value.id, 'uses'))
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign):
        """Detect singleton pattern and module-level class references"""
        # Check for singleton pattern: _instance = None or _instance: Optional[ClassName] = None
        if not self.current_class and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                var_name = target.id
                # Check if assigning a class instantiation
                if isinstance(node.value, ast.Call):
                    class_name = self._get_name(node.value.func)
                    if class_name and class_name in self.all_class_names:
                        self.singleton_instances[var_name] = class_name

        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign):
        """Detect typed singleton patterns and class attribute type annotations"""
        if node.target and isinstance(node.target, ast.Name):
            # Check annotation for class type references
            type_names = self._extract_type_names(node.annotation)
            for type_name in type_names:
                if type_name in self.all_class_names:
                    if self.current_class:
                        # Class attribute with type annotation (e.g., Pydantic field)
                        if type_name != self.current_class:
                            self.relationships.append((self.current_class, type_name, 'uses'))
                    else:
                        # Module-level singleton pattern
                        self.singleton_instances[node.target.id] = type_name

        self.generic_visit(node)

    def _check_factory_function(self, node: ast.FunctionDef):
        """
        Detect factory functions that return class instances.
        Patterns:
        - def get_foo() -> Foo:
        - def create_foo() -> Foo:
        - Functions with return statements that instantiate classes
        """
        # Check return annotation
        if node.returns:
            type_names = self._extract_type_names(node.returns)
            for type_name in type_names:
                if type_name in self.all_class_names:
                    self.factory_functions[node.name] = type_name
                    return

        # Check function body for class instantiation returns
        for child in ast.walk(node):
            if isinstance(child, ast.Return) and child.value:
                if isinstance(child.value, ast.Call):
                    class_name = self._get_name(child.value.func)
                    if class_name and class_name in self.all_class_names:
                        self.factory_functions[node.name] = class_name
                        return

    def _check_module_level_function(self, node: ast.FunctionDef):
        """
        Track class usage in module-level functions (not inside classes).
        This catches FastAPI routes, standalone functions, etc.

        Patterns:
        - Parameter type hints: def foo(request: StartWorkflowRequest)
        - Return type hints: def foo() -> WorkflowResponse
        - Decorator arguments: @router.get(..., response_model=WorkflowResponse)
        - Instantiation in function body: return WorkflowResponse(...)
        - Factory function calls: get_console_router() -> ConsoleRouter
        """
        # Check parameter type annotations
        for arg in node.args.args:
            if arg.annotation:
                type_names = self._extract_type_names(arg.annotation)
                for type_name in type_names:
                    if type_name in self.all_class_names:
                        self.module_level_usage.append((type_name, 'param_type'))

        # Check return type annotation
        if node.returns:
            type_names = self._extract_type_names(node.returns)
            for type_name in type_names:
                if type_name in self.all_class_names:
                    self.module_level_usage.append((type_name, 'return_type'))

        # Check decorators for response_model and similar patterns
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Call):
                for keyword in decorator.keywords:
                    if keyword.arg in ('response_model', 'model', 'schema'):
                        if isinstance(keyword.value, ast.Name):
                            if keyword.value.id in self.all_class_names:
                                self.module_level_usage.append((keyword.value.id, 'decorator'))

        # Check function body for class instantiation and factory function calls
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                call_name = self._get_name(child.func)
                if call_name:
                    # Direct class instantiation
                    if call_name in self.all_class_names:
                        self.module_level_usage.append((call_name, 'instantiates'))
                    # Factory function calls (will be resolved later when we have all factory functions)
                    # Store the function name for later cross-reference
                    elif call_name.startswith('get_') or call_name.startswith('create_'):
                        self.module_level_usage.append((call_name, 'factory_call'))

    def _check_annotation(self, annotation: ast.expr, rel_type: str):
        """Extract class references from type annotations"""
        names = self._extract_type_names(annotation)
        for name in names:
            if name in self.all_class_names and name != self.current_class:
                self.relationships.append((self.current_class, name, rel_type))

    def _extract_type_names(self, node: ast.expr) -> List[str]:
        """Extract all type names from a type annotation"""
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
        elif isinstance(node, ast.BinOp):  # Union types in 3.10+
            names.extend(self._extract_type_names(node.left))
            names.extend(self._extract_type_names(node.right))
        return names

    def _get_name(self, node: ast.expr) -> Optional[str]:
        """Get the name from a node"""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return node.attr
        return None


class DynamicPatternDetector:
    """
    Detects dynamic patterns using regex on source code.
    Catches patterns that AST analysis might miss.
    """

    # Patterns for dynamic class usage
    PATTERNS = [
        # importlib.import_module
        (r'importlib\.import_module\([\'"]([^"\']+)[\'"]\)', 'dynamic_import'),
        # getattr for class access
        (r'getattr\(\s*\w+,\s*[\'"](\w+)[\'"]\)', 'getattr'),
        # __class__.__name__ comparisons
        (r'__class__\.__name__\s*==\s*[\'"](\w+)[\'"]', 'class_check'),
        # isinstance checks
        (r'isinstance\([^,]+,\s*(\w+)\)', 'isinstance'),
        # Registry patterns: registry.get("ClassName") or registry["ClassName"]
        (r'registry\s*[\.\[]\s*[\'"]?(\w+)[\'"]?\s*\]?', 'registry'),
        # Factory patterns with string class names
        (r'create_(\w+)|get_(\w+)|build_(\w+)', 'factory_name'),
    ]

    def __init__(self, source_code: str, all_class_names: Set[str]):
        self.source_code = source_code
        self.all_class_names = all_class_names

    def find_dynamic_references(self) -> List[Tuple[str, str]]:
        """Find dynamically referenced classes"""
        references = []

        for pattern, pattern_type in self.PATTERNS:
            for match in re.finditer(pattern, self.source_code):
                for group in match.groups():
                    if group and group in self.all_class_names:
                        references.append((group, pattern_type))

        return references


def get_python_files(paths: List[str]) -> List[Tuple[str, str]]:
    """
    Get all Python files from given paths.
    Returns list of (full_path, module_prefix) tuples.
    """
    files = []

    for base_path in paths:
        if not os.path.exists(base_path):
            continue

        module_prefix = os.path.basename(base_path)

        for root, dirs, filenames in os.walk(base_path):
            # Skip __pycache__ and test directories
            dirs[:] = [d for d in dirs if d != '__pycache__' and not d.startswith('test')]

            for f in filenames:
                if f.endswith('.py') and not f.startswith('test_'):
                    full_path = os.path.join(root, f)
                    files.append((full_path, module_prefix, base_path))

    return files


def analyze_codebase(paths: List[str]) -> Dict[str, Any]:
    """
    Analyze multiple codebases and return combined class data.

    Args:
        paths: List of paths to analyze (e.g., ['modular', 'tui'])

    Returns:
        Dictionary with 'classes' and 'relationships' keys
    """
    all_classes: Dict[str, ClassInfo] = {}
    all_relationships: List[Tuple[str, str, str]] = []
    factory_functions: Dict[str, str] = {}

    # First pass: collect all class names and basic info
    python_files = get_python_files(paths)

    for filepath, module_prefix, base_path in python_files:
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            tree = ast.parse(content)
            rel_path = os.path.relpath(filepath, base_path).replace('\\', '/')

            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    bases = []
                    for base in node.bases:
                        if isinstance(base, ast.Name):
                            bases.append(base.id)
                        elif isinstance(base, ast.Attribute):
                            bases.append(base.attr)

                    all_classes[node.name] = ClassInfo(
                        name=node.name,
                        file=f"{module_prefix}/{rel_path}",
                        bases=bases,
                        module_path=module_prefix
                    )
        except Exception as e:
            pass

    class_names = set(all_classes.keys())

    # Second pass: find all relationships including dynamic ones
    # Also track which files use which classes at module level
    file_module_usage: Dict[str, List[Tuple[str, str]]] = {}  # filepath -> [(class, type)]

    for filepath, module_prefix, base_path in python_files:
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            tree = ast.parse(content)

            # AST-based analysis
            analyzer = EnhancedRelationshipAnalyzer(filepath, class_names, content)
            analyzer.visit(tree)
            all_relationships.extend(analyzer.relationships)
            factory_functions.update(analyzer.factory_functions)

            # Store module-level usage for later cross-referencing
            if analyzer.module_level_usage:
                file_module_usage[filepath] = analyzer.module_level_usage

            # Dynamic pattern detection
            dynamic_detector = DynamicPatternDetector(content, class_names)
            dynamic_refs = dynamic_detector.find_dynamic_references()

            # Add dynamic references as relationships if we're inside a class context
            # (This is a heuristic - we associate dynamic refs with classes in the same file)
            for class_name in analyzer.classes_in_file:
                for ref_class, ref_type in dynamic_refs:
                    if ref_class != class_name and ref_class in class_names:
                        all_relationships.append((class_name, ref_class, f'dynamic_{ref_type}'))

        except Exception as e:
            pass

    # Create cross-file relationships based on module-level usage
    # If a file uses classes at module level (e.g., FastAPI routes), create relationships
    # between those classes and other classes defined in the same file or imported together
    for filepath, usages in file_module_usage.items():
        used_classes = set()
        for item, usage_type in usages:
            if usage_type == 'factory_call':
                # Resolve factory function to its returned class
                if item in factory_functions:
                    used_classes.add(factory_functions[item])
            elif item in class_names:
                used_classes.add(item)

        # Find classes defined in this file
        file_classes = set()
        for cls_name, cls_info in all_classes.items():
            # Check if class is from this file
            rel_filepath = filepath.replace('\\', '/')
            if cls_info.file.endswith(rel_filepath.split('/')[-1]):
                file_classes.add(cls_name)

        # Create relationships: file's classes -> used classes
        # But we need a better approach: create inter-class relationships
        # If multiple classes are used together in the same module, they're related
        used_list = list(used_classes)
        for i, cls1 in enumerate(used_list):
            for cls2 in used_list[i+1:]:
                if cls1 != cls2 and cls1 in class_names and cls2 in class_names:
                    # Create bidirectional "used_together" relationship
                    all_relationships.append((cls1, cls2, 'used_with'))

    # Third pass: add factory function relationships
    # When a factory function is called, create relationship from caller to returned class
    for func_name, returned_class in factory_functions.items():
        # Find all classes that call this factory function
        for filepath, module_prefix, base_path in python_files:
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()

                # Simple regex to find factory calls
                pattern = rf'{func_name}\s*\('
                if re.search(pattern, content):
                    tree = ast.parse(content)
                    for node in ast.walk(tree):
                        if isinstance(node, ast.ClassDef):
                            # Check if this class calls the factory
                            class_source = ast.get_source_segment(content, node)
                            if class_source and re.search(pattern, class_source):
                                if node.name != returned_class:
                                    all_relationships.append((node.name, returned_class, 'factory'))
            except:
                pass

    # Deduplicate and prioritize relationship types
    rel_priority = {
        'inherits': 0,
        'instantiates': 1,
        'factory': 2,
        'returns': 3,
        'uses': 4,
        'used_with': 5,  # Classes used together in module-level code
        'dynamic_isinstance': 6,
        'dynamic_registry': 7,
        'dynamic_getattr': 8,
        'dynamic_import': 9,
    }

    unique_rels: Dict[Tuple[str, str], str] = {}
    for from_cls, to_cls, rel_type in all_relationships:
        if from_cls not in class_names or to_cls not in class_names:
            continue
        key = (from_cls, to_cls)
        current_priority = rel_priority.get(rel_type, 99)
        existing_priority = rel_priority.get(unique_rels.get(key, ''), 99)
        if current_priority < existing_priority:
            unique_rels[key] = rel_type

    # Build result
    result = {
        'classes': [
            {
                'name': info.name,
                'file': info.file,
                'bases': info.bases,
                'module': info.module_path
            }
            for info in all_classes.values()
        ],
        'relationships': [
            {'from': k[0], 'to': k[1], 'type': v}
            for k, v in unique_rels.items()
        ],
        'stats': {
            'total_classes': len(all_classes),
            'total_relationships': len(unique_rels),
            'by_type': defaultdict(int),
            'by_module': defaultdict(int)
        }
    }

    # Compute stats
    for rel in result['relationships']:
        result['stats']['by_type'][rel['type']] += 1
    for cls in result['classes']:
        result['stats']['by_module'][cls['module']] += 1

    # Convert defaultdicts to regular dicts for JSON serialization
    result['stats']['by_type'] = dict(result['stats']['by_type'])
    result['stats']['by_module'] = dict(result['stats']['by_module'])

    return result


if __name__ == '__main__':
    import sys

    # Default paths relative to script location
    script_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.dirname(script_dir)

    paths = [
        os.path.join(root_dir, 'modular'),
        os.path.join(root_dir, 'tui')
    ]

    result = analyze_codebase(paths)
    print(json.dumps(result, indent=2))
