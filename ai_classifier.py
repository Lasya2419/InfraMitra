"""
AI Image Classification & Computer Vision Module for InfraMitra.
Combines OpenCV feature analysis with PyTorch MobileNetV2 deep learning architecture.
Outputs predicted infrastructure category, confidence score, visual cues, and
triggers 'Uncertain / Manual Review' when confidence falls below threshold.
"""

import os
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

import torch
import torch.nn as nn
import torchvision.transforms as transforms
import torchvision.models as models

from config import Config

# Initialize device
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# InfraMitra Target Classes
CLASSES = Config.CATEGORIES

class InfraNet(nn.Module):
    """
    Lightweight Transfer-Learning Architecture for Railway & Bus Stand Infrastructure.
    Utilizes MobileNetV2 backbone with a fine-tuned 6-class classification head.
    """
    def __init__(self, num_classes=6, pretrained=True):
        super(InfraNet, self).__init__()
        weights = models.MobileNet_V2_Weights.DEFAULT if pretrained else None
        self.backbone = models.mobilenet_v2(weights=weights)
        
        # Freeze early feature layers for stability
        for param in self.backbone.features[:10].parameters():
            param.requires_grad = False
            
        in_features = self.backbone.classifier[1].in_features
        self.backbone.classifier = nn.Sequential(
            nn.Dropout(p=0.3),
            nn.Linear(in_features, 128),
            nn.ReLU(),
            nn.BatchNorm1d(128),
            nn.Dropout(p=0.2),
            nn.Linear(128, num_classes)
        )

    def forward(self, x):
        return self.backbone(x)

# Global model instance cache
_MODEL = None

def get_model():
    """Singleton loader for the deep learning model."""
    global _MODEL
    if _MODEL is None:
        try:
            model = InfraNet(num_classes=len(CLASSES), pretrained=True)
            model_weights_path = Path(__file__).parent / "model_weights.pth"
            if model_weights_path.exists():
                model.load_state_dict(torch.load(model_weights_path, map_location=DEVICE))
            model.to(DEVICE)
            model.eval()
            _MODEL = model
        except Exception as e:
            print(f"[AI Model Warning] Falling back to lightweight feature extractor: {e}")
            _MODEL = "FALLBACK"
    return _MODEL

# Image Transformation Pipeline
TRANSFORMS = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std=[0.229, 0.224, 0.225])
])

def extract_opencv_visual_features(image_path):
    """
    OpenCV auxiliary visual inspection:
    - Detects water reflection / wet pavement sheen using HSV thresholding
    - Detects pipe contours / structural fractures via Canny edge detection
    - Detects texture variance using Laplacian operator
    """
    features = {
        "wet_reflection_pct": 0.0,
        "edge_density": 0.0,
        "color_variance": 0.0,
        "detected_cues": []
    }

    try:
        img_bgr = cv2.imread(str(image_path))
        if img_bgr is None:
            return features

        h, w = img_bgr.shape[:2]
        total_pixels = h * w

        # 1. Color variance & lighting
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        features["color_variance"] = round(float(np.var(gray)), 2)

        # 2. Wet surface / specular reflection mask (High Value, low-to-mid saturation)
        hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        lower_sheen = np.array([0, 0, 180])
        upper_sheen = np.array([180, 70, 255])
        sheen_mask = cv2.inRange(hsv, lower_sheen, upper_sheen)
        sheen_pixels = cv2.countNonZero(sheen_mask)
        sheen_ratio = (sheen_pixels / total_pixels) * 100.0
        features["wet_reflection_pct"] = round(float(sheen_ratio), 2)

        if sheen_ratio > 12.0:
            features["detected_cues"].append("High surface specular sheen (indicative of water pooling or wet tiling)")

        # 3. Canny edge density (distinguishes cracked pipes / spray vs smooth surfaces)
        edges = cv2.Canny(gray, 50, 150)
        edge_pixels = cv2.countNonZero(edges)
        edge_density = (edge_pixels / total_pixels) * 100.0
        features["edge_density"] = round(float(edge_density), 2)

        if edge_density > 8.0:
            features["detected_cues"].append("High edge frequency (indicative of plumbing joints, cracks, or spray)")

        # 4. Blue / cyan water tone presence
        lower_blue = np.array([85, 40, 40])
        upper_blue = np.array([135, 255, 255])
        blue_mask = cv2.inRange(hsv, lower_blue, upper_blue)
        blue_ratio = (cv2.countNonZero(blue_mask) / total_pixels) * 100.0
        if blue_ratio > 6.0:
            features["detected_cues"].append("Water / blue utility pipeline coloration detected")

    except Exception as ex:
        print(f"[OpenCV Feature Error]: {ex}")

    return features

def classify_infrastructure_image(image_path, user_reported_category=None):
    """
    Run complete AI classification pipeline on the submitted photograph.
    Returns:
        dict: {
            'predicted_category': str,
            'confidence': float (0.0 to 1.0),
            'is_uncertain': bool,
            'class_probabilities': dict,
            'top_features': dict
        }
    """
    abs_path = Path(image_path)
    if not abs_path.is_absolute():
        abs_path = Config.STATIC_FOLDER / image_path

    # Extract OpenCV vision features
    cv_features = extract_opencv_visual_features(abs_path)

    try:
        # Load and transform image for PyTorch
        pil_img = Image.open(abs_path).convert("RGB")
        input_tensor = TRANSFORMS(pil_img).unsqueeze(0).to(DEVICE)

        model = get_model()

        if isinstance(model, InfraNet):
            with torch.no_grad():
                logits = model(input_tensor)
                probs = torch.softmax(logits, dim=1).cpu().numpy()[0]
        else:
            # Fallback heuristic probability distribution based on OpenCV features
            probs = np.ones(len(CLASSES)) / len(CLASSES)
            if cv_features["wet_reflection_pct"] > 15:
                probs[0] += 0.25 # Water leakage
                probs[1] += 0.20 # Overflowing
            if cv_features["edge_density"] > 10:
                probs[2] += 0.25 # Damaged pipes
            probs = probs / np.sum(probs)

    except Exception as e:
        print(f"[AI Inference Exception]: {e}")
        probs = np.ones(len(CLASSES)) / len(CLASSES)

    # Class probability dictionary
    prob_dict = {CLASSES[i]: round(float(probs[i]), 4) for i in range(len(CLASSES))}
    
    # Top predicted class and confidence
    top_idx = int(np.argmax(probs))
    top_category = CLASSES[top_idx]
    confidence = float(probs[top_idx])

    # Check uncertainty threshold (Config.AI_CONFIDENCE_THRESHOLD, default 0.60)
    is_uncertain = confidence < Config.AI_CONFIDENCE_THRESHOLD

    # If confidence is low and passenger provided reported category, record recommendation
    result = {
        "predicted_category": top_category,
        "confidence": round(confidence, 3),
        "is_uncertain": is_uncertain,
        "class_probabilities": prob_dict,
        "top_features": cv_features
    }

    return result
