import re

# Read the file
with open('/benchmarks/ds-3000.txt', 'r') as f:
    content = f.read()

# Find all lines with the pattern [xxx-num] The ... shall be
pattern = r'([A-Z]{3}-\d{4})\s+The (.+?) shall be'
matches = re.findall(pattern, content)

# Extract subjects (the part after "The" and before "shall be")
subjects = []
for req_id, subject in matches:
    subjects.append(subject.strip())

# Get unique subjects that are literally identical
unique_subjects = list(set(subjects))
unique_subjects.sort()

print(f"Total requirements found: {len(subjects)}")
print(f"Unique subjects: {len(unique_subjects)}")
print("\nList of unique subjects:")
for i, subject in enumerate(unique_subjects, 1):
    print(f"{i:2d}. {subject}")

# Show frequency of each subject
from collections import Counter
subject_counts = Counter(subjects)
print(f"\nSubjects appearing more than once:")
for subject, count in subject_counts.items():
    if count > 1:
        print(f"{subject}: {count} times")
