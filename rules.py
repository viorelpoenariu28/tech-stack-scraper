import json
import glob

def load_technologies():
    technologies = {}
    for path in glob.glob('webappanalyzer/src/technologies/*.json'):
        with open(path, encoding='utf-8') as f:
            technologies.update(json.load(f))
    return technologies

def as_list(value):
    if isinstance(value, str):
        return [value]
    return value