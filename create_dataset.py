"""
Dataset creation module for InfraMitra.
Generates structured train, validation, and held-out test splits of synthetic demonstration images
for verifying the computer vision and transfer-learning pipeline.
Clearly documents that these are synthetic demonstration images, not real transit photographs.
"""

import json
from pathlib import Path
import numpy as np
import cv2
from config import Config

def generate_pattern(cat_idx, variant_seed, base_color):
    """Generate a 224x224 synthetic pattern with variation."""
    np.random.seed(variant_seed)
    img = np.full((224, 224, 3), base_color, dtype=np.uint8)
    
    # Slight color noise
    noise = np.random.randint(-15, 15, (224, 224, 3), dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    if cat_idx == 0:  # Water leakage or dripping taps
        # Faucet and drip droplets
        cv2.rectangle(img, (90, 30), (134, 90), (90, 90, 90), -1)
        # Droplets with slight position offset
        offset_x = np.random.randint(-10, 10)
        cv2.circle(img, (112 + offset_x, 130), 12, (240, 150, 40), -1)
        cv2.circle(img, (112 + offset_x, 175), 16, (245, 180, 50), -1)

    elif cat_idx == 1:  # Overflowing taps or water tanks
        # Overflowing tank reservoir with surface wave lines
        cv2.rectangle(img, (35, 60), (189, 190), (170, 170, 170), -1)
        for y in range(90, 190, 25):
            cv2.line(img, (20, y), (204, y), (240, 190, 60), 3)

    elif cat_idx == 2:  # Damaged water pipes
        # Pipe cylinder with jagged fracture and spray
        cv2.line(img, (30, 112), (194, 112), (130, 130, 130), 24)
        fracture_x = 112 + np.random.randint(-15, 15)
        pts = np.array([[fracture_x - 15, 105], [fracture_x, 120], [fracture_x + 15, 102]], np.int32)
        cv2.polylines(img, [pts], False, (20, 20, 20), 4)
        # Spray
        cv2.line(img, (fracture_x, 100), (fracture_x - 20, 50), (240, 180, 40), 2)
        cv2.line(img, (fracture_x, 100), (fracture_x + 20, 50), (240, 180, 40), 2)

    elif cat_idx == 3:  # Drainage or waterlogging
        # Grate with dark water pooling
        cv2.ellipse(img, (112, 135), (90, 50), 0, 0, 360, (130, 100, 45), -1)
        for x in range(60, 165, 20):
            cv2.line(img, (x, 110), (x, 160), (30, 30, 30), 3)

    elif cat_idx == 4:  # Damaged public facilities
        # Platform bench slats with break line
        cv2.rectangle(img, (40, 75), (184, 105), (80, 110, 150), -1)
        cv2.rectangle(img, (40, 120), (184, 150), (80, 110, 150), -1)
        cv2.line(img, (105, 70), (120, 155), (20, 20, 20), 4)

    else:  # Other maintenance problems
        # Scattered tiles / debris
        for _ in range(12):
            rx = np.random.randint(40, 180)
            ry = np.random.randint(40, 180)
            cv2.rectangle(img, (rx, ry), (rx + 18, ry + 18), (110, 110, 110), -1)

    # Label on synthetic sample
    cv2.putText(img, f"SYNTHETIC DEMO: C{cat_idx}", (8, 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)

    return img

def create_dataset_splits():
    """
    Generate distinct Train, Validation, and Held-Out Test dataset splits.
    Saves images under Config.DATASET_FOLDER and creates dataset_manifest.json.
    """
    Config.init_app()
    dataset_dir = Config.DATASET_FOLDER
    
    train_dir = dataset_dir / "train"
    val_dir = dataset_dir / "val"
    test_dir = dataset_dir / "test"
    
    for d in (train_dir, val_dir, test_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Also maintain Config.TEST_SAMPLES_FOLDER for backwards compatibility
    Config.TEST_SAMPLES_FOLDER.mkdir(parents=True, exist_ok=True)

    base_colors = [
        (205, 185, 105),  # Drip
        (245, 185, 75),   # Overflow
        (105, 105, 185),  # Pipe
        (55, 85, 65),     # Drainage
        (125, 145, 155),  # Facility
        (165, 165, 165),  # Other
    ]

    manifest = {
        "dataset_name": "InfraMitra Synthetic Demonstration Dataset",
        "dataset_type": "synthetic_demonstration",
        "is_synthetic": True,
        "classes": Config.CATEGORIES,
        "splits": {"train": [], "val": [], "test": []},
        "limitation_statement": (
            "This dataset consists of synthetic demonstration samples generated to verify ML pipeline "
            "integration (data loading, training loop, validation loss, evaluation metrics, and uncertainty flags). "
            "It does NOT establish real-world generalization to actual Indian Railway station or bus terminal environments."
        )
    }

    # 1. Generate Training Split: 4 samples per class (24 images)
    print("Generating Training Split (4 samples/class = 24 images)...")
    for cat_idx, cat_name in enumerate(Config.CATEGORIES):
        for i in range(1, 5):
            fname = f"train_cat{cat_idx}_sample{i:02d}.jpg"
            img = generate_pattern(cat_idx, variant_seed=cat_idx * 100 + i, base_color=base_colors[cat_idx])
            cv2.imwrite(str(train_dir / fname), img)
            manifest["splits"]["train"].append({
                "filename": fname,
                "category_index": cat_idx,
                "category_name": cat_name
            })

    # 2. Generate Validation Split: 2 samples per class (12 images)
    print("Generating Validation Split (2 samples/class = 12 images)...")
    for cat_idx, cat_name in enumerate(Config.CATEGORIES):
        for i in range(1, 3):
            fname = f"val_cat{cat_idx}_sample{i:02d}.jpg"
            img = generate_pattern(cat_idx, variant_seed=cat_idx * 200 + i + 50, base_color=base_colors[cat_idx])
            cv2.imwrite(str(val_dir / fname), img)
            manifest["splits"]["val"].append({
                "filename": fname,
                "category_index": cat_idx,
                "category_name": cat_name
            })

    # 3. Generate Held-Out Test Split: 2 samples per class (12 images)
    print("Generating Held-Out Test Split (2 samples/class = 12 images)...")
    for cat_idx, cat_name in enumerate(Config.CATEGORIES):
        for i in range(1, 3):
            fname = f"test_cat{cat_idx}_sample{i:02d}.jpg"
            img = generate_pattern(cat_idx, variant_seed=cat_idx * 300 + i + 90, base_color=base_colors[cat_idx])
            cv2.imwrite(str(test_dir / fname), img)
            # Also write to TEST_SAMPLES_FOLDER for legacy lookups
            cv2.imwrite(str(Config.TEST_SAMPLES_FOLDER / fname), img)
            manifest["splits"]["test"].append({
                "filename": fname,
                "category_index": cat_idx,
                "category_name": cat_name
            })

    # Save Manifest
    manifest_path = dataset_dir / "dataset_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"[SUCCESS] Dataset splits created at: {dataset_dir}")
    print(f"  - Train: {len(manifest['splits']['train'])} samples")
    print(f"  - Validation: {len(manifest['splits']['val'])} samples")
    print(f"  - Held-Out Test: {len(manifest['splits']['test'])} samples")
    return manifest

if __name__ == "__main__":
    create_dataset_splits()
