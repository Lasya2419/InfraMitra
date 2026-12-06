"""
Training & Fine-Tuning Module for InfraMitra Classifier.
Trains MobileNetV2 classification layers strictly on the Training split (dataset/train/)
and monitors loss and accuracy on the separate Validation split (dataset/val/).
Never trains on or touches the Held-Out Test split.
"""

import json
from pathlib import Path
import torch
import torch.nn as nn
import torch.optim as optim
from PIL import Image
from config import Config
from ai_classifier import InfraNet, TRANSFORMS, DEVICE, CLASSES
from create_dataset import create_dataset_splits

def load_split_data(split_name="train"):
    """Load images and labels for a specific split from dataset_manifest.json."""
    manifest_path = Config.DATASET_FOLDER / "dataset_manifest.json"
    if not manifest_path.exists():
        print(f"Manifest not found. Generating dataset splits first...")
        create_dataset_splits()

    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    split_items = manifest["splits"].get(split_name, [])
    split_dir = Config.DATASET_FOLDER / split_name

    images = []
    labels = []
    for item in split_items:
        img_path = split_dir / item["filename"]
        if img_path.exists():
            img = Image.open(img_path).convert("RGB")
            images.append(TRANSFORMS(img))
            labels.append(item["category_index"])

    if not images:
        return None, None

    X = torch.stack(images).to(DEVICE)
    y = torch.tensor(labels, dtype=torch.long).to(DEVICE)
    return X, y

def train_and_save():
    print("==========================================================")
    print(" InfraMitra AI - Training Loop with Separate Val Split   ")
    print("==========================================================")

    # 1. Load Training Data
    X_train, y_train = load_split_data("train")
    if X_train is None:
        print("[ERROR] No training data found.")
        return

    # 2. Load Validation Data
    X_val, y_val = load_split_data("val")

    print(f"Loaded Training samples:   {len(X_train)} (4 per class across 6 classes)")
    print(f"Loaded Validation samples: {len(X_val) if X_val is not None else 0} (2 per class across 6 classes)")

    # 3. Model & Optimizer
    model = InfraNet(num_classes=len(CLASSES), pretrained=True).to(DEVICE)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.backbone.classifier.parameters(), lr=0.003, weight_decay=1e-4)

    epochs = 35
    best_val_loss = float("inf")
    best_weights = None

    for epoch in range(epochs):
        # Training Phase
        model.train()
        optimizer.zero_grad()
        outputs = model(X_train)
        loss = criterion(outputs, y_train)
        loss.backward()
        optimizer.step()

        train_preds = torch.argmax(outputs, dim=1)
        train_acc = (train_preds == y_train).float().mean().item() * 100

        # Validation Phase
        val_loss_val = None
        val_acc_val = None
        if X_val is not None:
            model.eval()
            with torch.no_grad():
                val_outputs = model(X_val)
                v_loss = criterion(val_outputs, y_val)
                val_preds = torch.argmax(val_outputs, dim=1)
                val_loss_val = v_loss.item()
                val_acc_val = (val_preds == y_val).float().mean().item() * 100

                if val_loss_val < best_val_loss:
                    best_val_loss = val_loss_val
                    best_weights = model.state_dict().copy()

        if (epoch + 1) % 5 == 0 or epoch == epochs - 1:
            val_info = f" | Val Loss: {val_loss_val:.4f} | Val Acc: {val_acc_val:.1f}%" if val_loss_val is not None else ""
            print(f"Epoch [{epoch+1:02d}/{epochs}] - Train Loss: {loss.item():.4f} - Train Acc: {train_acc:.1f}%{val_info}")

    # 4. Save Best Model Checkpoint
    weights_path = Path(__file__).parent / "model_weights.pth"
    save_state = best_weights if best_weights is not None else model.state_dict()
    torch.save(save_state, weights_path)
    print(f"\n[SUCCESS] Trained model weights saved to: {weights_path.name}")
    print("[NOTE] Held-Out Test split was NOT touched during training. Run evaluate_model.py for independent evaluation.")

if __name__ == "__main__":
    train_and_save()
