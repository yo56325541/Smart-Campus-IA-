import os

# Les tests locaux ne doivent jamais solliciter le GPU du PC : tout tourne sur CPU.
os.environ["CUDA_VISIBLE_DEVICES"] = ""
