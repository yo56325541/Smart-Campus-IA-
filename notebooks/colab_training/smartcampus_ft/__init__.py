"""Bibliothèque partagée du pipeline de fine-tuning QLoRA SmartCampus AI (Google Colab).

Les notebooks `notebooks/colab_training/0X_*.ipynb` importent ce paquet pour que la
logique (préparation du dataset, masquage des labels, entraînement, évaluation,
fusion LoRA, export Ollama) soit testable hors notebook.

Les modules lourds (torch, transformers, peft, bitsandbytes) ne sont importés
qu'à l'intérieur des fonctions qui en ont besoin : la préparation du dataset
fonctionne avec la bibliothèque standard seule.
"""

__version__ = "1.0.0"
