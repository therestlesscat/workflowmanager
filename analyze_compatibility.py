#!/usr/bin/env python
"""
Analyze compatibility scores between step 1 selections.

Generate CSV with all possible selection paths and their compatibility scores.
"""

import csv
import json
from typing import Dict, List, Any, Tuple
from itertools import combinations


def load_step1_options(step_path: str) -> Dict[str, List[Dict]]:
    """Load all selection options from step 1"""
    with open(step_path, 'r', encoding='utf-8') as f:
        step = json.load(f)

    options = {}

    for module in step.get('modules', []):
        name = module.get('name', '')
        inputs = module.get('inputs', {})

        if 'options' in inputs:
            opts = inputs['options']
            if opts and isinstance(opts, list) and len(opts) > 0:
                if isinstance(opts[0], dict) and 'tags' in opts[0]:
                    options[name] = opts

    return options


def calculate_tag_compatibility(source_tags: Dict, target_tags: Dict) -> float:
    """Calculate compatibility score between two tag sets using AVG method."""
    if not source_tags or not target_tags:
        return 0.0

    category_scores = []

    for category, source_tag_list in source_tags.items():
        if category not in target_tags:
            continue

        target_tag_list = target_tags[category]
        target_lookup = {t['tag']: t['value'] for t in target_tag_list}

        category_score = 0.0
        for source_tag in source_tag_list:
            tag_name = source_tag['tag']
            source_value = source_tag['value']

            if tag_name in target_lookup:
                target_value = target_lookup[tag_name]
                category_score += min(source_value, target_value)

        category_scores.append(category_score)

    if not category_scores:
        return 0.0

    return sum(category_scores) / len(category_scores)


def aggregate_selected_tags(selected_options: List[Dict]) -> Dict[str, List[Dict]]:
    """Aggregate tags from multiple selected options (max value per tag)."""
    aggregated = {}

    for option in selected_options:
        if not isinstance(option, dict) or 'tags' not in option:
            continue

        for category, tag_list in option['tags'].items():
            if category not in aggregated:
                aggregated[category] = {}

            for tag_entry in tag_list:
                tag_name = tag_entry['tag']
                tag_value = tag_entry['value']

                if tag_name not in aggregated[category]:
                    aggregated[category][tag_name] = tag_value
                else:
                    aggregated[category][tag_name] = max(aggregated[category][tag_name], tag_value)

    result = {}
    for category, tag_dict in aggregated.items():
        result[category] = [{'tag': k, 'value': v} for k, v in tag_dict.items()]

    return result


def get_max_compatibility(source_tags: Dict, target_options: List[Dict]) -> Tuple[float, str]:
    """Get the maximum compatibility score across all target options."""
    max_score = 0.0
    best_option = None

    for opt in target_options:
        score = calculate_tag_compatibility(source_tags, opt.get('tags', {}))
        if score > max_score:
            max_score = score
            best_option = opt.get('label', '?')

    return max_score, best_option


