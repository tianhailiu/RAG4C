import json

def load_observables_from_json(file_path: str) -> list[str]:
    """
    Load observables from a JSON file and extract the 'name' field from each object.
    
    Args:
        file_path: Path to the JSON file (e.g., 'output/03_observables.json')
    
    Returns:
        A list of observable names (strings)
    """
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
        
        # Extract 'name' field from each object in the list
        observable_names = [item['name'] for item in data]
        return observable_names
    
    except FileNotFoundError:
        print(f"Error: File '{file_path}' not found.")
        return []
    except json.JSONDecodeError:
        print(f"Error: File '{file_path}' is not valid JSON.")
        return []
    except KeyError:
        print("Error: One or more objects in the JSON is missing the 'name' field.")
        return []


# Usage example
if __name__ == "__main__":
    observables = load_observables_from_json('../evaluation/results/synthetic/ds-03/03_observables.json')
    print(observables)
    # Output: ['brake_pedal_force', 'steering_rack_turning_angle']
