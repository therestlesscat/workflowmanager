"""
Quick test of module auto-discovery
"""

from engine.module_registry import ModuleRegistry

def test_discovery():
    registry = ModuleRegistry()

    # Discover all modules
    count = registry.discover_modules()

    print(f"Discovered {count} modules:")
    print()

    # List all modules by category
    modules_by_category = {}
    for module_id in sorted(registry.list_modules()):
        category = module_id.split('.')[0]
        if category not in modules_by_category:
            modules_by_category[category] = []
        modules_by_category[category].append(module_id)

    for category, modules in sorted(modules_by_category.items()):
        print(f"{category.upper()} ({len(modules)} modules):")
        for module_id in modules:
            print(f"  - {module_id}")
        print()

if __name__ == "__main__":
    test_discovery()
