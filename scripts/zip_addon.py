import os
import zipfile
import sys

def zip_folder(folder_path, output_path):
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                if file.endswith('.zip'):
                    continue
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, folder_path)
                zipf.write(file_path, arcname)
    print(f"Created zip: {output_path}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python zip_addon.py <folder_path> <output_path>")
        sys.exit(1)
    zip_folder(sys.argv[1], sys.argv[2])
