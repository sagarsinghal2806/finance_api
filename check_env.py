print("--- STARTING TEST ---")
import os
try:
    from dotenv import load_dotenv
    print("Dotenv library imported.")
    load_dotenv()
    print("load_dotenv() executed.")
except ImportError:
    print("Error: python-dotenv not installed. Run 'pip install python-dotenv'")

uri = os.getenv("MONGO_URI")
print(f"Captured URI: {uri}")
print("--- END TEST ---")