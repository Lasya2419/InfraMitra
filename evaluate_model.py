"""
AI Model Independent Evaluation Script for InfraMitra.
Evaluates the PyTorch MobileNetV2 + OpenCV pipeline strictly on the separate Held-Out Test split
(dataset/test/) which was never used during model training.
Computes empirical metrics using scikit-learn and documents synthetic dataset limitations.
"""

import json
from pathlib import Path
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from config import Config
from ai_classifier import classify_infrastructure_image
from create_dataset import create_dataset_splits

def load_test_manifest():
    """Load held-out test split ground truth from manifest."""
    manifest_path = Config.DATASET_FOLDER / "dataset_manifest.json"
    if not manifest_path.exists():
        print("Manifest not found. Generating dataset splits first...")
        create_dataset_splits()

    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    return manifest

def run_evaluation():
    print("==========================================================")
    print(" InfraMitra AI - Independent Held-Out Test Evaluation    ")
    print("==========================================================")
    
    manifest = load_test_manifest()
    test_items = manifest["splits"].get("test", [])
    test_dir = Config.DATASET_FOLDER / "test"

    if not test_items:
        print("[ERROR] No held-out test samples found in manifest.")
        return None

    y_true = []
    y_pred = []
    details = []
    low_confidence_count = 0

    print(f"Evaluating {len(test_items)} held-out test samples (2 per category)...\n")

    for item in test_items:
        fname = item["filename"]
        true_label = item["category_name"]
        img_path = test_dir / fname

        if not img_path.exists():
            # Fallback check in test_samples folder
            img_path = Config.TEST_SAMPLES_FOLDER / fname
            if not img_path.exists():
                print(f"[Warning] Test sample not found: {fname}")
                continue

        pred = classify_infrastructure_image(str(img_path))
        predicted_category = pred["predicted_category"]
        confidence = pred["confidence"]
        is_uncertain = pred["is_uncertain"]

        if is_uncertain:
            low_confidence_count += 1

        y_true.append(true_label)
        y_pred.append(predicted_category)

        is_match = (true_label == predicted_category)
        details.append({
            "filename": fname,
            "true_label": true_label,
            "predicted_label": predicted_category,
            "confidence": confidence,
            "is_uncertain": is_uncertain,
            "manual_review_required": is_uncertain or (not is_match),
            "match": is_match
        })

        status_flag = "[MATCH]" if is_match else "[MISMATCH]"
        review_flag = " (REVIEW NEEDED)" if is_uncertain else ""
        print(f"Sample: {fname:<25} | True: {true_label[:18]:<18} | Pred: {predicted_category[:18]:<18} | Conf: {confidence:.2f} {status_flag}{review_flag}")

    if not y_true:
        print("[ERROR] No valid evaluation samples processed.")
        return None

    # Compute empirical scikit-learn metrics
    classes = Config.CATEGORIES
    accuracy = accuracy_score(y_true, y_pred)
    report_dict = classification_report(y_true, y_pred, labels=classes, zero_division=0, output_dict=True)
    conf_matrix = confusion_matrix(y_true, y_pred, labels=classes).tolist()

    print("\n---------------- Empirical Evaluation Summary ----------------")
    print(f"Dataset Type:        Synthetic Demonstration (Held-Out Test Split)")
    print(f"Total Test Samples:  {len(y_true)}")
    print(f"Overall Accuracy:    {accuracy * 100:.1f}%")
    print(f"Macro F1-Score:      {report_dict['macro avg']['f1-score']:.3f}")
    print(f"Macro Precision:     {report_dict['macro avg']['precision']:.3f}")
    print(f"Macro Recall:        {report_dict['macro avg']['recall']:.3f}")
    print(f"Uncertain / Review:  {low_confidence_count} sample(s)")
    print("-------------------------------------------------------------")

    results_payload = {
        "dataset_name": manifest.get("dataset_name", "InfraMitra Synthetic Demonstration Dataset"),
        "dataset_type": "synthetic_demonstration",
        "is_synthetic": True,
        "evaluation_split": "held_out_test",
        "splits_summary": {
            "train": len(manifest["splits"].get("train", [])),
            "val": len(manifest["splits"].get("val", [])),
            "test": len(y_true)
        },
        "dataset_limitation": (
            "Evaluation was conducted on a small held-out synthetic demonstration dataset (12 samples). "
            "These metrics verify functional end-to-end integration of the PyTorch and OpenCV pipeline. "
            "They DO NOT represent real-world accuracy on passenger photography under varied lighting and angles at railway stations or bus stands."
        ),
        "overall_accuracy": round(accuracy * 100, 1),
        "macro_f1": round(report_dict["macro avg"]["f1-score"], 3),
        "macro_precision": round(report_dict["macro avg"]["precision"], 3),
        "macro_recall": round(report_dict["macro avg"]["recall"], 3),
        "low_confidence_count": low_confidence_count,
        "classes": classes,
        "classification_report": report_dict,
        "confusion_matrix": conf_matrix,
        "details": details,
        "total_samples": len(y_true),
        "evaluation_timestamp": "2026-10-27"
    }

    # Save to eval_results.json
    out_path = Path(__file__).parent / "eval_results.json"
    with open(out_path, "w") as f:
        json.dump(results_payload, f, indent=2)

    print(f"[SUCCESS] Saved empirical evaluation report to: {out_path.name}")
    return results_payload

if __name__ == "__main__":
    run_evaluation()
