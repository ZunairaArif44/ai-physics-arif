# ai-physics-arif

## Description
This notebook sends three physics questions to a large language model through the Groq API and compares its answers with accepted values from the PDG and a standard textbook derivation.

## Environment
Built with conda, Python 3.11, tested on macOS (Apple Silicon). All package versions are pinned in environment.yml.

## Reproducing the results
1. Clone this repository and open the folder.
2. Create the environment: conda env create -f environment.yml
3. Activate it: conda activate ai-physics
4. Get a free API key at console.groq.com.
5. Create a file named .env in the project folder containing one line: GROQ_API_KEY=your_key_here
6. Start Jupyter: jupyter notebook
7. Open week02_arif.ipynb and run the cells from the top.

Re-running will not reproduce the model's answers exactly. The outputs in the notebook are the responses received when it was run.

## Model choice
The assignment's default is OpenAI's gpt-4o-mini. I used Groq through litellm instead, the free-tier alternative the assignment permits, with the model groq/openai/gpt-oss-120b.

## API key safety
The key is loaded from .env with python-dotenv and never appears in the notebook. .env is listed in .gitignore. I confirmed with git status that .env is not tracked, and searched the committed files for the key prefix, finding no occurrences.

## Use of AI assistance
I used an AI assistant (Claude, by Anthropic) to help set up the environment, write the query function, and identify errors in the Bhabha derivation. I verified the Z and η_b values myself against the PDG.

## Reflection
The Z and η_b masses were correct within 0.15σ; the Z value matched the older 2020 PDG figure rather than the current one; the Bhabha derivation reached the right result through invalid steps; and a model name suggested by an AI assistant turned out to have been retired.I believe that the effort put in doing research assissted with AI can reduce the time it but must be cross checked, cross referenced and evaluated everytime AI is used before submission.
