"""
Backward compatibility wrapper for create_dataset.py.
Calls create_dataset_splits() to populate Train, Validation, and Held-Out Test splits.
"""
from create_dataset import create_dataset_splits

def create_synthetic_test_images():
    return create_dataset_splits()

if __name__ == "__main__":
    create_dataset_splits()
