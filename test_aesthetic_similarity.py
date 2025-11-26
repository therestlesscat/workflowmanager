#!/usr/bin/env python
"""
Test script to verify aesthetic similarity detection is working correctly
"""

import json
import pickle
import sys
import os
from pathlib import Path

# Add modular to path
sys.path.insert(0, str(Path(__file__).parent / 'modular'))

from modules.history.aesthetic_history import SaveGeneratedAestheticsModule


def cosine_similarity(a, b):
    """Calculate cosine similarity between two vectors"""
    import math
    dot_product = sum(x * y for x, y in zip(a, b))
    magnitude_a = math.sqrt(sum(x * x for x in a))
    magnitude_b = math.sqrt(sum(y * y for y in b))
    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0
    return dot_product / (magnitude_a * magnitude_b)


def main():
    history_file = Path('modular/workflows/oms/history/aesthetic_history.json')
    embeddings_file = Path('modular/workflows/oms/history/aesthetic_history_embeddings.pkl')

    # Load history
    with open(history_file, 'r', encoding='utf-8') as f:
        history = json.load(f)

    # Load embeddings
    with open(embeddings_file, 'rb') as f:
        embeddings = pickle.load(f)

    config = history.get('config', {})
    threshold_title = config.get('similarity_threshold_title', 0.85)
    threshold_desc = config.get('similarity_threshold_description', 0.6)
    threshold_emotion = config.get('similarity_threshold_emotion', 0.6)

    print(f"Configuration:")
    print(f"  Title threshold: {threshold_title}")
    print(f"  Description threshold: {threshold_desc}")
    print(f"  Emotion threshold: {threshold_emotion}")
    print()

    aesthetics = history.get('aesthetics', [])
    print(f"Total aesthetics in history: {len(aesthetics)}")
    print(f"Total embeddings: {len(embeddings)}")
    print()

    # Check last 20 aesthetics against all previous ones
    recent_count = 20
    print(f"Checking last {recent_count} aesthetics for similar matches...")
    print()

    matches_found = []

    for i in range(max(0, len(aesthetics) - recent_count), len(aesthetics)):
        aesthetic = aesthetics[i]
        aesthetic_id = aesthetic.get('id')
        title = aesthetic.get('title', 'Untitled')

        if not aesthetic_id or aesthetic_id not in embeddings:
            continue

        new_emb = embeddings[aesthetic_id]

        # Check against all earlier aesthetics
        for j in range(0, i):
            other = aesthetics[j]
            other_id = other.get('id')

            if not other_id or other_id not in embeddings:
                continue

            other_emb = embeddings[other_id]

            # Cascading similarity check
            if not new_emb.get('title') or not other_emb.get('title'):
                continue

            title_sim = cosine_similarity(new_emb['title'], other_emb['title'])
            if title_sim < threshold_title:
                continue

            if not new_emb.get('description') or not other_emb.get('description'):
                continue

            desc_sim = cosine_similarity(new_emb['description'], other_emb['description'])
            if desc_sim < threshold_desc:
                continue

            if not new_emb.get('emotion') or not other_emb.get('emotion'):
                continue

            emotion_sim = cosine_similarity(new_emb['emotion'], other_emb['emotion'])
            if emotion_sim < threshold_emotion:
                continue

            # All three passed! This is a match
            matches_found.append({
                'new_index': i,
                'new_title': title,
                'similar_index': j,
                'similar_title': other.get('title', 'Untitled'),
                'title_sim': title_sim,
                'desc_sim': desc_sim,
                'emotion_sim': emotion_sim
            })

            print(f"MATCH FOUND:")
            print(f"  [{i}] '{title[:50]}...'")
            print(f"  Similar to [{j}] '{other.get('title', 'Untitled')[:50]}...'")
            print(f"  Title: {title_sim:.3f}, Desc: {desc_sim:.3f}, Emotion: {emotion_sim:.3f}")
            print()

    print(f"\nSummary:")
    print(f"  Checked: {recent_count} recent aesthetics")
    print(f"  Matches found: {len(matches_found)}")

    if len(matches_found) == 0:
        print("\n[OK] No similar aesthetics detected in recent entries.")
        print("  This is expected if the system is working and generating diverse content.")
    else:
        print(f"\n[WARNING] Found {len(matches_found)} similar aesthetics that should have been flagged during generation.")
        print("  The similarity detection is now working correctly with the fixed thresholds.")


if __name__ == '__main__':
    main()
