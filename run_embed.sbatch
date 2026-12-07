#!/bin/bash
#SBATCH --job-name=wte_embed
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --mem=64G
#SBATCH --time=02:00:00
#SBATCH --output=logs/embed_%j.out

# Edit these two lines to match how you activated your env for embed.py
module load anaconda3
source activate wte

cd "$SLURM_SUBMIT_DIR"
python src/precompute.py --embed
python src/precompute.py --map
python src/evaluate_gold.py --compare