def find_dead_ends_csv(options: Dict[str, List[Dict]], output_path: str, threshold: float = 80.0):
    """
    Find combinations where NO option in the next step has >=threshold compatibility.

    These are "dead ends" - user selections that leave no good choice for the next step.

    Output CSV with columns showing the selection so far, which step has no good option,
    and what the best available option scores.
    """
    tone_options = options.get('select_tone', [])
    theme_options = options.get('select_theme', [])
    brightness_options = options.get('select_brightness', [])
    visual_style_options = options.get('select_visual_style', [])

    print(f"Options count:")
    print(f"  Tones: {len(tone_options)}")
    print(f"  Themes: {len(theme_options)}")
    print(f"  Brightness: {len(brightness_options)}")
    print(f"  Visual Styles: {len(visual_style_options)}")
    print(f"\nThreshold: {threshold}%")
    print(f"Output: {output_path}")
    print()

    rows = []

    # Step 1: Tone -> Theme (find tones with no theme >=threshold)
    print("Checking Tone -> Theme...")
    for tone in tone_options:
        tone_label = tone.get('label', '?')
        tone_tags = aggregate_selected_tags([tone])
        max_score, best_option = get_max_compatibility(tone_tags, theme_options)

        if max_score < threshold:
            rows.append({
                'Tone': tone_label,
                'Theme': '',
                'Brightness': '',
                'Visual_Style': '',
                'Dead_End_At': 'Theme',
                'Best_Available': best_option,
                'Best_Score': round(max_score, 1)
            })

    # Step 2: Tone + Theme -> Brightness
    print("Checking Tone + Theme -> Brightness...")
    for tone in tone_options:
        tone_label = tone.get('label', '?')
        for theme in theme_options:
            theme_label = theme.get('label', '?')
            combined_tags = aggregate_selected_tags([tone, theme])
            max_score, best_option = get_max_compatibility(combined_tags, brightness_options)

            if max_score < threshold:
                rows.append({
                    'Tone': tone_label,
                    'Theme': theme_label,
                    'Brightness': '',
                    'Visual_Style': '',
                    'Dead_End_At': 'Brightness',
                    'Best_Available': best_option,
                    'Best_Score': round(max_score, 1)
                })

    # Step 3: Tone + Theme + Brightness -> Visual Style
    print("Checking Tone + Theme + Brightness -> Visual Style...")
    for tone in tone_options:
        tone_label = tone.get('label', '?')
        for theme in theme_options:
            theme_label = theme.get('label', '?')
            for brightness in brightness_options:
                brightness_label = brightness.get('label', '?')
                combined_tags = aggregate_selected_tags([tone, theme, brightness])
                max_score, best_option = get_max_compatibility(combined_tags, visual_style_options)

                if max_score < threshold:
                    rows.append({
                        'Tone': tone_label,
                        'Theme': theme_label,
                        'Brightness': brightness_label,
                        'Visual_Style': '',
                        'Dead_End_At': 'Visual_Style',
                        'Best_Available': best_option,
                        'Best_Score': round(max_score, 1)
                    })

    # Sort by best score (worst first)
    rows.sort(key=lambda r: r['Best_Score'])

    # Write CSV
    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        fieldnames = ['Tone', 'Theme', 'Brightness', 'Visual_Style', 'Dead_End_At', 'Best_Available', 'Best_Score']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWrote {len(rows)} dead-end combinations to {output_path}")

    # Summary by step
    theme_dead_ends = sum(1 for r in rows if r['Dead_End_At'] == 'Theme')
    brightness_dead_ends = sum(1 for r in rows if r['Dead_End_At'] == 'Brightness')
    style_dead_ends = sum(1 for r in rows if r['Dead_End_At'] == 'Visual_Style')

    print(f"\nDead ends by step:")
    print(f"  Tone -> Theme: {theme_dead_ends} tones have no theme >={threshold}%")
    print(f"  Tone+Theme -> Brightness: {brightness_dead_ends} combinations have no brightness >={threshold}%")
    print(f"  T+T+B -> Visual Style: {style_dead_ends} combinations have no style >={threshold}%")

    # Show worst 10
    if rows:
        print(f"\nWorst 10 dead ends:")
        for i, row in enumerate(rows[:10]):
            selections = [row['Tone']]
            if row['Theme']:
                selections.append(row['Theme'])
            if row['Brightness']:
                selections.append(row['Brightness'])
            print(f"  {i+1}. [{' + '.join(selections)}] -> {row['Dead_End_At']}: best is '{row['Best_Available']}' at {row['Best_Score']}%")


def main():
    step_path = r"D:\openai\mod_vnext\modular\workflows\oms\steps\1_user_input\step.json"
    output_path = r"D:\openai\mod_vnext\compatibility_dead_ends.csv"

    print("Loading step 1 options...")
    options = load_step1_options(step_path)
    print()

    find_dead_ends_csv(options, output_path, threshold=80.0)


if __name__ == '__main__':
    main()
